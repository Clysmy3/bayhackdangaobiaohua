"""Hardware-free schema, MIT mapping and safe-zero call-order regression tests.

Mocks verify schema, MIT mapping and the wrapper shutdown gates without
loading LeRobot/MotorBridge. Freshness, per-motor failures, timing separation
and error recovery have additional tests; real CAN and motors remain untested.
"""

import json
import sys
import unittest
from pathlib import Path

TOOLS = Path(__file__).parents[1] / "tools"
if str(TOOLS) not in sys.path:
    sys.path.insert(0, str(TOOLS))
import record_b601_rs_drag as module
from drag_fakes import make_session, frame


class B601RSDragSchemaTest(unittest.TestCase):
    """Check recording fields and the enabled-drag/safe-zero contract with mocks."""

    def setUp(self):
        """Create deterministic six-joint and gripper feedback in follower units."""
        self.observation = {
            f"{name}.{field}": float(index + 1)
            for index, name in enumerate((*module.ARM_JOINTS, module.GRIPPER))
            for field in ("pos", "vel", "torque")
        }

    def test_sample_has_six_arm_joints_and_separate_gripper(self):
        """Keep gripper data separate and avoid inventing a leader state."""
        sample = module.build_sample(
            self.observation,
            elapsed_s=0.25,
            time_unix_ns=1_700_000_000_000_000_000,
            time_monotonic_ns=250_000_000,
        )
        self.assertEqual(sample["kind"], "sample")
        self.assertEqual(len(sample["follower"]["position_rad"]), 6)
        self.assertEqual(len(sample["follower"]["velocity_rad_s"]), 6)
        self.assertIsNone(sample["leader"])
        self.assertEqual(sample["gripper"]["state_angle_deg"], 7.0)
        self.assertAlmostEqual(sample["gripper"]["state_grasp"], 7.0 / 270.0)

    def test_gripper_reverse_and_missing_values_are_deterministic(self):
        """Check reversed grasp mapping and the explicit missing-value fallback."""
        sample = module.build_sample(
            {"gripper.pos": 270.0},
            elapsed_s=0.0,
            time_unix_ns=1_700_000_000_000_000_000,
            time_monotonic_ns=0,
            gripper_reverse=True,
        )
        self.assertEqual(sample["gripper"]["state_grasp"], 0.0)
        self.assertEqual(sample["follower"]["position_rad"], [0.0] * 6)

    def test_metadata_declares_enabled_gravity_drag(self):
        """Describe the requested drag behavior and declare safe-zero shutdown."""
        metadata = module.build_metadata(
            task="test",
            can="can0",
            sample_hz=20.0,
            output=Path("episode.jsonl"),
            camera_video=None,
            gripper_reverse=False,
            kd=0.2,
            gripper_kd=0.05,
        )
        json.dumps(metadata)
        self.assertEqual(metadata["arm_model"], "seeed_b601_rs")
        self.assertEqual(metadata["drag_control"]["arm_kp"], 0.0)
        self.assertFalse(metadata["drag_control"]["torque_disable"])
        self.assertEqual(metadata["drag_control"]["stop_behavior"], "safe_zero_fresh_pose_confirmation_then_disable")
        self.assertEqual(metadata["joint_names"], list(module.ARM_JOINTS))
        self.assertTrue(module.RS_URDF.is_file())

    def test_drag_command_is_rs_mit_zero_kp_with_gravity_tau(self):
        """Check zero stiffness, damping and URDF torque mapping for seven motors."""
        session = make_session()
        motors = session.follower.motors
        frames = {name: frame() for name in (*module.ARM_JOINTS, module.GRIPPER)}
        session.send_drag_command(frames)

        for name in module.ARM_JOINTS:
            command = motors[name].commands[0]
            self.assertEqual(command[2], 0.0)  # kp
            self.assertEqual(command[3], 0.2)  # arm damping
        self.assertEqual(motors[module.ARM_JOINTS[0]].commands[0][4], 1.25)
        self.assertEqual(motors[module.GRIPPER].commands[0][2:], (0.0, 0.05, 0.0))

    def test_close_delegates_to_follower_shutdown(self):
        """Require safe-zero to return before disconnect is called."""
        session = make_session()
        follower = session.follower
        session.close()
        self.assertEqual(follower.events[0], ("safe_zero", False))
        self.assertEqual(follower.events[-2:], ["watch.close", "disconnect"])
        # Fresh post-return frames may require several hold ticks before disable.
        holds = follower.events[1:-2]
        self.assertGreaterEqual(len(holds), 1)
        self.assertTrue(all(event == "zero_hold" for event in holds))
        self.assertTrue(follower._skip_safe_zero_on_disconnect)
        self.assertTrue(follower._drag_shutdown_authorized)
        self.assertFalse(session.connected)

    def test_close_does_not_disable_when_safe_zero_fails(self):
        """Preserve the connected wrapper when safe-zero raises an exception."""
        session = make_session()
        session.follower.zero_error = RuntimeError("simulated safe-zero failure")
        with self.assertRaises(module.ShutdownError) as caught:
            session.close()
        self.assertIs(caught.exception.session, session)
        self.assertTrue(session.connected)
        self.assertTrue(session.shutdown_pending)
        self.assertFalse(session.follower._drag_shutdown_authorized)
        self.assertNotIn("disconnect", session.follower.events)



if __name__ == "__main__":
    unittest.main()
