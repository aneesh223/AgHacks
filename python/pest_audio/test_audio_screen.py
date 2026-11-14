"""Unit checks for audio_screen.py (insect acoustic presence screen).

All fixtures here are SYNTHETIC (generated tones, noise, fake manifest
rows). None of these checks is a real-data evaluation.

Run from the repo root:
  (cd python/pest_audio && ../../.venv/bin/python -m unittest test_audio_screen -v)
"""

import contextlib
import hashlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np
import soundfile as sf
import torch

import audio_screen as A

COMMIT = "a" * 40


def make_row(fold, src, take, category, data=None):
    target = A.CATEGORY_TARGETS[category]
    fn = f"{fold}-{src}-{take}-{target}.wav"
    data = data if data is not None else fn.encode()
    return {
        "filename": fn,
        "url": f"https://raw.githubusercontent.com/karolpiczak/ESC-50/{COMMIT}/audio/{fn}",
        "sha256": hashlib.sha256(data).hexdigest(),
        "git_blob_sha1": A.git_blob_sha1(data),
        "bytes": len(data),
        "src_file": str(src),
        "take": take,
        "target": target,
        "category": category,
        "fold": fold,
        "label": 1 if category in A.POSITIVE_CATEGORIES else 0,
        "attribution_key": f"{fold}-{src}-{take}.ogg",
        "attribution": "clip derived from x.wav by someone [CC0]",
    }


def fixture_rows():
    rows = []
    for fold in range(1, 6):
        rows.append(make_row(fold, 1000 + fold, "A", "insects"))
        rows.append(make_row(fold, 2000 + fold, "A", "crickets"))
        rows.append(make_row(fold, 3000 + fold, "A", "rain"))
        rows.append(make_row(fold, 3000 + fold, "B", "rain"))
        rows.append(make_row(fold, 4000 + fold, "A", "engine"))
    return rows


def tone(sr=44100, sec=5.0, f=3000.0, amp=0.3, seed=0):
    t = np.arange(int(sr * sec)) / sr
    rng = np.random.default_rng(seed)
    return (amp * np.sin(2 * np.pi * f * t) + 0.01 * rng.standard_normal(t.size)).astype(np.float32)


class ManifestChecks(unittest.TestCase):
    def test_valid_rows_and_official_fold_split(self):
        rows = fixture_rows()
        summary = A.validate_manifest(rows)
        self.assertEqual(summary["n_clips"], 25)
        split = A.split_rows(rows)
        self.assertEqual({r["fold"] for r in split["train"]}, {1, 2, 3})
        self.assertEqual({r["fold"] for r in split["val"]}, {4})
        self.assertEqual({r["fold"] for r in split["test"]}, {5})
        self.assertEqual(len(split["train"]) + len(split["val"]) + len(split["test"]), 25)

    def test_source_leak_across_folds_rejected(self):
        rows = fixture_rows()
        leak = make_row(5, 1001, "B", "insects")  # src 1001 already in fold 1
        with self.assertRaisesRegex(ValueError, "src_file"):
            A.validate_manifest(rows + [leak])

    def test_bad_rows_rejected(self):
        cases = []
        r = fixture_rows(); r[0]["filename"] = "../" + r[0]["filename"]; cases.append(r)
        r = fixture_rows(); r[0]["label"] = 0; cases.append(r)
        r = fixture_rows(); r[0]["fold"] = 6; cases.append(r)
        r = fixture_rows(); r.append(dict(r[0])); cases.append(r)
        r = fixture_rows(); r[0]["category"] = "dog"; cases.append(r)
        r = fixture_rows(); r[0]["attribution_key"] = r[0]["filename"]; cases.append(r)
        r = fixture_rows(); r[0]["sha256"] = "z" * 64; cases.append(r)
        # fold 5 loses all positive support
        r = [x for x in fixture_rows() if not (x["fold"] == 5 and x["label"] == 1)]; cases.append(r)
        for i, rows in enumerate(cases):
            with self.subTest(case=i), self.assertRaises(ValueError):
                A.validate_manifest(rows)

    def test_file_checks_detect_sha_mismatch(self):
        with tempfile.TemporaryDirectory() as td:
            audio = Path(td) / "audio"
            audio.mkdir()
            rows = fixture_rows()
            for r in rows:
                (audio / r["filename"]).write_bytes(r["filename"].encode())
            A.validate_manifest(rows, check_files=True, data_dir=Path(td))
            (audio / rows[3]["filename"]).write_bytes(b"tampered")
            with self.assertRaisesRegex(ValueError, "sha256|bytes"):
                A.validate_manifest(rows, check_files=True, data_dir=Path(td))

    def test_license_attribution_parse(self):
        text = (
            "## Licensing/attribution details for individual clips:\n\n"
            "101 - Dog:\n"
            "- [1-100032-A.ogg]: clip derived from rose_bark.wav (http://x/100032/) by nfrae [CC0]\n"
            "- [1-110389-A.ogg]: clip derived from a.wav (http://x/110389/) by s [CC-BY]\n"
        )
        att = A.parse_license_attributions(text)
        self.assertEqual(att["1-110389-A.ogg"]["license"], "CC-BY")
        self.assertIn("nfrae", att["1-100032-A.ogg"]["text"])
        self.assertEqual(A.attribution_key("1-100032-A-0.wav"), "1-100032-A.ogg")


class WaveformAndFeatureChecks(unittest.TestCase):
    def test_invalid_waveforms_are_uncertain(self):
        sr = 44100
        bad = {
            "empty": np.zeros(0, np.float32),
            "nonfinite": np.where(np.arange(sr * 5) == 7, np.nan, tone()).astype(np.float32),
            "silent": np.zeros(sr * 5, np.float32),
            "clipped": np.clip(tone(amp=5.0), -1, 1),
            "too_short": tone(sec=0.5),
            "too_long": tone(sec=31.0),
        }
        for name, y in bad.items():
            with self.subTest(name=name):
                v = A.validate_waveform(y, sr)
                self.assertFalse(v["ok"], name)
        self.assertTrue(A.validate_waveform(tone(), sr)["ok"])
        self.assertFalse(A.validate_waveform(tone(sr=8000), 8000)["ok"])

    def test_features_deterministic_shape_range_and_center_crop(self):
        y = tone()
        f1 = A.waveform_features(y, 44100)
        f2 = A.waveform_features(y.copy(), 44100)
        self.assertEqual(f1.shape, (A.N_MELS, A.N_FRAMES))
        self.assertEqual(f1.dtype, np.float32)
        self.assertTrue(np.array_equal(f1, f2))
        self.assertGreaterEqual(float(f1.min()), 0.0)
        self.assertLessEqual(float(f1.max()), 1.0)
        # longer input: exactly one deterministic center 5 s segment
        long = np.concatenate([np.zeros(16000 * 2, np.float32), tone(sr=16000, seed=1),
                               np.zeros(16000 * 2, np.float32)])
        seg = A.prepare_waveform(long, 16000)
        self.assertEqual(seg.size, A.TARGET_SAMPLES)
        self.assertTrue(np.array_equal(seg, tone(sr=16000, seed=1)))
        self.assertEqual(A.prepare_waveform(tone(sr=16000, sec=3.0), 16000).size, A.TARGET_SAMPLES)

    def test_feature_code_sha256_covers_prepared_segment_validation(self):
        base = A.feature_code_sha256()

        def prepared_features(y, sr):  # changed gate source must change cache provenance
            return None, "changed"

        def features_for_rows(data_dir, rows):  # changed row validation source too
            return None

        for name, repl in (("prepared_features", prepared_features), ("features_for_rows", features_for_rows)):
            with mock.patch.object(A, name, repl):
                self.assertNotEqual(A.feature_code_sha256(), base, name)
        self.assertEqual(A.feature_code_sha256(), base)

    def test_feature_cache_rejects_mismatched_provenance(self):
        with tempfile.TemporaryDirectory() as td:
            rows = fixture_rows()[:2]
            X = np.zeros((2, A.N_MELS, A.N_FRAMES), np.float32)
            flags = np.zeros(2, np.float64)
            path = A.write_feature_cache(Path(td), rows, X, flags)
            got = A.load_feature_cache(Path(td), rows)
            self.assertIsNotNone(got)
            self.assertTrue(np.array_equal(got[0], X))
            changed = [dict(r) for r in rows]
            changed[0]["sha256"] = "b" * 64
            self.assertIsNone(A.load_feature_cache(Path(td), changed))
            # tampered cache file with the right name is not trusted
            np.savez(path, X=X + 2.0, clipped_fraction=flags, filenames=np.array(["x", "y"]),
                     provenance=np.array("{}"))
            self.assertIsNone(A.load_feature_cache(Path(td), rows))


class ModelAndPolicyChecks(unittest.TestCase):
    def test_wingbeat_architecture_import_is_isolated(self):
        before = list(sys.path)
        had_features = "features" in sys.modules
        cls = A.load_wingbeat_cnn_class()
        self.assertEqual(sys.path, before)
        self.assertEqual("features" in sys.modules, had_features)
        model = cls(2)
        convs = [m for m in model.modules() if isinstance(m, torch.nn.Conv2d)]
        self.assertEqual(len(convs), 3)
        self.assertEqual(model.head.out_features, 2)
        out = model(torch.zeros(2, 1, A.N_MELS, A.N_FRAMES))
        self.assertEqual(tuple(out.shape), (2, 2))

    def test_threshold_policy(self):
        scores = np.array([0.95, 0.9, 0.85, 0.8, 0.6, 0.3, 0.2, 0.05])
        labels = np.array([1, 1, 1, 0, 1, 0, 0, 0])
        t = A.choose_threshold(scores, labels)
        self.assertAlmostEqual(t["threshold"], 0.85)
        self.assertIsNone(A.choose_threshold(scores, 1 - labels)["threshold"])
        self.assertEqual(A.decide(0.9, 0.85), "insect_sound_present")
        self.assertEqual(A.decide(0.5, 0.85), "uncertain")
        self.assertEqual(A.decide(0.05, 0.85), "background")
        self.assertEqual(A.decide(0.99, None), "uncertain")
        self.assertEqual(A.decide(0.01, None), "uncertain")

    def test_model_loading_rejects_invalid_and_infer_is_honest(self):
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            rng = np.random.default_rng(0)
            lr = {"scaler_mean": rng.standard_normal(2 * A.N_MELS).tolist(),
                  "scaler_scale": (1 + rng.random(2 * A.N_MELS)).tolist(),
                  "coef": rng.standard_normal(2 * A.N_MELS).tolist(), "intercept": 0.1}
            A.write_logistic_json(d / "logistic.json", **lr)
            A.write_inference_card(d, "logistic", "logistic.json", 0.8)
            model = A.load_model(d)
            wav = d / "ok.wav"
            sf.write(wav, tone(), 44100)
            out = A.infer_file(model, wav)
            self.assertIsInstance(out["score"], float)
            self.assertIn(out["status"], {"insect_sound_present", "background", "uncertain"})
            self.assertNotIn("species", out["status"])
            silent = d / "silent.wav"
            sf.write(silent, np.zeros(44100 * 5, np.float32), 44100)
            self.assertEqual(A.infer_file(model, silent)["status"], "uncertain")
            self.assertIsNone(A.infer_file(model, silent)["score"])
            (d / "empty.wav").write_bytes(b"")
            self.assertEqual(A.infer_file(model, d / "empty.wav")["status"], "uncertain")

            # nonfinite coefficient and wrong shape are rejected (card hash refreshed)
            bad = dict(lr, coef=lr["coef"][:-1])
            A.write_logistic_json(d / "logistic.json", **bad)
            A.write_inference_card(d, "logistic", "logistic.json", 0.8)
            with self.assertRaises(ValueError):
                A.load_model(d)
            bad = dict(lr); bad["intercept"] = float("nan")
            A.write_logistic_json(d / "logistic.json", **bad)
            A.write_inference_card(d, "logistic", "logistic.json", 0.8)
            with self.assertRaises(ValueError):
                A.load_model(d)
            # file swapped after the card was written: hash mismatch
            A.write_logistic_json(d / "logistic.json", **lr)
            A.write_inference_card(d, "logistic", "logistic.json", 0.8)
            A.write_logistic_json(d / "logistic.json", **dict(lr, intercept=0.2))
            with self.assertRaisesRegex(ValueError, "sha256"):
                A.load_model(d)

            # CNN: good state dict loads; pickled object and wrong keys rejected
            cls = A.load_wingbeat_cnn_class()
            torch.save(cls(2).state_dict(), d / "cnn.pt")
            A.write_inference_card(d, "cnn", "cnn.pt", None)
            self.assertEqual(A.load_model(d)["type"], "cnn")
            self.assertEqual(A.infer_file(A.load_model(d), wav)["status"], "uncertain")
            torch.save({"net": torch.nn.Linear(2, 2)}, d / "cnn.pt")  # pickled module object
            A.write_inference_card(d, "cnn", "cnn.pt", None)
            with self.assertRaises(ValueError):
                A.load_model(d)
            sd = cls(2).state_dict(); sd.pop("head.bias")
            torch.save(sd, d / "cnn.pt")
            A.write_inference_card(d, "cnn", "cnn.pt", None)
            with self.assertRaises(ValueError):
                A.load_model(d)

    def test_logistic_json_matches_sklearn_and_no_overwrite(self):
        from sklearn.linear_model import LogisticRegression
        from sklearn.preprocessing import StandardScaler
        rng = np.random.default_rng(1)
        X = rng.standard_normal((60, 2 * A.N_MELS))
        y = (X[:, 0] + 0.3 * rng.standard_normal(60) > 0).astype(int)
        sc = StandardScaler().fit(X)
        clf = LogisticRegression(C=1.0, class_weight="balanced", random_state=0,
                                 max_iter=2000).fit(sc.transform(X), y)
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "lr.json"
            A.write_logistic_json(p, sc.mean_.tolist(), sc.scale_.tolist(),
                                  clf.coef_[0].tolist(), float(clf.intercept_[0]))
            lr = A.read_logistic_json(p)
            ours = A.logistic_scores(lr, X)
            self.assertTrue(np.allclose(ours, clf.predict_proba(sc.transform(X))[:, 1], atol=1e-9))
            existing = Path(td) / "out"
            existing.mkdir()
            with self.assertRaises(FileExistsError):
                A.create_new_out_dir(existing)


class QualityGuardChecks(unittest.TestCase):
    """Operational numbers must follow the same raw clipping guard as infer_file."""

    def test_guarded_decision_abstains_on_quality_reason(self):
        self.assertEqual(A.guarded_decision(0.99, 0.8, "clipped"), ("uncertain", "clipped"))
        self.assertEqual(A.guarded_decision(0.01, 0.8, "clipped"), ("uncertain", "clipped"))
        self.assertEqual(A.guarded_decision(0.99, 0.8), ("insect_sound_present", None))
        self.assertEqual(A.guarded_decision(0.05, 0.8), ("background", None))
        self.assertEqual(A.guarded_decision(0.5, 0.8), ("uncertain", "score between cutoffs"))
        self.assertEqual(A.guarded_decision(0.99, None), ("uncertain", "no validated threshold"))
        self.assertEqual(A.clip_quality_reason(A.CLIP_FRACTION_MAX), None)
        self.assertEqual(A.clip_quality_reason(A.CLIP_FRACTION_MAX * 2), "clipped")

    def test_cached_clip_fraction_rule_matches_infer_guard(self):
        sr = 44100
        clipped = np.clip(tone(amp=5.0), -1, 1)
        for y, want in ((clipped, "clipped"), (tone(), None)):
            v_train = A.validate_waveform(y, sr, allow_clipped=True)
            self.assertTrue(v_train["ok"])
            self.assertEqual(A.clip_quality_reason(v_train["clipped_fraction"]), want)
            v_infer = A.validate_waveform(y, sr)
            self.assertEqual(None if v_infer["ok"] else v_infer["reason"], want)
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            rng = np.random.default_rng(0)
            A.write_logistic_json(d / "logistic.json", rng.standard_normal(2 * A.N_MELS),
                                  1 + rng.random(2 * A.N_MELS), rng.standard_normal(2 * A.N_MELS), 0.1)
            A.write_inference_card(d, "logistic", "logistic.json", 0.8)
            sf.write(d / "clipped.wav", clipped, sr, subtype="FLOAT")
            out = A.infer_file(A.load_model(d), d / "clipped.wav")
            self.assertEqual((out["status"], out["reason"], out["score"]), ("uncertain", "clipped", None))

    def _logistic_dir(self, d):
        rng = np.random.default_rng(0)
        A.write_logistic_json(d / "logistic.json", rng.standard_normal(2 * A.N_MELS),
                              1 + rng.random(2 * A.N_MELS), rng.standard_normal(2 * A.N_MELS), 0.1)
        A.write_inference_card(d, "logistic", "logistic.json", 0.8)
        return d

    def test_invalid_prepared_segment_is_uncertain_not_a_crash(self):
        sr = 16000
        t = np.arange(5 * sr) / sr
        s = (0.05 * np.sin(2 * np.pi * 480 * t)).astype(np.float32)
        anti_phase = np.stack([s, -s], axis=1)  # passes raw checks, cancels exactly on mono
        outer = np.zeros(9 * sr, np.float32)
        outer[:2 * sr] = s[:2 * sr]
        outer[-2 * sr:] = s[:2 * sr]  # signal only outside the selected center 5 s
        with tempfile.TemporaryDirectory() as td:
            d = self._logistic_dir(Path(td))
            model = A.load_model(d)
            for name, y in (("anti_phase.wav", anti_phase), ("outer.wav", outer)):
                self.assertTrue(A.validate_waveform(y, sr)["ok"], name)
                sf.write(d / name, y, sr, subtype="FLOAT")
                out = A.infer_file(model, d / name)
                self.assertEqual((out["status"], out["score"]), ("uncertain", None), name)
                self.assertEqual(out["reason"], "prepared_segment_silent", name)
                buf = io.StringIO()
                with contextlib.redirect_stdout(buf):
                    rc = A.main(["infer", "--model-dir", str(d), "--audio", str(d / name)])
                self.assertEqual(rc, 0)
                self.assertEqual(json.loads(buf.getvalue())["reason"], "prepared_segment_silent")

    def test_feature_value_error_is_uncertain(self):
        from unittest import mock
        with tempfile.TemporaryDirectory() as td:
            d = self._logistic_dir(Path(td))
            sf.write(d / "ok.wav", tone(), 44100)
            with mock.patch.object(A, "logmel", side_effect=ValueError("mel spectrogram is empty or nonfinite")):
                out = A.infer_file(A.load_model(d), d / "ok.wav")
            self.assertEqual((out["status"], out["score"]), ("uncertain", None))
            self.assertTrue(out["reason"].startswith("feature_extraction_failed"))

    def test_nonfinite_model_score_is_uncertain_null(self):
        from unittest import mock
        with tempfile.TemporaryDirectory() as td:
            d = self._logistic_dir(Path(td))
            sf.write(d / "ok.wav", tone(), 44100)
            model = A.load_model(d)
            for bad in (np.nan, np.inf):
                with mock.patch.object(A, "model_scores", return_value=np.array([bad])):
                    out = A.infer_file(model, d / "ok.wav")
                self.assertEqual((out["status"], out["score"], out["reason"]),
                                 ("uncertain", None, "nonfinite_model_score"))
                json.dumps(out, allow_nan=False)

    def test_training_features_apply_the_prepared_segment_gate(self):
        sr = 16000
        t = np.arange(5 * sr) / sr
        s = (0.05 * np.sin(2 * np.pi * 480 * t)).astype(np.float32)
        feats, reason = A.prepared_features(np.stack([s, -s], axis=1), sr)
        self.assertEqual((feats, reason), (None, "prepared_segment_silent"))
        feats, reason = A.prepared_features(tone(), 44100)
        self.assertIsNone(reason)
        self.assertTrue(np.array_equal(feats, A.waveform_features(tone(), 44100)))

    def test_operational_metrics_invalid_rows_abstain_and_stay_in_recall(self):
        scores = np.array([0.99, 0.99, 0.95, 0.05])
        labels = np.array([1, 0, 1, 0])
        reasons = ["clipped", "clipped", None, None]
        unguarded = A.operational_metrics(scores, labels, 0.9)
        self.assertEqual(unguarded["positive_calls"], 3)
        self.assertAlmostEqual(unguarded["positive_call_precision"], 2 / 3)
        g = A.operational_metrics(scores, labels, 0.9, reasons)
        self.assertEqual(g["n"], 4)
        self.assertEqual(g["n_true_positive"], 2)
        self.assertEqual(g["quality_abstentions"], 2)
        self.assertEqual(g["n_quality_accepted"], 2)
        self.assertEqual(g["positive_calls"], 1)
        self.assertEqual(g["background_calls"], 1)
        self.assertEqual(g["uncertain_abstentions"], 2)
        self.assertEqual(g["positive_call_precision"], 1.0)
        self.assertEqual(g["positive_recall_over_all_true_positives"], 0.5)

    def test_threshold_precision_is_guarded_and_recall_keeps_invalid_positives(self):
        scores = np.array([0.99, 0.97, 0.95, 0.9, 0.85, 0.3, 0.05])
        labels = np.array([0, 1, 1, 1, 1, 0, 0])
        reasons = ["clipped", "clipped", None, None, None, None, None]
        self.assertIsNone(A.choose_threshold(scores, labels)["threshold"])
        t = A.choose_threshold(scores, labels, reasons)
        self.assertAlmostEqual(t["threshold"], 0.85)
        self.assertEqual(t["precision"], 1.0)
        self.assertEqual(t["recall"], 0.75)
        self.assertEqual(t["n_predicted_positive"], 3)
        self.assertEqual(t["n_quality_abstained"], 2)

    def test_source_aggregation_averages_only_accepted_clips(self):
        rows = [{"src_file": "a", "label": 1}, {"src_file": "a", "label": 1},
                {"src_file": "b", "label": 0}, {"src_file": "c", "label": 1}]
        scores = np.array([0.99, 0.6, 0.99, 0.2])
        reasons = ["clipped", None, "clipped", None]
        forced = A.aggregate_by_source(rows, scores)
        self.assertEqual(forced["src_files"], ["a", "b", "c"])
        self.assertAlmostEqual(forced["scores"][0], 0.795)
        g = A.aggregate_by_source(rows, scores, reasons)
        self.assertEqual(g["scores"], [0.6, None, 0.2])
        self.assertEqual(g["quality_reasons"], [None, "no_accepted_clips", None])
        self.assertEqual(g["n_clips"], [2, 1, 1])
        self.assertEqual(g["n_accepted_clips"], [1, 0, 1])
        op = A.operational_metrics(g["scores"], g["labels"], 0.5, g["quality_reasons"])
        self.assertEqual(op["n"], 3)
        self.assertEqual(op["quality_abstentions"], 1)
        self.assertEqual(op["positive_calls"], 1)
        self.assertEqual(op["positive_call_precision"], 1.0)

    def test_clip_prediction_rows_carry_quality_and_abstain(self):
        rows = [{"filename": "5-1-A-7.wav", "src_file": "1", "category": "insects", "label": 1},
                {"filename": "5-2-A-10.wav", "src_file": "2", "category": "rain", "label": 0}]
        out = A.clip_prediction_rows(rows, {"logistic": np.array([0.99, 0.99])}, np.array([0.99, 0.99]),
                                     0.8, np.array([0.5, 0.0]))
        self.assertEqual(out[0]["quality_status"], "rejected")
        self.assertEqual(out[0]["quality_reason"], "clipped")
        self.assertEqual(out[0]["selected_decision"], "uncertain")
        self.assertEqual(out[0]["selected_reason"], "clipped")
        self.assertEqual(out[0]["score_logistic"], 0.99)
        self.assertEqual(out[1]["quality_status"], "accepted")
        self.assertIsNone(out[1]["quality_reason"])
        self.assertEqual(out[1]["selected_decision"], "insect_sound_present")

    def test_decision_counts_separate_quality_abstentions(self):
        c = A.decision_counts([0.99, 0.99, 0.05], 0.8, ["clipped", None, None])
        self.assertEqual(c, {"insect_sound_present": 1, "uncertain": 1, "background": 1,
                             "quality_abstentions": 1})
        self.assertEqual(A.decision_counts([0.99], 0.8)["quality_abstentions"], 0)

    def test_wingbeat_source_hashes(self):
        h = A.wingbeat_source_hashes()
        self.assertEqual(h["wingbeat_train_py_sha256"], A.sha256_file(A.WINGBEAT_TRAIN))
        text = A.WINGBEAT_TRAIN.read_text(encoding="utf-8")
        start = text.index("class WingbeatCNN")
        self.assertRegex(h["wingbeat_cnn_class_source_sha256"], "^[0-9a-f]{64}$")
        seg = next(text[start:i] for i in range(len(text), start, -1)
                   if hashlib.sha256(text[start:i].encode()).hexdigest() == h["wingbeat_cnn_class_source_sha256"])
        self.assertTrue(seg.startswith("class WingbeatCNN"))


def write_synthetic_dataset(root, clipped_names):
    """SYNTHETIC ESC-50 shaped data dir: tones for positives, noise for negatives."""
    audio, meta = root / "audio", root / "meta"
    audio.mkdir(parents=True)
    meta.mkdir()
    rows = []
    for i, r in enumerate(fixture_rows()):
        rng = np.random.default_rng(i)
        y = tone(sr=16000, f=2500.0 + 50 * i, seed=i) if r["label"] else \
            (0.2 * rng.standard_normal(16000 * 5)).astype(np.float32)
        if r["filename"] in clipped_names:
            y = np.clip(y * 20.0, -1, 1)
        buf = io.BytesIO()
        sf.write(buf, y, 16000, format="WAV", subtype="FLOAT")
        data = buf.getvalue()
        (audio / r["filename"]).write_bytes(data)
        rows.append(make_row(r["fold"], r["src_file"], r["take"], r["category"], data))
    meta_files = {}
    for name in A.META_FILES:
        (meta / name).write_bytes(f"SYNTHETIC {name}\n".encode())
        meta_files[name] = {"sha256": A.sha256_file(meta / name)}
    A.write_json(root / "manifest.json", {
        "schema": A.MANIFEST_SCHEMA, "source": {"commit_sha": COMMIT},
        "positive_categories": list(A.POSITIVE_CATEGORIES),
        "negative_categories": list(A.NEGATIVE_CATEGORIES), "meta_files": meta_files, "rows": rows})
    return rows


class SyntheticTrainSmoke(unittest.TestCase):
    """End to end train() on a tiny SYNTHETIC dataset. Plumbing only, never a score."""

    def test_train_propagates_quality_guard(self):
        clipped = {"5-1005-A-7.wav", "5-3005-B-10.wav", "4-3004-A-10.wav"}
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            write_synthetic_dataset(root / "data", clipped)
            with contextlib.redirect_stdout(io.StringIO()):
                res = A.train(root / "data", root / "out")
            frozen = json.loads((root / "out" / "frozen.json").read_text())
            self.assertEqual(frozen["data"]["clipped_clip_count"], 3)
            want = {"cnn_precision": "float32", "logistic_precision": "float64",
                    "logmel_cache_precision": "float32"}
            for k, v in want.items():
                self.assertEqual(frozen["design"]["numeric_precision"][k], v)
                self.assertEqual(res["settings"][k], v)
            self.assertNotIn("precision", res["settings"])
            thr =frozen["threshold_COMPUTED_on_validation"]
            self.assertEqual(thr["n_quality_abstained"], 1)
            preds = {r["filename"]: r for r in res["test_clip_predictions"]["rows"]}
            self.assertEqual(len(preds), 5)
            for fn in ("5-1005-A-7.wav", "5-3005-B-10.wav"):
                self.assertEqual(preds[fn]["quality_reason"], "clipped")
                self.assertEqual(preds[fn]["selected_decision"], "uncertain")
            op = res["test_operational_selected_clip_level"]
            self.assertEqual((op["n"], op["n_true_positive"], op["quality_abstentions"]), (5, 2, 2))
            forced = res["test_forced_binary_clip_level"]["logistic"]
            self.assertEqual(forced["n"], 5)
            src = res["test_original_recording_level"]
            sel = res["selected_model"]
            self.assertEqual(src[sel]["forced"]["n"], 4)
            self.assertEqual(src[sel]["operational"]["n"], 4)
            self.assertEqual(src[sel]["operational"]["quality_abstentions"], 1)
            self.assertEqual(sum(src["accepted_clips_per_source"].values()), 3)
            syn = res["synthetic_diagnostic"]
            self.assertIn("model_only", syn["per_snr_db"]["0"])
            self.assertIn("operational_guarded_on_mixture_waveform", syn["per_snr_db"]["0"])
            noise = syn["noise_only_controls"]
            self.assertIn("model_only_unguarded", noise)
            self.assertIn("quality_abstentions", noise["operational_guarded"])


if __name__ == "__main__":
    unittest.main()
