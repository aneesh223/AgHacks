"""Patch C regressions: evaluation integrity and artifact safety.

The driver test runs on SYNTHETIC streams exported to a temporary
directory and writes only to a temporary output directory. It tests
plumbing, never metric values.

Run: python3 -m unittest discover -s tests -v
"""

import copy
import hashlib
import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE))

import run_challenge1  # noqa: E402
from pocketnav.challenge1 import (  # noqa: E402
    Trace,
    detection_latency,
    false_quarantines,
    onset_cause,
    run_scenario,
    sample_targets,
    scenario_seed,
    validate_schedule,
)
from pocketnav.datasets import (  # noqa: E402
    SynthesisConfig,
    synthesize_sensors,
    synthetic_trajectory,
)
from pocketnav.degradation import DegradationWindow  # noqa: E402
from pocketnav.faults import SCENARIO_ORDER  # noqa: E402
from pocketnav.fusion import FilterConfig  # noqa: E402
from pocketnav.gate import GateConfig  # noqa: E402
from pocketnav.organizer import export_example  # noqa: E402


def synth(n_steps=13000):
    times, pos = synthetic_trajectory(n_steps=n_steps)
    return synthesize_sensors(times, pos, SynthesisConfig(), sequence="synthetic")


def trace_with(quar_by_time, events=(), dt=0.1, t_end=200.0):
    times = np.arange(0.0, t_end, dt)
    n = len(times)
    quars = [frozenset(quar_by_time(t)) for t in times]
    return Trace(times=times, est=np.zeros((n, 3)), sigma=np.ones(n),
                 err95=np.ones(n), quarantined=quars, true_err=np.zeros(n),
                 events=list(events))


def tree_digest(root: Path) -> str:
    h = hashlib.sha256()
    for p in sorted(root.rglob("*")):
        if p.is_file():
            h.update(str(p.relative_to(root)).encode())
            h.update(p.read_bytes())
    return h.hexdigest()


class TestSequenceIdentity(unittest.TestCase):
    def test_explicit_wins(self):
        self.assertEqual(
            run_challenge1.sequence_id(Path("/x/organizer_csv"), "seqA"), "seqA"
        )

    def test_known_citrusfarm_dirs(self):
        self.assertEqual(
            run_challenge1.sequence_id(Path("/d/citrusfarm/organizer_csv"), None),
            "citrusfarm_01",
        )
        self.assertEqual(
            run_challenge1.sequence_id(
                Path("/d/citrusfarm/organizer_csv_03"), None),
            "citrusfarm_03",
        )

    def test_other_dirs_use_directory_name(self):
        self.assertEqual(
            run_challenge1.sequence_id(Path("/d/organizer/day2_run"), None),
            "day2_run",
        )


class TestSeedsAndInjection(unittest.TestCase):
    def test_seed_depends_only_on_scenario(self):
        seeds = [scenario_seed(s) for s in SCENARIO_ORDER]
        self.assertEqual(len(set(seeds)), len(seeds))
        self.assertEqual(scenario_seed("gps_outage_60s"),
                         scenario_seed("gps_outage_60s"))

    def test_run_scenario_does_not_mutate_base(self):
        base = synth()
        snap = copy.deepcopy(base)
        targets = sample_targets(base)
        run_scenario(base, "gps_multipath_60s", "quarantine", targets,
                     GateConfig(), FilterConfig(vio_step_sigma_m=0.05), seed=5)
        run_scenario(base, "wheel_slip_60s", "naive", targets,
                     GateConfig(), FilterConfig(vio_step_sigma_m=0.05), seed=5)
        for f in ("times", "gt_positions", "vio_deltas", "vio_features",
                  "gps_times", "gps_positions", "gps_accuracy_m",
                  "loop_times", "loop_positions", "lidar_confidence"):
            np.testing.assert_array_equal(getattr(base, f), getattr(snap, f))
        self.assertEqual(base.vio_tracking, snap.vio_tracking)


class TestScheduleValidation(unittest.TestCase):
    def test_full_length_passes(self):
        validate_schedule(synth(), SCENARIO_ORDER, GateConfig())

    def test_short_run_fails(self):
        with self.assertRaises(ValueError):
            validate_schedule(synth(9000), ["baseline"], GateConfig())

    def test_short_run_targets_fail_instead_of_clamping(self):
        with self.assertRaises(ValueError):
            sample_targets(synth(9000))

    def test_fault_window_beyond_end_fails(self):
        # 560 s window end, 540 s run: windows are checked before the
        # target span, so the error names the window.
        with self.assertRaisesRegex(ValueError, "window"):
            validate_schedule(synth(5400), ["gps_outage_60s"], GateConfig())

    def test_targets_at_or_after_schedule_and_outside_calibration(self):
        base = synth()
        base.times = base.times + 0.04  # grid off the schedule
        targets = sample_targets(base)
        sched = 200.0 + 30.0 * np.arange(len(targets))
        got = np.array([t.t_s for t in targets])
        self.assertTrue(np.all(got >= sched))
        self.assertTrue(np.all(got - sched < 0.1 + 1e-9))
        self.assertGreaterEqual(got[0], 200.0)
        self.assertEqual(len(set(got)), len(got))


class TestLatencyAndAttribution(unittest.TestCase):
    def test_preexisting_quarantine_is_not_credited(self):
        tr = trace_with(lambda t: {"gps"} if t >= 40.0 else set())
        self.assertIsNone(detection_latency(tr, 50.0, 60.0, "gps"))

    def test_new_onset_after_recovery_is_credited(self):
        tr = trace_with(
            lambda t: {"gps"} if (40.0 <= t < 45.0 or t >= 53.0) else set())
        self.assertAlmostEqual(detection_latency(tr, 50.0, 60.0, "gps"), 3.0,
                               places=6)

    def test_undetected_stays_none(self):
        tr = trace_with(lambda t: set())
        self.assertIsNone(detection_latency(tr, 50.0, 60.0, "vio"))

    def test_false_quarantines_and_causes(self):
        events = [
            {"t_s": 30.0, "source": "vio", "event": "quarantine",
             "cause": "gps_odometry_disagreement"},
            {"t_s": 52.0, "source": "gps", "event": "quarantine",
             "cause": "stale"},
        ]
        tr = trace_with(
            lambda t: ({"vio"} if 30.0 <= t < 35.0 else set())
            | ({"gps"} if t >= 52.0 else set()),
            events=events,
        )
        win = [DegradationWindow("gps", 50.0, 60.0, "gps_denial")]
        fq = false_quarantines(tr, win)
        self.assertEqual(len(fq), 1)
        self.assertEqual(fq[0]["source"], "vio")
        self.assertEqual(fq[0]["cause"], "gps_odometry_disagreement")
        self.assertAlmostEqual(fq[0]["t_s"], 30.0, places=6)
        self.assertEqual(onset_cause(tr, 52.0, "gps"), "stale")
        # Baseline: no windows, every onset is false.
        self.assertEqual(len(false_quarantines(tr, [])), 2)


class TestDriverArtifacts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        root = Path(cls.tmp.name)
        cls.data = root / "synthetic_seq"
        export_example(synth(), cls.data)
        cls.out = root / "out"
        cls.results_digest = tree_digest(run_challenge1.RESULTS_DIR)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def _main(self, *extra):
        buf = io.StringIO()
        with redirect_stdout(buf), redirect_stderr(buf):
            rc = run_challenge1.main([
                "--quick", "--organizer-dir", str(self.data),
                "--output-dir", str(self.out), *extra,
            ])
        return rc, buf.getvalue()

    def test_driver_isolated_identity_and_overwrite_guard(self):
        rc, log = self._main()
        self.assertEqual(rc, 0, log)
        names = sorted(p.name for p in self.out.iterdir())
        self.assertEqual(
            names, ["challenge1.json", "challenge1.md", "decisions.jsonl"])
        self.assertIn("synthetic_seq", log)

        rows = [json.loads(x) for x in
                (self.out / "decisions.jsonl").read_text().splitlines()]
        self.assertTrue(rows)
        for r in rows:
            self.assertEqual(r["sequence"], "synthetic_seq")
            for k in ("run_id", "seed", "sigma_diagnostic",
                      "keep_loop_closures", "interval_multiplier"):
                self.assertIn(k, r)
            self.assertEqual(r["seed"], scenario_seed(r["scenario"]))
        self.assertEqual(
            len({r["run_id"] for r in rows}),
            len({(r["scenario"], r["mode"], r["keep_loop_closures"],
                  r["sigma_diagnostic"]) for r in rows}))

        payload = json.loads((self.out / "challenge1.json").read_text())
        prov = payload["provenance"]
        self.assertEqual(prov["sequence"], "synthetic_seq")
        self.assertEqual(prov["interval_multiplier"]["value"], 5.15)
        self.assertEqual(prov["interval_multiplier"]["label"], "DESIGN")
        self.assertIn("threshold_m", prov["consistency_calibration"])
        for r in payload["results"]:
            self.assertEqual(r["sequence"], "synthetic_seq")
            self.assertIn("n_false_quarantines", r)
        md = (self.out / "challenge1.md").read_text()
        self.assertIn("synthetic_seq", md)
        self.assertNotIn("seq 01", md)
        self.assertNotIn(chr(0x2014), md + log)
        self.assertNotIn(chr(0x2013), md + log)

        before = tree_digest(self.out)
        rc, log = self._main()
        self.assertNotEqual(rc, 0)
        self.assertIn("--overwrite", log)
        self.assertEqual(tree_digest(self.out), before)

        rc, log = self._main("--overwrite")
        self.assertEqual(rc, 0, log)
        # The repo results directory was never touched.
        self.assertEqual(tree_digest(run_challenge1.RESULTS_DIR),
                         self.results_digest)

    def test_short_input_fails_before_writing(self):
        with tempfile.TemporaryDirectory() as d:
            short = Path(d) / "short_seq"
            export_example(synth(9000), short)
            out = Path(d) / "o"
            buf = io.StringIO()
            with redirect_stdout(buf), redirect_stderr(buf):
                with self.assertRaises(ValueError):
                    run_challenge1.main([
                        "--quick", "--organizer-dir", str(short),
                        "--output-dir", str(out)])
            self.assertFalse(out.exists() and any(out.iterdir()))


if __name__ == "__main__":
    unittest.main()
