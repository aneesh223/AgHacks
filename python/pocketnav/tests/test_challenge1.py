"""Challenge 1 scored-core tests.

Run: python3 -m unittest discover -s tests -v
"""

import math
import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from pocketnav.challenge1 import (  # noqa: E402
    HORIZ_AXES,
    calibrate_sigma,
    detection_latency,
    horizontal_error,
    run_trace,
    sample_targets,
    score_decisions,
)
from pocketnav.datasets import (  # noqa: E402
    SynthesisConfig,
    synthesize_sensors,
    synthetic_trajectory,
)
from pocketnav.degradation import (  # noqa: E402
    DegradationWindow,
    Scenario,
    inject_degradation,
)
from pocketnav.faults import CHALLENGE1_SCENARIOS, SCENARIO_ORDER  # noqa: E402
from pocketnav.fusion import ComplementaryFilter, FilterConfig  # noqa: E402
from pocketnav.gate import (  # noqa: E402
    RADIAL_95_FACTOR,
    GateConfig,
    GateDecision,
    apply_gate,
    decide_gate,
    err95_m,
)


class TestErr95(unittest.TestCase):
    def test_factor_value(self):
        self.assertAlmostEqual(
            RADIAL_95_FACTOR, math.sqrt(-2.0 * math.log(0.05)), places=12
        )

    def test_err95_scales(self):
        self.assertAlmostEqual(err95_m(1.0), 2.447746830680816)
        self.assertAlmostEqual(err95_m(2.0), 2.0 * RADIAL_95_FACTOR)


class TestDecideGate(unittest.TestCase):
    def setUp(self):
        self.cfg = GateConfig(tolerance_m=5.0, max_holds=2)

    def test_treat_within_tolerance(self):
        d, r = decide_gate(4.9, 0, 0, None, self.cfg)
        self.assertEqual(d, "TREAT")
        d, r = decide_gate(5.0, 0, 0, None, self.cfg)
        self.assertEqual(d, "TREAT")

    def test_hold_first_exceed(self):
        d, r = decide_gate(6.0, 0, 0, None, self.cfg)
        self.assertEqual(d, "HOLD")

    def test_hold_again_when_shrinking(self):
        d, r = decide_gate(5.5, 0, 1, 6.0, self.cfg)
        self.assertEqual(d, "HOLD")

    def test_stop_when_growing(self):
        d, r = decide_gate(7.0, 0, 1, 6.0, self.cfg)
        self.assertEqual(d, "STOP")
        self.assertIn("growing", r)

    def test_stop_when_retries_exhausted(self):
        d, r = decide_gate(5.5, 0, 2, 6.0, self.cfg)
        self.assertEqual(d, "STOP")
        self.assertIn("exhausted", r)

    def test_stop_two_quarantined_even_when_within_tolerance(self):
        d, r = decide_gate(1.0, 2, 0, None, self.cfg)
        self.assertEqual(d, "STOP")
        self.assertIn("two or more", r)

    def test_stop_uncertainty_unavailable(self):
        d, r = decide_gate(float("inf"), 0, 0, None, self.cfg)
        self.assertEqual(d, "STOP")
        d, r = decide_gate(float("nan"), 0, 0, None, self.cfg)
        self.assertEqual(d, "STOP")


class TestApplyGate(unittest.TestCase):
    def _trace(self, err95, true_err, n_q):
        n = len(err95)
        times = [float(i) for i in range(n)]
        return (
            times,
            [float(e) for e in err95],
            [float(e) for e in true_err],
            [int(q) for q in n_q],
            [set() for _ in range(n)],
        )

    def test_treat_and_wrong_target(self):
        # Two targets: one truly inside tolerance, one truly outside.
        times, e95, terr, nq, qs = self._trace(
            [2.0] * 100, [1.0] * 50 + [9.0] * 50, [0] * 100
        )
        cfg = GateConfig(tolerance_m=5.0)
        out = apply_gate(times, e95, terr, nq, qs,
                         [("A", 10.0), ("B", 60.0)], cfg)
        self.assertEqual([d.decision for d in out], ["TREAT", "TREAT"])
        self.assertEqual(out[0].is_wrong_target, False)
        self.assertEqual(out[1].is_wrong_target, True)

    def test_hold_then_treat(self):
        # err95 starts above tolerance, falls below after one wait.
        e95 = [8.0] * 20 + [3.0] * 80
        times, e95, terr, nq, qs = self._trace(e95, [1.0] * 100, [0] * 100)
        cfg = GateConfig(tolerance_m=5.0, relocalize_wait_s=10.0)
        out = apply_gate(times, e95, terr, nq, qs, [("A", 10.0)], cfg)
        self.assertEqual(out[0].decision, "TREAT")
        self.assertEqual(out[0].n_holds, 1)
        self.assertEqual(out[0].err95_history_m, [8.0, 3.0])

    def test_hold_then_stop_growing(self):
        e95 = [8.0] * 20 + [9.0] * 80
        times, e95, terr, nq, qs = self._trace(e95, [1.0] * 100, [0] * 100)
        cfg = GateConfig(tolerance_m=5.0, relocalize_wait_s=10.0)
        out = apply_gate(times, e95, terr, nq, qs, [("A", 10.0)], cfg)
        self.assertEqual(out[0].decision, "STOP")
        self.assertIn("growing", out[0].reason)

    def test_retry_beyond_trace_end(self):
        times, e95, terr, nq, qs = self._trace(
            [8.0] * 30, [1.0] * 30, [0] * 30
        )
        cfg = GateConfig(tolerance_m=5.0, relocalize_wait_s=10.0)
        out = apply_gate(times, e95, terr, nq, qs, [("A", 25.0)], cfg)
        self.assertEqual(out[0].decision, "STOP")
        self.assertIn("beyond trace end", out[0].reason)


class TestScoreDecisions(unittest.TestCase):
    def _dec(self, decision, true_err, tol=5.0):
        d = GateDecision(
            target_id="T", target_t_s=0.0, decision_t_s=0.0,
            decision=decision, err95_m=1.0, true_error_m=true_err,
            reason="x", n_holds=0,
        )
        d._tolerance_m = tol
        return d

    def test_rates(self):
        out = score_decisions([
            self._dec("TREAT", 1.0),
            self._dec("TREAT", 9.0),
            self._dec("TREAT", 2.0),
            self._dec("STOP", 9.0),
        ])
        self.assertEqual(out["n_targets"], 4)
        self.assertEqual(out["n_treat"], 3)
        self.assertAlmostEqual(out["treat_rate"], 0.75)
        self.assertEqual(out["n_wrong_target"], 1)
        self.assertAlmostEqual(out["wrong_target_rate"], 1.0 / 3.0)

    def test_no_treats_is_none_not_zero(self):
        out = score_decisions([self._dec("STOP", 9.0)])
        self.assertIsNone(out["wrong_target_rate"])
        self.assertEqual(out["treat_rate"], 0.0)


class TestFaultInjection(unittest.TestCase):
    def _streams(self, n=1000):
        times, pos = synthetic_trajectory(n_steps=n)
        return synthesize_sensors(
            times, pos, SynthesisConfig(), sequence="synthetic"
        )

    def test_wheel_slip_scales_deltas(self):
        base = self._streams()
        scen = Scenario("slip", "", [
            DegradationWindow("vio", 10.0, 20.0, "wheel_slip",
                              slip_scale=1.15),
        ])
        out, log = inject_degradation(base, scen, np.random.default_rng(0))
        mask = (base.times >= 10.0) & (base.times < 20.0)
        np.testing.assert_allclose(
            out.vio_deltas[mask], base.vio_deltas[mask] * 1.15
        )
        np.testing.assert_allclose(
            out.vio_deltas[~mask], base.vio_deltas[~mask]
        )
        # Ground truth is never modified.
        np.testing.assert_allclose(out.gt_positions, base.gt_positions)
        self.assertEqual(log[0]["slip_scale"], 1.15)

    def test_imu_drift_ramps(self):
        base = self._streams()
        scen = Scenario("drift", "", [
            DegradationWindow("vio", 10.0, 20.0, "imu_drift",
                              drift_rate_m_per_s=0.001),
        ])
        out, log = inject_degradation(base, scen, np.random.default_rng(0))
        idx = np.nonzero(
            (base.times >= 10.0) & (base.times < 20.0)
        )[0]
        # First step in the window: near-zero bias. Last step:
        # about rate * 10 s on each horizontal axis.
        first = out.vio_deltas[idx[0]] - base.vio_deltas[idx[0]]
        last = out.vio_deltas[idx[-1]] - base.vio_deltas[idx[-1]]
        self.assertAlmostEqual(first[0], 0.0, places=9)
        self.assertAlmostEqual(last[0], 0.001 * 9.9, places=6)
        self.assertAlmostEqual(last[1], 0.001 * 9.9, places=6)
        # Vertical axis untouched.
        self.assertAlmostEqual(last[2], 0.0, places=9)
        np.testing.assert_allclose(out.gt_positions, base.gt_positions)

    def test_challenge1_scenarios_all_defined(self):
        for name in SCENARIO_ORDER:
            self.assertIn(name, CHALLENGE1_SCENARIOS)
        self.assertEqual(
            CHALLENGE1_SCENARIOS["baseline"].windows, []
        )


class TestFilterCovarianceIsotropic(unittest.TestCase):
    """The gate reads the step-callback sigma as the horizontal
    per-axis sigma. That is valid only because the filter's
    covariance stays identical across axes. Verify by construction:
    propagate and update add scalar variances, so an initially
    uniform variance stays uniform."""

    def test_variance_stays_uniform(self):
        filt = ComplementaryFilter(FilterConfig())
        filt.init_from_fix(np.zeros(3), 1.0)
        rng = np.random.default_rng(0)
        for _ in range(50):
            filt.propagate(rng.normal(0, 0.1, size=3), 1.0)
            filt.update_gps(rng.normal(0, 1.0, size=3), 1.0, 1.0)
        self.assertAlmostEqual(filt.var[0], filt.var[1], places=12)
        self.assertAlmostEqual(filt.var[1], filt.var[2], places=12)


class TestCalibrationAndTargets(unittest.TestCase):
    def test_calibrate_sigma_recovers_known_noise(self):
        # Synthetic streams with known VIO noise sigma 0.003 plus a
        # 0.002 scale bias; calibration should land near the noise
        # level, not near zero and not near the bias.
        times, pos = synthetic_trajectory(n_steps=3000)
        streams = synthesize_sensors(
            times, pos, SynthesisConfig(seed=3), sequence="synthetic"
        )
        stats = calibrate_sigma(streams, calib_end_s=200.0)
        self.assertGreater(stats["n_moving_steps"], 1000)
        self.assertLess(stats["recommended_sigma_m"], 0.02)
        self.assertGreater(stats["recommended_sigma_m"], 0.001)

    def test_sample_targets_spacing(self):
        times, pos = synthetic_trajectory(n_steps=13000)
        streams = synthesize_sensors(
            times, pos, SynthesisConfig(), sequence="synthetic"
        )
        targets = sample_targets(streams)
        self.assertEqual(len(targets), 36)
        self.assertAlmostEqual(targets[0].t_s, 200.0, delta=0.11)
        self.assertAlmostEqual(targets[-1].t_s, 1250.0, delta=0.11)
        diffs = np.diff([t.t_s for t in targets])
        self.assertTrue(np.all(diffs > 29.0) and np.all(diffs < 31.0))

    def test_horizontal_error_uses_xy(self):
        est = np.array([[0.0, 0.0, 100.0]])
        gt = np.array([[3.0, 4.0, 100.0]])
        self.assertAlmostEqual(horizontal_error(est, gt)[0], 5.0)

    def test_segment_labels(self):
        from pocketnav.challenge1 import segment_of, segment_sort_key

        self.assertEqual(segment_of(200.0), "[200,400)")
        self.assertEqual(segment_of(399.9), "[200,400)")
        self.assertEqual(segment_of(400.0), "[400,600)")
        # A target a hair below 200 s clamps to the first segment.
        self.assertEqual(segment_of(199.97), "[200,400)")
        self.assertLess(
            segment_sort_key("[200,400)"), segment_sort_key("[1000,1200)")
        )


class TestDetectionLatency(unittest.TestCase):
    def test_latency_and_not_detected(self):
        from pocketnav.challenge1 import Trace

        times = np.arange(0.0, 100.0, 0.1)
        n = len(times)
        quars = [frozenset() for _ in range(n)]
        # GPS quarantined from t = 52.3 s onward.
        for i, t in enumerate(times):
            if t >= 52.3:
                quars[i] = frozenset({"gps"})
        trace = Trace(
            times=times, est=np.zeros((n, 3)), sigma=np.ones(n),
            err95=np.ones(n), quarantined=quars,
            true_err=np.zeros(n),
        )
        lat = detection_latency(trace, 50.0, 60.0, "gps")
        self.assertAlmostEqual(lat, 2.3, places=6)
        self.assertIsNone(detection_latency(trace, 50.0, 60.0, "vio"))

    def test_grace_period(self):
        from pocketnav.challenge1 import Trace

        times = np.arange(0.0, 200.0, 0.1)
        n = len(times)
        quars = [frozenset() for _ in range(n)]
        for i, t in enumerate(times):
            if t >= 95.0:
                quars[i] = frozenset({"vio"})
        trace = Trace(
            times=times, est=np.zeros((n, 3)), sigma=np.ones(n),
            err95=np.ones(n), quarantined=quars,
            true_err=np.zeros(n),
        )
        # Window ends at 60 s; quarantine at 95 s is past the 30 s
        # grace, so it does not count as detecting this fault.
        self.assertIsNone(detection_latency(trace, 50.0, 60.0, "vio"))


class TestOdometryTrace(unittest.TestCase):
    def test_uncertainty_grows_without_bound(self):
        times, pos = synthetic_trajectory(n_steps=2000)
        streams = synthesize_sensors(
            times, pos, SynthesisConfig(), sequence="synthetic"
        )
        trace = run_trace(
            streams, "odometry",
            FilterConfig(vio_step_sigma_m=0.15),
        )
        self.assertEqual(len(trace.sigma), 2000)
        # Monotone growth: no updates ever pull it back.
        self.assertTrue(np.all(np.diff(trace.sigma) >= 0))
        self.assertGreater(trace.sigma[-1], trace.sigma[0] * 5)


if __name__ == "__main__":
    unittest.main()
