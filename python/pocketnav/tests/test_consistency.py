"""Patch B regressions: causal GPS / odometry consistency.

All streams here are SYNTHETIC (straight-ish line, 1.2 m/s, 10 Hz
odometry, 1 Hz GPS). They test behavior, not detection rates.

Run: python3 -m unittest discover -s tests -v
"""

import math
import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from pocketnav.consistency import (  # noqa: E402
    ConsistencyConfig,
    ConsistencyMonitor,
    calibrate_consistency,
    replay_consistency,
)
from pocketnav.datasets import SensorStreams  # noqa: E402
from pocketnav.evaluate import run_filter  # noqa: E402
from pocketnav.fusion import FilterConfig  # noqa: E402
from pocketnav.health import HealthMonitor, HealthState  # noqa: E402

CAUSE = "gps_odometry_disagreement"


def line_streams(duration_s=600.0, seed=0, odo_sigma=0.02, gps_sigma=0.7):
    """SYNTHETIC straight-ish path with healthy self-reports."""
    rng = np.random.default_rng(seed)
    dt = 0.1
    n = int(round(duration_s / dt)) + 1
    times = np.arange(n) * dt
    gt = np.zeros((n, 3))
    gt[:, 0] = 1.2 * times
    gt[:, 1] = 5.0 * np.sin(times / 60.0)
    steps = np.zeros_like(gt)
    steps[1:] = gt[1:] - gt[:-1]
    vio = steps + rng.normal(0.0, odo_sigma, size=(n, 3))
    vio[0] = 0.0
    gidx = np.arange(0, n, 10)
    gps = gt[gidx] + rng.normal(0.0, gps_sigma, size=(len(gidx), 3))
    return SensorStreams(
        times=times,
        gt_positions=gt,
        vio_deltas=vio,
        vio_tracking=["normal"] * n,
        vio_features=np.full(n, 100),
        gps_times=times[gidx].copy(),
        gps_positions=gps,
        gps_accuracy_m=np.full(len(gidx), 1.5),
        loop_times=np.zeros(0),
        loop_positions=np.zeros((0, 3)),
        lidar_confidence=np.full(n, 0.9),
        sequence="synthetic_line",
    )


def mask(times, lo, hi):
    return (times >= lo) & (times < hi)


def calibrated_cfg(streams):
    cal = calibrate_consistency(streams, ConsistencyConfig(), calib_end_s=200.0)
    return ConsistencyConfig(threshold_m=cal["threshold_m"]), cal


def flag_events(mon, kind):
    return [e for e in mon.events if e["event"] == kind]


class TestCalibration(unittest.TestCase):
    def test_uses_only_calibration_segment_and_no_ground_truth(self):
        a = line_streams()
        b = line_streams()
        b.gt_positions[:] = np.nan  # ground truth must not be read
        late = b.times >= 200.0
        b.vio_deltas[late] *= 3.0  # data after calibration must not matter
        ca = calibrate_consistency(a, ConsistencyConfig(), calib_end_s=200.0)
        cb = calibrate_consistency(b, ConsistencyConfig(), calib_end_s=200.0)
        self.assertEqual(ca["threshold_m"], cb["threshold_m"])
        self.assertGreater(ca["n_checks"], 100)
        self.assertTrue(math.isfinite(ca["threshold_m"]))

    def test_too_few_checks_raises(self):
        # 40 s gives about 11 checks (first check needs a 30 s window).
        s = line_streams(duration_s=40.0)
        with self.assertRaises(ValueError):
            calibrate_consistency(s, ConsistencyConfig(), calib_end_s=200.0)

    def test_default_threshold_never_flags(self):
        s = line_streams()
        s.vio_deltas[mask(s.times, 300, 400)] *= 2.0
        mon = replay_consistency(s, ConsistencyConfig())
        self.assertEqual(mon.events, [])


class TestConsistencyBehavior(unittest.TestCase):
    def test_healthy_noisy_motion_does_not_flag(self):
        s = line_streams()
        cfg, _ = calibrated_cfg(s)
        mon = replay_consistency(s, cfg)
        self.assertGreater(mon.n_checks, 300)
        self.assertEqual(flag_events(mon, "disagreement_on"), [])

    def test_persistent_disagreement_flags_then_recovers(self):
        s = line_streams()
        cfg, _ = calibrated_cfg(s)
        s.vio_deltas[mask(s.times, 300, 400)] *= 1.5
        mon = replay_consistency(s, cfg)
        on = flag_events(mon, "disagreement_on")
        off = flag_events(mon, "disagreement_off")
        self.assertEqual(len(on), 1)
        self.assertTrue(300.0 <= on[0]["t_s"] < 400.0)
        self.assertEqual(len(off), 1)
        # Recovery needs the window to clear the fault plus a run of
        # agreeing checks: after 400 s plus one window.
        self.assertGreater(off[0]["t_s"], 400.0 + cfg.window_s)
        self.assertFalse(mon.active)

    def test_single_outlier_does_not_flag(self):
        s = line_streams()
        cfg, _ = calibrated_cfg(s)
        k = int(np.argmin(np.abs(s.gps_times - 300.0)))
        s.gps_positions[k, 0] += 50.0  # reported accuracy stays healthy
        mon = replay_consistency(s, cfg)
        self.assertGreaterEqual(mon.n_disagree_checks, 1)
        self.assertEqual(flag_events(mon, "disagreement_on"), [])

    def test_unavailable_gps_gives_no_evidence(self):
        s = line_streams()
        cfg, _ = calibrated_cfg(s)
        s.vio_deltas[mask(s.times, 300, 400)] *= 1.5
        keep = ~mask(s.gps_times, 300, 400)
        s.gps_times = s.gps_times[keep]
        s.gps_positions = s.gps_positions[keep]
        s.gps_accuracy_m = s.gps_accuracy_m[keep]
        mon = replay_consistency(s, cfg)
        self.assertEqual(flag_events(mon, "disagreement_on"), [])
        checked = [t for t, _ in mon.disagreements if 300.0 <= t < 400.0]
        self.assertEqual(checked, [])

    def test_gps_reporting_bad_accuracy_is_not_used(self):
        s = line_streams()
        cfg, _ = calibrated_cfg(s)
        s.vio_deltas[mask(s.times, 300, 400)] *= 1.5
        s.gps_accuracy_m[mask(s.gps_times, 300, 400)] = 30.0
        mon = replay_consistency(s, cfg)
        self.assertEqual(flag_events(mon, "disagreement_on"), [])

    def test_stale_fix_is_not_used(self):
        mon = ConsistencyMonitor(ConsistencyConfig(threshold_m=1.0))
        out = mon.on_fix(10.0, 8.0, np.zeros(3), 1.5)  # 2 s old
        self.assertIsNone(out)
        self.assertEqual(mon.n_checks, 0)

    def test_unhealthy_odometry_window_is_not_checked(self):
        s = line_streams()
        cfg, _ = calibrated_cfg(s)
        m = mask(s.times, 300, 360)
        s.vio_deltas[m] = 0.0
        for i in np.nonzero(m)[0]:
            s.vio_tracking[i] = "not_available"
        s.vio_features[m] = 0
        mon = replay_consistency(s, cfg)
        self.assertEqual(flag_events(mon, "disagreement_on"), [])


class TestHealthHold(unittest.TestCase):
    def test_observe_cannot_overwrite_hold_and_recovery_is_sustained(self):
        mon = HealthMonitor()
        mon.observe_vio(0.0, "normal", 100)
        mon.set_hold("vio", 1.0, CAUSE)
        self.assertEqual(mon.sources["vio"].state, HealthState.QUARANTINED)
        for k in range(100):  # 10 s of perfect self-reports
            mon.observe_vio(1.0 + 0.1 * k, "normal", 100)
        self.assertEqual(mon.sources["vio"].state, HealthState.QUARANTINED)
        mon.clear_hold("vio", 11.0)
        mon.observe_vio(11.0, "normal", 100)
        self.assertEqual(mon.sources["vio"].state, HealthState.QUARANTINED)
        t = 11.0
        while t < 13.05:
            t += 0.1
            mon.observe_vio(t, "normal", 100)
        self.assertEqual(mon.sources["vio"].state, HealthState.HEALTHY)
        kinds = [(e["event"], e["cause"]) for e in mon.events]
        self.assertIn(("quarantine", CAUSE), kinds)
        self.assertEqual(kinds[-1][0], "reintegrate")

    def test_self_report_and_stale_causes_are_recorded(self):
        mon = HealthMonitor()
        mon.observe_vio(0.0, "not_available", 0)
        mon.observe_gps(0.0, 1.0)
        mon.check_stale(5.0)
        causes = {(e["source"], e["cause"]) for e in mon.events
                  if e["event"] == "quarantine"}
        self.assertIn(("vio", "self_report"), causes)
        self.assertIn(("gps", "stale"), causes)


class TestRunFilterIntegration(unittest.TestCase):
    def test_disagreement_quarantines_odometry_causally(self):
        s = line_streams()
        cfg, _ = calibrated_cfg(s)
        s.vio_deltas[mask(s.times, 300, 400)] *= 1.5
        events = []
        quars = []
        run_filter(
            s, True, filter_cfg=FilterConfig(vio_step_sigma_m=0.02),
            step_callback=lambda t, p, sg, q: quars.append((t, set(q))),
            consistency_cfg=cfg, events_out=events,
        )
        q_on = [e for e in events if e["event"] == "quarantine"
                and e["source"] == "vio"]
        self.assertEqual(len(q_on), 1)
        self.assertEqual(q_on[0]["cause"], CAUSE)
        self.assertTrue(300.0 <= q_on[0]["t_s"] < 400.0)
        # Quarantine lasts beyond the flag-off plus reintegration time,
        # then odometry is back.
        self.assertNotIn("vio", quars[-1][1])
        before = [q for t, q in quars if t < 300.0]
        self.assertTrue(all("vio" not in q for q in before))

    def test_without_consistency_cfg_behavior_is_unchanged(self):
        s = line_streams()
        s.vio_deltas[mask(s.times, 300, 400)] *= 1.5
        est_a, _, _ = run_filter(s, True)
        est_b, _, _ = run_filter(s, True, consistency_cfg=None)
        np.testing.assert_array_equal(est_a, est_b)


if __name__ == "__main__":
    unittest.main()
