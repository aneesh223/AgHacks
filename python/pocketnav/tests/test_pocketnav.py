"""PocketNav tests. Run: python3 -m unittest discover -s tests -v"""

import math
import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from pocketnav.datasets import (  # noqa: E402
    SynthesisConfig,
    find_kitti_poses,
    load_kitti_poses,
    synthesize_sensors,
    synthetic_trajectory,
)
from pocketnav.degradation import DegradationWindow, Scenario, inject_degradation  # noqa: E402
from pocketnav.evaluate import run_experiment, run_filter  # noqa: E402
from pocketnav.fusion import ComplementaryFilter, FilterConfig  # noqa: E402
from pocketnav.health import (  # noqa: E402
    HealthConfig,
    HealthMonitor,
    HealthState,
    gps_score,
    lidar_score,
    vio_score,
)
from pocketnav.metrics import ate_metrics, rpe_metrics  # noqa: E402
from pocketnav.organizer import export_example, load_organizer_csv  # noqa: E402


class TestHealthScores(unittest.TestCase):
    def setUp(self):
        self.cfg = HealthConfig()

    def test_gps_score_thresholds(self):
        self.assertEqual(gps_score(1.5, self.cfg), 1.0)
        self.assertEqual(gps_score(2.0, self.cfg), 1.0)
        self.assertAlmostEqual(gps_score(10.0, self.cfg), 0.5)
        self.assertEqual(gps_score(25.0, self.cfg), 0.0)
        self.assertEqual(gps_score(50.0, self.cfg), 0.0)
        self.assertEqual(gps_score(float("nan"), self.cfg), 0.0)

    def test_vio_score(self):
        self.assertEqual(vio_score("normal", 120, self.cfg), 1.0)
        self.assertEqual(vio_score("not_available", 120, self.cfg), 0.0)
        self.assertEqual(vio_score("normal", 5, self.cfg), 0.0)
        self.assertAlmostEqual(vio_score("limited", 120, self.cfg), 0.5)

    def test_lidar_score(self):
        self.assertEqual(lidar_score(0.85, self.cfg), 1.0)
        self.assertEqual(lidar_score(0.70, self.cfg), 1.0)
        self.assertEqual(lidar_score(0.15, self.cfg), 0.0)
        self.assertEqual(lidar_score(0.05, self.cfg), 0.0)
        mid = lidar_score(0.425, self.cfg)
        self.assertTrue(0.4 < mid < 0.6)

    def test_variance_multiplier(self):
        mon = HealthMonitor(self.cfg)
        self.assertEqual(mon.variance_multiplier_for(1.0), 1.0)
        self.assertEqual(mon.variance_multiplier_for(0.5), 4.0)
        self.assertTrue(math.isinf(mon.variance_multiplier_for(0.0)))
        self.assertLessEqual(mon.variance_multiplier_for(0.06), 100.0)


class TestHealthMonitor(unittest.TestCase):
    def test_dead_sample_quarantines_immediately(self):
        mon = HealthMonitor()
        h = mon.observe_gps(0.0, 30.0)
        self.assertEqual(h.state, HealthState.QUARANTINED)
        self.assertTrue(math.isinf(h.variance_multiplier))
        self.assertEqual(h.n_quarantines, 1)

    def test_single_good_sample_does_not_reintegrate(self):
        mon = HealthMonitor()
        mon.observe_gps(0.0, 30.0)
        h = mon.observe_gps(1.0, 1.5)
        self.assertEqual(h.state, HealthState.QUARANTINED)

    def test_sustained_good_evidence_reintegrates(self):
        mon = HealthMonitor()  # reintegration_time_s = 2.0
        mon.observe_gps(0.0, 30.0)
        mon.observe_gps(1.0, 1.5)
        mon.observe_gps(2.0, 1.5)
        h = mon.observe_gps(3.0, 1.5)  # 2.0 s of healthy samples
        self.assertEqual(h.state, HealthState.HEALTHY)
        self.assertTrue(math.isfinite(h.variance_multiplier))

    def test_broken_healthy_run_resets_the_clock(self):
        mon = HealthMonitor()
        mon.observe_gps(0.0, 30.0)
        mon.observe_gps(1.0, 1.5)
        mon.observe_gps(1.5, 12.0)  # degraded sample breaks the run
        h = mon.observe_gps(3.5, 1.5)
        self.assertEqual(h.state, HealthState.QUARANTINED)

    def test_stale_source_quarantined(self):
        mon = HealthMonitor()
        mon.observe_gps(0.0, 1.5)
        mon.check_stale(1.0)
        self.assertEqual(mon.sources["gps"].state, HealthState.HEALTHY)
        mon.check_stale(3.0)  # gps_stale_s = 2.0
        self.assertEqual(mon.sources["gps"].state, HealthState.QUARANTINED)

    def test_degraded_state_and_inflation(self):
        mon = HealthMonitor()
        h = mon.observe_gps(0.0, 10.0)
        self.assertEqual(h.state, HealthState.DEGRADED)
        self.assertAlmostEqual(h.variance_multiplier, 4.0)


class TestFusion(unittest.TestCase):
    def test_gps_update_pulls_toward_fix(self):
        f = ComplementaryFilter(FilterConfig())
        f.init_from_fix(np.array([0.0, 0.0, 0.0]), 1.0)
        f.propagate(np.array([10.0, 0.0, 0.0]), 1.0)
        self.assertAlmostEqual(f.position()[0], 10.0)
        f.update_gps(np.array([0.0, 0.0, 0.0]), sigma_m=0.01,
                     variance_multiplier=1.0)
        self.assertAlmostEqual(f.position()[0], 0.0, places=2)

    def test_quarantined_update_is_ignored(self):
        f = ComplementaryFilter(FilterConfig())
        f.init_from_fix(np.array([1.0, 2.0, 3.0]), 1.0)
        ok = f.update_gps(np.array([100.0, 100.0, 100.0]), sigma_m=1.0,
                          variance_multiplier=math.inf)
        self.assertFalse(ok)
        np.testing.assert_allclose(f.position(), [1.0, 2.0, 3.0])

    def test_coast_holds_position_and_grows_variance(self):
        f = ComplementaryFilter(FilterConfig())
        f.init_from_fix(np.array([1.0, 2.0, 3.0]), 1.0)
        var0 = f.var.copy()
        f.coast()
        np.testing.assert_allclose(f.position(), [1.0, 2.0, 3.0])
        self.assertTrue(np.all(f.var > var0))

    def test_inflated_update_moves_less_than_nominal(self):
        f1 = ComplementaryFilter(FilterConfig())
        f1.init_from_fix(np.zeros(3), 1.0)
        f1.update_gps(np.array([10.0, 0.0, 0.0]), 1.0, 1.0)
        f2 = ComplementaryFilter(FilterConfig())
        f2.init_from_fix(np.zeros(3), 1.0)
        f2.update_gps(np.array([10.0, 0.0, 0.0]), 1.0, 100.0)
        self.assertLess(f2.position()[0], f1.position()[0])


class TestMetrics(unittest.TestCase):
    def test_ate_identical_is_zero(self):
        a = np.array([[0.0, 0.0, 0.0], [1.0, 0.0, 0.0]])
        m = ate_metrics(a, a.copy())
        self.assertEqual(m["ate_rmse_m"], 0.0)
        self.assertEqual(m["ate_max_m"], 0.0)
        self.assertEqual(m["n"], 2)

    def test_ate_known_offset(self):
        gt = np.zeros((4, 3))
        est = np.tile([3.0, 4.0, 0.0], (4, 1))
        m = ate_metrics(est, gt)
        self.assertAlmostEqual(m["ate_rmse_m"], 5.0)
        self.assertAlmostEqual(m["ate_max_m"], 5.0)

    def test_rpe_identical_is_zero(self):
        a = np.cumsum(np.ones((20, 3)), axis=0)
        m = rpe_metrics(a, a.copy(), delta_steps=5)
        self.assertEqual(m["rpe_rmse_m"], 0.0)
        self.assertEqual(m["n"], 15)

    def test_rpe_detects_scale_error(self):
        gt = np.column_stack([np.arange(20, dtype=float), np.zeros(20),
                              np.zeros(20)])
        est = gt * 1.1
        m = rpe_metrics(est, gt, delta_steps=10)
        self.assertAlmostEqual(m["rpe_mean_m"], 1.0)


class TestDatasets(unittest.TestCase):
    def test_kitti_loader(self):
        poses = find_kitti_poses()
        times, pos = load_kitti_poses(poses / "04.txt")
        self.assertEqual(len(times), 271)
        self.assertEqual(pos.shape, (271, 3))
        self.assertAlmostEqual(times[1] - times[0], 0.1)

    def test_synthesis_is_deterministic(self):
        poses = find_kitti_poses()
        times, pos = load_kitti_poses(poses / "04.txt")
        a = synthesize_sensors(times, pos, SynthesisConfig(seed=7))
        b = synthesize_sensors(times, pos, SynthesisConfig(seed=7))
        np.testing.assert_allclose(a.vio_deltas, b.vio_deltas)
        np.testing.assert_allclose(a.gps_positions, b.gps_positions)

    def test_synthesis_lengths_consistent(self):
        times, pos = synthetic_trajectory(n_steps=500)
        s = synthesize_sensors(times, pos, SynthesisConfig(seed=7))
        self.assertEqual(len(s.vio_deltas), 500)
        self.assertEqual(len(s.vio_tracking), 500)
        self.assertEqual(len(s.lidar_confidence), 500)
        self.assertEqual(len(s.gps_times), 50)  # 1 Hz over 50 s
        self.assertEqual(len(s.loop_times), 3)  # every 200 steps

    def test_synthetic_trajectory_moves(self):
        _, pos = synthetic_trajectory(n_steps=500)
        path = np.linalg.norm(np.diff(pos, axis=0), axis=1).sum()
        self.assertGreater(path, 40.0)


class TestDegradation(unittest.TestCase):
    def _streams(self):
        times, pos = synthetic_trajectory(n_steps=1000)
        return synthesize_sensors(times, pos, SynthesisConfig(seed=7))

    def test_gps_denial_drops_only_window_fixes(self):
        s = self._streams()
        scen = Scenario("t", "t", [DegradationWindow("gps", 10.0, 20.0,
                                                     "gps_denial")])
        out, log = inject_degradation(s, scen, np.random.default_rng(0))
        self.assertEqual(log[0]["n_affected"], 10)
        self.assertEqual(len(out.gps_times), len(s.gps_times) - 10)
        self.assertTrue(np.all((out.gps_times < 10.0) | (out.gps_times >= 20.0)))

    def test_vio_dropout_zeroes_only_window(self):
        s = self._streams()
        scen = Scenario("t", "t", [DegradationWindow("vio", 10.0, 20.0,
                                                     "vio_dropout")])
        out, _ = inject_degradation(s, scen, np.random.default_rng(0))
        mask = (s.times >= 10.0) & (s.times < 20.0)
        np.testing.assert_allclose(out.vio_deltas[mask], 0.0)
        self.assertTrue(all(t == "not_available"
                            for t in np.array(out.vio_tracking)[mask]))
        np.testing.assert_allclose(out.vio_deltas[~mask], s.vio_deltas[~mask])

    def test_injection_does_not_modify_input(self):
        s = self._streams()
        before = s.vio_deltas.copy()
        scen = Scenario("t", "t", [DegradationWindow("vio", 10.0, 20.0,
                                                     "vio_dropout")])
        inject_degradation(s, scen, np.random.default_rng(0))
        np.testing.assert_allclose(s.vio_deltas, before)


class TestEndToEnd(unittest.TestCase):
    def test_short_run_beats_loose_bound(self):
        poses = find_kitti_poses()
        times, pos = load_kitti_poses(poses / "04.txt")
        base = synthesize_sensors(times, pos, SynthesisConfig(seed=7),
                                  sequence="kitti_04")
        scen = Scenario("baseline", "none", [])
        res = run_experiment(base, scen, use_quarantine=True, seed=0)
        self.assertEqual(res.ate_n, 271)
        self.assertLess(res.ate_rmse_m, 3.0)

    def test_quarantine_beats_naive_under_multipath(self):
        times, pos = synthetic_trajectory(n_steps=1000)
        base = synthesize_sensors(times, pos, SynthesisConfig(seed=7),
                                  sequence="synthetic")
        scen = Scenario("m", "m", [DegradationWindow(
            "gps", 30.0, 60.0, "gps_multipath")])
        q = run_experiment(base, scen, use_quarantine=True, seed=0)
        nv = run_experiment(base, scen, use_quarantine=False, seed=0)
        self.assertLess(q.ate_rmse_m, nv.ate_rmse_m)

    def test_quarantine_beats_naive_under_vio_dropout(self):
        times, pos = synthetic_trajectory(n_steps=1000)
        base = synthesize_sensors(times, pos, SynthesisConfig(seed=7),
                                  sequence="synthetic")
        scen = Scenario("v", "v", [DegradationWindow(
            "vio", 30.0, 60.0, "vio_dropout")])
        q = run_experiment(base, scen, use_quarantine=True, seed=0)
        nv = run_experiment(base, scen, use_quarantine=False, seed=0)
        self.assertLess(q.ate_rmse_m, nv.ate_rmse_m)


class TestOrganizerRoundtrip(unittest.TestCase):
    def test_export_and_reload(self):
        import tempfile

        poses = find_kitti_poses()
        times, pos = load_kitti_poses(poses / "04.txt")
        base = synthesize_sensors(times, pos, SynthesisConfig(seed=7),
                                  sequence="kitti_04")
        with tempfile.TemporaryDirectory() as tmp:
            export_example(base, tmp)
            loaded, report = load_organizer_csv(tmp)
            self.assertEqual(len(loaded.times), 271)
            self.assertEqual(report["n_gps_rows"], len(base.gps_times))
            np.testing.assert_allclose(loaded.vio_deltas, base.vio_deltas,
                                       atol=1e-5)
            # Reloaded streams filter end to end.
            est, _, _ = run_filter(loaded, use_quarantine=True)
            self.assertEqual(est.shape, (271, 3))

    def test_missing_column_raises(self):
        import tempfile

        with tempfile.TemporaryDirectory() as tmp:
            Path(tmp, "ground_truth.csv").write_text("t,x,y\n0,0,0\n")
            with self.assertRaises(ValueError):
                load_organizer_csv(tmp)


if __name__ == "__main__":
    unittest.main()
