#!/usr/bin/env python3
"""Tests for acoustic_ranging.py.

Run: python3 test_acoustic.py
All data SYNTHETIC. No em dashes in this file, by team rule.
"""

import os
import sys
import unittest

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from acoustic_ranging import (  # noqa: E402
    CHIRP_DUR_S,
    SR,
    detect_beeps,
    homing_trial,
    make_chirp,
    simulate_two_way_ranging,
)


class TestChirp(unittest.TestCase):
    def test_length(self):
        c = make_chirp()
        self.assertEqual(len(c), int(SR * CHIRP_DUR_S))

    def test_band(self):
        # Peak spectral energy must sit inside the 19 to 21 kHz band.
        c = make_chirp()
        spec = np.abs(np.fft.rfft(c * np.hanning(len(c))))
        freqs = np.fft.rfftfreq(len(c), 1.0 / SR)
        peak = freqs[int(np.argmax(spec))]
        self.assertGreaterEqual(peak, 19000.0)
        self.assertLessEqual(peak, 21000.0)

    def test_below_nyquist(self):
        # Highest chirp frequency must stay under the 24 kHz Nyquist
        # limit of a 48 kHz recording, with margin.
        self.assertLess(21000.0, SR / 2.0)


class TestDetection(unittest.TestCase):
    def test_finds_injected_beep(self):
        rng = np.random.default_rng(0)
        template = make_chirp()
        rec = rng.normal(0.0, 0.05, size=SR)
        at = 10000
        rec[at : at + len(template)] += template * 0.5
        peaks = detect_beeps(rec, template)
        self.assertGreaterEqual(len(peaks), 1)
        best = max(peaks, key=lambda p: p[1])
        self.assertLessEqual(abs(best[0] - at), 3)

    def test_silence_finds_nothing(self):
        rng = np.random.default_rng(1)
        template = make_chirp()
        rec = rng.normal(0.0, 0.01, size=SR)
        peaks = detect_beeps(rec, template)
        # Noise-only: any peaks found must be tiny next to a real beep.
        # A real beep at amplitude 0.5 gives a correlation peak near
        # 0.5 * sum(template^2) ~ 450; noise peaks stay under 20.
        for _, value in peaks:
            self.assertLess(value, 50.0)


class TestTwoWayRanging(unittest.TestCase):
    def test_5m_accuracy(self):
        errs = []
        for seed in range(10):
            r = simulate_two_way_ranging(5.0, snr_db=10.0, seed=seed)
            self.assertTrue(r["detected"])
            errs.append(abs(r["error_m"]))
        self.assertLess(float(np.median(errs)), 0.05)

    def test_offset_cancels(self):
        med = {}
        for offset in (0.10, 0.50):
            errs = []
            for seed in range(10):
                r = simulate_two_way_ranging(
                    5.0, offset_s=offset, snr_db=10.0, seed=seed
                )
                self.assertTrue(r["detected"])
                errs.append(r["error_m"])
            med[offset] = float(np.median(errs))
        self.assertLess(abs(med[0.10] - med[0.50]), 0.05)

    def test_zero_offset_fails_safe(self):
        # Offset 0 overlaps the beeps; the exchange must report no
        # detection rather than invent a range.
        r = simulate_two_way_ranging(5.0, offset_s=0.0, snr_db=10.0, seed=0)
        self.assertFalse(r["detected"])
        self.assertIsNone(r["estimated_m"])

    def test_multipath_survives(self):
        errs = []
        for seed in range(10):
            r = simulate_two_way_ranging(
                5.0, snr_db=10.0, multipath=True, seed=seed
            )
            self.assertTrue(r["detected"])
            errs.append(abs(r["error_m"]))
        self.assertLess(float(np.median(errs)), 0.05)


class TestInputBounds(unittest.TestCase):
    """Regressions from the Nov 13 audio audit. SYNTHETIC inputs."""

    def test_recording_shorter_than_template_finds_nothing(self):
        # SciPy 'valid' correlation swaps the inputs when the recording
        # is shorter than the template and returns a bogus peak.
        template = make_chirp()
        self.assertEqual(detect_beeps(template[:1000].copy(), template), [])

    def test_empty_recording_finds_nothing(self):
        self.assertEqual(detect_beeps(np.zeros(0), make_chirp()), [])

    def test_nonfinite_recording_raises(self):
        # One NaN poisons the whole FFT correlation and silently hides a
        # real beep elsewhere; the caller must be told.
        template = make_chirp()
        rec = np.zeros(SR)
        rec[10000 : 10000 + len(template)] += template
        rec[30000] = np.nan
        with self.assertRaises(ValueError):
            detect_beeps(rec, template)

    def test_chirp_rejects_bad_parameters(self):
        for kwargs in (
            {"dur_s": 0.0},
            {"dur_s": -0.01},
            {"sr": 0},
            {"sr": 16000},  # 21 kHz top above the 8 kHz Nyquist
            {"f0": 21000.0, "f1": 19000.0},
            {"f0": -1.0},
            {"dur_s": float("nan")},
        ):
            with self.subTest(kwargs=kwargs):
                with self.assertRaises(ValueError):
                    make_chirp(**kwargs)

    def test_simulation_rejects_out_of_window_geometry(self):
        for kwargs in (
            {"distance_m": 300.0},
            {"distance_m": -1.0},
            {"distance_m": float("nan")},
            {"distance_m": 5.0, "offset_s": 0.9},
        ):
            with self.subTest(kwargs=kwargs):
                with self.assertRaises(ValueError):
                    simulate_two_way_ranging(**kwargs)

    def test_strong_delayed_reflection_uses_first_arrival(self):
        # A blocked direct path can make the wall echo louder than the
        # direct peer beep. Picking the loudest non-own peak then ranges
        # the echo path (5 ms late, about 0.86 m long after averaging).
        errs = []
        for seed in range(10):
            r = simulate_two_way_ranging(
                5.0, snr_db=20.0, multipath=True, reflection_gain=1.5,
                seed=seed,
            )
            self.assertTrue(r["detected"])
            errs.append(abs(r["error_m"]))
        self.assertLess(float(np.median(errs)), 0.05)


class TestHoming(unittest.TestCase):
    def test_homing_arrives(self):
        results = [homing_trial(seed=s) for s in range(5)]
        n_ok = sum(1 for r in results if r["success"])
        self.assertGreaterEqual(n_ok, 4)
        for r in results:
            if r["success"]:
                self.assertLess(r["path_len_m"], 30.0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
