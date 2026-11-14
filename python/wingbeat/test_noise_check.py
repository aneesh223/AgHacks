#!/usr/bin/env python3
"""Tests for noise_check.py. All signals SYNTHETIC; no dataset needed.

Run from the repo root:
  (cd python/wingbeat && ../../.venv/bin/python test_noise_check.py)
The one model test runs only if out/seed_0.pt..seed_2.pt exist and
asserts output shape and threshold logic, never a confidence value.
No em dashes in this file, by team rule.
"""

import csv
import math
import os
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from noise_check import (  # noqa: E402
    PROBE_SR,
    bandpass,
    check_splits,
    input_check,
    make_control,
    names_species,
)


def _dbfs(y):
    return 20 * math.log10(float(np.sqrt(np.mean(y ** 2))))


class TestControls(unittest.TestCase):
    def test_seeded_and_levelled(self):
        for kind in ("white", "pink", "hum", "mixed"):
            with self.subTest(kind=kind):
                a = make_control(kind, level_dbfs=-30.0, seed=3)
                b = make_control(kind, level_dbfs=-30.0, seed=3)
                np.testing.assert_array_equal(a, b)
                self.assertAlmostEqual(_dbfs(a), -30.0, delta=0.5)

    def test_special_controls(self):
        self.assertEqual(make_control("empty").size, 0)
        self.assertTrue(np.isnan(make_control("nan")).any())
        self.assertFalse(np.any(make_control("silence")))
        self.assertLessEqual(np.max(np.abs(make_control("clipped"))), 1.0)


class TestInputCheck(unittest.TestCase):
    def test_reasons(self):
        self.assertIn("empty", input_check(make_control("empty"), PROBE_SR))
        self.assertIn("nonfinite", input_check(make_control("nan"), PROBE_SR))
        self.assertIn("clipped", input_check(make_control("clipped"), PROBE_SR))
        self.assertIn("low_energy",
                      input_check(make_control("silence"), PROBE_SR))
        self.assertIn("low_energy", input_check(
            make_control("tone", level_dbfs=-100.0), PROBE_SR))
        self.assertIn("too_short", input_check(
            make_control("tone", dur_s=1.0), PROBE_SR))
        self.assertEqual(input_check(
            make_control("tone", level_dbfs=-20.0), PROBE_SR), [])


class TestBandpass(unittest.TestCase):
    def test_benchmark_filter_keeps_raw_and_length(self):
        raw = make_control("mixed", level_dbfs=-20.0, seed=1)
        keep = raw.copy()
        out = bandpass(raw, PROBE_SR)
        np.testing.assert_array_equal(raw, keep)
        self.assertEqual(out.shape, raw.shape)
        self.assertIsNot(out, raw)

    def test_band_effect(self):
        t = np.arange(4 * PROBE_SR) / PROBE_SR
        hum = np.sin(2 * np.pi * 60 * t)
        tone = np.sin(2 * np.pi * 480 * t)
        self.assertLess(_dbfs(bandpass(hum, PROBE_SR)) - _dbfs(hum), -20.0)
        self.assertGreater(_dbfs(bandpass(tone, PROBE_SR)) - _dbfs(tone), -1.0)

    def test_not_applicable_on_invalid(self):
        self.assertIsNone(bandpass(make_control("empty"), PROBE_SR))
        self.assertIsNone(bandpass(make_control("nan"), PROBE_SR))


class TestThresholdMirror(unittest.TestCase):
    def test_mirrors_sidecar_comparison(self):
        # sidecar.py nulls the species only when conf < 0.50, so a NaN
        # confidence would still name a species. The mirror must agree
        # with that exact comparison so the probe surfaces it.
        self.assertFalse(names_species(0.49))
        self.assertTrue(names_species(0.50))
        self.assertTrue(names_species(float("nan")))


class TestSplits(unittest.TestCase):
    def _write(self, d, split, rows):
        with open(Path(d) / f"{split}_manifest.csv", "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=["clip_id", "file", "group",
                                              "start_sec", "species", "label"])
            w.writeheader()
            for clip, file, group in rows:
                w.writerow({"clip_id": clip, "file": file, "group": group,
                            "start_sec": 0, "species": "x", "label": 0})

    def test_clean_and_leaky(self):
        with tempfile.TemporaryDirectory() as d:
            self._write(d, "train", [("a_w0.npy", "a", "devA_day1"),
                                     ("a_w1.npy", "a", "devA_day1")])
            self._write(d, "val", [("b_w0.npy", "b", "devB_day1")])
            self._write(d, "test", [("c_w0.npy", "c", "devA_day2")])
            r = check_splits(d)
            self.assertEqual(r["errors"], [])
            self.assertEqual(len(r["test_groups_sha256"]), 64)
            self._write(d, "test", [("c_w0.npy", "c", "devA_day1")])
            self.assertTrue(any("group" in e for e in check_splits(d)["errors"]))
            self._write(d, "test", [("a_w5.npy", "a", "devC_day3")])
            self.assertTrue(any("file" in e for e in check_splits(d)["errors"]))


@unittest.skipUnless(all((HERE / "out" / f"seed_{s}.pt").exists()
                         for s in (0, 1, 2)), "ensemble checkpoints absent")
class TestModelSmoke(unittest.TestCase):
    def test_probe_rows(self):
        from noise_check import load_models, run_probe

        models, classes = load_models(HERE / "out")
        rows = run_probe(models, classes, seeds=[0],
                         conditions=[("silence", None), ("tone480", -6.0)])
        self.assertEqual(len(rows), 4)  # 2 conditions x raw, bandpassed
        for r in rows:
            self.assertIn(r["variant"], ("raw", "bandpassed"))
            if r["confidence"] is not None and not math.isnan(r["confidence"]):
                self.assertEqual(r["names_species"], r["confidence"] >= 0.5)


if __name__ == "__main__":
    unittest.main(verbosity=2)
