"""Claim-boundary tests for the Challenge 1 driver.

Data labels must come from explicit conversion metadata, never from
the driver's assumptions about CitrusFarm, and every rendering of a
sequence 01 input must keep the retrospective-diagnostic caveat for
the 5.15 interval factor, whatever the display name.
"""

from __future__ import annotations

import io
import json
import re
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

import run_challenge1  # noqa: E402
from pocketnav.datasets import (  # noqa: E402
    SynthesisConfig,
    synthesize_sensors,
    synthetic_trajectory,
)
from pocketnav.organizer import export_example  # noqa: E402

MEASURED = re.compile(r"\bMEASURED\b")
CAVEAT = "RETROSPECTIVE DIAGNOSTIC"

SEQ01_SUMMARY = {
    "sequence": "citrusfarm_01_13B_Jackal",
    "seed": 7,
    "labels": {
        "ground_truth": "MEASURED (CitrusFarm gt.csv, RTK-derived)",
        "vio_increments": "MEASURED (Jackal wheel odometry, one fixed yaw "
                          "rotation into GT frame)",
        "gps_noise": "SYNTHETIC (sigma 1.0 m horiz, 2.0 m vert, seed 7, "
                     "KITTI model)",
        "loop_closures": "SYNTHETIC (GT every 20 s, sigma 0.15 m, seed 7, "
                         "KITTI model)",
        "lidar_confidence": "SYNTHETIC (mean 0.85, sigma 0.05, seed 7, "
                            "KITTI model)",
    },
}


def _export(directory: Path, summary=None, raw_summary: str | None = None):
    times, pos = synthetic_trajectory(n_steps=13000)
    export_example(
        synthesize_sensors(times, pos, SynthesisConfig(), sequence="s"),
        directory,
    )
    if summary is not None:
        raw_summary = json.dumps(summary)
    if raw_summary is not None:
        (directory / "conversion_summary.json").write_text(raw_summary)


def _run(data: Path, out: Path, *extra):
    buf = io.StringIO()
    with redirect_stdout(buf), redirect_stderr(buf):
        rc = run_challenge1.main([
            "--quick", "--organizer-dir", str(data),
            "--output-dir", str(out), *extra,
        ])
    md = (out / "challenge1.md").read_text()
    prov = json.loads((out / "challenge1.json").read_text())["provenance"]
    return rc, buf.getvalue(), md, prov


class _Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.root = Path(cls.tmp.name)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def assert_no_dashes(self, *texts):
        for t in texts:
            self.assertNotIn(chr(0x2014), t)
            self.assertNotIn(chr(0x2013), t)


class TestUnknownInputLabels(_Base):
    """Synthetic or unknown-lineage CSVs are never labeled MEASURED,
    and their loop closures are not described as CitrusFarm GT
    checkpoints."""

    def _check_unverified(self, log, md, prov):
        prov_s = json.dumps(prov)
        for text in (log, md, prov_s):
            self.assertIsNone(MEASURED.search(text), text[:400])
            self.assertNotIn("CitrusFarm RTK", text)
            self.assertNotIn("SYNTHETIC GT every 20 s", text)
            self.assertIn("UNVERIFIED", text)
        self.assertNotIn("SYNTHETIC loop closures (GT every 20 s", md)
        for key in ("ground_truth", "odometry", "gps_noise",
                    "lidar_confidence", "loop_closures"):
            self.assertIn("UNVERIFIED", prov[key], key)
        self.assert_no_dashes(log, md)

    def test_synthetic_input_is_unverified_and_lineage_unknown(self):
        data = self.root / "synthetic_seq"
        _export(data)
        rc, log, md, prov = _run(data, self.root / "o1")
        self.assertEqual(rc, 0, log)
        self._check_unverified(log, md, prov)
        im = prov["interval_multiplier"]
        # Unknown lineage: neither "retrospective" nor "independent".
        self.assertIsNone(im["retrospective_diagnostic"])
        self.assertNotIn(CAVEAT, md)
        self.assertIn("lineage unknown", md)
        self.assertIn("lineage unknown", log)
        self.assertIsNone(prov["source_sequence"])

    def test_synthetic_csvs_in_citrusfarm_dir_keep_caveat_not_labels(self):
        # Directory alias says sequence 01, but there is no conversion
        # metadata: the caveat applies, the MEASURED labels do not.
        data = self.root / "citrusfarm" / "organizer_csv"
        _export(data)
        rc, log, md, prov = _run(data, self.root / "o2")
        self.assertEqual(rc, 0, log)
        self._check_unverified(log, md, prov)
        self.assertTrue(prov["interval_multiplier"]["retrospective_diagnostic"])
        self.assertIn(CAVEAT, md)
        self.assertIn(CAVEAT, log)


class TestSequence01Caveat(_Base):
    def _check_caveat(self, log, md, prov):
        self.assertTrue(prov["interval_multiplier"]["retrospective_diagnostic"])
        self.assertIn(CAVEAT, md)
        self.assertIn(CAVEAT, log)
        self.assert_no_dashes(log, md)

    def test_full_alias_sequence_name_keeps_caveat(self):
        data = self.root / "plain_dir"
        _export(data)
        rc, log, md, prov = _run(
            data, self.root / "o3", "--sequence", "citrusfarm_01_13B_Jackal")
        self.assertEqual(rc, 0, log)
        self._check_caveat(log, md, prov)

    def test_metadata_seq01_with_display_alias_keeps_caveat(self):
        data = self.root / "organizer_csv_legacy_01"
        _export(data, SEQ01_SUMMARY)
        rc, log, md, prov = _run(
            data, self.root / "o4", "--sequence", "demo_display")
        self.assertEqual(rc, 0, log)
        self._check_caveat(log, md, prov)
        # Display identity stays separate from source lineage.
        self.assertEqual(prov["sequence"], "demo_display")
        self.assertEqual(prov["source_sequence"], "citrusfarm_01_13B_Jackal")
        rows = (self.root / "o4" / "decisions.jsonl").read_text().splitlines()
        self.assertEqual(json.loads(rows[0])["sequence"], "demo_display")
        # Labels come from the conversion metadata.
        self.assertIn("MEASURED (CitrusFarm gt.csv, RTK-derived)",
                      prov["ground_truth"])
        self.assertIn("MEASURED (Jackal wheel odometry", prov["odometry"])
        self.assertIn("SYNTHETIC (GT every 20 s", prov["loop_closures"])
        self.assertIn("MEASURED (CitrusFarm gt.csv, RTK-derived)", log)
        self.assertIn("MEASURED (CitrusFarm gt.csv, RTK-derived)", md)

    def test_metadata_other_sequence_is_not_independent_validation(self):
        data = self.root / "organizer_csv_03"
        summ = dict(SEQ01_SUMMARY, sequence="citrusfarm_03_13B_Jackal")
        _export(data, summ)
        rc, log, md, prov = _run(data, self.root / "o5")
        self.assertEqual(rc, 0, log)
        im = prov["interval_multiplier"]
        self.assertIs(im["retrospective_diagnostic"], False)
        self.assertIn("not validated", im["status"])
        self.assertIn("not validated", md)
        self.assertNotIn(CAVEAT, md)


class TestMalformedMetadata(_Base):
    def _expect_fail(self, name, raw):
        data = self.root / name
        _export(data, raw_summary=raw)
        out = self.root / ("out_" + name)
        buf = io.StringIO()
        with redirect_stdout(buf), redirect_stderr(buf):
            with self.assertRaisesRegex(ValueError, "conversion_summary"):
                run_challenge1.main([
                    "--quick", "--organizer-dir", str(data),
                    "--output-dir", str(out)])
        self.assertFalse(out.exists())

    def test_invalid_json_fails_before_writing(self):
        self._expect_fail("bad_json", "{not json")

    def test_missing_sequence_fails_before_writing(self):
        self._expect_fail("no_seq", json.dumps({"labels": {}}))

    def test_non_string_label_fails_before_writing(self):
        self._expect_fail("bad_label", json.dumps(
            {"sequence": "x", "labels": {"ground_truth": 1}}))


if __name__ == "__main__":
    unittest.main()
