"""Regression tests for outside review findings (SYNTHETIC inputs only).

Each test drives the controller through its public surface on a FakeClock
and asserts that TREAT is not commanded on stale or rejected input.
"""

import shutil
import sys
import tempfile
import types
import unittest
from unittest import mock

import numpy as np

from controller.audio import MicAudioSource
from controller.fakes import SimWorld
from controller.state_machine import ARRIVED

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


if __name__ == "__main__":
    unittest.main()
