"""Offline MotorBridge substitute, through the live RS adapter and type-2 decoder."""
import contextlib
import io
import math
import socket
import struct
import unittest
from unittest.mock import patch

import numpy as np

import dry_run as live
from arm_check import FRAME, Result
from shell_path import build, PlanningError

POSE = [-13.931, -.039, .737, -.242, -2.470, -11.933]


class Startup(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with patch.object(socket, "socket", side_effect=AssertionError("offline only")):
            cls.plan = build(POSE, 120.)

    def test_hold_without_recipe_or_ik(self):
        with patch("油纸六轴.make_plan", side_effect=AssertionError("no shell")), \
                patch("shell_path.transit", side_effect=AssertionError("no transit")):
            s = live.prepare(np.array(POSE), True, hold_only=True)
        self.assertEqual(s.angles.shape, (1, 6))
        np.testing.assert_allclose(np.degrees(s.rest), POSE)
        np.testing.assert_allclose(s.angles[0], self.plan.angles[0])
        np.testing.assert_allclose(s.gravity[0], self.plan.gravity[0])
        np.testing.assert_allclose(s.angles[0], self.plan.angles[-1], atol=1e-10)
        self.assertEqual(s.angles[0, 1], 0.)
        self.assertGreaterEqual(self.plan.clearance, 60.)

    def replay(self, *, hold=False, dead=False, fail=False):
        now = [1_000_000_000]
        events = []
        enabled = set()
        positions = []
        listener = [None]
        log = io.StringIO()

        def advance(dt):
            now[0] += round(dt * 1e9)

        class Watch(live.RobStrideFeedbackWatch):
            def __init__(self, *args):
                with patch.object(socket, "socket"):
                    super().__init__(*args)
                self._wall_offset_ns = 0
                listener[0] = self
            def drain(self):
                pass

        class Motor:
            def __init__(self, index):
                self.i = index
                self.q = math.radians(POSE[index-1])

            def report(self, tau=0.):
                advance(.0001)
                i = self.i
                pmax, vmax, tmax = live.B601_RS_LIMITS[live.MODELS[i-1]]
                # J3/4 standby spikes and J6 raw-speed chatter at fixed position.
                v = [0., 0., -.0855, -.0841, 0., -.062][i-1]
                payload = struct.pack(">4H", round((self.q/pmax+1)*32767),
                                      round((v/vmax+1)*32767), round((tau/tmax+1)*32767), 240)
                mode = 2 if i in enabled else 0
                packet = FRAME.pack(0x820000FD | i << 8 | mode << 22, 8, payload)
                listener[0].ingest(packet, now[0])

            def enable(self):
                events.append(("enable", self.i))
                if fail and self.i == 3:
                    raise RuntimeError("J3 enable failed")
                enabled.add(self.i)
                self.report()

            def disable(self):
                events.append(("standby", self.i))
                enabled.discard(self.i)
                self.report()

            def send_mit(self, q, vel, kp, kd, tau):
                assert enabled == set(range(1,7))
                assert vel == 0 and kd == live.KD[self.i-1]
                self.q = q
                if self.i == 2:
                    assert q >= 0.
                    positions.append(q)
                    self.q += math.radians(POSE[1])*(1.-kp/live.KP[1])
                self.report(0. if dead else tau)

            def close(self):
                pass

        class Bus:
            def __init__(self, chan):
                assert chan == "can0"
            def add_robstride_motor(self, i, host, model):
                assert i in range(1,7) and host == 253 and model == live.MODELS[i-1]
                return Motor(i)
            def close(self):
                pass

        adapter = live.Drives
        rows = [Result(i, q, .011, 0, -.0376, 48., 49., 0., .11, .0528, .005)
                for i,q in enumerate(POSE, 1)]
        with patch.object(socket, "socket", side_effect=AssertionError("offline only")), \
                patch.object(live, "check_terminal"), patch.object(live, "driver", return_value=Bus), \
                patch.object(live, "Drives", side_effect=lambda factory: adapter(factory, Watch)), \
                patch.object(live, "survey", return_value=rows), patch.object(live, "build", return_value=self.plan), \
                patch.object(live.time, "monotonic_ns", side_effect=lambda: now[0]), \
                patch.object(live.time, "sleep", side_effect=advance), patch("builtins.input", side_effect=["1"]), \
                contextlib.redirect_stdout(log), contextlib.redirect_stderr(log):
            if fail:
                with self.assertRaisesRegex(RuntimeError,"J3 enable failed"):
                    live.session(hold_only=hold)
                self.assertEqual(enabled, {1,2})
                self.assertEqual(positions, [])
                self.assertIn("核验通过 2/6", log.getvalue())
                self.assertNotIn("6/6 已回读运行态", log.getvalue())
                return
            if dead:
                with self.assertRaisesRegex(PlanningError,"力矩反馈"):
                    live.session(hold_only=hold)
            else:
                live.session(hold_only=hold)
        self.assertEqual(events, [(op,i) for op in ("standby","enable","standby") for i in range(1,7)])
        self.assertFalse(enabled)
        self.assertIn("6/6 已回读运行态", log.getvalue())
        self.assertIn("反馈力矩中位", log.getvalue())
        self.assertIn("已卸力并复核支承位", log.getvalue())
        if hold or dead:
            self.assertNotIn("开始进场", log.getvalue())
            self.assertEqual(max(positions), 0.)
        else:
            self.assertIn("高位单枚，无料", log.getvalue())
            self.assertAlmostEqual(max(positions), np.max(self.plan.angles[:,1]))
            self.assertEqual(positions[-1], 0.)

    def test_hold(self):
        self.replay(hold=True)

    def test_enable_then_shell(self):
        self.replay()

    def test_no_torque_cancels_before_entry(self):
        self.replay(dead=True)

    def test_partial_enable(self):
        self.replay(fail=True)
