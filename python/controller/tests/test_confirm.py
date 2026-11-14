"""PROPOSED opt in classifier confirmation of the energy trigger (SYNTHETIC).

Pure logic on the FakeClock with an injected fake classifier: no Core ML.
The integration test at the bottom runs the committed pest-sound-m3 package
and is skipped unless coremltools and the package load.
"""

import hashlib
import io
import json
import math
import os
import re
import shutil
import tempfile
import threading
import time
import unittest
from concurrent.futures import Future
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

import numpy as np

from controller.confirm import (CANCELLED, CONFIRMED, NOT_CONFIRMED, Confirmer,
                                Verdict, inline_submit, thread_submit)
from controller.fakes import SimWorld
from controller.state_machine import (APPROACH, ARRIVED, HOLD, SEARCH, TRIGGERED,
                                      StateMachine)
from helpers import bearing, fresh_inputs, gate

REPO = Path(__file__).resolve().parents[3]
FIXTURES = REPO / "apps" / "ios" / "pest-sound-checks" / "fixtures"

# COMPUTED on origin/main at 52a04b3 (before this change), this Mac:
# sha256 of every byte the controller wrote to the FakeMega, and of stdout,
# for run.py --simulate --seconds 20.
MAIN_SERIAL_SHA256 = "603542416f4f693ff790c0b1e1056de0bbca5b2a11d3d7f4338abd7d250f2df6"
MAIN_SERIAL_BYTES = 518
MAIN_STDOUT_SHA256 = "f3e2ea4af8eff121638f4a2c133f007dd22ee811ee4c855801998c04b6f2195a"

CRICKET = Verdict("cricket", "Cricket", 0.99, None)   # SYNTHETIC
NO_CALL = Verdict(None, None, None, "below_threshold")  # SYNTHETIC

TICK = 0.05
FRAME_S = 512 / 16000.0


class FakeClassify:
    def __init__(self, verdict=CRICKET, exc=None):
        self.verdict, self.exc = verdict, exc
        self.calls = []

    def __call__(self, samples, sample_rate):
        self.calls.append((np.asarray(samples).copy(), sample_rate))
        if self.exc is not None:
            raise self.exc
        return self.verdict


class ManualSubmit:
    """Jobs complete only when the test says so."""

    def __init__(self):
        self.jobs = []

    def __call__(self, fn):
        f = Future()
        self.jobs.append((fn, f))
        return f

    def run_all(self):
        for fn, f in self.jobs:
            if not f.done():
                try:
                    f.set_result(fn())
                except BaseException as e:
                    f.set_exception(e)


class Base(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="controller-confirm-test-")
        self.addCleanup(shutil.rmtree, self.dir, True)

    def world(self, classify=None, submit=inline_submit, sound_at=4.0, **kw):
        w = SimWorld(self.dir, seed=1, sound_at=sound_at, **kw)
        w.runner.event_log_path = os.path.join(self.dir, "controller.jsonl")
        self.classify = classify or FakeClassify()
        w.runner.confirm = Confirmer(self.classify, w.trigger.sr, submit=submit,
                                     model="SYNTHETIC fake")
        return w

    def log(self):
        p = os.path.join(self.dir, "controller.jsonl")
        if not os.path.exists(p):
            return []
        with open(p, encoding="utf-8") as f:
            return [json.loads(line) for line in f]

    def confirm_records(self):
        return [r for r in self.log() if r["type"] == "classifier_confirm"]

    def trigger_t(self, w):
        return w.runner.trigger_events[0].t

    def run_to_trigger(self, w):
        while w.machine.state != TRIGGERED:
            w.step()
            self.assertLess(w.clock.now(), 10.0, "never triggered")
        return self.trigger_t(w)


class TestStateMachineAwaitConfirm(unittest.TestCase):
    def test_triggered_waits_for_confirmation_even_with_a_bearing(self):
        m = StateMachine()
        m.state = TRIGGERED
        inp = fresh_inputs(10.0, sonar_cm=300.0, bearing_rec=bearing(5.0, 0.9, 1.0))
        from dataclasses import replace
        out = m.step(replace(inp, await_confirm=True), 10.0)
        self.assertEqual((out.state, out.mega_cmd), (TRIGGERED, "HOLD"))
        self.assertIn("waiting for classifier confirmation", out.reasons)
        out = m.step(inp, 10.05)
        self.assertEqual(out.state, APPROACH)

    def test_arrived_drops_to_triggered_and_hold_while_unconfirmed(self):
        from dataclasses import replace
        m = StateMachine()
        m.state = ARRIVED
        inp = fresh_inputs(10.0, sonar_cm=30.0, bearing_rec=bearing(0.0, 0.9, 1.0),
                           gate_rec=gate("TREAT", 1.0))
        out = m.step(replace(inp, await_confirm=True), 10.0)
        self.assertEqual((out.state, out.mega_cmd), (TRIGGERED, "HOLD"))

    def test_default_inputs_do_not_wait(self):
        from controller.state_machine import Inputs
        self.assertFalse(Inputs().await_confirm)


class TestConfirmerUnit(unittest.TestCase):
    def frames(self, t0, n, sr=16000, frame=512):
        return [(t0 + (k + 1) * frame / sr, np.full(frame, 0.01, np.float32))
                for k in range(n)]

    def test_collects_exactly_one_window_after_the_trigger(self):
        c = FakeClassify()
        conf = Confirmer(c, 16000, submit=inline_submit)
        fr = self.frames(0.0, 200)
        conf.start(0.0, fr[:2])  # frames already polled this tick count
        for rx, x in fr[2:]:
            conf.feed(rx, x)
        self.assertEqual(len(c.calls), 1)
        self.assertEqual(len(c.calls[0][0]), 80000)
        self.assertEqual(c.calls[0][1], 16000)

    def test_frames_at_or_before_the_trigger_are_not_collected(self):
        c = FakeClassify()
        conf = Confirmer(c, 16000, submit=inline_submit)
        fr = self.frames(0.0, 200)
        conf.start(fr[9][0], fr[:10])
        for rx, x in fr[10:]:
            conf.feed(rx, x)
        res = conf.poll(fr[-1][0])
        self.assertEqual(res.outcome, CONFIRMED)
        self.assertAlmostEqual(res.window_s, 5.0)

    def test_gap_in_window_audio_is_not_confirmed_and_never_classified(self):
        c = FakeClassify()
        conf = Confirmer(c, 16000, submit=inline_submit)
        conf.start(0.0)
        fr = self.frames(0.0, 200)
        for rx, x in fr[:50] + [(rx + 0.5, x) for rx, x in fr[50:]]:  # 0.5 s hole
            conf.feed(rx, x)
        res = conf.poll(fr[-1][0] + 0.5)
        self.assertEqual(res.outcome, NOT_CONFIRMED)
        self.assertEqual(res.reason, "audio gap")
        self.assertEqual(c.calls, [])

    def test_malformed_verdicts_are_not_confirmed(self):
        bad = [Verdict("cricket", "Cricket", float("nan"), None),
               Verdict("cricket", "Cricket", 1.5, None),
               Verdict("cricket", "Cricket", None, None),
               Verdict("", "Cricket", 0.9, None),
               {"label": "cricket"}, None, "Cricket"]
        for v in bad:
            with self.subTest(v=v):
                conf = Confirmer(FakeClassify(v), 16000, submit=inline_submit)
                conf.start(0.0)
                for rx, x in self.frames(0.0, 157):
                    conf.feed(rx, x)
                res = conf.poll(5.1)
                self.assertEqual(res.outcome, NOT_CONFIRMED)
                self.assertIsNone(res.name)
                self.assertTrue(res.reason.startswith("classifier error"))

    def test_never_name_classes_are_never_confirmed(self):
        for label in ("deer", "wild_boar"):
            conf = Confirmer(FakeClassify(Verdict(label, label, 0.99, None)), 16000,
                             submit=inline_submit)
            conf.start(0.0)
            for rx, x in self.frames(0.0, 157):
                conf.feed(rx, x)
            res = conf.poll(5.1)
            self.assertEqual(res.outcome, NOT_CONFIRMED)
            self.assertIsNone(res.name)

    def test_busy_worker_refuses_a_second_job(self):
        sub = ManualSubmit()
        conf = Confirmer(FakeClassify(), 16000, submit=sub)
        conf.start(0.0)
        for rx, x in self.frames(0.0, 157):
            conf.feed(rx, x)
        self.assertEqual(conf.poll(7.1).reason, "timeout")  # job still running
        conf.start(10.0)
        for rx, x in self.frames(10.0, 157):
            conf.feed(rx, x)
        res = conf.poll(15.1)
        self.assertEqual(res.outcome, NOT_CONFIRMED)
        self.assertEqual(res.reason, "classifier busy")
        self.assertEqual(len(sub.jobs), 1)

    def test_thread_submit_does_not_block_the_caller(self):
        gate_ev = threading.Event()

        def slow(samples, sr):
            gate_ev.wait(5.0)
            return CRICKET

        conf = Confirmer(slow, 16000, submit=thread_submit)
        conf.start(0.0)
        t = time.perf_counter()
        for rx, x in self.frames(0.0, 157):
            conf.feed(rx, x)
        self.assertIsNone(conf.poll(5.1))
        self.assertLess(time.perf_counter() - t, 1.0)  # wall seconds, generous
        gate_ev.set()
        deadline = time.perf_counter() + 5.0
        res = None
        while res is None and time.perf_counter() < deadline:
            res = conf.poll(5.2)
            time.sleep(0.005)
        self.assertEqual(res.outcome, CONFIRMED)
        self.assertGreaterEqual(res.infer_s, 0.0)


class TestRunnerConfirm(Base):
    def test_confirmed_stays_triggered_and_records_class(self):
        w = self.world()
        t0 = self.run_to_trigger(w)
        w.run_until(t0 + 6.0)
        self.assertEqual(w.machine.state, TRIGGERED)
        self.assertEqual(len(self.classify.calls), 1)
        recs = self.confirm_records()
        self.assertEqual(len(recs), 1)
        r = recs[0]
        self.assertEqual((r["outcome"], r["name"], r["label"]),
                         (CONFIRMED, "Cricket", "SYNTHETIC"))
        self.assertAlmostEqual(r["percent"], 99.0)
        self.assertAlmostEqual(r["window_s"], 5.0)
        self.assertIn("infer_s", r)
        self.assertIsNone(r["reason"])
        self.assertEqual(len(w.runner.confirm_new), 1)  # the console line source

    def test_not_confirmed_returns_to_search_after_exactly_one_window(self):
        w = self.world(FakeClassify(NO_CALL))
        t0 = self.run_to_trigger(w)
        release = None
        while release is None:
            out = w.step()
            if out.state != TRIGGERED:
                release = (w.clock.now(), out)
        t, out = release
        self.assertEqual(out.state, SEARCH)
        self.assertGreaterEqual(t - t0, 5.0 - 1e-9)
        self.assertLessEqual(t - t0, 5.0 + FRAME_S + TICK + 1e-6)
        self.assertTrue(any("not confirmed" in r for r in out.reasons))
        self.assertEqual(out.mega_cmd, "HOLD")
        recs = self.confirm_records()
        self.assertEqual([(r["outcome"], r["reason"], r["released"]) for r in recs],
                         [(NOT_CONFIRMED, "below_threshold", True)])
        self.assertEqual(w.runner.confirm.counts[NOT_CONFIRMED], 1)

    def test_classifier_error_releases(self):
        w = self.world(FakeClassify(exc=RuntimeError("boom")))
        t0 = self.run_to_trigger(w)
        w.run_until(t0 + 5.0 + FRAME_S + TICK + 1e-6)
        recs = self.confirm_records()
        self.assertEqual(len(recs), 1)
        self.assertEqual(recs[0]["outcome"], NOT_CONFIRMED)
        self.assertTrue(recs[0]["reason"].startswith("classifier error"))
        self.assertIn("SEARCH", [o.state for _, o in w.history[-3:]])
        self.assertNotIn("classifier", w.runner.errors)  # not a component fault

    def test_timeout_releases_and_not_before(self):
        sub = ManualSubmit()
        w = self.world(submit=sub)
        t0 = self.run_to_trigger(w)
        release = None
        while release is None:
            out = w.step()
            if out.state != TRIGGERED:
                release = (w.clock.now(), out.state)
            self.assertLess(w.clock.now(), t0 + 8.0)
        self.assertEqual(release[1], SEARCH)
        self.assertGreaterEqual(release[0], t0 + 7.0 - 1e-9)
        self.assertLess(release[0], t0 + 7.0 + TICK + 1e-6)
        self.assertEqual(len(sub.jobs), 1)
        recs = self.confirm_records()
        self.assertEqual([(r["outcome"], r["reason"]) for r in recs],
                         [(NOT_CONFIRMED, "timeout")])
        # A result that arrives after the timeout changes nothing.
        sub.run_all()
        w.step()
        self.assertEqual(len(self.confirm_records()), 1)

    def test_second_trigger_during_window_starts_no_second_classification(self):
        w = self.world()
        t0 = self.run_to_trigger(w)
        w.run_until(t0 + 4.9)
        self.assertGreaterEqual(len(w.runner.trigger_events), 3)  # bursts re-arm
        w.run_until(t0 + 5.5)
        self.assertEqual(len(self.classify.calls), 1)
        self.assertGreaterEqual(w.runner.confirm.counts["ignored_triggers"], 2)

    def test_stale_or_silent_audio_during_window_means_hold_and_cancels(self):
        for kind in ("stale", "silent"):
            with self.subTest(kind=kind):
                w = self.world(audio_stop_at=6.0 if kind == "stale" else None)
                t0 = self.run_to_trigger(w)
                if kind == "silent":
                    w.run_until(6.0)
                    w.audio.silent = True
                w.run_until(t0 + 3.5)
                self.assertEqual(w.machine.state, HOLD)
                w.run_until(20.0)
                self.assertEqual(self.classify.calls, [])
                self.assertTrue(all(o.state == HOLD for t, o in w.history if t > t0 + 3.5))
                recs = [r for r in self.confirm_records()
                        if r["t_clock"] > t0 - 1e-9]
                self.assertEqual([r["outcome"] for r in recs], [CANCELLED])
                os.remove(os.path.join(self.dir, "controller.jsonl"))

    def test_hold_during_inference_ignores_the_late_result(self):
        sub = ManualSubmit()
        w = self.world(submit=sub, pose_die_at=9.5)
        t0 = self.run_to_trigger(w)
        self.assertLess(t0, 9.5 - 5.1)
        w.run_until(10.2)
        self.assertEqual(w.machine.state, HOLD)
        self.assertEqual(len(sub.jobs), 1)
        sub.run_all()  # would have confirmed
        w.run_until(12.0)
        outcomes = [r["outcome"] for r in self.confirm_records()]
        self.assertEqual(outcomes, [CANCELLED])
        self.assertEqual(w.machine.state, HOLD)

    def test_no_approach_or_treat_before_confirmation(self):
        sub = ManualSubmit()
        w = self.world(submit=sub, bearing_at=5.0, gate_decision="TREAT")
        t0 = self.run_to_trigger(w)
        w.run_until(t0 + 6.5)
        states = {o.state for t, o in w.history if t >= t0}
        self.assertEqual(states, {TRIGGERED})
        self.assertNotIn("TREAT", [o.mega_cmd for _, o in w.history])
        sub.run_all()
        w.run_until(t0 + 6.7)
        self.assertEqual(self.confirm_records()[0]["outcome"], CONFIRMED)
        self.assertEqual(w.machine.state, APPROACH)

    def test_not_confirmed_with_bearing_never_approaches(self):
        w = self.world(FakeClassify(NO_CALL), bearing_at=5.0)
        t0 = self.run_to_trigger(w)
        w.run_until(t0 + 5.2)
        self.assertNotIn(APPROACH, [o.state for _, o in w.history])

    def test_release_sends_no_motion_with_teleop(self):
        from test_teleop import Keys
        from controller.teleop import Teleop
        w = self.world(FakeClassify(NO_CALL), enable_drive=True)
        w.audio.burst_on_s, w.audio.burst_off_s = 2.0, 100.0  # SYNTHETIC, one burst
        keys = Keys()
        w.runner.teleop = Teleop(w.clock)
        w.runner.keyboard = keys
        w.run_until(3.0)
        keys.text = "r"
        w.step()
        keys.text = "w"
        w.step()
        self.assertEqual(w.mega.motor_state, "FWD")
        t0 = self.run_to_trigger(w)
        n_written = len(w.transport.written)
        while w.clock.now() < t0 + 6.5:
            keys.text = "w"  # operator holds forward through the release
            w.step()
        self.assertEqual(self.confirm_records()[0]["released"], True)
        self.assertEqual(w.machine.state, SEARCH)
        self.assertEqual(w.mega.motor_state, "HALT")
        self.assertTrue(w.runner.teleop.latched)
        drive = [d for d in w.transport.written[n_written:]
                 if d.strip() in (b"FWD", b"LEFT", b"RIGHT")]
        self.assertEqual(drive, [])
        keys.text = "r"
        w.step()
        keys.text = "w"
        w.step()
        self.assertEqual(w.mega.motor_state, "FWD")  # only the operator resumes


class TestCli(Base):
    def call(self, mod, argv):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = mod.main(argv)
        return code, out.getvalue(), err.getvalue()

    def test_default_simulate_serial_bytes_identical_to_main(self):
        import run
        import controller.fakes as fakes
        seen = []

        class Recording(fakes.SimWorld):
            def __init__(self, *a, **k):
                super().__init__(*a, **k)
                seen.append(self)

        with mock.patch.object(fakes, "SimWorld", Recording):
            code, out, _ = self.call(run, ["--simulate", "--seconds", "20",
                                           "--log-dir", self.dir])
        self.assertEqual(code, 0)
        data = b"".join(seen[0].transport.written)
        self.assertEqual(len(data), MAIN_SERIAL_BYTES)
        self.assertEqual(hashlib.sha256(data).hexdigest(), MAIN_SERIAL_SHA256)
        self.assertEqual(hashlib.sha256(out.encode()).hexdigest(), MAIN_STDOUT_SHA256)
        self.assertIsNone(seen[0].runner.confirm)

    def test_simulate_with_confirm_prints_synthetic_result_and_reaches_treat(self):
        import run
        code, out, _ = self.call(run, ["--simulate", "--confirm-classifier",
                                       "--seconds", "20", "--log-dir", self.dir])
        self.assertEqual(code, 0)
        lines = [l for l in out.splitlines()
                 if re.search(r" classifier (CONFIRMED|NOT_CONFIRMED|CANCELLED) ", l)]
        self.assertEqual(len(lines), 1, out)
        self.assertTrue(lines[0].startswith("SYNTHETIC classifier CONFIRMED"), lines[0])
        for part in ("name=", "percent=", "reason=", "window=", "infer="):
            self.assertIn(part, lines[0])
        self.assertIn("mega=TREAT", out)
        for l in out.splitlines():
            self.assertTrue(l.startswith("SYNTHETIC"), l)

    def test_live_confirm_without_classifier_exits_before_opening_port(self):
        import run
        from controller import pest_classifier, serial_link
        opened = []
        with mock.patch.object(pest_classifier, "load",
                               side_effect=pest_classifier.ClassifierUnavailable(
                                   "coremltools is not installed")), \
                mock.patch.object(serial_link, "SerialTransport",
                                  side_effect=lambda *a, **k: opened.append(a)):
            code, _, err = self.call(run, ["--port", "/dev/nonexistent-confirm",
                                           "--run-id", "brain-x", "--confirm-classifier",
                                           "--log-dir", self.dir])
        self.assertEqual(code, 2)
        self.assertIn("coremltools is not installed", err)
        self.assertIn("--confirm-classifier", err)
        self.assertEqual(opened, [])

    def test_try_mic_confirm_synthetic_prints_one_result(self):
        import try_mic
        from controller import pest_classifier
        fake = FakeClassify()
        fake.model, fake.load_s = "SYNTHETIC fake", 0.0
        with mock.patch.object(pest_classifier, "load", return_value=fake):
            code, out, _ = self.call(try_mic, ["--synthetic", "--seconds", "8",
                                               "--confirm-classifier"])
        self.assertEqual(code, 0)
        lines = [l for l in out.splitlines() if " classifier CONFIRMED" in l]
        self.assertEqual(len(lines), 1, out)
        self.assertTrue(lines[0].startswith("SYNTHETIC"))
        self.assertEqual(len(fake.calls), 1)

    def test_try_mic_confirm_without_classifier_exits_2(self):
        import try_mic
        from controller import pest_classifier
        with mock.patch.object(pest_classifier, "load",
                               side_effect=pest_classifier.ClassifierUnavailable("missing pkg")):
            code, _, err = self.call(try_mic, ["--synthetic", "--seconds", "2",
                                               "--confirm-classifier"])
        self.assertEqual(code, 2)
        self.assertIn("missing pkg", err)

    def test_try_mic_default_output_has_no_classifier_lines(self):
        import try_mic
        code, out, _ = self.call(try_mic, ["--synthetic", "--seconds", "8"])
        self.assertEqual(code, 0)
        self.assertNotIn("classifier", out)


class TestPestClassifierLogic(unittest.TestCase):
    """The real wrapper's decision rule with fake logits: no Core ML."""

    @classmethod
    def setUpClass(cls):
        from controller import pest_classifier
        cls.pc = pest_classifier
        with open(pest_classifier.LABELS, encoding="utf-8") as f:
            cls.labels = json.load(f)
        cls.names = [c["label"] for c in cls.labels["classes"]]
        rng = np.random.default_rng(0)
        cls.noise = (0.05 * rng.standard_normal(80000)).astype(np.float32)  # SYNTHETIC

    def clf(self, logits):
        return self.pc.PestClassifier(lambda m: np.asarray(logits, np.float64), self.labels)

    def onehot(self, label, big=20.0):
        z = np.zeros(len(self.names))
        z[self.names.index(label)] = big
        return z

    def test_confident_animal_is_named(self):
        v = self.clf(self.onehot("cricket"))(self.noise, 16000)
        self.assertEqual((v.label, v.name), ("cricket", "Cricket"))
        self.assertGreater(v.probability, 0.69)
        self.assertIsNone(v.reason)

    def test_below_threshold_is_no_call(self):
        v = self.clf(np.zeros(len(self.names)))(self.noise, 16000)
        self.assertIsNone(v.label)
        self.assertEqual(v.reason, "below_threshold")

    def test_never_name_top_is_no_call_and_never_named(self):
        for label in ("deer", "wild_boar"):
            v = self.clf(self.onehot(label))(self.noise, 16000)
            self.assertIsNone(v.label)
            self.assertIsNone(v.name)
            self.assertEqual(v.reason, "unreliable_class")

    def test_confident_background_class_is_not_a_target(self):
        for label in ("human", "other_background", "wind", "rain", "machinery"):
            v = self.clf(self.onehot(label))(self.noise, 16000)
            self.assertIsNone(v.label)
            self.assertEqual(v.reason, "background_class:" + label)

    def test_input_checks(self):
        c = self.clf(self.onehot("cricket"))
        self.assertEqual(c(np.zeros(80000, np.float32), 16000).reason, "silent")
        self.assertEqual(c(self.noise[:8000], 16000).reason, "too_short")
        self.assertEqual(c(self.noise, 22050).reason, "unsupported_sample_rate")

    def test_nonfinite_or_wrong_size_model_output_raises(self):
        z = self.onehot("cricket")
        z[0] = float("nan")
        with self.assertRaises(ValueError):
            self.clf(z)(self.noise, 16000)
        with self.assertRaises(ValueError):
            self.clf(np.zeros(3))(self.noise, 16000)

    def test_confirmer_never_name_matches_labels_file(self):
        from controller import confirm
        self.assertEqual(set(confirm.NEVER_NAME), set(self.labels["abstain"]["never_name"]))

    def test_mel_basis_shape_from_labels(self):
        b = self.pc.mel_basis_from_labels(self.labels)
        self.assertEqual(b.shape, (128, 513))
        self.assertTrue(np.all(b >= 0) and np.all(np.isfinite(b)))


def _real_classifier():
    try:
        import coremltools  # noqa: F401
        from controller import pest_classifier
        return pest_classifier.load()
    except Exception:
        return None


class TestPestSoundCoreMLIntegration(unittest.TestCase):
    """COMPUTED on this machine with the committed package; skipped without it."""

    @classmethod
    def setUpClass(cls):
        cls.clf = _real_classifier()
        if cls.clf is None:
            raise unittest.SkipTest("coremltools or apps/ios/Models/PestSound.mlpackage unavailable")
        print("\nCOMPUTED pest-sound-m3 Core ML load %.3f s (this Mac)" % cls.clf.load_s)

    def run_one(self, name, samples, sr=16000):
        x = np.asarray(samples, np.float32)
        n = 512  # the last chunk may be partial; the window takes what it needs
        # The committed fixtures are 4.0 s; the window is the clip, centre padded
        # to 5 s by the reference exactly as the app does.
        conf = Confirmer(self.clf, sr, window_s=min(5.0, len(x) / sr),
                         submit=inline_submit, model=self.clf.model)
        conf.start(0.0)
        for k in range(0, len(x), n):
            conf.feed((k + n) / sr, x[k:k + n])
        res = conf.poll(len(x) / sr)
        print("COMPUTED %s: outcome=%s name=%s percent=%s reason=%s window=%.2f s "
              "infer=%.3f s" % (name, res.outcome, res.name,
                                None if res.probability is None else
                                "%.1f" % (100 * res.probability),
                                res.reason, res.window_s, res.infer_s or 0.0))
        return res

    def fixture(self, name):
        return np.fromfile(FIXTURES / name, "<i2").astype(np.float32) / 32768.0

    def test_cricket_fixture_is_confirmed_as_cricket(self):
        res = self.run_one("cricket_16k.s16", self.fixture("cricket_16k.s16"))
        self.assertEqual(res.outcome, CONFIRMED)
        self.assertEqual(res.name, "Cricket")
        ref = json.loads((REPO / "apps/ios/pest-sound-checks/reference.json").read_text())
        want = [f for f in ref["pcm_fixtures"] if f["file"] == "cricket_16k.s16"][0]
        self.assertAlmostEqual(res.probability, want["result"]["ranked"][0]["probability"],
                               places=3)

    def test_human_fixture_is_not_confirmed(self):
        res = self.run_one("human_16k.s16", self.fixture("human_16k.s16"))
        self.assertEqual(res.outcome, NOT_CONFIRMED)
        self.assertIsNone(res.name)

    def test_generated_silence_is_not_confirmed(self):
        res = self.run_one("SYNTHETIC silence 5 s", np.zeros(80000, np.float32))
        self.assertEqual(res.outcome, NOT_CONFIRMED)
        self.assertEqual(res.reason, "silent")

    def test_generated_white_noise_is_not_confirmed(self):
        rng = np.random.default_rng(7)
        res = self.run_one("SYNTHETIC white noise 5 s RMS 0.05",
                           (0.05 * rng.standard_normal(80000)).astype(np.float32))
        self.assertEqual(res.outcome, NOT_CONFIRMED)
        self.assertIsNone(res.name)

    def test_per_window_inference_time(self):
        rng = np.random.default_rng(8)
        x = (0.05 * rng.standard_normal(80000)).astype(np.float32)
        ts = []
        for _ in range(5):
            t = time.perf_counter()
            self.clf(x, 16000)
            ts.append(time.perf_counter() - t)
        print("COMPUTED per 5 s window, full pipeline (resample, log-mel, Core ML): "
              "median %.3f s, max %.3f s over 5 runs (this Mac)" % (
                  sorted(ts)[2], max(ts)))
        self.assertTrue(all(math.isfinite(t) for t in ts))


if __name__ == "__main__":
    unittest.main()
