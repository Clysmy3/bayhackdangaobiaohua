"""Deterministic hardware substitutes for enabled-drag and shutdown regressions.

No helper opens CAN or imports LeRobot/MotorBridge. Follower cache access and
manual driver polling deliberately fail: the controller must use the observed
status snapshot. These substitutes verify software boundaries, not real motors.
"""

from __future__ import annotations

import sys
import time
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

TOOLS = Path(__file__).parents[1] / "tools"
if str(TOOLS) not in sys.path:
    sys.path.insert(0, str(TOOLS))
import record_b601_rs_drag as recorder

NAMES = (*recorder.ARM_JOINTS, recorder.GRIPPER)


def frame(position: float = 0.25, *, timestamp_ns: int | None = None, faults: int = 0) -> recorder.StatusFrame:
    """Create one measured-shape frame with a controllable monotonic timestamp."""
    return recorder.StatusFrame(
        pos=position, vel=0.0, torq=0.0, temperature_c=25.0,
        fault_bits=faults, mode_state=2, received_unix_ns=time.time_ns(),
        received_monotonic_ns=time.monotonic_ns() if timestamp_ns is None else timestamp_ns,
    )


class FakeWatch:
    """Produce same-position frames with new timestamps, or freeze selected motors."""

    def __init__(self, events: list) -> None:
        """Initialize a nonzero arm pose and explicitly configurable failure cases."""
        self.events = events
        self.frames = {name: frame() for name in NAMES}
        self.frozen: set[str] = set()
        self.zero_pose = False
        self.gripper_stuck = False
        self.arm_stuck = False
        self.faults: dict[str, int] = {}
        self.closed = False

    def drain(self) -> None:
        """Advance receive time for responding motors, retaining silent motor age."""
        if self.closed:
            raise RuntimeError("fake receive socket is closed")
        for name in NAMES:
            if name in self.frozen:
                continue
            position = 0.0 if self.zero_pose else 0.25
            if (self.gripper_stuck and name == recorder.GRIPPER) or (self.arm_stuck and name == NAMES[0]):
                position = 0.25
            self.frames[name] = frame(position, faults=self.faults.get(name, 0))

    def snapshot(self) -> dict:
        """Return copies while retaining the timestamps in each immutable frame."""
        return dict(self.frames)

    def close(self) -> None:
        """Record listener closure without producing a motor command."""
        self.events.append("watch.close")
        self.closed = True


class FakeMotor:
    """Capture MIT sends and reject attempts to use untimestamped driver cache."""

    def __init__(self) -> None:
        """Create an empty command history and an optional synchronization hook."""
        self.commands: list[tuple] = []
        self.after_send = None

    def get_state(self):
        """Fail if the controller bypasses its verified observation snapshot."""
        raise AssertionError("drag controller must not read MotorBridge cache")

    def send_mit(self, *args) -> None:
        """Record enabled MIT updates without touching a real bus."""
        self.commands.append(args)
        if self.after_send is not None:
            self.after_send()


class FakeFollower:
    """Model a follower whose zero return must precede authorized disconnect."""

    def __init__(self, watch: FakeWatch, events: list) -> None:
        """Keep motor operations observable and automatic shutdown unauthorized."""
        self.watch = watch
        self.events = events
        self.motors = {name: FakeMotor() for name in NAMES}
        self.config = SimpleNamespace(temp_overheat_threshold_c=125.0)
        self.bus = SimpleNamespace(poll_feedback_once=Mock(side_effect=AssertionError("duplicate RX polling")))
        self._skip_safe_zero_on_disconnect = False
        self._drag_shutdown_authorized = False
        self._emergency_disable_requested = False
        self.zero_error = None
        self.gravity_positions = None

    def _gravity_feedforward(self, *, positions_rad: dict) -> dict:
        """Expose which measured pose was used for gravity without importing numpy."""
        self.gravity_positions = dict(positions_rad)
        result = {name: 0.0 for name in recorder.ARM_JOINTS}
        result[recorder.ARM_JOINTS[0]] = 1.25
        return result

    def safe_zero(self, *, exit_on_complete: bool) -> None:
        """Simulate a trajectory return; its completion does not itself disable."""
        self.events.append(("safe_zero", exit_on_complete))
        if self.zero_error is not None:
            raise self.zero_error
        self.watch.zero_pose = True

    def send_action(self, action: dict) -> None:
        """Accept only the explicit all-motor zero hold used for confirmation."""
        if action != {f"{name}.pos": 0.0 for name in NAMES}:
            raise AssertionError("expected a zero hold for all seven motors")
        self.events.append("zero_hold")

    def disconnect(self) -> None:
        """Require measured-zero authorization before representing a disable."""
        if not self._drag_shutdown_authorized:
            raise AssertionError("disable attempted before measured-zero confirmation")
        self.events.append("disconnect")
        self.bus = None


def make_session(**option_overrides) -> recorder.B601RSDragSession:
    """Construct the real controller around fake I/O without its hardware init."""
    options = recorder.SessionOptions(zero_confirm_timeout_s=0.04, **option_overrides)
    session = object.__new__(recorder.B601RSDragSession)
    session.options = options
    session.connected = True
    session._io_lock = recorder.RLock()
    session._control_stop = recorder.Event()
    session._control_thread = None
    session._control_error = None
    session._latest_feedback = {}
    session._zero_confirmed = False
    session._shutdown_error = None
    events = []
    session._feedback_watch = FakeWatch(events)
    session.follower = FakeFollower(session._feedback_watch, events)
    return session
