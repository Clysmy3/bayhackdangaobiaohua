"""Offline regressions. No socket or controller is constructed."""
import unittest
from dataclasses import replace
from unittest.mock import patch

import numpy as np

from plan import Recipe, PlanningError, make_plan
from 手法 import stroke
from 连裱复核 import assembly, station
from 油纸六轴 import Guard, Halt, NAMES, PaperSetup, ROTATION, StatusFrame, simulate


class Paper(unittest.TestCase):
    def test_table_geometry_and_gesture(self):
        robot, _, plan = PaperSetup(count=5, lift_mm=0).build()
        self.assertEqual((robot.nq, robot.nu), (6, 6))
        names = {robot.geom(i).name for i in range(robot.ngeom)}
        self.assertIn('table', names)
        self.assertFalse({'tray', 'cake', 'trim', 'pump'} & names)
        self.assertEqual(len(plan.q), 1177)
        self.assertAlmostEqual(plan.duration, 29.663, places=3)
        self.assertGreater(plan.summary["min_joint_margin_deg"], 50)
        for event in plan.recipe.items:
            for t in (0., .25, .5, 1.):
                expected = stroke(event, t)
                _, state, _ = plan.recipe.at(event['a'] + t*(event['b']-event['a']))
                np.testing.assert_allclose(state[:2], ROTATION @ expected[:2])
                np.testing.assert_allclose(state[[2,3,5,6]], expected[[2,3,5,6]])
                self.assertAlmostEqual(state[4], expected[4]-60)

    def test_raised_cake_does_not_accept_table_targets(self):
        cake = station([.42, 0, .077], assembly(), 10)
        with self.assertRaises(PlanningError):
            make_plan(cake, Recipe("shell", np.array([.42, 0., 0.]), 2))

    def test_dry_run_disables_feed(self):
        opt = PaperSetup()
        _, _, plan = opt.build()
        self.assertTrue(all(plan.recipe.at(f)[1][6] == 0
                            for f in np.linspace(plan.recipe.start, plan.recipe.end, 200)))
        with patch("socket.socket", side_effect=AssertionError("network or hardware access")):
            result = simulate(opt, check_from_deg=[0.]*6)
        self.assertEqual(result['motor_ids'], [1,2,3,4,5,6])
        self.assertFalse(result['feed_enabled'])
        self.assertEqual(result['reference_timing_s'], [])
        self.assertGreater(result['min_gap_mm'], 32.)
        self.assertLess(result['peak_tip_error_mm'], .1)
        for name in ('approach', 'return'):
            self.assertGreater(result['transfer_study'][name]['min_gap_mm'], 70.)

    def test_ground_pass_and_mass_bias(self):
        opt = PaperSetup(lift_mm=0.)
        result = simulate(opt)
        self.assertAlmostEqual(result['duration_s'], 14.454, places=3)
        self.assertAlmostEqual(result['min_gap_mm'], 2.826, places=3)
        self.assertEqual(len(result['reference_timing_s']), 2)
        self.assertFalse(result['feed_enabled'])
        with self.assertRaisesRegex(Halt, "出口偏差"):
            simulate(replace(opt, payload_g=200.))

    def test_rejections(self):
        for kwargs in [dict(lift_mm=-1.), dict(count=0), dict(outer_mm=float('nan')),
                       dict(center_xy_mm=[0,0]), dict(assumed_g=0)]:
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                PaperSetup(**kwargs).build()
        with self.assertRaises(PlanningError):
            simulate(PaperSetup(), check_from_deg=[0.]*7)
        with self.assertRaisesRegex(Halt, "停止请求"):
            simulate(PaperSetup(), stop_at_ms=108)


class Monitor(unittest.TestCase):
    def test_faults_are_latched(self):
        current = 20_000_000
        good = StatusFrame(0., 0., 0., 25., 0, 2, current, current)
        frames = dict.fromkeys(NAMES, good)
        missing = frames.copy()
        del missing[NAMES[-1]]
        for bad in [missing, {**frames, "joint7": good}] + [
            {**frames, NAMES[1]: replace(good, **changes)} for changes in [
                dict(received_monotonic_ns=1), dict(received_monotonic_ns=current + 1),
                dict(fault_bits=1), dict(mode_state=0), dict(pos=np.nan), dict(pos=.1)]]:
            with self.subTest(bad=bad):
                guard = Guard()
                with self.assertRaises(Halt):
                    guard.check(bad, current, np.zeros(6))
                with self.assertRaises(Halt):
                    guard.check(frames, current+1, np.zeros(6))
        for dt in [0, -1, 12_000_000]:
            guard = Guard()
            guard.check(frames, current, np.zeros(6))
            with self.assertRaisesRegex(Halt, "时钟"):
                guard.check(frames, current+dt, np.zeros(6))


if __name__ == "__main__":
    unittest.main()
