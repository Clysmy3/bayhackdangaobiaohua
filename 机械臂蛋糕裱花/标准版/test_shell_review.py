"""Offline checks for the direct J6 mount and the display-only trace."""
import unittest

import numpy as np

from plan import PlanningError
from 连裱复核 import assembly, cues, review


class ShellReview(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.plan, cls.report = review(2, 43, [420, 0, 77], 20, 10)

    def test_tool_reference_and_replan(self):
        report = self.report
        mount = assembly()
        local = np.linalg.solve(mount[:3, :3], report["tcp_in_link6_mm"] - 1000 * mount[:3, 3])
        np.testing.assert_allclose(local, [0, 0, -10], atol=1e-6)
        self.assertEqual(self.plan.q.shape, (574, 6))
        self.assertAlmostEqual(report["reuse_old_angles_gap_mm"], -5.56, places=2)
        self.assertAlmostEqual(report["replanned_tip_gap_mm"], 2.827, places=3)
        self.assertLess(report["gap_if_j2_plus_0.5_deg_mm"], 0)
        self.assertLess(report["gap_if_j3_minus_0.5_deg_mm"], 0)

    def test_clock_and_cues(self):
        self.assertAlmostEqual(self.plan.duration, 15.712, places=3)
        self.assertLessEqual(self.report["peak_deg_s"], 20.)
        rows = list(cues(self.plan))
        self.assertTrue(np.all(np.diff([float(r[0]) for r in rows]) > 0))
        self.assertEqual(rows[-1], ["15.712", 2, "贝壳边", "完成", "0.00000"])
        for t, index, motif, phase, squeeze in rows:
            self.assertEqual(motif, "贝壳边")
            self.assertTrue(0 <= float(squeeze) <= 1)
            if phase not in ("起挤", "成形", "收压"):
                self.assertEqual(float(squeeze), 0)
            if float(squeeze):
                timing = self.report["timing"][index - 1]
                self.assertLess(timing["start_s"], float(t))
                self.assertLess(float(t), timing["end_s"])
        for item in self.report["timing"]:
            peak = self.plan.recipe.at(self.plan.frame_at(item["ease_off_s"]))[1][6]
            self.assertAlmostEqual(peak, 1.)

    def test_bad_inputs_and_unreachable_hover(self):
        for bad in ((0, 43, [420, 0, 77], 20, 10), (1, 11.2, [420, 0, 77], 20, 10),
                    (2, 43, [420, 0, 0], 20, 10), (2, 43, [420, 0, 77], 20, np.nan)):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                review(*bad)
        with self.assertRaisesRegex(PlanningError, "新工位未通过规划"):
            review(5, 43, [441, 0, 77], 20, 10)


if __name__ == "__main__":
    unittest.main()
