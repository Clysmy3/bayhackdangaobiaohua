"""Exercise control/record separation and fail-closed zero-confirmation gates.

Tests use the real Python controller with fake telemetry and motor sinks.
They cover silent motors, stale caches, stuck grippers, shutdown failures,
recoverable retry and a blocking camera, without opening hardware CAN.
"""

import ast
import logging
import math
import tempfile
import time
import unittest
from pathlib import Path
from threading import Event
from types import SimpleNamespace
from unittest.mock import Mock, patch

from drag_fakes import NAMES, frame, make_session, recorder


class DragControlTests(unittest.TestCase):
    """Fresh received status must govern control, gravity and recorded state."""

    def test_control_uses_one_measured_snapshot_without_backend_poll(self):
        """MotorBridge's cache and receiver are not used by the drag control tick."""
        session = make_session()
        session._control_tick()
        observation, frames, _ = session.recording_snapshot()
        for name in recorder.ARM_JOINTS:
            self.assertEqual(session.follower.gravity_positions[name], frames[name].pos)
            self.assertAlmostEqual(observation[f"{name}.pos"], math.degrees(frames[name].pos))
            self.assertEqual(session.follower.motors[name].commands[-1][0], frames[name].pos)
        session.follower.bus.poll_feedback_once.assert_not_called()

    def test_one_silent_motor_stops_commands_even_when_other_motors_report(self):
        """Existing nonempty state must not hide one motor whose receive time froze."""
        session = make_session()
        silent = NAMES[2]
        session._feedback_watch.frozen.add(silent)
        session._feedback_watch.frames[silent] = frame(timestamp_ns=time.monotonic_ns() - 1_000_000_000)
        with self.assertRaisesRegex(recorder.FeedbackTimeout, silent):
            session._control_tick()
        self.assertTrue(all(not motor.commands for motor in session.follower.motors.values()))

    def test_recording_refuses_old_published_frames(self):
        """Repeated cache access does not reset actual feedback age."""
        session = make_session()
        session._latest_feedback = {name: frame(timestamp_ns=time.monotonic_ns() - 1_000_000_000) for name in NAMES}
        with self.assertRaises(recorder.FeedbackTimeout):
            session.recording_snapshot()
        self.assertGreater(session.feedback_age_s, 0.25)

    def test_faulted_motor_stops_drag_before_sending(self):
        """A valid frame carrying an undervoltage/fault flag is not valid drag input."""
        session = make_session()
        session._feedback_watch.faults[NAMES[0]] = 1
        with self.assertRaisesRegex(RuntimeError, "fault bits"):
            session._control_tick()
        self.assertFalse(session.follower.motors[NAMES[0]].commands)

    def test_incomplete_gravity_does_not_silently_send_zero_torque(self):
        """Failure to compute one joint's gravity prevents all MIT sends."""
        session = make_session()
        session.follower._gravity_feedforward = Mock(return_value={})
        with self.assertRaisesRegex(RuntimeError, "gravity calculation"):
            session._control_tick()
        self.assertTrue(all(not motor.commands for motor in session.follower.motors.values()))

    def test_gripper_can_move_and_is_recorded_separately(self):
        """Manual gripper changes enter state data with zero stiffness commands."""
        session = make_session()
        session._feedback_watch.frames[recorder.GRIPPER] = frame(1.0)
        session._feedback_watch.frozen.add(recorder.GRIPPER)
        session._control_tick()
        observation, frames, sample_ns = session.recording_snapshot()
        sample = recorder.build_sample(observation, elapsed_s=0, time_unix_ns=time.time_ns(), time_monotonic_ns=sample_ns, feedback_frames=frames)
        self.assertAlmostEqual(sample["gripper"]["state_angle_deg"], math.degrees(1.0))
        self.assertEqual(len(sample["follower"]["position_rad"]), 6)
        self.assertEqual(session.follower.motors[recorder.GRIPPER].commands[-1][2:], (0.0, 0.05, 0.0))
        self.assertEqual(sample["feedback"]["received_unix_ns"][recorder.GRIPPER], frames[recorder.GRIPPER].received_unix_ns)

    def test_camera_block_does_not_block_mit_controller(self):
        """Keep sending while a real record loop is blocked in its camera read."""
        session = make_session(camera_index=0, max_samples=1)
        session.connect = Mock(side_effect=session.start_control)
        motor = session.follower.motors[NAMES[0]]
        camera_waiting = Event()
        continued_control = Event()
        first_count = [0]

        def after_send():
            """Signal that the sender advanced after the camera began waiting."""
            if camera_waiting.is_set() and len(motor.commands) > first_count[0]:
                continued_control.set()

        def camera_read():
            """Wait on a sender event instead of relying on an exact sleep count."""
            first_count[0] = len(motor.commands)
            camera_waiting.set()
            if not continued_control.wait(1.0):
                raise AssertionError("camera read blocked the control loop")
            return {"video_frame_index": 0}

        motor.after_send = after_send
        camera = SimpleNamespace(read=camera_read, close=Mock())
        with tempfile.TemporaryDirectory() as output_dir:
            session.options.output = Path(output_dir) / "episode.jsonl"
            with patch.object(recorder, "B601RSDragSession", return_value=session), patch.object(recorder, "OpenCVRecorder", return_value=camera):
                output = recorder.record(session.options)
            self.assertTrue(output.is_file())
            self.assertTrue(continued_control.is_set())
            self.assertFalse(session.connected)
            camera.close.assert_called_once()

    def test_shared_drag_session_records_without_reconnecting_or_disabling(self):
        """Recording start/stop must not change the independently enabled drag session."""
        session = make_session(max_samples=1)
        session._control_tick()
        session.connect = Mock()
        session.close = Mock()
        session.start_control = Mock()
        with tempfile.TemporaryDirectory() as output_dir:
            session.options.output = Path(output_dir) / "episode.jsonl"
            output = recorder.record(session.options, session=session)
            self.assertTrue(output.is_file())
        session.connect.assert_not_called()
        session.close.assert_not_called()
        session.start_control.assert_called_once_with()


class DragShutdownTests(unittest.TestCase):
    """The measured pose, not safe_zero's return value, authorizes normal disable."""

    def test_stuck_gripper_keeps_disable_unauthorized(self):
        """Six arm joints at zero cannot substitute for a nonzero gripper."""
        session = make_session()
        session._feedback_watch.gripper_stuck = True
        with self.assertRaises(recorder.ShutdownError):
            session.close()
        self.assertTrue(session.connected)
        self.assertFalse(session.follower._drag_shutdown_authorized)
        self.assertNotIn("disconnect", session.follower.events)

    def test_stuck_arm_joint_keeps_disable_unauthorized(self):
        """A single arm joint outside tolerance prevents normal disable."""
        session = make_session()
        session._feedback_watch.arm_stuck = True
        with self.assertRaises(recorder.ShutdownError):
            session.close()
        self.assertFalse(session._zero_confirmed)
        self.assertNotIn("disconnect", session.follower.events)

    def test_stale_zero_feedback_does_not_authorize_disable(self):
        """Pre-return zero frames cannot prove a new post-return measured pose."""
        session = make_session()
        session._feedback_watch.frozen = set(NAMES)
        session._feedback_watch.frames = {name: frame(0.0) for name in NAMES}
        with self.assertRaises(recorder.ShutdownError):
            session.close()
        self.assertFalse(session.follower._drag_shutdown_authorized)
        self.assertNotIn("disconnect", session.follower.events)

    def test_lost_feedback_refuses_blind_homing(self):
        """A missing pose prevents a return trajectory and a normal disable."""
        session = make_session()
        session._feedback_watch.frozen = set(NAMES)
        session._feedback_watch.frames = {}
        with self.assertRaises(recorder.ShutdownError):
            session.close()
        self.assertEqual(session.follower.events, [])

    def test_failed_return_can_be_retried_on_same_session(self):
        """After resolving a stuck gripper, an explicit retry completes shutdown."""
        session = make_session()
        session._feedback_watch.gripper_stuck = True
        with self.assertRaises(recorder.ShutdownError) as caught:
            session.close()
        self.assertIs(caught.exception.session, session)
        session._feedback_watch.gripper_stuck = False
        session.close()
        self.assertFalse(session.connected)
        self.assertFalse(session.shutdown_pending)
        self.assertEqual(session.follower.events[-2:], ["watch.close", "disconnect"])

    def test_sender_is_joined_before_zero_return(self):
        """Drag commands must stop before safe_zero begins sending position targets."""
        session = make_session()
        sender = Mock()
        sender.is_alive.return_value = False
        sender.join.side_effect = lambda **_kwargs: session.follower.events.append("join_sender")
        session._control_thread = sender
        session.close()
        self.assertEqual(session.follower.events[0:2], ["join_sender", ("safe_zero", False)])

    def test_camera_cleanup_error_does_not_hide_pending_shutdown(self):
        """Retain the session even when motor shutdown and camera close both fail."""
        session = make_session(camera_index=0, max_samples=1)
        session.connect = Mock(side_effect=session.start_control)
        session._feedback_watch.gripper_stuck = True
        camera = SimpleNamespace(read=lambda: None, close=Mock(side_effect=RuntimeError("camera close failed")))
        with tempfile.TemporaryDirectory() as output_dir:
            session.options.output = Path(output_dir) / "episode.jsonl"
            with patch.object(recorder, "B601RSDragSession", return_value=session), patch.object(recorder, "OpenCVRecorder", return_value=camera):
                with self.assertRaises(recorder.ShutdownError) as caught:
                    recorder.record(session.options)
        self.assertIs(caught.exception.session, session)
        self.assertTrue(session.shutdown_pending)

    def test_shared_follower_guard_blocks_destructor_disable(self):
        """Execute the actual shared disconnect method without loading LeRobot."""
        source = Path(__file__).parents[1] / "lerobot_robot_seeed_b601/seeed_b601_follower.py"
        tree = ast.parse(source.read_text())
        follower_class = next(node for node in tree.body if isinstance(node, ast.ClassDef) and node.name == "SeeedB601FollowerBase")
        method = next(node for node in follower_class.body if isinstance(node, ast.FunctionDef) and node.name == "disconnect")
        namespace = {"logger": logging.getLogger("test_disconnect")}
        exec(compile(ast.Module(body=[method], type_ignores=[]), str(source), "exec"), namespace)
        fake = SimpleNamespace(_drag_shutdown_authorized=False, motors={"arm": Mock()}, bus=Mock())
        with self.assertRaisesRegex(RuntimeError, "not confirmed"):
            namespace["disconnect"](fake)
        fake.motors["arm"].disable.assert_not_called()
        fake.bus.close.assert_not_called()

    def test_normal_follower_without_guard_keeps_its_shutdown_path(self):
        """Existing non-drag/DM callers still use their original disconnect behavior."""
        source = Path(__file__).parents[1] / "lerobot_robot_seeed_b601/seeed_b601_follower.py"
        tree = ast.parse(source.read_text())
        cls = next(node for node in tree.body if isinstance(node, ast.ClassDef) and node.name == "SeeedB601FollowerBase")
        method = next(node for node in cls.body if isinstance(node, ast.FunctionDef) and node.name == "disconnect")
        namespace = {"logger": logging.getLogger("test_disconnect")}
        exec(compile(ast.Module(body=[method], type_ignores=[]), str(source), "exec"), namespace)
        motor, bus = Mock(), Mock()
        fake = SimpleNamespace(is_connected=True, _in_safe_zero=False, _emergency_disable_requested=False, _skip_safe_zero_on_disconnect=False, safe_zero=Mock(), motors={"arm": motor}, config=SimpleNamespace(disable_torque_on_disconnect=True), bus=bus, cameras={})
        namespace["disconnect"](fake)
        fake.safe_zero.assert_called_once_with(exit_on_complete=False)
        motor.disable.assert_called_once()
        bus.close.assert_called_once()
        self.assertIsNone(fake.bus)


if __name__ == "__main__":
    unittest.main()
