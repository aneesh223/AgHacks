#!/usr/bin/env python3
"""Tests for echo_ranging.py (single-device echo prototype).

Run from python/push: ../../.venv/bin/python acoustic/test_echo.py
All recordings here are SYNTHETIC: a known chirp, an ideal integer
sample delay per path, Gaussian or pink-ish noise, and a 60 Hz hum.
Model assumptions: one speaker and one mic share a sample clock;
path delays are rounded to whole samples (at 48 kHz that is under
2 mm of one-way range); speed of sound 343 m/s (ASSUMED). Passing
these tests says nothing about accuracy on a phone. No em dashes.
"""

import json
import os
import sys
import tempfile
import unittest
from dataclasses import replace

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from echo_ranging import (  # noqa: E402
    EchoConfig,
    calibrate,
    estimate_range,
    main,
    make_echo_chirp,
    measure_echo_delay,
    simulate_echo_recording,
)

CFG = EchoConfig()
ROUTE = "builtin-speaker>builtin-mic"
BIAS_S = 0.00042  # SYNTHETIC geometry plus processing offset


def _cal(cfg=CFG, route=ROUTE, bias_s=BIAS_S):
    refs = []
    for i, d in enumerate((0.5, 1.0, 2.0, 1.0)):
        rec = simulate_echo_recording(d, cfg, bias_s=bias_s, seed=100 + i)
        refs.append((d, rec))
    return calibrate(refs, cfg, route=route, data_label="SYNTHETIC")


class TestConfig(unittest.TestCase):
    def test_invalid_config_rejected(self):
        bad = (
            {"sr": 0},
            {"sr": 44100},  # 22 kHz top is above 0.95 of Nyquist
            {"f0": 22000.0, "f1": 18000.0},
            {"dur_s": 0.0},
            {"dur_s": 0.2},  # longer than the design ceiling
            {"max_range_m": -1.0},
            {"max_range_m": 0.1},  # inside the blind guard
            {"max_range_m": float("nan")},
            {"guard_s": 0.0},
        )
        for kw in bad:
            with self.subTest(kw=kw):
                with self.assertRaises(ValueError):
                    replace(CFG, **kw).validate()

    def test_chirp_is_short_and_broad(self):
        c = make_echo_chirp(CFG)
        self.assertEqual(len(c), int(CFG.sr * CFG.dur_s))
        self.assertGreaterEqual(CFG.f1 - CFG.f0, 4000.0)
        self.assertLess(CFG.dur_s, 0.05)


class TestMeasure(unittest.TestCase):
    def test_scheduling_delay_cancels(self):
        # Different OS lead delays before the emission must not move
        # the direct-to-echo sample count.
        delays = []
        for lead in (0.01, 0.037, 0.0913):
            rec = simulate_echo_recording(1.0, CFG, lead_s=lead, seed=1)
            r = measure_echo_delay(rec, CFG)
            self.assertEqual(r["status"], "ok", r)
            delays.append(r["delay_samples"])
        self.assertEqual(len(set(delays)), 1)

    def test_missing_reflection(self):
        rec = simulate_echo_recording(1.0, CFG, echo_gain=0.0, seed=2)
        r = measure_echo_delay(rec, CFG)
        self.assertEqual(r["status"], "no_echo")
        self.assertIsNone(r["delay_samples"])

    def test_multi_peak_ambiguity(self):
        rec = simulate_echo_recording(
            1.0, CFG, extra_reflections=((1.8, 0.05),), seed=3
        )
        self.assertEqual(measure_echo_delay(rec, CFG)["status"], "ambiguous")

    def test_weak_second_reflection_is_not_ambiguous(self):
        rec = simulate_echo_recording(
            1.0, CFG, extra_reflections=((1.8, 0.01),), seed=3
        )
        self.assertEqual(measure_echo_delay(rec, CFG)["status"], "ok")

    def test_loud_direct_bleed_alone_is_not_an_echo(self):
        # Direct bleed 40 dB above the noise and no reflector: the
        # chirp's own correlation sidelobes must not pass as an echo.
        rec = simulate_echo_recording(
            1.0, CFG, direct_gain=0.9, echo_gain=0.0, noise_rms=1e-5, seed=4
        )
        self.assertEqual(measure_echo_delay(rec, CFG)["status"], "no_echo")

    def test_weak_echo_under_loud_direct_bleed(self):
        rec = simulate_echo_recording(
            1.0, CFG, direct_gain=0.9, echo_gain=0.009, noise_rms=1e-4, seed=5
        )
        self.assertEqual(measure_echo_delay(rec, CFG)["status"], "ok")

    def test_shorter_than_template(self):
        rec = np.zeros(len(make_echo_chirp(CFG)) - 1)
        self.assertEqual(measure_echo_delay(rec, CFG)["status"], "too_short")

    def test_empty(self):
        self.assertEqual(
            measure_echo_delay(np.zeros(0), CFG)["status"], "too_short"
        )

    def test_silence(self):
        rec = np.zeros(int(0.2 * CFG.sr))
        self.assertEqual(measure_echo_delay(rec, CFG)["status"], "no_direct")

    def test_noise_only(self):
        rng = np.random.default_rng(6)
        rec = rng.normal(0.0, 0.01, int(0.2 * CFG.sr))
        self.assertIn(
            measure_echo_delay(rec, CFG)["status"], ("no_direct", "no_echo")
        )

    def test_nan(self):
        rec = simulate_echo_recording(1.0, CFG, seed=7)
        rec[100] = np.nan
        self.assertEqual(measure_echo_delay(rec, CFG)["status"], "nonfinite")

    def test_clipped(self):
        rec = simulate_echo_recording(1.0, CFG, direct_gain=3.0, seed=8)
        rec = np.clip(rec, -1.0, 1.0)
        self.assertEqual(measure_echo_delay(rec, CFG)["status"], "clipped")

    def test_echo_beyond_range_window(self):
        rec = simulate_echo_recording(4.5, CFG, seed=9)
        self.assertEqual(measure_echo_delay(rec, CFG)["status"], "no_echo")

    def test_recording_ends_inside_window(self):
        rec = simulate_echo_recording(1.0, CFG, seed=10)
        r = measure_echo_delay(rec, CFG)
        cut = rec[: r["direct_index"] + len(make_echo_chirp(CFG)) + 50]
        self.assertEqual(
            measure_echo_delay(cut, CFG)["status"], "window_truncated"
        )

    def test_raw_input_not_mutated(self):
        rec = simulate_echo_recording(1.0, CFG, seed=11)
        before = rec.copy()
        measure_echo_delay(rec, CFG)
        np.testing.assert_array_equal(rec, before)


class TestCalibrationAndRange(unittest.TestCase):
    def test_uncalibrated_returns_null(self):
        rec = simulate_echo_recording(1.0, CFG, seed=12)
        r = estimate_range(rec, CFG.sr, ROUTE, None, CFG)
        self.assertIsNone(r["range_m"])
        self.assertEqual(r["reason"], "uncalibrated")
        self.assertIsNotNone(r["delay_samples"])

    def test_known_offset_and_range(self):
        cal = _cal()
        self.assertTrue(cal["valid"], cal)
        self.assertAlmostEqual(cal["offset_s"], BIAS_S, delta=2.0 / CFG.sr)
        for d in (0.6, 1.5, 2.5):
            rec = simulate_echo_recording(
                d, CFG, bias_s=BIAS_S, lead_s=0.023, seed=13
            )
            r = estimate_range(rec, CFG.sr, ROUTE, cal, CFG,
                               data_label="SYNTHETIC")
            self.assertEqual(r["reason"], None, r)
            self.assertLess(abs(r["range_m"] - d), 0.01)
            self.assertEqual(r["data_label"], "SYNTHETIC")

    def test_sample_rate_change_invalidates(self):
        cal = _cal()
        cfg96 = replace(CFG, sr=96000)
        rec = simulate_echo_recording(1.0, cfg96, bias_s=BIAS_S, seed=14)
        r = estimate_range(rec, 96000, ROUTE, cal, cfg96)
        self.assertIsNone(r["range_m"])
        self.assertEqual(r["reason"], "sample_rate_mismatch")

    def test_route_change_invalidates(self):
        cal = _cal()
        rec = simulate_echo_recording(1.0, CFG, bias_s=BIAS_S, seed=15)
        r = estimate_range(rec, CFG.sr, "bluetooth>builtin-mic", cal, CFG)
        self.assertIsNone(r["range_m"])
        self.assertEqual(r["reason"], "route_mismatch")

    def test_chirp_change_invalidates(self):
        cal = _cal()
        cfg2 = replace(CFG, dur_s=0.004)
        rec = simulate_echo_recording(1.0, cfg2, bias_s=BIAS_S, seed=16)
        r = estimate_range(rec, CFG.sr, ROUTE, cal, cfg2)
        self.assertEqual(r["reason"], "config_mismatch")

    def test_no_echo_with_calibration_is_null(self):
        cal = _cal()
        rec = simulate_echo_recording(1.0, CFG, echo_gain=0.0, seed=17)
        r = estimate_range(rec, CFG.sr, ROUTE, cal, CFG, data_label="SYNTHETIC")
        self.assertIsNone(r["range_m"])
        self.assertEqual(r["reason"], "no_echo")

    def test_synthetic_calibration_never_ranges_a_real_recording(self):
        cal = _cal()
        rec = simulate_echo_recording(1.0, CFG, bias_s=BIAS_S, seed=18)
        r = estimate_range(rec, CFG.sr, ROUTE, cal, CFG)  # UNVALIDATED
        self.assertIsNone(r["range_m"])
        self.assertEqual(r["reason"], "data_label_mismatch")

    def test_chirp_train_events(self):
        # Three chirp events one period apart, as in the emitted probe.
        def train(gains):
            parts = [simulate_echo_recording(
                1.0, CFG, bias_s=BIAS_S, echo_gain=g, lead_s=0.05,
                duration_s=CFG.period_s, seed=30 + k)
                for k, g in enumerate(gains)]
            return np.concatenate(parts)
        cal = _cal()
        r = estimate_range(train((0.05, 0.05, 0.05)), CFG.sr, ROUTE, cal, CFG,
                           data_label="SYNTHETIC")
        self.assertEqual(r["n_events"], 3)
        self.assertLess(abs(r["range_m"] - 1.0), 0.01)
        r = estimate_range(train((0.05, 0.0, 0.0)), CFG.sr, ROUTE, cal, CFG,
                           data_label="SYNTHETIC")
        self.assertIsNone(r["range_m"])
        self.assertEqual(r["reason"], "insufficient_valid_events")

    def test_calibration_needs_two_distinct_distances(self):
        refs = [
            (1.0, simulate_echo_recording(1.0, CFG, seed=s)) for s in range(3)
        ]
        cal = calibrate(refs, CFG, route=ROUTE)
        self.assertFalse(cal["valid"])
        self.assertEqual(cal["reason"], "need_two_distinct_distances")

    def test_calibration_rejects_inconsistent_references(self):
        # Tape says 2.0 m but the reflector sat at 2.5 m.
        refs = [
            (0.5, simulate_echo_recording(0.5, CFG, seed=20)),
            (1.0, simulate_echo_recording(1.0, CFG, seed=21)),
            (2.0, simulate_echo_recording(2.5, CFG, seed=22)),
        ]
        cal = calibrate(refs, CFG, route=ROUTE)
        self.assertFalse(cal["valid"])
        self.assertEqual(cal["reason"], "residual_too_large")

    def test_calibration_rejects_failed_reference(self):
        refs = [
            (0.5, simulate_echo_recording(0.5, CFG, seed=23)),
            (1.0, simulate_echo_recording(1.0, CFG, echo_gain=0.0, seed=24)),
            (2.0, simulate_echo_recording(2.0, CFG, seed=25)),
        ]
        cal = calibrate(refs, CFG, route=ROUTE)
        self.assertFalse(cal["valid"])
        self.assertTrue(cal["reason"].startswith("reference_failed"))

    def test_realistic_noise_seeded(self):
        # Pink-ish noise plus 60 Hz hum plus two weak extra reflections;
        # echo about 6 dB under the per-sample noise RMS before the
        # matched filter. SYNTHETIC.
        cal = _cal()
        errs, fails = [], 0
        for seed in range(10):
            rec = simulate_echo_recording(
                1.2, CFG, bias_s=BIAS_S, echo_gain=0.02, noise_rms=0.04,
                pink=True, hum_rms=0.02,
                extra_reflections=((2.2, 0.004), (2.7, 0.003)), seed=seed,
            )
            r = estimate_range(rec, CFG.sr, ROUTE, cal, CFG,
                               data_label="SYNTHETIC")
            if r["range_m"] is None:
                fails += 1
            else:
                errs.append(abs(r["range_m"] - 1.2))
        self.assertLessEqual(fails, 1)
        self.assertLess(max(errs), 0.02)


def _synth_refs(labels, true_d=None, seed0=200):
    true_d = true_d or labels
    return [(lab, simulate_echo_recording(d, CFG, bias_s=BIAS_S, seed=seed0 + i))
            for i, (lab, d) in enumerate(zip(labels, true_d))]


class TestCalibrationTrust(unittest.TestCase):
    """Malformed tape references and calibration metadata fail closed."""

    def test_bad_tape_distances_never_valid(self):
        bad = (float("nan"), float("inf"), float("-inf"), 0.0, -0.5, True,
               "1.0", None, [1.0])
        for b in bad:
            with self.subTest(bad=b):
                refs = _synth_refs((0.5, 1.0, 2.0))
                refs[1] = (b, refs[1][1])
                try:
                    cal = calibrate(refs, CFG, route=ROUTE,
                                    data_label="SYNTHETIC")
                except ValueError:
                    continue
                self.assertFalse(cal["valid"], cal)
                self.assertIsNone(cal["offset_s"])
                for x in cal["residuals_m"]:
                    self.assertTrue(np.isfinite(x))

    def test_shifted_nonpositive_labels_rejected(self):
        # Labels -0.5, 0, 0.5 on reflectors at 0.5, 1.0, 1.5 m: a constant
        # shift the offset would absorb. Must not become a valid fit.
        refs = _synth_refs((-0.5, 0.0, 0.5), true_d=(0.5, 1.0, 1.5))
        try:
            cal = calibrate(refs, CFG, route=ROUTE, data_label="SYNTHETIC")
        except ValueError:
            return
        self.assertFalse(cal["valid"], cal)
        rec = simulate_echo_recording(1.5, CFG, bias_s=BIAS_S, seed=230)
        r = estimate_range(rec, CFG.sr, ROUTE, cal, CFG, data_label="SYNTHETIC")
        self.assertIsNone(r["range_m"])
        self.assertEqual(r["reason"], "calibration_invalid")

    def test_bad_route_never_valid(self):
        for route in ("", None, 5):
            with self.subTest(route=route):
                try:
                    cal = calibrate(_synth_refs((0.5, 1.0, 2.0)), CFG,
                                    route=route, data_label="SYNTHETIC")
                except ValueError:
                    continue
                self.assertFalse(cal["valid"], cal)

    def _check_invalid(self, cal, reason="calibration_invalid"):
        rec = simulate_echo_recording(1.5, CFG, bias_s=BIAS_S, seed=240)
        before = rec.copy()
        r = estimate_range(rec, CFG.sr, ROUTE, cal, CFG, data_label="SYNTHETIC")
        self.assertIsNone(r["range_m"], r)
        self.assertEqual(r["reason"], reason, r)
        np.testing.assert_array_equal(rec, before)
        json.dumps(r, allow_nan=False)  # every output finite

    def test_non_mapping_calibration(self):
        for cal in ([], [1, 2], "valid", 3, 1.5, True):
            with self.subTest(cal=cal):
                self._check_invalid(cal)

    def test_malformed_fields(self):
        base = _cal()
        self.assertTrue(base["valid"])
        nan, inf = float("nan"), float("inf")
        edits = {
            "offset_none": ("offset_s", None),
            "offset_str": ("offset_s", "0.0004"),
            "offset_list": ("offset_s", [0.0004]),
            "offset_dict": ("offset_s", {"v": 0.0004}),
            "offset_bool": ("offset_s", True),
            "offset_nan": ("offset_s", nan),
            "offset_inf": ("offset_s", inf),
            "offset_shifted": ("offset_s", base["offset_s"] + 0.001),
            "valid_str": ("valid", "true"),
            "valid_int": ("valid", 1),
            "kind": ("kind", "bitecount-echo-probe"),
            "version_2": ("version", 2),
            "version_bool": ("version", True),
            "version_str": ("version", "1"),
            "rate_str": ("sample_rate_hz", "48000"),
            "rate_bool": ("sample_rate_hz", True),
            "rate_nan": ("sample_rate_hz", nan),
            "route_none": ("route", None),
            "route_list": ("route", [ROUTE]),
            "label_none": ("data_label", None),
            "config_none": ("config", None),
            "speed": ("speed_of_sound_mps", 300.0),
            "speed_nan": ("speed_of_sound_mps", nan),
            "refs_none": ("references", None),
            "refs_short": ("references", base["references"][:2]),
            "resid_nan": ("residuals_m", [nan] * len(base["residuals_m"])),
            "resid_big": ("residuals_m", [0.5] * len(base["residuals_m"])),
            "resid_short": ("residuals_m", base["residuals_m"][:1]),
        }
        for name, (key, val) in edits.items():
            with self.subTest(edit=name):
                cal = json.loads(json.dumps(base))
                cal[key] = val
                self._check_invalid(cal)
        for key in ("offset_s", "valid", "sample_rate_hz", "route",
                    "references", "residuals_m", "speed_of_sound_mps"):
            with self.subTest(missing=key):
                cal = json.loads(json.dumps(base))
                del cal[key]
                self._check_invalid(cal)

    def test_malformed_reference_entries(self):
        base = _cal()
        bad = ({"distance_m": float("nan")}, {"distance_m": -1.0},
               {"distance_m": 0.0}, {"distance_m": True},
               {"delay_samples": None}, {"delay_samples": 1.5},
               {"delay_samples": -10}, {"status": "no_echo"})
        for b in bad:
            with self.subTest(bad=b):
                cal = json.loads(json.dumps(base))
                cal["references"][0].update(b)
                self._check_invalid(cal)
        cal = json.loads(json.dumps(base))
        cal["references"][0] = "ref"
        self._check_invalid(cal)

    def test_valid_roundtrip_still_ranges_and_mismatch_reasons_kept(self):
        cal = json.loads(json.dumps(_cal()))
        rec = simulate_echo_recording(1.5, CFG, bias_s=BIAS_S, seed=250)
        r = estimate_range(rec, CFG.sr, ROUTE, cal, CFG, data_label="SYNTHETIC")
        self.assertIsNone(r["reason"], r)
        self.assertLess(abs(r["range_m"] - 1.5), 0.01)
        r = estimate_range(rec, CFG.sr, "bluetooth>builtin-mic", cal, CFG,
                           data_label="SYNTHETIC")
        self.assertEqual(r["reason"], "route_mismatch")
        r = estimate_range(rec, CFG.sr, ROUTE, cal, CFG)
        self.assertEqual(r["reason"], "data_label_mismatch")
        rec = simulate_echo_recording(1.5, CFG, echo_gain=0.0, seed=251)
        r = estimate_range(rec, CFG.sr, ROUTE, cal, CFG, data_label="SYNTHETIC")
        self.assertIsNone(r["range_m"])
        self.assertEqual(r["reason"], "no_echo")


class TestCliTrust(unittest.TestCase):
    def _refs(self, tmp, dists=("0.5", "1.0", "2.0")):
        out = []
        for i, d in enumerate(("0.5", "1.0", "2.0")):
            p = os.path.join(tmp, f"ref_{i}.wav")
            main(["synth", "--distance", d, "--out", p, "--seed", str(i)])
            out += ["--ref", f"{p}:{dists[i]}"]
        return out

    def test_calibrate_bad_distance_exits_1(self):
        for bad in ("nan", "inf", "-inf", "0", "-0.5", "abc", "true", ""):
            with self.subTest(bad=bad), tempfile.TemporaryDirectory() as tmp:
                cal = os.path.join(tmp, "cal.json")
                rc = main(["calibrate", "--route", ROUTE, "--out", cal]
                          + self._refs(tmp, ("0.5", bad, "2.0")))
                self.assertEqual(rc, 1)
                if os.path.exists(cal):
                    with open(cal) as f:
                        meta = json.load(f)
                    self.assertFalse(meta["valid"])
                    self.assertIsNone(meta["offset_s"])

    def test_calibrate_ref_without_distance_exits_1(self):
        with tempfile.TemporaryDirectory() as tmp:
            refs = self._refs(tmp)
            refs[1] = refs[1].rsplit(":", 1)[0].replace(":", "")
            rc = main(["calibrate", "--route", ROUTE, "--out",
                       os.path.join(tmp, "cal.json")] + refs)
            self.assertEqual(rc, 1)

    def test_analyze_malformed_calibration_files(self):
        bodies = ("[]", '"x"', "3", "{not json", '{"valid": true}',
                  None)  # None: a valid file with offset_s NaN
        with tempfile.TemporaryDirectory() as tmp:
            cal = os.path.join(tmp, "cal.json")
            self.assertEqual(main(["calibrate", "--route", ROUTE, "--out", cal]
                                  + self._refs(tmp)), 0)
            with open(cal) as f:
                good = json.load(f)
            test = os.path.join(tmp, "test.wav")
            main(["synth", "--distance", "1.5", "--out", test, "--seed", "9"])
            for body in bodies:
                with self.subTest(body=body):
                    bad = os.path.join(tmp, "bad.json")
                    with open(bad, "w") as f:
                        if body is None:
                            json.dump(dict(good, offset_s=float("nan")), f)
                        else:
                            f.write(body)
                    out = os.path.join(tmp, "res.json")
                    rc = main(["analyze", "--wav", test, "--route", ROUTE,
                               "--calibration", bad, "--json-out", out])
                    self.assertEqual(rc, 0)
                    with open(out) as f:
                        res = json.loads(f.read(), parse_constant=self.fail)
                    self.assertIsNone(res["range_m"])
                    self.assertEqual(res["reason"], "calibration_invalid")
                    self.assertEqual(res["data_label"], "SYNTHETIC")


class TestDocs(unittest.TestCase):
    DOC = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..",
                       "..", "docs", "AUDIO-CALIBRATION.md")

    def test_every_route_argument_is_quoted(self):
        with open(self.DOC) as f:
            text = f.read()
        n = 0
        for line in text.splitlines():
            for part in line.split("--route ")[1:]:
                n += 1
                self.assertIn(part[:1], ("'", '"'), line)
        self.assertGreater(n, 0)

    def test_no_em_or_en_dashes(self):
        here = os.path.dirname(os.path.abspath(__file__))
        for p in (self.DOC, os.path.join(here, "echo_ranging.py"), __file__):
            with open(p, encoding="utf-8") as f:
                text = f.read()
            for ch in (chr(0x2014), chr(0x2013)):
                self.assertFalse(ch in text, p)


class TestCli(unittest.TestCase):
    def test_emit_synth_calibrate_analyze(self):
        with tempfile.TemporaryDirectory() as tmp:
            probe = os.path.join(tmp, "probe.wav")
            self.assertEqual(main(["emit", "--out", probe]), 0)
            with open(probe[:-4] + ".json") as f:
                meta = json.load(f)
            self.assertEqual(meta["sample_rate_hz"], CFG.sr)
            self.assertFalse(meta["played"])
            refs = []
            for d in (0.5, 1.0, 2.0):
                p = os.path.join(tmp, f"ref_{d}.wav")
                self.assertEqual(
                    main(["synth", "--distance", str(d), "--out", p,
                          "--seed", str(int(d * 10))]), 0)
                refs += ["--ref", f"{p}:{d}"]
            cal = os.path.join(tmp, "cal.json")
            self.assertEqual(
                main(["calibrate", "--route", ROUTE, "--out", cal] + refs), 0
            )
            test = os.path.join(tmp, "test.wav")
            main(["synth", "--distance", "1.5", "--out", test, "--seed", "99"])
            out = os.path.join(tmp, "result.json")
            self.assertEqual(
                main(["analyze", "--wav", test, "--route", ROUTE,
                      "--calibration", cal, "--json-out", out]), 0)
            with open(out) as f:
                res = json.load(f)
            self.assertEqual(res["data_label"], "SYNTHETIC")
            self.assertLess(abs(res["range_m"] - 1.5), 0.01)

    def test_no_audio_device_modules_imported(self):
        import echo_ranging

        src = open(echo_ranging.__file__).read()
        for mod in ("sounddevice", "pyaudio", "simpleaudio", "afplay"):
            self.assertNotIn(mod, src)


if __name__ == "__main__":
    unittest.main(verbosity=2)
