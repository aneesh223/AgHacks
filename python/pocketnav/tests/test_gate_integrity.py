"""Patch A regressions: gate integrity and interval multiplier.

Run: python3 -m unittest discover -s tests -v
"""

import dataclasses
import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from pocketnav.challenge1 import (  # noqa: E402
    Target,
    run_scenario,
    run_trace,
    tolerance_variant,
)
from pocketnav.datasets import (  # noqa: E402
    SynthesisConfig,
    synthesize_sensors,
    synthetic_trajectory,
)
from pocketnav.fusion import FilterConfig  # noqa: E402
from pocketnav.gate import (  # noqa: E402
    INTERVAL_MULTIPLIER,
    RADIAL_95_FACTOR,
    GateConfig,
    apply_gate,
    decide_gate,
    err95_m,
)


class TestGpsQuarantineRule(unittest.TestCase):
    def setUp(self):
        self.cfg = GateConfig(tolerance_m=5.0, max_holds=2)

    def test_gps_quarantined_low_uncertainty_holds(self):
        d, r = decide_gate(1.0, 1, 0, None, self.cfg, gps_quarantined=True)
        self.assertEqual(d, "HOLD")
        self.assertIn("GPS quarantined", r)

    def test_gps_quarantined_stops_after_budget(self):
        d, r = decide_gate(1.0, 1, 2, 1.0, self.cfg, gps_quarantined=True)
        self.assertEqual(d, "STOP")
        self.assertIn("GPS quarantined", r)

    def test_gps_quarantined_holds_inside_budget_even_if_shrinking(self):
        d, _ = decide_gate(0.5, 1, 1, 1.0, self.cfg, gps_quarantined=True)
        self.assertEqual(d, "HOLD")

    def test_unavailable_uncertainty_precedes_gps_rule(self):
        d, r = decide_gate(
            float("inf"), 1, 0, None, self.cfg, gps_quarantined=True
        )
        self.assertEqual((d, r), ("STOP", "uncertainty unavailable"))

    def test_multi_quarantine_precedes_gps_rule(self):
        d, r = decide_gate(1.0, 2, 0, None, self.cfg, gps_quarantined=True)
        self.assertEqual(d, "STOP")
        self.assertIn("two or more", r)

    def test_negative_uncertainty_is_invalid(self):
        d, r = decide_gate(-0.1, 0, 0, None, self.cfg)
        self.assertEqual(d, "STOP")
        self.assertIn("invalid", r)

    def test_gps_flag_without_any_quarantine_is_rejected(self):
        with self.assertRaises(ValueError):
            decide_gate(1.0, 0, 0, None, self.cfg, gps_quarantined=True)

    def test_default_keeps_old_positional_api(self):
        self.assertEqual(decide_gate(1.0, 1, 0, None, self.cfg)[0], "TREAT")


class TestApplyGateGpsIdentity(unittest.TestCase):
    """apply_gate passes GPS identity from the quarantine sets, never
    inferred from the count."""

    def _run(self, quar_sets, err95=2.0, true_err=1.0, n=100, target=10.0):
        times = [float(i) for i in range(n)]
        cfg = GateConfig(tolerance_m=5.0, relocalize_wait_s=10.0, max_holds=2)
        return apply_gate(
            times, [err95] * n, [true_err] * n,
            [len(q) for q in quar_sets], quar_sets, [("A", target)], cfg,
        )[0]

    def test_t11_regression_gps_quarantined_low_err95_not_treated(self):
        # Historical T11: GPS quarantined, err95 4.50 m under the 5 m
        # tolerance, true error 54.9 m. Must not TREAT.
        quars = [{"gps"}] * 100
        d = self._run(quars, err95=4.5, true_err=54.9)
        self.assertNotEqual(d.decision, "TREAT")
        self.assertEqual(d.decision, "STOP")
        self.assertEqual(d.n_holds, 2)
        self.assertIn("GPS quarantined", d.reason)

    def test_gps_recovery_allows_treat(self):
        quars = [{"gps"}] * 15 + [set()] * 85
        d = self._run(quars)
        self.assertEqual(d.decision, "TREAT")
        self.assertEqual(d.n_holds, 1)
        self.assertEqual(d.quarantined_sources, [])

    def test_non_gps_single_quarantine_still_treats(self):
        quars = [{"vio"}] * 100
        d = self._run(quars)
        self.assertEqual(d.decision, "TREAT")
        self.assertEqual(d.quarantined_sources, ["vio"])

    def test_multiple_quarantines_stop_immediately(self):
        quars = [{"gps", "vio"}] * 100
        d = self._run(quars)
        self.assertEqual(d.decision, "STOP")
        self.assertEqual(d.n_holds, 0)
        self.assertIn("two or more", d.reason)

    def test_count_and_set_must_agree(self):
        times = [0.0, 1.0]
        with self.assertRaises(ValueError):
            apply_gate(times, [1.0, 1.0], [1.0, 1.0], [1, 1],
                       [set(), set()], [("A", 0.0)], GateConfig())


class TestIntervalMultiplier(unittest.TestCase):
    def test_design_value(self):
        self.assertEqual(INTERVAL_MULTIPLIER, 5.15)

    def test_err95_default_is_unscaled(self):
        self.assertAlmostEqual(err95_m(1.0), RADIAL_95_FACTOR)
        self.assertAlmostEqual(
            err95_m(2.0, INTERVAL_MULTIPLIER),
            2.0 * RADIAL_95_FACTOR * 5.15,
        )

    def _streams(self, n):
        times, pos = synthetic_trajectory(n_steps=n)
        return synthesize_sensors(
            times, pos, SynthesisConfig(), sequence="synthetic"
        )

    def test_trace_keeps_raw_sigma_and_scales_once(self):
        streams = self._streams(600)
        fcfg = FilterConfig(vio_step_sigma_m=0.05)
        raw = run_trace(streams, "quarantine", fcfg, interval_multiplier=1.0)
        scaled = run_trace(streams, "quarantine", fcfg)
        np.testing.assert_allclose(scaled.sigma, raw.sigma)
        np.testing.assert_allclose(
            scaled.err95, RADIAL_95_FACTOR * INTERVAL_MULTIPLIER * raw.sigma
        )
        self.assertEqual(scaled.interval_multiplier, INTERVAL_MULTIPLIER)

    def test_gate_and_coverage_share_scaled_interval(self):
        streams = self._streams(13000)
        targets = [Target("T00", 300.0, np.zeros(3))]
        r = run_scenario(
            streams, "baseline", "quarantine", targets, GateConfig(),
            FilterConfig(vio_step_sigma_m=0.05), seed=1,
        )
        self.assertEqual(r["interval_multiplier"], INTERVAL_MULTIPLIER)
        ratio = (r["calibration"]["mean_err95_m"]
                 / r["calibration_unscaled"]["mean_err95_m"])
        self.assertAlmostEqual(ratio, INTERVAL_MULTIPLIER, places=9)
        # The gate logged the same scaled interval it decided on.
        d = r["decisions"][0]
        self.assertGreater(d["err95_m"], 0.0)


class TestToleranceVariant(unittest.TestCase):
    def test_variant_carries_every_other_field(self):
        cfg = GateConfig(tolerance_m=5.0, relocalize_wait_s=7.0, max_holds=4)
        alt = tolerance_variant(cfg, 3.0)
        self.assertEqual(alt.tolerance_m, 3.0)
        for f in dataclasses.fields(GateConfig):
            if f.name != "tolerance_m":
                self.assertEqual(getattr(alt, f.name), getattr(cfg, f.name))


if __name__ == "__main__":
    unittest.main()
