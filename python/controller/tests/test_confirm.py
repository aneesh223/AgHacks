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

from controller.confirm import (CANCELLED, CONFIRMED, DEFAULT_TARGETS, HOLDOFF_S,
                                NOT_CONFIRMED, SECOND_WINDOW, ConfirmResult,
                                Confirmer, Verdict, inline_submit, thread_submit)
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
NOT_TARGET = Verdict("human", "Human sounds or speech", 0.99, None)  # SYNTHETIC

TICK = 0.05
FRAME_S = 512 / 16000.0


class FakeClassify:
    """verdict may be a list: one per call, the last one repeats."""

    def __init__(self, verdict=CRICKET, exc=None):
        self.verdict, self.exc = verdict, exc
        self.calls = []

    def __call__(self, samples, sample_rate):
        self.calls.append((np.asarray(samples).copy(), sample_rate))
        if self.exc is not None:
            raise self.exc
        if isinstance(self.verdict, list):
            return self.verdict[min(len(self.calls), len(self.verdict)) - 1]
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

    def test_overdue_result_is_rejected(self):
        # C2: a result that finished during a loop stall past the deadline.
        sub = ManualSubmit()
        conf = Confirmer(FakeClassify(), 16000, submit=sub)
        conf.start(0.0)
        for rx, x in self.frames(0.0, 157):
            conf.feed(rx, x)
        sub.run_all()
        res = conf.poll(7.5)
        self.assertEqual((res.outcome, res.reason), (NOT_CONFIRMED, "timeout"))

    def test_frames_before_or_at_trigger_never_enter_the_window(self):
        # K14: content check, not only the length.
        c = FakeClassify()
        conf = Confirmer(c, 16000, submit=inline_submit)
        before = [(k * 0.032, np.ones(512, np.float32)) for k in range(1, 11)]
        t0 = before[-1][0]
        after = [(t0 + k * 0.032, np.full(512, 0.01, np.float32)) for k in range(1, 200)]
        conf.start(t0, before + after[:3])
        for rx, x in after[3:]:
            conf.feed(rx, x)
        x = c.calls[0][0]
        self.assertEqual(len(x), 80000)
        self.assertTrue(np.all(np.isclose(x, 0.01)))

    def test_named_class_outside_the_allowlist_is_not_confirmed(self):
        for v, targets, want in ((Verdict("coyote", "Coyote", 0.95, None), DEFAULT_TARGETS,
                                  (NOT_CONFIRMED, "not_a_target:coyote")),
                                 (Verdict("coyote", "Coyote", 0.95, None), ("coyote",),
                                  (CONFIRMED, None)),
                                 (CRICKET, ("katydid",), (NOT_CONFIRMED, "not_a_target:cricket"))):
            conf = Confirmer(FakeClassify(v), 16000, submit=inline_submit, targets=targets)
            conf.start(0.0)
            for rx, x in self.frames(0.0, 157):
                conf.feed(rx, x)
            res = conf.poll(5.1)
            self.assertEqual((res.outcome, res.reason), want)

    def test_never_name_cannot_be_a_target(self):
        with self.assertRaises(ValueError):
            Confirmer(FakeClassify(), 16000, targets=("cricket", "deer"))

    def run_windows(self, conf, t_end, start=0.0):
        out = []
        t = start
        while t < t_end:
            t += 0.032
            conf.feed(t, np.full(512, 0.01, np.float32))
            res = conf.poll(t)
            if res is not None:
                out.append(res)
        return out

    def test_below_threshold_gets_exactly_one_second_window(self):
        for seq, want in (([NO_CALL, CRICKET], [SECOND_WINDOW, CONFIRMED]),
                          ([NO_CALL, NO_CALL], [SECOND_WINDOW, NOT_CONFIRMED]),
                          ([NO_CALL, NOT_TARGET], [SECOND_WINDOW, NOT_CONFIRMED])):
            with self.subTest(seq=seq):
                c = FakeClassify(seq)
                conf = Confirmer(c, 16000, submit=inline_submit)
                conf.start(0.0)
                res = self.run_windows(conf, 30.0)
                self.assertEqual([r.outcome for r in res], want)
                self.assertEqual(len(c.calls), 2)
                self.assertEqual(res[-1].t_start, 0.0)  # the trigger time
                self.assertLessEqual(res[-1].t_result, 2 * (5.0 + 2.0))
                self.assertEqual([r.window_index for r in res], [1, 2])

    def test_other_no_calls_get_no_second_window(self):
        for v in (Verdict(None, None, None, "silent"), NOT_TARGET,
                  Verdict(None, None, None, "unreliable_class")):
            c = FakeClassify(v)
            conf = Confirmer(c, 16000, submit=inline_submit)
            conf.start(0.0)
            res = self.run_windows(conf, 30.0)
            self.assertEqual([r.outcome for r in res], [NOT_CONFIRMED])
            self.assertEqual(len(c.calls), 1)
        c = FakeClassify(exc=RuntimeError("x"))
        conf = Confirmer(c, 16000, submit=inline_submit)
        conf.start(0.0)
        self.assertEqual([r.outcome for r in self.run_windows(conf, 30.0)], [NOT_CONFIRMED])

    def test_second_window_timeout_is_bounded(self):
        sub = ManualSubmit()
        conf = Confirmer(FakeClassify([NO_CALL]), 16000, submit=sub)
        conf.start(0.0)
        res = []
        t = 0.0
        while t < 30.0 and not (res and res[-1].outcome != SECOND_WINDOW):
            t += 0.032
            conf.feed(t, np.full(512, 0.01, np.float32))
            sub.run_all() if len(sub.jobs) == 1 else None  # only the first job answers
            r = conf.poll(t)
            if r is not None:
                res.append(r)
        self.assertEqual([(r.outcome, r.reason) for r in res],
                         [(SECOND_WINDOW, "below_threshold"), (NOT_CONFIRMED, "timeout")])
        self.assertLessEqual(res[-1].t_result, 2 * (5.0 + 2.0) + 0.032)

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
        w = self.world(FakeClassify(NOT_TARGET))
        t0 = self.run_to_trigger(w)
        release = None
        while release is None:
            out = w.step()
            if out.state != TRIGGERED:
                release = (w.clock.now(), out)
            self.assertLess(w.clock.now(), t0 + 8.0)  # fail, never hang
        t, out = release
        self.assertEqual(out.state, SEARCH)
        self.assertGreaterEqual(t - t0, 5.0 - 1e-9)
        self.assertLessEqual(t - t0, 5.0 + FRAME_S + TICK + 1e-6)
        self.assertTrue(any("not confirmed" in r for r in out.reasons))
        self.assertEqual(out.mega_cmd, "HOLD")
        recs = self.confirm_records()
        self.assertEqual([(r["outcome"], r["reason"], r["released"]) for r in recs],
                         [(NOT_CONFIRMED, "not_a_target:human", True)])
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
        w = self.world(FakeClassify(NOT_TARGET), bearing_at=5.0)
        t0 = self.run_to_trigger(w)
        w.run_until(t0 + 5.2)
        self.assertNotIn(APPROACH, [o.state for _, o in w.history])

    def test_release_sends_no_motion_with_teleop(self):
        from test_teleop import Keys
        from controller.teleop import Teleop
        w = self.world(FakeClassify(NOT_TARGET), enable_drive=True)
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
                 if d.strip() in (b"FWD", b"BACK", b"LEFT", b"RIGHT")]
        self.assertEqual(drive, [])
        keys.text = "r"
        w.step()
        keys.text = "w"
        w.step()
        self.assertEqual(w.mega.motor_state, "FWD")  # only the operator resumes


class TestFixRound(Base):
    def test_confirm_log_writes_come_after_every_serial_write(self):
        # C1: a slow log sink (it advances the fake clock) must never sit
        # between taking `now` and the step and serial writes of a tick.
        w = self.world(bearing_at=5.0)
        events = []
        real_send, real_drive, real_write = w.link.send, w.link.send_drive, w.runner._write

        def send(tok):
            events.append("send")
            return real_send(tok)

        def slow_write(rec):
            events.append("write")
            real_write(rec)
            w.clock.advance(0.3)

        real_step, real_hold = w.machine.step, w.machine.force_hold

        def step(*a):
            events.append("step")
            return real_step(*a)

        def hold(*a):
            events.append("step")
            return real_hold(*a)

        w.link.send = send
        w.runner._write = slow_write
        w.machine.step, w.machine.force_hold = step, hold
        while w.clock.now() < 14.0:
            events.append("tick")
            w.step()
        self.assertIn("write", events)
        ticks = " ".join(events).split("tick")
        for t in ticks:
            parts = t.split()
            if "write" in parts:
                after = parts[parts.index("write"):]
                self.assertNotIn("send", after, t)
                self.assertNotIn("step", after, t)

    def test_after_confirmed_then_hold_next_trigger_needs_a_new_window(self):
        # R1, kills K15 (a confirmation held across leaving TRIGGERED).
        w = self.world(FakeClassify([CRICKET, NOT_TARGET]), bearing_at=5.0,
                       gate_decision="TREAT")
        while "TREAT" not in [o.mega_cmd for _, o in w.history]:
            w.step()
            self.assertLess(w.clock.now(), 20.0)
        real = w.runner.phone.poll
        state = {"n": 0}

        def flaky():
            state["n"] += 1
            if state["n"] == 1:
                raise RuntimeError("SYNTHETIC one tick phone fault")
            return real()

        w.runner.phone.poll = flaky
        w.step()
        self.assertEqual(w.machine.state, HOLD)
        t_fault = w.clock.now()
        w.run_until(t_fault + 30.0)
        later = [o for t, o in w.history if t > t_fault]
        self.assertNotIn("TREAT", [o.mega_cmd for o in later])
        self.assertNotIn(APPROACH, [o.state for o in later])
        self.assertIn(TRIGGERED, [o.state for o in later])  # it did retrigger
        self.assertGreaterEqual(len(self.classify.calls), 2)

    def continuous(self, w, on_s=100.0, off_s=0.3):
        w.audio.burst_on_s, w.audio.burst_off_s = on_s, off_s  # SYNTHETIC

    def release_time(self, w):
        while True:
            out = w.step()
            if out.state == SEARCH and w.runner.trigger_events:
                return w.clock.now()
            self.assertLess(w.clock.now(), 20.0)

    def test_holdoff_ignores_a_sound_still_on_for_10_s_and_reports_once(self):
        # R3
        w = self.world(FakeClassify(NOT_TARGET))
        self.continuous(w)
        self.run_to_trigger(w)
        t_rel = self.release_time(w)
        w.run_until(t_rel + HOLDOFF_S - TICK)
        held = [o.state for t, o in w.history if t_rel <= t < t_rel + HOLDOFF_S - 1e-9]
        self.assertEqual(set(held), {SEARCH})
        w.run_until(t_rel + HOLDOFF_S + 2 * TICK)
        self.assertEqual(w.machine.state, TRIGGERED)  # still on, after the hold off
        recs = [r for r in self.log() if r["type"] == "classifier_holdoff"]
        self.assertEqual(len(recs), 1)
        lines = [l for l in w.runner.confirm_new if "HOLDOFF" in l]
        self.assertEqual(len(lines), 1)
        self.assertEqual(len(w.runner.trigger_events), 1)  # no new event at all

    def test_new_trigger_event_after_1_s_quiet_during_holdoff_still_triggers(self):
        # N2: an onset after 1.0 s (DESIGN) without a persistent frame counts.
        w = self.world(FakeClassify(NOT_TARGET))
        self.continuous(w, on_s=6.0, off_s=1.2)  # SYNTHETIC: a new onset at 11.2 s
        self.run_to_trigger(w)
        t_rel = self.release_time(w)
        self.assertLess(t_rel, 10.0)
        w.run_until(11.4)
        self.assertEqual(w.machine.state, TRIGGERED)
        self.assertLess(w.clock.now(), t_rel + HOLDOFF_S)

    def test_new_trigger_event_after_short_gap_waits_for_the_holdoff_end(self):
        # N2: a gap of 0.3 s re-arms the trigger but is not 1.0 s of quiet.
        w = self.world(FakeClassify(NOT_TARGET))
        self.continuous(w, on_s=6.0, off_s=0.3)  # SYNTHETIC: onsets at 10.3 s, ...
        self.run_to_trigger(w)
        t_rel = self.release_time(w)
        w.run_until(t_rel + HOLDOFF_S - TICK)
        held = [o.state for t, o in w.history if t_rel <= t < t_rel + HOLDOFF_S - 1e-9]
        self.assertEqual(set(held), {SEARCH})
        self.assertGreaterEqual(len(w.runner.trigger_events), 2)  # events did fire
        w.run_until(t_rel + HOLDOFF_S + 2 * TICK)
        self.assertEqual(w.machine.state, TRIGGERED)

    def cycles_per_minute(self, on_s, off_s):
        w = self.world(FakeClassify(NOT_TARGET))
        self.continuous(w, on_s=on_s, off_s=off_s)
        w.run_until(4.0 + 60.0)
        states = [o.state for t, o in w.history if t >= 4.0]
        entries = sum(1 for a, b in zip(states, states[1:]) if b == TRIGGERED and a != TRIGGERED)
        entries += states[0] == TRIGGERED
        return entries, len(w.runner.confirm_new)

    def test_cycle_rate_for_bursting_and_steady_sounds(self):
        # N2: SYNTHETIC; one minute from the onset, every window not a target.
        for name, on_s, off_s in (("bursting 0.3 s on 0.2 s off", 0.3, 0.2),
                                  ("steady", 100.0, 0.3)):
            entries, lines = self.cycles_per_minute(on_s, off_s)
            print("\nSYNTHETIC %s: %d TRIGGERED entries and %d classifier lines in 60 s"
                  % (name, entries, lines))
            self.assertLessEqual(entries, 5)  # one window plus a 10 s hold off each
            self.assertGreaterEqual(entries, 3)

    def test_holdoff_never_delays_hold(self):
        w = self.world(FakeClassify(NOT_TARGET), pose_die_at=11.0)
        self.continuous(w)
        self.run_to_trigger(w)
        t_rel = self.release_time(w)
        self.assertLess(t_rel, 11.0)
        w.run_until(11.0 + 0.5 + 2 * TICK)  # DESIGN pose staleness 0.5 s
        self.assertEqual(w.machine.state, HOLD)

    def test_teleop_log_failure_cancels_the_window_on_the_same_tick(self):
        from test_teleop import Keys
        from controller.teleop import Teleop
        w = self.world(enable_drive=True)
        w.runner.teleop = Teleop(w.clock)
        w.runner.keyboard = Keys()
        real_log = w.runner._log

        def bad_log(now, out):
            if out.state == TRIGGERED:
                raise OSError("SYNTHETIC disk full")
            return real_log(now, out)

        w.runner._log = bad_log
        while not w.runner.trigger_events:
            w.step()
            self.assertLess(w.clock.now(), 10.0)
        self.assertEqual(w.machine.state, HOLD)
        self.assertFalse(w.runner.confirm.pending)

    def test_defensive_release_only_from_triggered(self):
        # K01: the state is not reachable through the public flow (a pending
        # window is cancelled whenever TRIGGERED is left); forced here.
        w = self.world()
        self.run_to_trigger(w)
        w.machine.state = HOLD
        res = ConfirmResult(NOT_CONFIRMED, None, None, None, "SYNTHETIC", 5.0, None,
                            0.0, w.clock.now(), 1)
        w.runner.confirm.poll = lambda now: res
        out = w.step()
        self.assertEqual(out.state, HOLD)
        self.assertEqual(self.confirm_records()[-1]["released"], False)

    def test_defensive_unconfirmed_idle_still_waits(self):
        # K09: await_confirm is "not confirmed", not "window pending"; an idle
        # confirmer in TRIGGERED (forced) must still block APPROACH.
        w = self.world(bearing_at=5.0, submit=ManualSubmit())
        self.run_to_trigger(w)
        w.run_until(6.0)
        w.runner.confirm.state = "idle"
        out = w.step()
        self.assertEqual(out.state, TRIGGERED)


class ScriptedAudio:
    """SYNTHETIC audio whose loud frames follow loud(t) (t = frame start, s);
    noise is seeded per frame so two worlds hear identical audio."""

    def __init__(self, clock, loud, sr=16000, frame=512):
        from controller.audio import SyntheticAudioSource
        self.src = SyntheticAudioSource(clock, sr=sr, frame=frame)
        self.loud = loud
        self.src._frame = self._frame
        self.sr, self.frame = sr, frame

    def _frame(self, k):
        t = k * self.frame / self.sr
        n = np.arange(self.frame) + k * self.frame
        x = 0.01 * np.random.default_rng(k).standard_normal(self.frame)
        if self.loud(t):
            x = x + 0.05 * np.sin(2 * np.pi * 3000.0 * n / self.sr)
        return x.astype(np.float32)

    def start(self):
        self.src.start()

    def poll(self):
        return self.src.poll()

    def stop(self):
        self.src.stop()


class TestTeleopStopNeverLater(Base):
    """N1: with --teleop, the flag must never make the base stop later than
    the same audio and keys without the flag."""

    def run_pair(self, loud, keys_at, seconds, classify_seq=None):
        from test_teleop import Keys
        from controller.teleop import Teleop
        runs = []
        for flag in (False, True):
            w = SimWorld(self.dir, seed=1, sound_at=None, enable_drive=True)
            audio = ScriptedAudio(w.clock, loud)
            w.runner.audio = w.audio = audio
            audio.start()
            if flag:
                w.runner.confirm = Confirmer(FakeClassify(classify_seq or NOT_TARGET),
                                             w.trigger.sr, submit=inline_submit,
                                             model="SYNTHETIC fake")
            keys = Keys()
            w.runner.teleop = Teleop(w.clock)
            w.runner.keyboard = keys
            trace = []
            while w.clock.now() < seconds - 1e-9:
                keys.text = keys_at(round(w.clock.now() + w.tick_s, 2))
                out = w.step()
                trace.append((round(w.clock.now(), 2), out.state, w.runner.teleop.action))
            runs.append(trace)
        return runs

    def check(self, base, flag):
        moved = 0
        for (t, bs, ba), (t2, fs, fa) in zip(base, flag):
            self.assertEqual(t, t2)
            moved += fa != "HALT"
            if ba == "HALT" and bs != SEARCH:  # the run without the flag stops on sound
                self.assertEqual(fa, "HALT", "t=%.2f without flag %s HALT, with flag %s %s"
                                 % (t, bs, fs, fa))
        return moved

    @staticmethod
    def first_halt_after(trace, t0):
        return next(t for t, s, a in trace if t >= t0 and a == "HALT")

    def test_reviewer_sequence_staccato_then_sustained_sound(self):
        def loud(t):
            if 4.0 <= t < 9.6:
                return True
            if 9.6 <= t < 12.0:  # two loud frames, two quiet: never persistence
                return int(round((t - 9.6) / 0.032)) % 4 < 2
            return t >= 12.0

        def keys_at(t):
            if abs(t - 11.0) < 1e-6:
                return "r"
            return "w" if t > 11.0 else ""

        base, flag = self.run_pair(loud, keys_at, 20.0)
        self.assertGreater(self.check(base, flag), 0)
        hb, hf = self.first_halt_after(base, 11.1), self.first_halt_after(flag, 11.1)
        print("\nSYNTHETIC N1 sequence: HALT at %.2f s without the flag, %.2f s with it"
              % (hb, hf))
        self.assertLessEqual(hf, hb)
        self.assertLess(hb, 12.3)

    def test_randomised_audio_and_keys(self):
        moved = 0
        for seed in range(12):
            rng = np.random.default_rng(100 + seed)
            edges = np.cumsum(rng.uniform(0.05, 3.0, 40))  # SYNTHETIC segments
            mode = rng.integers(0, 3, 40)  # 0 quiet, 1 loud, 2 staccato

            def loud(t, edges=edges, mode=mode):
                i = int(np.searchsorted(edges, t))
                m = mode[min(i, len(mode) - 1)] if t >= 2.5 else 0
                return m == 1 or (m == 2 and int(t / 0.032) % 4 < 2)

            key_seq = rng.choice(["", "w", "w", "w", "r", " ", "a"], 1000)

            def keys_at(t, key_seq=key_seq):
                return str(key_seq[int(round(t / 0.05)) % len(key_seq)])

            seq = [[NOT_TARGET], [NO_CALL, NOT_TARGET], [CRICKET]][seed % 3]
            base, flag = self.run_pair(loud, keys_at, 30.0, seq)
            moved += self.check(base, flag)
        self.assertGreater(moved, 0)  # the invariant was not vacuous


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

    def test_confirm_labels_validation_exits_2(self):
        import run
        for argv, msg in ((["--confirm-labels", "cricket,deer"], "never"),
                          (["--confirm-labels", "mosquito"], "mosquito"),
                          (["--confirm-labels", ""], "empty")):
            code, _, err = self.call(run, ["--simulate", "--confirm-classifier",
                                           "--seconds", "1", "--log-dir", self.dir] + argv)
            self.assertEqual(code, 2, argv)
            self.assertIn(msg, err)
        code, _, err = self.call(run, ["--simulate", "--confirm-labels", "cricket",
                                       "--seconds", "1", "--log-dir", self.dir])
        self.assertEqual(code, 2)
        self.assertIn("--confirm-classifier", err)

    def test_confirm_labels_narrow_the_simulated_targets(self):
        import run
        code, out, _ = self.call(run, ["--simulate", "--confirm-classifier",
                                       "--confirm-labels", "katydid", "--seconds", "12",
                                       "--log-dir", self.dir])
        self.assertEqual(code, 0)
        self.assertIn("classifier NOT_CONFIRMED name=- percent=- "
                      "reason=not_a_target:cricket", out)
        self.assertNotIn("mega=TREAT", out)

    def test_confirm_labels_refuses_background_classes(self):
        import run
        for labels in ("human", "rain,wind"):
            code, _, err = self.call(run, ["--simulate", "--confirm-classifier",
                                           "--confirm-labels", labels, "--seconds", "1",
                                           "--log-dir", self.dir])
            self.assertEqual(code, 2, labels)
            self.assertIn("not an animal class", err)

    def test_live_bad_confirm_labels_exit_before_opening_port(self):
        import run
        from controller import pest_classifier, serial_link
        opened = []
        with mock.patch.object(pest_classifier, "load",
                               side_effect=AssertionError("must validate labels first")), \
                mock.patch.object(serial_link, "SerialTransport",
                                  side_effect=lambda *a, **k: opened.append(a)):
            code, _, err = self.call(run, ["--port", "/dev/nonexistent-confirm",
                                           "--run-id", "brain-x", "--confirm-classifier",
                                           "--confirm-labels", "wild_boar",
                                           "--log-dir", self.dir])
        self.assertEqual(code, 2)
        self.assertIn("never", err)
        self.assertEqual(opened, [])

    def test_try_mic_confirm_labels(self):
        import try_mic
        code, _, err = self.call(try_mic, ["--synthetic", "--seconds", "2",
                                           "--confirm-classifier", "--confirm-labels", "deer"])
        self.assertEqual(code, 2)
        self.assertIn("never", err)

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

    def test_confident_non_target_named_by_model_is_not_confirmed(self):
        # The wrapper reports what the model named; the Confirmer's allowlist decides.
        for label in ("human", "other_background", "wind", "dog", "coyote", "starling"):
            v = self.clf(self.onehot(label))(self.noise, 16000)
            self.assertEqual(v.label, label)
            conf = Confirmer(lambda s, sr, v=v: v, 16000, submit=inline_submit)
            conf.start(0.0)
            for k in range(157):
                conf.feed((k + 1) * 0.032, np.full(512, 0.01, np.float32))
            res = conf.poll(5.1)
            self.assertEqual((res.outcome, res.reason), (NOT_CONFIRMED, "not_a_target:" + label))

    def test_default_targets_are_the_insect_classes_in_the_labels_file(self):
        kinds = {c["label"]: c for c in self.labels["classes"]}
        self.assertEqual(set(DEFAULT_TARGETS),
                         {"cricket", "cicada", "katydid", "grasshopper", "flying_insect"})
        for t in DEFAULT_TARGETS:
            self.assertIn(t, kinds)
            self.assertNotIn(t, self.labels["abstain"]["never_name"])

    def test_parse_targets(self):
        pt = self.pc.parse_targets
        self.assertEqual(pt("cricket, cicada", self.labels), ("cricket", "cicada"))
        for bad in ("deer", "cricket,wild_boar", "mosquito", "", " , ", "human",
                    "rain,wind", "cricket,other_background"):
            with self.assertRaises(self.pc.ClassifierUnavailable):
                pt(bad, self.labels)

    def test_malformed_labels_files_are_unavailable_before_coremltools(self):
        # R5: every malformed labels file is ClassifierUnavailable, never a
        # KeyError or TypeError, and it is checked before coremltools loads.
        good = json.dumps(self.labels)
        no_cal = dict(self.labels)
        no_cal.pop("calibration")
        bad_cls = dict(self.labels, classes=[{"label": "x"}])
        bad_thr = dict(self.labels, abstain=dict(self.labels["abstain"], threshold="high"))
        bad_bands = dict(self.labels, input=dict(self.labels["input"], mel_bands=[{"start": 1}]))
        thr = [dict(self.labels, abstain=dict(self.labels["abstain"], threshold=v))
               for v in (0.0, 0.3, 1.0, 1.5)]  # outside the DESIGN bounds 0.5 to 0.99
        # A missing threshold key is not an explicit null: the reference indexes it.
        no_thr_abstain = dict(self.labels["abstain"])
        no_thr_abstain.pop("threshold")
        no_thr = dict(self.labels, abstain=no_thr_abstain)
        texts = ["[]", "{}", "null", '{"classes": 3}', "{not json", good[:100],
                 json.dumps(no_cal), json.dumps(bad_cls), json.dumps(bad_thr),
                 json.dumps(bad_bands), json.dumps(no_thr)] + [json.dumps(x) for x in thr]
        d = tempfile.mkdtemp(prefix="labels-test-")
        self.addCleanup(shutil.rmtree, d, True)
        import builtins
        real_import = builtins.__import__

        def no_coreml(name, *a, **k):
            if name.startswith("coremltools"):
                raise AssertionError("coremltools imported before the labels check")
            return real_import(name, *a, **k)

        for i, text in enumerate(texts):
            path = os.path.join(d, "labels%d.json" % i)
            with open(path, "w", encoding="utf-8") as f:
                f.write(text)
            with self.subTest(text=text[:40]), mock.patch.object(builtins, "__import__",
                                                                 no_coreml):
                with self.assertRaises(self.pc.ClassifierUnavailable):
                    self.pc.load(pkg=self.pc.PKG, labels_path=path)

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

    def test_non_target_fixtures_are_not_confirmed(self):
        for name, sr, label in (("human_16k.s16", 16000, "human"),
                                ("coyote_16k.s16", 16000, "coyote"),
                                ("raccoon_48k.s16", 48000, "raccoon"),
                                ("starling_48k.s16", 48000, "starling")):
            with self.subTest(name=name):
                res = self.run_one(name, self.fixture(name), sr)
                self.assertEqual((res.outcome, res.reason),
                                 (NOT_CONFIRMED, "not_a_target:" + label))
                self.assertIsNone(res.name)

    def demo_offsets(self, clip, offsets):
        """The demo loops a clip from a speaker; the controller hears 16 kHz.
        Each offset: the loop from that point, through the full second window rule."""
        from scipy.io import wavfile
        from scipy.signal import resample_poly
        sr, x = wavfile.read(REPO / "docs" / "demo" / "clips" / clip)
        self.assertEqual(sr, 48000)
        x16 = resample_poly(x.astype(np.float64) / 32768.0, 1, 3).astype(np.float32)
        loop = np.tile(x16, 6)
        out = []
        for off in offsets:
            conf = Confirmer(self.clf, 16000, submit=inline_submit, model=self.clf.model)
            conf.start(0.0)
            seg = loop[int(off * 16000):]
            res, k, results = None, 0, []
            while res is None or res.outcome == SECOND_WINDOW:
                rx = (k + 512) / 16000.0
                conf.feed(rx, seg[k:k + 512])
                k += 512
                res = conf.poll(rx)
                if res is not None:
                    results.append(res)
                self.assertLess(k, len(seg) - 512)
            final = results[-1]
            first = results[0]
            print("COMPUTED %s offset %.1f s: windows=%d final=%s name=%s percent=%s "
                  "reason=%s first=%s" % (
                      clip, off, len(results), final.outcome, final.name,
                      None if final.probability is None else "%.1f" % (100 * final.probability),
                      final.reason, first.reason or first.outcome))
            out.append(final)
        return out

    def test_demo_clips_at_several_offsets_with_the_second_window_rule(self):
        if not (REPO / "docs" / "demo" / "clips" / "cicada.wav").exists():
            self.skipTest("docs/demo/clips not in this checkout")
        cricket = self.demo_offsets("cricket.wav", [0.5 * k for k in range(14)])
        cicada = self.demo_offsets("cicada.wav", [0.5 * k for k in range(18)])
        self.assertTrue(all(r.outcome == CONFIRMED and r.label == "cricket" for r in cricket))
        for r in cicada:
            self.assertIn(r.outcome, (CONFIRMED, NOT_CONFIRMED))
            self.assertIn(r.label, (None, "cicada"))
        n = sum(r.outcome == CONFIRMED for r in cicada)
        second = sum(r.window_index == 2 for r in cicada)
        print("COMPUTED cicada.wav confirmed at %d of %d offsets (%d needed the second "
              "window); cricket.wav %d of %d" % (n, len(cicada), second,
                                                 len(cricket), len(cricket)))
        # Pinned to this Mac's measurement (COMPUTED): 18 of 18 with the rule.
        self.assertEqual(n, 18)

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
