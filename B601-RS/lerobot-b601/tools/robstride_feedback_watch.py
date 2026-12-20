"""Receive B601-RS status copies with kernel timestamps on a passive CAN socket.

MotorBridge's MotorState has no receive timestamp. This listener never sends
frames, changes firmware, or consumes MotorBridge's receive socket. The drag
controller uses its decoded status snapshot for both gravity and recording,
so an old MotorBridge cache cannot masquerade as a newly measured pose.

Only extended private-protocol comm-type 2 status replies and comm-type 24
active reports from configured motor/host IDs count. Version replies, RTR/error
frames and malformed packets are ignored.
Kernel wall-clock timestamps are mapped to monotonic time using the offset at
socket creation. A large clock adjustment invalidates the listener rather than
making a queued old packet appear fresh. Real CAN/firmware reporting is still
an explicit deployment check; unit tests use recorded-shape packets and mocks.
"""

from __future__ import annotations

import math
import socket
import struct
import time
from dataclasses import dataclass
from typing import Mapping


FRAME = struct.Struct("=IB3x8s")
TIMESPEC = struct.Struct("@ll")
EFF = 0x80000000
RTR = 0x40000000
ERR = 0x20000000
STATUS_TYPE = 2
ACTIVE_REPORT_TYPE = 24
STATUS_TYPES = (STATUS_TYPE, ACTIVE_REPORT_TYPE)
# CAN_ERR_FLAG in a Linux receive mask selects error frames instead of
# ordinary data frames. ingest() still rejects packets carrying ERR.
STATUS_FILTER_MASK = EFF | RTR | 0x1F00FFFF
SO_TIMESTAMPNS = getattr(socket, "SO_TIMESTAMPNS", 35)
CLOCK_OFFSET_TOLERANCE_NS = 1_000_000
# Bounds match the local MotorBridge private-protocol RS model catalog.
B601_RS_LIMITS = {"rs-00": (4.0 * math.pi, 33.0, 14.0), "rs-06": (4.0 * math.pi, 50.0, 36.0)}


class FeedbackTimeout(RuntimeError):
    """At least one configured motor lacks a sufficiently recent status frame."""


class TimestampClockError(RuntimeError):
    """A wall-clock step invalidates the listener's wall/monotonic conversion."""


@dataclass(frozen=True)
class StatusFrame:
    """One decoded, timestamped motor frame in rad, rad/s, N m and degrees C."""

    pos: float
    vel: float
    torq: float
    temperature_c: float
    fault_bits: int
    mode_state: int
    received_unix_ns: int
    received_monotonic_ns: int


def require_fresh(
    frames: Mapping[str, StatusFrame],
    names: tuple[str, ...],
    timeout_s: float,
    now_monotonic_ns: int,
    *,
    after_monotonic_ns: int | None = None,
) -> dict[str, StatusFrame]:
    """Require recent frames for every motor, optionally after a shutdown barrier.

    Checking per motor prevents one responding joint from hiding a silent
    joint. Re-reading a snapshot never advances its receive timestamps.
    """
    invalid = []
    for name in names:
        frame = frames.get(name)
        if frame is None:
            invalid.append(name + " (missing)")
            continue
        age_s = (now_monotonic_ns - frame.received_monotonic_ns) * 1e-9
        if age_s < -0.001 or age_s > timeout_s:
            invalid.append(f"{name} (age={age_s:.3f}s)")
        elif after_monotonic_ns is not None and frame.received_monotonic_ns <= after_monotonic_ns:
            invalid.append(name + " (before return-to-zero completed)")
    if invalid:
        raise FeedbackTimeout("B601-RS status feedback unavailable: " + ", ".join(invalid))
    return {name: frames[name] for name in names}


class RobStrideFeedbackWatch:
    """Observe each motor on an independent socket without transmitting CAN."""

    def __init__(
        self,
        channel: str,
        motor_ids: Mapping[str, tuple[int, int]],
        motor_limits: Mapping[str, tuple[float, float, float]],
    ) -> None:
        """Validate the mapping and bind filters with Linux receive timestamps."""
        self.motor_ids = dict(motor_ids)
        self.motor_limits = dict(motor_limits)
        if not self.motor_ids or self.motor_ids.keys() != self.motor_limits.keys():
            raise ValueError("feedback IDs and model limits must cover the same motors")
        if len(set(self.motor_ids.values())) != len(self.motor_ids):
            raise ValueError("motor/host pairs must be unique")
        for name, (motor, host) in self.motor_ids.items():
            if not 1 <= motor <= 255 or not 0 <= host <= 255:
                raise ValueError(f"invalid motor/host ID for {name}")
            if any(not math.isfinite(value) or value <= 0 for value in self.motor_limits[name]):
                raise ValueError(f"invalid model limits for {name}")
        self._names_by_id = {pair: name for name, pair in self.motor_ids.items()}
        self._frames: dict[str, StatusFrame] = {}
        self._replies: dict[str, StatusFrame] = {}
        self.first_fault: tuple[str, StatusFrame] | None = None
        self._wall_offset_ns = time.time_ns() - time.monotonic_ns()
        self.clock_changed = False
        self._sock = socket.socket(socket.AF_CAN, socket.SOCK_RAW, socket.CAN_RAW)
        try:
            filters = b"".join(
                struct.pack("=II", EFF | (comm_type << 24) | (motor << 8) | host, STATUS_FILTER_MASK)
                for motor, host in self.motor_ids.values()
                for comm_type in STATUS_TYPES
            )
            self._sock.setsockopt(socket.SOL_CAN_RAW, socket.CAN_RAW_FILTER, filters)
            self._sock.setsockopt(socket.SOL_SOCKET, SO_TIMESTAMPNS, 1)
            self._sock.bind((channel,))
            self._sock.setblocking(False)
        except BaseException:
            self._sock.close()
            raise

    def ingest(self, packet: bytes, received_unix_ns: int) -> None:
        """Decode a valid status and retain the actual kernel receive time.

        Position/velocity/torque scaling matches MotorBridge decode_status_frame;
        RS00 and RS06 require different velocity and torque bounds. Bits 16..21
        are fault flags, bits 22..23 are mode, and neither is part of motor ID.
        """
        if len(packet) != FRAME.size or received_unix_ns <= 0:
            return
        raw_id, length, data = FRAME.unpack(packet)
        if not raw_id & EFF or raw_id & (RTR | ERR) or length != 8:
            return
        can_id = raw_id & 0x1FFFFFFF
        comm_type = (can_id >> 24) & 0x1F
        if comm_type not in STATUS_TYPES or (comm_type == STATUS_TYPE and data[:3] == b"\x00\xc4\x56"):
            return
        name = self._names_by_id.get(((can_id >> 8) & 255, can_id & 255))
        if name is None:
            return
        previous = self._frames.get(name)
        if previous is not None and received_unix_ns <= previous.received_unix_ns:
            return
        pmax, vmax, tmax = self.motor_limits[name]
        position, velocity, torque, temperature = struct.unpack(">HHHH", data)
        self._frames[name] = StatusFrame(
            pos=(position / 0x7FFF - 1.0) * pmax,
            vel=(velocity / 0x7FFF - 1.0) * vmax,
            torq=(torque / 0x7FFF - 1.0) * tmax,
            temperature_c=temperature * 0.1,
            fault_bits=(can_id >> 16) & 0x3F,
            mode_state=(can_id >> 22) & 0x03,
            received_unix_ns=received_unix_ns,
            received_monotonic_ns=received_unix_ns - self._wall_offset_ns,
        )
        if comm_type == STATUS_TYPE:
            self._replies[name] = self._frames[name]
        if self._frames[name].fault_bits and self.first_fault is None:
            self.first_fault = (name, self._frames[name])

    def drain(self) -> None:
        """Read a bounded batch; delayed queue draining does not refresh old data."""
        offset = time.time_ns() - time.monotonic_ns()
        if abs(offset - self._wall_offset_ns) > CLOCK_OFFSET_TOLERANCE_NS:
            self.clock_changed = True
            raise TimestampClockError("system wall clock changed; CAN receive timestamps need a new listener")
        for _ in range(256):
            try:
                packet, ancillary, flags, _address = self._sock.recvmsg(FRAME.size, 128)
            except BlockingIOError:
                return
            if flags & (socket.MSG_TRUNC | socket.MSG_CTRUNC):
                continue
            for level, kind, payload in ancillary:
                if level == socket.SOL_SOCKET and kind == SO_TIMESTAMPNS and len(payload) >= TIMESPEC.size:
                    seconds, nanoseconds = TIMESPEC.unpack(payload[:TIMESPEC.size])
                    self.ingest(packet, seconds * 1_000_000_000 + nanoseconds)
                    break

    def snapshot(self) -> dict[str, StatusFrame]:
        """Return a copy whose frozen entries retain their original receive times."""
        return dict(self._frames)

    def reply_snapshot(self) -> dict[str, StatusFrame]:
        """Type 2 only. An unsolicited type 24 cannot confirm a new command."""
        return dict(self._replies)

    def close(self) -> None:
        """Close the listener; this operation never commands or disables motors."""
        self._sock.close()
