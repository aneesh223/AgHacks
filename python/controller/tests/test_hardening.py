"""Fix pass: security audit and review findings (H1, M1, L1 to L5, R-M1).
All inputs SYNTHETIC; no wall clock, no real signals."""

import dataclasses
import io
import json
import os
import re
import shutil
import signal
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

import helpers
from controller import feeds, protocol
from controller.clock import FakeClock
from controller.fakes import SimWorld
from controller.feeds import (JsonlFileFeed, PhoneFileFeed, ScriptedBearingFeed,
                              ScriptedGateFeed, ScriptedPhoneFeed, validate_bearing)
from controller.state_machine import (ARRIVED, HOLD, SEARCH, TRIGGERED, Stamped,
                                      StateMachine)

REPO = Path(__file__).resolve().parents[3]
HUGE = 10 ** 400


class TempDir(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="controller-hard-test-")
        self.addCleanup(shutil.rmtree, self.dir, True)
        self.clock = FakeClock(100.0)


class TestH1HugeInts(TempDir):
    def test_is_num_never_raises(self):
        for v in (HUGE, -HUGE, 2 ** 53 + 1, 10 ** 30):
            self.assertFalse(protocol.is_num(v), v)
        self.assertTrue(protocol.is_num(2 ** 53))
        self.assertFalse(protocol.is_int(HUGE))

    def test_strict_loads_rejects_long_ints(self):
        with self.assertRaises(ValueError):
            protocol.strict_loads('{"a":%d}' % HUGE)
        with self.assertRaises(ValueError):
            protocol.strict_loads('{"a":-%s}' % ("9" * 21))
        self.assertEqual(protocol.strict_loads('{"a":%s}' % ("9" * 20)), {"a": int("9" * 20)})

    def test_phone_file_huge_t_mono(self):
        path = os.path.join(self.dir, helpers.RUN_ID + ".jsonl")
        feed = PhoneFileFeed(self.clock, self.dir, helpers.RUN_ID)
        rec = json.dumps(helpers.pose(1, 1.0)).replace('"t_mono": 1.0', '"t_mono": %d' % HUGE)
        with open(path, "w") as f:
            f.write(rec + "\n")
        feed.poll()  # must not raise
        self.assertIsNone(feed.pose)
        self.assertGreaterEqual(feed.bad, 1)

    def test_scripted_records_with_huge_ints(self):
        phone = ScriptedPhoneFeed(self.clock, helpers.RUN_ID)
        p = helpers.pose(1, 1.0)
        p["t_mono"] = HUGE
        self.assertFalse(phone.push(p))
        h = helpers.health(1, 1.0)
        h["sigma_m"] = HUGE
        self.assertFalse(phone.push(h))
        b = ScriptedBearingFeed(self.clock)
        self.assertFalse(b.push(helpers.bearing(HUGE, 0.9, 1.0)))
        self.assertFalse(b.push(helpers.bearing(1.0, 0.9, HUGE)))
        g = ScriptedGateFeed(self.clock)
        self.assertFalse(g.push(helpers.gate("TREAT", HUGE)))
        self.assertFalse(g.push(helpers.gate("TREAT", 1.0, err95=HUGE)))

    def test_bearing_and_gate_files_huge_ints(self):
        for name, validator, rec in (
                ("b.jsonl", feeds.validate_bearing, helpers.bearing(1.0, 0.9, 1.0)),
                ("g.jsonl", feeds.validate_gate, helpers.gate("TREAT", 1.0))):
            path = os.path.join(self.dir, name)
            feed = JsonlFileFeed(self.clock, path, validator)
            text = json.dumps(rec).replace('"t": 1.0', '"t": %d' % HUGE)
            with open(path, "w") as f:
                f.write(text + "\n")
            feed.poll()
            self.assertIsNone(feed.latest)

    def test_state_machine_huge_ints(self):
        sm = StateMachine()
        inp = helpers.fresh_inputs(1.0)
        inp = dataclasses.replace(inp, mega_rx=HUGE, audio_rx=-HUGE)
        self.assertEqual(sm.step(inp, 1.0).state, HOLD)
        self.assertEqual(sm.step(helpers.fresh_inputs(2.0), HUGE).state, HOLD)


class CountingParse:
    def __init__(self):
        self.calls = 0
        self.real = feeds._parse

    def __call__(self, raw):
        self.calls += 1
        return self.real(raw)


class TestM1BoundedPoll(TempDir):
    def poll_once(self, content):
        path = os.path.join(self.dir, helpers.RUN_ID + ".jsonl")
        feed = PhoneFileFeed(self.clock, self.dir, helpers.RUN_ID)
        with open(path, "wb") as f:
            f.write(content)
        counter = CountingParse()
        with mock.patch.object(feeds, "_parse", counter):
            feed.poll()
        return feed, counter.calls

    def test_megabyte_of_newlines(self):
        feed, calls = self.poll_once(b"\n" * (1024 * 1024))
        self.assertEqual(calls, 0)
        self.assertLessEqual(feed.tail.offset, feeds.MAX_POLL_BYTES)
        self.assertLessEqual(feed.tail.last_lines, feeds.MAX_POLL_LINES)

    def test_megabyte_of_tiny_records(self):
        feed, calls = self.poll_once(b"{}\n" * (1024 * 1024 // 3))
        self.assertLessEqual(calls, feeds.MAX_POLL_LINES)
        self.assertLessEqual(feed.tail.offset, feeds.MAX_POLL_BYTES)

    def test_capped_poll_resumes_without_loss(self):
        path = os.path.join(self.dir, helpers.RUN_ID + ".jsonl")
        feed = PhoneFileFeed(self.clock, self.dir, helpers.RUN_ID)
        with open(path, "w") as f:
            for i in range(1, 2501):
                f.write(json.dumps(helpers.pose(i, float(i))) + "\n")
        polls = 0
        while feed.pose is None or feed.pose.value["seq"] != 2500:
            feed.poll()
            polls += 1
            self.assertLess(polls, 50)
        self.assertGreaterEqual(polls, 3)
        self.assertEqual(feed.order_violations, 0)
        self.assertEqual(feed.bad, 0)

    def test_limits_are_design_values(self):
        self.assertEqual(feeds.MAX_POLL_LINES, 1000)
        self.assertEqual(feeds.MAX_POLL_BYTES, 256 * 1024)


class TestL3TruncateRegrow(TempDir):
    def test_same_inode_truncate_and_regrow_resets(self):
        path = os.path.join(self.dir, helpers.RUN_ID + ".jsonl")
        feed = PhoneFileFeed(self.clock, self.dir, helpers.RUN_ID)
        with open(path, "w") as f:
            for i in range(1, 4):
                f.write(json.dumps(helpers.pose(i, float(i))) + "\n")
        feed.poll()
        ino = os.stat(path).st_ino
        # Same inode: truncate, then grow past the old offset with new content.
        with open(path, "r+") as f:
            f.truncate(0)
            f.seek(0)
            for i in range(10, 20):
                rec = helpers.pose(i, float(i))
                rec["traj_len_m"] = 123456.789
                f.write(json.dumps(rec) + "\n")
        self.assertEqual(os.stat(path).st_ino, ino)
        feed.poll()
        self.assertEqual(feed.tail.resets, 1)
        self.assertEqual(feed.bad, 0)  # no spliced half record
        self.assertEqual(feed.pose.value["seq"], 19)

    def test_partial_dropped_on_reset(self):
        path = os.path.join(self.dir, helpers.RUN_ID + ".jsonl")
        feed = PhoneFileFeed(self.clock, self.dir, helpers.RUN_ID)
        with open(path, "w") as f:
            f.write(json.dumps(helpers.pose(1, 1.0)) + "\n" + '{"partial": ')
        feed.poll()
        os.truncate(path, 0)
        with open(path, "a") as f:
            f.write(json.dumps(helpers.pose(5, 5.0)) + "\n")
        feed.poll()
        self.assertEqual(feed.pose.value["seq"], 5)


class TestRM1RejectedClears(TempDir):
    def test_bad_health_clears_health(self):
        phone = ScriptedPhoneFeed(self.clock, helpers.RUN_ID)
        self.assertTrue(phone.push(helpers.health(1, 1.0)))
        self.clock.advance(0.5)
        bad = helpers.health(2, 1.5, sigma=float("nan"))
        self.assertFalse(phone.push(bad))
        self.assertIsNone(phone.health)

    def test_unparsable_line_clears_both(self):
        path = os.path.join(self.dir, helpers.RUN_ID + ".jsonl")
        feed = PhoneFileFeed(self.clock, self.dir, helpers.RUN_ID)
        with open(path, "w") as f:
            f.write(json.dumps(helpers.pose(1, 1.0)) + "\n")
            f.write(json.dumps(helpers.health(2, 1.0)) + "\n")
        feed.poll()
        self.assertIsNotNone(feed.pose)
        with open(path, "a") as f:
            f.write('{"type":"health","sigma_m":NaN}\n')
        feed.poll()
        self.assertIsNone(feed.pose)
        self.assertIsNone(feed.health)

    def test_other_record_types_do_not_clear(self):
        phone = ScriptedPhoneFeed(self.clock, helpers.RUN_ID)
        phone.push(helpers.pose(1, 1.0))
        phone.push({"t": 1.0, "t_mono": 1.0, "seq": 2, "type": "imu",
                    "run_id": helpers.RUN_ID})
        self.assertIsNotNone(phone.pose)

    def test_bad_bearing_and_gate_clear(self):
        b = ScriptedBearingFeed(self.clock)
        b.push(helpers.bearing(1.0, 0.9, 1.0))
        b.push(helpers.bearing(1.0, 2.0, 2.0))
        self.assertIsNone(b.latest)
        g = ScriptedGateFeed(self.clock)
        g.push(helpers.gate("TREAT", 1.0))
        g.push(helpers.gate("GO", 2.0))
        self.assertIsNone(g.latest)

    def test_world_bad_health_holds_on_that_tick(self):
        w = SimWorld(self.dir)
        w.run_until(4.0)
        self.assertEqual(w.history[-1][1].state, SEARCH)
        w.phone_feed.push(helpers.health(10 ** 6, 10 ** 6, sigma=float("nan"),
                                         run_id=w.phone_feed.run_id))
        out = w.step()
        self.assertEqual(out.state, HOLD)
        self.assertTrue(any("health" in r for r in out.reasons), out.reasons)


class TestFileFeedPermissions(TempDir):
    def test_world_writable_bearing_file_refused(self):
        path = os.path.join(self.dir, "b.jsonl")
        with open(path, "w") as f:
            f.write("")
        os.chmod(path, 0o666)
        feed = JsonlFileFeed(self.clock, path, validate_bearing)
        with open(path, "a") as f:
            f.write(json.dumps(helpers.bearing(1.0, 0.9, 1.0)) + "\n")
        os.chmod(path, 0o666)
        feed.poll()
        self.assertIsNone(feed.latest)
        self.assertGreaterEqual(feed.tail.refused, 1)
        os.chmod(path, 0o644)
        with open(path, "a") as f:
            f.write(json.dumps(helpers.bearing(2.0, 0.9, 2.0)) + "\n")
        feed.poll()
        self.assertIsNotNone(feed.latest)


class Boom(Exception):
    pass


def raiser(*a, **k):
    raise Boom("injected")


class TestL1TickGuards(TempDir):
    def world_arrived(self):
        w = SimWorld(self.dir, sound_at=4.0, bearing_at=5.0)
        w.run_until(9.0)
        self.assertEqual(w.history[-1][1].state, ARRIVED)
        self.assertEqual(w.history[-1][1].mega_cmd, "TREAT")
        return w

    def check_fault(self, name, inject, undo):
        w = self.world_arrived()
        inject(w)
        err = io.StringIO()
        with redirect_stderr(err):
            out = w.step()
            out2 = w.step()
        self.assertEqual((out.state, out.mega_cmd), (HOLD, "HOLD"), name)
        self.assertEqual(out2.state, HOLD, name)
        self.assertGreaterEqual(w.runner.errors.get(name, 0), 1, (name, w.runner.errors))
        self.assertEqual(err.getvalue().count("\n"), 1, err.getvalue())  # rate limited
        undo(w)
        w.run_until(w.clock.now() + 3.0)
        self.assertNotEqual(w.history[-1][1].state, HOLD, name)

    def test_each_component_failure_holds_and_survives(self):
        cases = {
            "phone": ("phone_feed", "poll"),
            "bearing": ("bearing_feed", "poll"),
            "gate": ("gate_feed", "poll"),
            "audio": ("audio", "poll"),
            "trigger": ("trigger", "process"),
        }
        for name, (attr, meth) in cases.items():
            def inject(w, attr=attr, meth=meth):
                setattr(getattr(w, attr), meth, raiser)

            def undo(w, attr=attr, meth=meth):
                delattr(getattr(w, attr), meth)

            self.check_fault(name, inject, undo)

    def test_transport_read_and_write_failures(self):
        self.check_fault("link_read", lambda w: setattr(w.transport, "read", raiser),
                         lambda w: delattr(w.transport, "read"))
        self.check_fault("link_write", lambda w: setattr(w.transport, "write", raiser),
                         lambda w: delattr(w.transport, "write"))

    def test_reopen_after_transport_failure(self):
        w = self.world_arrived()
        good = w.transport
        broken = mock.Mock()
        broken.read.side_effect = Boom("gone")
        broken.write.side_effect = Boom("gone")
        w.link.transport = broken
        opened = []

        def reopen():
            opened.append(1)
            good.peer._boot()  # opening the port resets the Mega (DTR)
            return good

        w.runner.reopen = reopen
        with redirect_stderr(io.StringIO()):
            self.assertEqual(w.step().state, HOLD)
            w.run_until(w.clock.now() + 4.0)
        self.assertTrue(opened)
        self.assertIs(w.link.transport, good)
        self.assertNotEqual(w.history[-1][1].state, HOLD)

    def test_log_failure(self):
        w = self.world_arrived()
        w.runner.event_log_path = self.dir  # a directory: open() fails
        with redirect_stderr(io.StringIO()):
            w.machine.state  # noqa: B018
            out = w.step()
            # Force a state change so the logger runs.
            w.phone.die_at = 0.0
            w.run_until(w.clock.now() + 1.0)
        self.assertGreaterEqual(w.runner.errors.get("log", 0), 1)
        self.assertEqual(w.history[-1][1].state, HOLD)
        self.assertIn(out.state, (HOLD, ARRIVED))

    def test_trigger_events_bounded(self):
        w = SimWorld(self.dir)
        self.assertIsNotNone(w.runner.trigger_events.maxlen)


class TestL5ReplyFreshness(unittest.TestCase):
    def test_treat_needs_fresh_cmd_reply(self):
        from test_state_machine import to_arrived
        from helpers import bearing, fresh_inputs, gate
        sm = StateMachine()
        t, out = to_arrived(sm)
        self.assertEqual(out.mega_cmd, "TREAT")
        t_reply = t
        out = None
        now = t
        while now < t + 1.4:
            inp = fresh_inputs(now, bearing_rec=bearing(5.0, 0.9, now), sonar_cm=40.0,
                               gate_rec=gate("TREAT", now))
            inp = dataclasses.replace(inp, mega_reply=Stamped("TREAT", t_reply))
            out = sm.step(inp, now)
            now = round(now + 0.1, 9)
        self.assertEqual(out.mega_cmd, "TREAT")
        inp = fresh_inputs(t + 1.6, bearing_rec=bearing(5.0, 0.9, t + 1.6), sonar_cm=40.0,
                           gate_rec=gate("TREAT", t + 1.6))
        inp = dataclasses.replace(inp, mega_reply=Stamped("TREAT", t_reply))
        out = sm.step(inp, t + 1.6)
        self.assertEqual((out.state, out.mega_cmd), (HOLD, "HOLD"))
        self.assertTrue(any("reply" in r for r in out.reasons), out.reasons)

    def test_design_value(self):
        from controller.state_machine import Config
        self.assertEqual(Config().reply_fresh_s, 1.5)


class TestReviewMinors(unittest.TestCase):
    def test_non_finite_sigma_holds(self):
        from test_state_machine import to_search
        for sigma in (float("nan"), float("inf")):
            sm = StateMachine()
            t = to_search(sm)
            inp = dataclasses.replace(helpers.fresh_inputs(t),
                                      health=Stamped(helpers.health(1, 1.0, sigma=sigma), t))
            out = sm.step(inp, t)
            self.assertEqual(out.state, HOLD)
            self.assertTrue(any("health" in r for r in out.reasons))

    def test_triggered_stale_sonar_reason_names_sonar(self):
        from test_state_machine import to_triggered
        from helpers import bearing, fresh_inputs
        from controller.state_machine import SonarReading
        sm = StateMachine()
        t = to_triggered(sm)
        inp = fresh_inputs(t, bearing_rec=bearing(30.0, 0.9, t))
        inp = dataclasses.replace(inp, sonar=Stamped(SonarReading(300.0, True), t - 1.0))
        out = sm.step(inp, t)
        self.assertEqual(out.state, TRIGGERED)
        self.assertTrue(any("sonar" in r for r in out.reasons), out.reasons)

    def test_run_id_pattern_matches_receiver(self):
        text = (REPO / "apps/ios/receiver.py").read_text(encoding="utf-8")
        m = re.search(r'RUN_ID_RE\s*=\s*re\.compile\(r"([^"]+)"\)', text)
        self.assertIsNotNone(m)
        self.assertEqual(feeds.RUN_ID_RE.pattern, m.group(1))

    def test_silent_audio_holds(self):
        d = tempfile.mkdtemp(prefix="controller-silent-test-")
        self.addCleanup(shutil.rmtree, d, True)
        w = SimWorld(d)
        w.run_until(4.0)
        self.assertEqual(w.history[-1][1].state, SEARCH)
        w.audio.silent = True
        w.run_until(6.0)
        t_hold = next(t for t, o in w.history if t >= 4.0 and o.state == HOLD)
        self.assertLessEqual(t_hold - 4.0, 1.0 + 2 * w.tick_s + 1e-6)
        self.assertTrue(any("audio" in r for r in w.history[-1][1].reasons))


class TestL2Signals(TempDir):
    def test_handler_raises_keyboard_interrupt(self):
        import run
        with self.assertRaises(KeyboardInterrupt):
            run.interrupt_handler(signal.SIGTERM, None)

    def test_install_and_restore(self):
        import run
        old = run.install_signal_handlers()
        try:
            self.assertIs(signal.getsignal(signal.SIGTERM), run.interrupt_handler)
            if hasattr(signal, "SIGHUP"):
                self.assertIs(signal.getsignal(signal.SIGHUP), run.interrupt_handler)
        finally:
            run.restore_signal_handlers(old)
        self.assertIsNot(signal.getsignal(signal.SIGTERM), run.interrupt_handler)

    def test_live_loop_sends_hold_on_interrupt(self):
        import run
        from controller import audio as audio_mod
        from controller import clock as clock_mod
        from controller import serial_link
        from controller.fakes import FakeMega
        from controller.serial_link import FakeTransport

        clock = FakeClock(0.0)
        made = []

        def fake_serial(port, baud=115200):
            t = FakeTransport(FakeMega(clock))
            made.append(t)
            return t

        def fake_mic(c, **kw):
            return audio_mod.SyntheticAudioSource(clock)

        ticks = {"n": 0}

        def fake_sleep(dt):
            clock.advance(dt)
            ticks["n"] += 1
            if ticks["n"] == 5:
                raise KeyboardInterrupt  # what a SIGTERM now becomes

        with mock.patch.object(serial_link, "SerialTransport", fake_serial), \
                mock.patch.object(audio_mod, "MicAudioSource", fake_mic), \
                mock.patch.object(clock_mod, "MonotonicClock", lambda: clock), \
                mock.patch.object(run.time, "sleep", fake_sleep), \
                redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            code = run.main(["--port", "/dev/fake", "--run-id", "brain-x",
                             "--receiver-dir", self.dir, "--log-dir", self.dir])
        self.assertEqual(code, 0)
        self.assertEqual(made[0].written[-1], b"HOLD\n")
        self.assertIs(signal.getsignal(signal.SIGTERM), signal.SIG_DFL)


class TestBridgeFailureLogged(TempDir):
    def test_bridge_failure_counted_and_logged_once(self):
        from controller.serial_link import MegaLink
        from test_serial_link import ScriptedTransport
        t = ScriptedTransport()
        link = MegaLink(t, self.clock, self.dir, source="SYNTHETIC")
        err = io.StringIO()
        with mock.patch.object(link.bridge, "handle_line", side_effect=OSError("disk")), \
                redirect_stderr(err):
            for _ in range(5):
                t.chunks.append(protocol.encode_sonar(1, 10.0))
                link.poll()
        self.assertEqual(link.bridge_errors, 5)
        self.assertEqual(err.getvalue().count("\n"), 1)
        self.assertIn("bridge", err.getvalue())


if __name__ == "__main__":
    unittest.main()
