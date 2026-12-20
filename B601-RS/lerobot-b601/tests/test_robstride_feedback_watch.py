"""Verify frame filtering, model decoding and actual receive-age semantics.

Socket calls are mocked. Packets follow the local MotorBridge private-protocol
layout; this validates parsing and watchdog decisions, not firmware behavior.
"""

import math
import socket
import struct
import sys
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

ROOT = Path(__file__).parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from tools import robstride_feedback_watch as watcher


class FeedbackWatchTests(unittest.TestCase):
    """Reject non-status traffic and never refresh old data by reading it again."""

    def setUp(self):
        """Build a two-model listener around a fake nonblocking CAN socket."""
        self.socket = Mock()
        self.socket.recvmsg.side_effect = BlockingIOError()
        with patch.object(watcher.socket, "socket", return_value=self.socket), \
             patch.object(watcher.time, "time_ns", return_value=11_000_000_000), \
             patch.object(watcher.time, "monotonic_ns", return_value=1_000_000_000):
            self.watch = watcher.RobStrideFeedbackWatch(
                "can0", {"arm": (1, 0xFD), "gripper": (7, 0xFD)},
                {"arm": watcher.B601_RS_LIMITS["rs-06"], "gripper": watcher.B601_RS_LIMITS["rs-00"]},
            )
        self.addCleanup(self.watch.close)

    @staticmethod
    def packet(motor=1, host=0xFD, comm_type=2, raw_flags=watcher.EFF, data=None, dlc=8, status_bits=0):
        """Make one Linux CAN frame with independently configurable ID and data."""
        if data is None:
            data = struct.pack(">HHHH", 0x7FFF, 0xFFFF, 0xFFFF, 250)
        can_id = raw_flags | (comm_type << 24) | (status_bits << 16) | (motor << 8) | host
        return watcher.FRAME.pack(can_id, dlc, data)

    def test_filter_matches_status_with_mode_and_fault_bits(self):
        """Status flags may vary, but type, format and motor/host must match."""
        args = self.socket.setsockopt.call_args_list[0].args
        filter_blob = args[2]
        filters = [struct.unpack("=II", filter_blob[offset:offset + 8]) for offset in range(0, len(filter_blob), 8)]
        expected_id, mask = filters[0]
        self.assertTrue(all(not item_mask & watcher.ERR for _, item_mask in filters))
        for bits in (0, 0x80, 0xBF):
            actual_id = struct.unpack("=I", self.packet(status_bits=bits)[:4])[0]
            self.assertEqual(actual_id & mask, expected_id & mask)
        active_report_id = watcher.EFF | (watcher.ACTIVE_REPORT_TYPE << 24) | (1 << 8) | 0xFD
        self.assertTrue(any(active_report_id & item_mask == item_id & item_mask for item_id, item_mask in filters))
        wrong = struct.unpack("=I", self.packet(motor=2)[:4])[0]
        self.assertNotEqual(wrong & mask, expected_id & mask)
        self.socket.bind.assert_called_once_with(("can0",))

    def test_decodes_real_active_report_can_id(self):
        """Captured IDs such as 0x188001FD are type-24 status reports."""
        payload = struct.pack(">HHHH", 0x7FFF, 0x8000, 0x7FFF, 250)
        packet = self.packet(comm_type=watcher.ACTIVE_REPORT_TYPE, status_bits=0x80, data=payload)
        self.assertEqual(struct.unpack("=I", packet[:4])[0] & 0x1FFFFFFF, 0x188001FD)
        self.watch.ingest(packet, 11_000_000_000)
        frame = self.watch.snapshot()["arm"]
        self.assertAlmostEqual(frame.pos, 0.0)
        self.assertEqual(frame.mode_state, 2)

    def test_decoding_uses_rs00_and_rs06_limits(self):
        """Identical raw velocity/torque values have different model scaling."""
        for motor in (1, 7):
            self.watch.ingest(self.packet(motor=motor), 11_000_000_000)
        frames = self.watch.snapshot()
        self.assertAlmostEqual(frames["arm"].pos, 0.0)
        self.assertAlmostEqual(frames["arm"].vel, (0xFFFF / 0x7FFF - 1) * 50.0)
        self.assertAlmostEqual(frames["gripper"].vel, (0xFFFF / 0x7FFF - 1) * 33.0)
        self.assertAlmostEqual(frames["arm"].torq, (0xFFFF / 0x7FFF - 1) * 36.0)
        self.assertEqual(frames["gripper"].temperature_c, 25.0)
        self.assertEqual(frames["arm"].received_monotonic_ns, 1_000_000_000)

    def test_wrong_ids_nonstatus_remote_errors_and_versions_are_rejected(self):
        """Unrelated/version traffic must not make the feedback watchdog fresh."""
        packets = [
            self.packet(motor=2), self.packet(host=0xFE), self.packet(comm_type=17),
            self.packet(raw_flags=0), self.packet(raw_flags=watcher.EFF | watcher.RTR),
            self.packet(raw_flags=watcher.EFF | watcher.ERR), self.packet(dlc=7),
            self.packet(data=b"\x00\xc4\x56\x00\x03\x01\x29\x00"), b"short",
        ]
        for packet in packets:
            self.watch.ingest(packet, 11_000_000_000)
        self.assertEqual(self.watch.snapshot(), {})

    def test_queued_old_status_does_not_become_fresh_on_drain(self):
        """The kernel arrival time survives a delayed read and repeated snapshot."""
        timestamp = watcher.TIMESPEC.pack(11, 0)
        self.socket.recvmsg.side_effect = [
            (self.packet(), [(socket.SOL_SOCKET, watcher.SO_TIMESTAMPNS, timestamp)], 0, ("can0",)),
            BlockingIOError(),
        ]
        with patch.object(watcher.time, "time_ns", return_value=12_000_000_000), \
             patch.object(watcher.time, "monotonic_ns", return_value=2_000_000_000):
            self.watch.drain()
        for _ in range(2):
            with self.assertRaises(watcher.FeedbackTimeout):
                watcher.require_fresh(self.watch.snapshot(), ("arm",), 0.25, 2_000_000_000)
        self.assertEqual(self.watch.snapshot()["arm"].received_monotonic_ns, 1_000_000_000)

    def test_one_missing_motor_is_not_hidden_by_another(self):
        """A responding arm cannot substitute for missing gripper telemetry."""
        self.watch.ingest(self.packet(), 11_000_000_000)
        with self.assertRaisesRegex(watcher.FeedbackTimeout, "gripper"):
            watcher.require_fresh(self.watch.snapshot(), ("arm", "gripper"), 0.25, 1_000_000_000)

    def test_out_of_order_status_does_not_replace_newer_pose(self):
        """Queued timestamps determine order even if ingest calls are reordered."""
        self.watch.ingest(self.packet(), 11_000_000_000)
        self.watch.ingest(self.packet(data=struct.pack(">HHHH", 0, 0, 0, 250)), 10_999_000_000)
        self.assertEqual(self.watch.snapshot()["arm"].pos, 0.0)

    def test_pre_return_zero_feedback_cannot_authorize_disable(self):
        """Zero positions from before the return barrier are insufficient."""
        self.watch.ingest(self.packet(), 11_000_000_000)
        with self.assertRaisesRegex(watcher.FeedbackTimeout, "before return"):
            watcher.require_fresh(self.watch.snapshot(), ("arm",), 0.25, 1_100_000_000, after_monotonic_ns=1_050_000_000)

    def test_wall_clock_step_invalidates_listener(self):
        """A changed wall/monotonic offset cannot make old packets look fresh."""
        with patch.object(watcher.time, "time_ns", return_value=10_000_000_000), \
             patch.object(watcher.time, "monotonic_ns", return_value=1_000_000_000):
            with self.assertRaisesRegex(RuntimeError, "wall clock changed"):
                self.watch.drain()
        self.socket.recvmsg.assert_not_called()

    def test_status_mode_and_fault_bits_are_decoded(self):
        """Bit fields are outside the motor ID and survive status filtering."""
        self.watch.ingest(self.packet(status_bits=0x81), 11_000_000_000)
        state = self.watch.snapshot()["arm"]
        self.assertEqual(state.mode_state, 2)
        self.assertEqual(state.fault_bits, 1)

    def test_active_report_is_not_an_ack_and_cannot_clear_a_fault(self):
        self.watch.ingest(self.packet(comm_type=24, status_bits=0x80), 11_000_000_000)
        self.assertEqual(self.watch.reply_snapshot(), {})
        self.watch.ingest(self.packet(status_bits=0x80), 11_000_100_000)
        self.watch.ingest(self.packet(comm_type=24, status_bits=0x81), 11_000_200_000)
        self.watch.ingest(self.packet(comm_type=24, status_bits=0x80), 11_000_300_000)
        self.assertEqual(self.watch.reply_snapshot()["arm"].received_unix_ns, 11_000_100_000)
        self.assertEqual(self.watch.snapshot()["arm"].received_unix_ns, 11_000_300_000)
        self.assertEqual(self.watch.first_fault[0], "arm")
        self.assertEqual(self.watch.first_fault[1].fault_bits, 1)


if __name__ == "__main__":
    unittest.main()
