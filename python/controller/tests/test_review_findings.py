"""Regression tests for outside review findings (SYNTHETIC inputs only).

Each test drives the controller through its public surface on a FakeClock
and asserts that TREAT is not commanded on stale or rejected input.
"""

import json
import os
import shutil
import sys
import tempfile
import types
import unittest
from unittest import mock

import numpy as np

from controller.audio import MicAudioSource, SyntheticAudioSource
from controller.fakes import SIM_RUN_ID, FakeMega, SimWorld, SyntheticPhone
from controller.feeds import (MAX_RECORD_BYTES, JsonlFileFeed, PhoneFileFeed,
                              ScriptedPhoneFeed, validate_gate)
from controller.serial_link import FakeTransport
from controller.state_machine import (APPROACH, ARRIVED, HOLD, SEARCH,
                                      TRIGGERED)

TICK = 0.05


class FakeSoundDevice:
    """Stand-in for the sounddevice module: keeps the stream callback so a
    test can deliver microphone blocks on the FakeClock."""

    def __init__(self):
        self.callback = None
        mod = types.ModuleType("sounddevice")
        mod.InputStream = self._stream
        self.module = mod

    def _stream(self, callback=None, **kw):
        self.callback = callback
        return mock.Mock()

    def deliver(self, frame):
        self.callback(np.asarray(frame, dtype=np.float32).reshape(-1, 1),
                      len(frame), None, None)


class MicFeeder:
    """Moves due SYNTHETIC frames into the fake microphone callback, as a
    live capture thread would, once per world step."""

    def __init__(self, synthetic, sd):
        self.synthetic, self.sd = synthetic, sd
        self.alive = True

    def tick(self):
        if not self.alive:
            return
        for _, frame in self.synthetic.poll():
            self.sd.deliver(frame)


class TestMicStampedAtCapture(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="controller-review-test-")
        self.addCleanup(shutil.rmtree, self.dir, True)

    def test_queued_frames_after_stall_do_not_keep_treat(self):
        """Finding 1: frames queued before a loop stall, with the microphone
        dead during the stall, must not look fresh when polling resumes."""
        w = SimWorld(self.dir, tick_s=TICK, sound_at=4.0, bearing_at=5.0,
                     bearing_deg=5.0)
        sd = FakeSoundDevice()
        with mock.patch.dict(sys.modules, {"sounddevice": sd.module}):
            mic = MicAudioSource(w.clock)
            mic.start()
        feeder = MicFeeder(w.audio, sd)
        w.streams.append(feeder)
        w.runner.audio = mic
        w.run_until(12.0)
        self.assertEqual(w.history[-1][1].state, ARRIVED)
        self.assertEqual(w.history[-1][1].mega_cmd, "TREAT")
        # The microphone delivers a few more blocks, then dies; the loop
        # stalls for 3 s (SYNTHETIC) before it polls the queued blocks.
        w.clock.advance(0.1)
        feeder.tick()
        feeder.alive = False
        w.clock.advance(3.0 - TICK)
        out = w.step()
        self.assertNotEqual(out.mega_cmd, "TREAT", out)
        self.assertTrue(any("audio" in r for r in out.reasons), out.reasons)

    def test_poll_preserves_capture_time(self):
        from controller.clock import FakeClock
        clock = FakeClock(10.0)
        sd = FakeSoundDevice()
        with mock.patch.dict(sys.modules, {"sounddevice": sd.module}):
            mic = MicAudioSource(clock)
            mic.start()
        sd.deliver(np.zeros(mic.frame))
        clock.advance(2.0)
        sd.deliver(np.zeros(mic.frame))
        clock.advance(5.0)
        self.assertEqual([rx for rx, _ in mic.poll()], [10.0, 12.0])


class FileWriter:
    """Appends each pushed record to a JSONL file, as the phone receiver or
    a gate producer would; keeps the last record of each type."""

    def __init__(self, path, run_id=SIM_RUN_ID):
        self.path, self.run_id = path, run_id
        self.last = {}
        open(path, "w").close()

    def push(self, rec):
        self.last[rec["type"]] = rec
        self.write(json.dumps(rec) + "\n")

    def write(self, text):
        with open(self.path, "a", encoding="utf-8") as f:
            f.write(text)

    def oversized(self):
        self.write("x" * (MAX_RECORD_BYTES + 1) + "\n")


def newer(rec, k):
    return dict(rec, seq=rec["seq"] + 1000 + k, t_mono=rec["t_mono"] + 0.01 * (k + 1))


class TestRejectionKeepsStreamOrder(unittest.TestCase):
    """Finding 2: a rejected record after a valid one in the same poll must
    invalidate the feed; nothing earlier in the poll may undo it."""

    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="controller-review-test-")
        self.addCleanup(shutil.rmtree, self.dir, True)

    def arrived_world(self):
        w = SimWorld(self.dir, tick_s=TICK, sound_at=4.0, bearing_at=5.0,
                     bearing_deg=5.0)
        return w

    def assert_arrived_treat(self, w):
        w.run_until(12.0)
        self.assertEqual(w.history[-1][1].state, ARRIVED)
        self.assertEqual(w.history[-1][1].mega_cmd, "TREAT")

    def test_gate_file_valid_then_oversized_holds(self):
        w = self.arrived_world()
        writer = FileWriter(os.path.join(self.dir, "gate.jsonl"))
        os.chmod(writer.path, 0o600)
        gate_stream = [s for s in w.streams if s.feed is w.gate_feed][0]
        gate_stream.feed = writer
        w.runner.gate = feed = JsonlFileFeed(w.clock, writer.path, validate_gate)
        self.assert_arrived_treat(w)
        w.streams.remove(gate_stream)
        last = writer.last["gate"]
        writer.push(dict(last, t=last["t"] + 0.01))
        writer.oversized()
        out = w.step()
        self.assertNotEqual(out.mega_cmd, "TREAT", out)
        self.assertIsNone(feed.latest)
        out = w.step()  # rejected record came last: still invalid
        self.assertNotEqual(out.mega_cmd, "TREAT", out)
        self.assertIsNone(feed.latest)
        writer.push(dict(last, t=last["t"] + 0.02))
        w.step()
        self.assertIsNotNone(feed.latest)  # a later valid record restores it

    def test_phone_file_valid_then_oversized_holds(self):
        w = self.arrived_world()
        rdir = os.path.join(self.dir, "receiver")
        os.makedirs(rdir)
        writer = FileWriter(os.path.join(rdir, SIM_RUN_ID + ".jsonl"))
        w.streams.remove(w.phone)
        phone = SyntheticPhone(w.clock, writer)
        w.streams.insert(0, phone)
        w.runner.phone = feed = PhoneFileFeed(w.clock, rdir, SIM_RUN_ID)
        self.assert_arrived_treat(w)
        w.streams.remove(phone)
        writer.push(newer(writer.last["pose"], 0))
        writer.push(newer(writer.last["health"], 1))
        writer.oversized()
        out = w.step()
        self.assertNotEqual(out.mega_cmd, "TREAT", out)
        self.assertIsNone(feed.pose)
        self.assertIsNone(feed.health)
        out = w.step()
        self.assertNotEqual(out.mega_cmd, "TREAT", out)
        writer.push(newer(writer.last["pose"], 2))
        w.step()
        self.assertIsNotNone(feed.pose)


class QuietBootMega(FakeMega):
    """SYNTHETIC Mega whose boot reply comes only when the test calls
    boot(), as after a slow bootloader."""

    def _boot(self):
        self.state = "HOLD"

    def boot(self):
        FakeMega._boot(self)


class TestBootWait(unittest.TestCase):
    """Review item A: after open or reopen the laptop sends nothing until
    the boot reply or 3 s (DESIGN), and the machine stays in HOLD."""

    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="controller-review-test-")
        self.addCleanup(shutil.rmtree, self.dir, True)

    def test_nothing_sent_before_boot_reply(self):
        w = SimWorld(self.dir, tick_s=TICK, mega_cls=QuietBootMega)
        w.run_until(1.5)
        self.assertEqual(w.transport.written, [])
        self.assertTrue(all(out.state == HOLD and out.mega_cmd == "HOLD"
                            for _, out in w.history))
        w.mega.boot()
        w.step()
        self.assertEqual(w.transport.written, [b"HOLD\n", b"PING\n"])

    def test_no_boot_reply_sends_after_3s(self):
        w = SimWorld(self.dir, tick_s=TICK, mega_cls=QuietBootMega)
        w.run_until(2.95)
        self.assertEqual(w.transport.written, [])
        self.assertTrue(all(out.state == HOLD for _, out in w.history))
        w.run_until(3.05)
        self.assertEqual(w.transport.written, [b"HOLD\n", b"PING\n"])

    def test_reopen_waits_for_boot_reply(self):
        w = SimWorld(self.dir, tick_s=TICK)
        w.run_until(3.0)
        old = w.transport
        old.cut = True

        def read_fails():
            raise OSError("device gone")

        old.read = read_fails
        mega = QuietBootMega(w.clock)
        new = FakeTransport(mega)
        w.runner.reopen = lambda: new
        with mock.patch("sys.stderr"):
            w.step()
        self.assertIs(w.link.transport, new)
        w.run_until(w.clock.now() + 1.0)
        self.assertEqual(new.written, [])
        self.assertTrue(all(out.state == HOLD for _, out in w.history[-20:]))
        mega.boot()
        w.step()
        self.assertEqual(new.written, [b"HOLD\n", b"PING\n"])


class CrawlingPhone:
    """SYNTHETIC backlogged phone: a record every tick, but its phone time
    (t_mono) advances only `rate` seconds per laptop second, as when a
    Wi-Fi or TCP backlog drains old data."""

    def __init__(self, w, last, rate=0.01):
        self.w, self.rate = w, rate
        self.t0 = w.clock.now()
        self.last = dict(last)
        self.k = 0

    def tick(self):
        t_mono = self.last["pose"]["t_mono"] + 0.001 + self.rate * (
            self.w.clock.now() - self.t0)
        for kind in ("pose", "health"):
            self.k += 1
            rec = dict(self.last[kind], seq=self.last[kind]["seq"] + 1000 + self.k,
                       t_mono=t_mono)
            self.w.phone_feed.push(rec)


class TestLatePhoneDataIsStale(unittest.TestCase):
    """Review item B: a record whose phone time lags the laptop clock by
    more than the type's staleness threshold is stale, so HOLD."""

    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="controller-review-test-")
        self.addCleanup(shutil.rmtree, self.dir, True)

    def test_backlogged_phone_stops_treat(self):
        w = SimWorld(self.dir, tick_s=TICK, sound_at=4.0, bearing_at=5.0,
                     bearing_deg=5.0)
        w.run_until(12.0)
        self.assertEqual(w.history[-1][1].mega_cmd, "TREAT")
        last = {"pose": w.phone_feed.pose.value, "health": w.phone_feed.health.value}
        w.streams.remove(w.phone)
        w.streams.insert(0, CrawlingPhone(w, last))
        t0 = w.clock.now()
        w.run_until(t0 + 1.0)
        out = w.history[-1][1]
        self.assertNotEqual(out.mega_cmd, "TREAT", out)
        self.assertTrue(any(r.startswith("pose stale") for r in out.reasons),
                        out.reasons)

    def test_lag_counts_as_age(self):
        from controller.clock import FakeClock
        from helpers import RUN_ID, pose
        clock = FakeClock(100.0)
        feed = ScriptedPhoneFeed(clock, RUN_ID)
        self.assertTrue(feed.push(pose(1, 1.0)))
        self.assertAlmostEqual(clock.now() - feed.pose.rx, 0.0)
        clock.advance(10.0)
        self.assertTrue(feed.push(pose(2, 1.1)))  # phone time moved 0.1 s
        self.assertAlmostEqual(clock.now() - feed.pose.rx, 9.9)
        clock.advance(1.0)
        self.assertTrue(feed.push(pose(3, 1.0 + 11.0)))  # caught up
        self.assertAlmostEqual(clock.now() - feed.pose.rx, 0.0)


def nested(depth):
    return "[" * depth + "]" * depth


class TestNestingDepth(unittest.TestCase):
    """Review item C: deep nesting is rejected by an explicit depth limit
    (32, DESIGN), the same on every Python version."""

    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="controller-review-test-")
        self.addCleanup(shutil.rmtree, self.dir, True)

    def test_strict_loads_depth_limit(self):
        from controller import protocol
        self.assertEqual(protocol.strict_loads('{"a":%s}' % nested(31)),
                         {"a": json.loads(nested(31))})
        for depth in (32, 33, 32000):
            with self.assertRaises(ValueError, msg=depth):
                protocol.strict_loads('{"a":%s}' % nested(depth))

    def test_brackets_inside_strings_do_not_count(self):
        from controller import protocol
        text = json.dumps({"s": "[" * 100 + '\\"{' * 50, "t": "\\"})
        self.assertEqual(protocol.strict_loads(text)["t"], "\\")

    def test_deep_pose_and_gate_rejected(self):
        from controller.clock import FakeClock
        from helpers import RUN_ID, gate, pose
        clock = FakeClock(0.0)
        path = os.path.join(self.dir, RUN_ID + ".jsonl")
        open(path, "w").close()
        feed = PhoneFileFeed(clock, self.dir, RUN_ID)
        gpath = os.path.join(self.dir, "gate.jsonl")
        open(gpath, "w").close()
        os.chmod(gpath, 0o600)
        gfeed = JsonlFileFeed(clock, gpath, validate_gate)
        for k, depth in enumerate((33, 32000)):
            with open(path, "a") as f:
                f.write(json.dumps(pose(2 * k + 1, 1.0 + k)) + "\n")
                f.write(json.dumps(pose(2 * k + 2, 1.5 + k))[:-1]
                        + ',"x":%s}\n' % nested(depth))
            with open(gpath, "a") as f:
                f.write(json.dumps(gate("TREAT", 1.0 + k)) + "\n")
                f.write(json.dumps(gate("TREAT", 1.5 + k))[:-1]
                        + ',"x":%s}\n' % nested(depth))
            clock.advance(0.1)
            feed.poll()
            gfeed.poll()
            self.assertIsNone(feed.pose, depth)
            self.assertIsNone(gfeed.latest, depth)


class TestRecoverWithContinuousSound(unittest.TestCase):
    """Review item D: after a fault in APPROACH, HOLD and then SEARCH must
    pick up a sound that is still on, not wait for a new trigger edge."""

    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="controller-review-test-")
        self.addCleanup(shutil.rmtree, self.dir, True)

    def world(self):
        w = SimWorld(self.dir, tick_s=TICK, sound_at=4.0, bearing_at=5.0,
                     bearing_deg=5.0, approach_cm_s=20.0)
        # Continuous SYNTHETIC tone from 4.0 s: never quiet, so never re-arms.
        w.audio = SyntheticAudioSource(w.clock, onset_s=4.0, burst_on_s=1000.0,
                                       burst_off_s=0.0)
        w.audio.start()
        w.runner.audio = w.audio
        return w

    def test_recovers_after_fault_in_approach(self):
        w = self.world()
        w.run_until(5.5)
        self.assertEqual(w.history[-1][1].state, APPROACH)
        def boom():
            raise RuntimeError("injected")
        w.bearing_feed.poll = boom
        with mock.patch("sys.stderr"):
            self.assertEqual(w.step().state, HOLD)
        del w.bearing_feed.poll
        t_fault = w.clock.now()
        w.run_until(t_fault + 2.2)
        self.assertIn(w.history[-1][1].state, (SEARCH, TRIGGERED, APPROACH))
        w.run_until(t_fault + 3.0)
        states = [out.state for t, out in w.history if t > t_fault]
        self.assertIn(TRIGGERED, states)
        self.assertIn(APPROACH, states)
        # TREAT only ever in ARRIVED.
        for _, out in w.history:
            if out.mega_cmd == "TREAT":
                self.assertEqual(out.state, ARRIVED)

    def test_quiet_search_still_needs_sound(self):
        w = SimWorld(self.dir, tick_s=TICK, bearing_at=1.0)
        w.run_until(8.0)
        self.assertTrue(all(out.state in (HOLD, SEARCH) for _, out in w.history))


if __name__ == "__main__":
    unittest.main()
