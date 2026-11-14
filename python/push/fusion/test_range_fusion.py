#!/usr/bin/env python3
"""Tests for range_fusion.py and cv_range_sim.py.

Run: python3 test_range_fusion.py
All data SYNTHETIC. No em dashes in this file, by team rule.
"""

import math
import os
import sys
import unittest

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(
    0,
    os.path.join(
        os.path.dirname(os.path.abspath(__file__)),
        "..",
        "..",
        "pocketnav",
    ),
)

from pocketnav.fusion import ComplementaryFilter  # noqa: E402
from range_fusion import (  # noqa: E402
    apply_direction_fix,
    apply_range_update,
    simulate_dead_drive,
    uwb_health_score,
)
from cv_range_sim import simulate_cv  # noqa: E402


class TestRangeUpdate(unittest.TestCase):
    def _filter_at(self, pos, var=1.0):
        f = ComplementaryFilter()
        f.init_from_fix(np.array(pos, dtype=float), math.sqrt(var))
        return f

    def test_pulls_toward_truth(self):
        # Estimate at origin, truth at (2, 0, 0), anchor at (10, 0, 0).
        # Measured range 8.0 m. After the update the estimate must move
        # toward +x (away from the anchor is wrong; toward truth is +x
        # here because truth is between estimate and anchor).
        f = self._filter_at([0.0, 0.0, 0.0], var=4.0)
        ok = apply_range_update(f, np.array([10.0, 0.0, 0.0]), 8.0, 0.1)
        self.assertTrue(ok)
        self.assertGreater(f.position()[0], 0.0)
        self.assertLess(f.position()[0], 2.5)

    def test_reduces_radial_error(self):
        f = self._filter_at([0.0, 0.0, 0.0], var=4.0)
        anchor = np.array([10.0, 0.0, 0.0])
        before = abs(float(np.linalg.norm(anchor - f.position())) - 8.0)
        apply_range_update(f, anchor, 8.0, 0.1)
        after = abs(float(np.linalg.norm(anchor - f.position())) - 8.0)
        self.assertLess(after, before)

    def test_quarantined_multiplier_excluded(self):
        f = self._filter_at([0.0, 0.0, 0.0])
        before = f.position().copy()
        ok = apply_range_update(
            f, np.array([10.0, 0.0, 0.0]), 8.0, 0.1,
            variance_multiplier=math.inf,
        )
        self.assertFalse(ok)
        np.testing.assert_array_equal(f.position(), before)

    def test_anchor_at_estimate_returns_false(self):
        f = self._filter_at([5.0, 5.0, 0.0])
        ok = apply_range_update(f, np.array([5.0, 5.0, 0.0]), 0.0, 0.1)
        self.assertFalse(ok)

    def test_uninitialized_returns_false(self):
        f = ComplementaryFilter()
        ok = apply_range_update(f, np.array([10.0, 0.0, 0.0]), 8.0, 0.1)
        self.assertFalse(ok)

    def test_variance_shrinks_along_ray(self):
        f = self._filter_at([0.0, 0.0, 0.0], var=4.0)
        var_before = f.var.copy()
        apply_range_update(f, np.array([10.0, 0.0, 0.0]), 8.0, 0.1)
        # Variance along x (the ray) must shrink; y variance untouched
        # to first order because the ray is along x.
        self.assertLess(f.var[0], var_before[0])
        self.assertAlmostEqual(f.var[1], var_before[1], places=9)


class TestDirectionFix(unittest.TestCase):
    def test_fix_position_geometry(self):
        # Anchor at (10, 0, 0). Robot at (4, 0, 0). Direction from
        # robot to anchor is +x. Range 6.0. Measured position must be
        # anchor - 6 * (+x) = (4, 0, 0).
        f = ComplementaryFilter()
        f.init_from_fix(np.array([0.0, 0.0, 0.0]), 5.0)
        ok = apply_direction_fix(
            f,
            np.array([10.0, 0.0, 0.0]),
            np.array([1.0, 0.0, 0.0]),
            6.0,
            math.radians(10.0),
            0.10,
        )
        self.assertTrue(ok)
        self.assertGreater(f.position()[0], 3.0)

    def test_coarse_direction_gets_large_sigma(self):
        # At 10 m with a 10 degree direction error, the lateral sigma
        # is 10 * tan(10 deg) = 1.76 m, so the fix must NOT pull a
        # confident estimate all the way to the measured position.
        f = ComplementaryFilter()
        f.init_from_fix(np.array([4.0, 0.0, 0.0]), 0.05)
        apply_direction_fix(
            f,
            np.array([10.0, 0.0, 0.0]),
            np.array([1.0, 0.0, 0.0]),
            6.0,
            math.radians(10.0),
            0.10,
        )
        # Estimate barely moves: prior sigma 0.05 m beats fix sigma 1.76 m.
        self.assertAlmostEqual(f.position()[0], 4.0, places=2)


class TestUwbHealthScore(unittest.TestCase):
    def test_healthy(self):
        self.assertEqual(uwb_health_score(True, 10, 5.0), 1.0)

    def test_sparse(self):
        self.assertEqual(uwb_health_score(True, 5, 5.0), 0.5)

    def test_no_distance(self):
        self.assertEqual(uwb_health_score(False, 0), 0.0)

    def test_beyond_max_distance(self):
        self.assertEqual(uwb_health_score(True, 10, 60.0), 0.0)

    def test_too_few_samples(self):
        self.assertEqual(uwb_health_score(True, 1, 5.0), 0.0)


class TestSimulations(unittest.TestCase):
    def test_coast_only_diverges(self):
        # Guards the scenario itself: with no range and no motion
        # input, the position-only filter must lose the robot.
        finals = [
            simulate_dead_drive(seed=s, use_range=False)["final_error_m"]
            for s in range(3)
        ]
        self.assertGreater(float(np.mean(finals)), 20.0)

    def test_range_only_does_not_diverge(self):
        # Regression guard for the sign bug found during development:
        # with the wrong sign this returned errors near 1e83.
        finals = [
            simulate_dead_drive(seed=s, use_range=True)["final_error_m"]
            for s in range(3)
        ]
        self.assertLess(float(np.mean(finals)), 35.0)

    def test_range_plus_direction_bounds_error(self):
        finals = [
            simulate_dead_drive(seed=s, use_range=True,
                                use_direction=True)["final_error_m"]
            for s in range(3)
        ]
        self.assertLess(float(np.mean(finals)), 3.0)

    def test_cv_two_anchors_bounds_error(self):
        finals = [
            simulate_cv(
                seed=s,
                anchors=((15.0, -5.0, 0.0), (25.0, 6.0, 0.0)),
            )["final_error_m"]
            for s in range(3)
        ]
        self.assertLess(float(np.mean(finals)), 4.0)

    def test_cv_beats_position_only_coast(self):
        cv_final = float(np.mean([
            simulate_cv(seed=s, anchors=(), range_hz=1e-9)["final_error_m"]
            for s in range(3)
        ]))
        pos_final = float(np.mean([
            simulate_dead_drive(seed=s, use_range=False)["final_error_m"]
            for s in range(3)
        ]))
        self.assertLess(cv_final, pos_final)


if __name__ == "__main__":
    unittest.main(verbosity=2)
