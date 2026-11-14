"""Mono energy trigger on SYNTHETIC audio, plus the mic source guard."""

import io
import sys
import unittest
from contextlib import redirect_stderr, redirect_stdout
from unittest import mock

import numpy as np

from controller.audio import (EnergyTrigger, MicAudioSource, MicUnavailable,
                              SyntheticAudioSource)
from controller.clock import FakeClock

SR, FRAME = 16000, 512
FD = FRAME / SR  # 32 ms per frame (DESIGN)


def run(source, clock, trigger, seconds, dt=0.05):
    events = []
    for _ in range(int(round(seconds / dt))):
        clock.advance(dt)
        for rx, frame in source.poll():
            ev = trigger.process(frame, rx)
            if ev:
                events.append(ev)
    return events


def make(seed=1, **kw):
    clock = FakeClock(0.0)
    src = SyntheticAudioSource(clock, sr=SR, frame=FRAME, seed=seed, **kw)
    src.start()
    return clock, src, EnergyTrigger(SR, FRAME)


class TestTrigger(unittest.TestCase):
    def test_fires_after_onset_with_persistence_not_before(self):
        for seed in range(20):
            onset = 1.0 + 0.137 * seed
            clock, src, trig = make(seed=seed, onset_s=onset, burst_on_s=5.0)
            events = run(src, clock, trig, onset + 1.0)
            self.assertEqual(len(events), 1, seed)
            t = events[0].t
            # Persistence: at least 3 frames after onset (one may straddle).
            self.assertGreaterEqual(t, onset + (trig.persist - 1) * FD, seed)
            self.assertLessEqual(t, onset + (trig.persist + 1) * FD + 1e-9, seed)

    def test_no_trigger_without_onset(self):
        for seed in range(10):
            clock, src, trig = make(seed=seed, onset_s=None)
            self.assertEqual(run(src, clock, trig, 10.0), [], seed)

    def test_short_burst_below_persistence_does_not_fire(self):
        # 2 frames of tone, frame aligned: below the 3 frame persistence.
        clock, src, trig = make(onset_s=FD * 40, burst_on_s=FD * 2,
                                burst_off_s=FD * 20)
        self.assertEqual(run(src, clock, trig, 4.0), [])

    def test_repeated_bursts_fire_once_each(self):
        clock, src, trig = make(onset_s=1.0, burst_on_s=0.3, burst_off_s=0.5)
        events = run(src, clock, trig, 1.0 + 0.8 * 4 - 0.1)
        self.assertEqual(len(events), 4)

    def test_out_of_band_tone_does_not_fire(self):
        for hz in (400.0, 7500.0):
            clock, src, trig = make(onset_s=1.0, burst_hz=hz, burst_on_s=5.0)
            self.assertEqual(run(src, clock, trig, 4.0), [], hz)

    def test_silent_source_never_triggers(self):
        clock, src, trig = make(onset_s=1.0, silent=True)
        self.assertEqual(run(src, clock, trig, 4.0), [])
        self.assertTrue(trig.fresh(clock.now()))  # frames arrive, all silent
        self.assertGreater(trig.silent_frames, 0)

    def test_below_floor_never_triggers(self):
        clock, src, trig = make(onset_s=1.0, noise_amp=1e-6, burst_amp=5e-5)
        self.assertEqual(run(src, clock, trig, 4.0), [])

    def test_stale_source_never_triggers(self):
        clock, src, trig = make(onset_s=2.0, stop_at_s=1.0, burst_on_s=5.0)
        self.assertEqual(run(src, clock, trig, 4.0), [])
        self.assertFalse(trig.fresh(clock.now()))
        self.assertFalse(trig.fresh(1.0 + 1.01))
        self.assertTrue(trig.fresh(1.0))

    def test_gap_resets_persistence(self):
        trig = EnergyTrigger(SR, FRAME)
        rng = np.random.default_rng(0)
        t = 0.0
        for _ in range(20):
            t += FD
            trig.process((0.01 * rng.standard_normal(FRAME)).astype(np.float32), t)
        tone = (0.05 * np.sin(2 * np.pi * 3000 * np.arange(FRAME) / SR)).astype(np.float32)
        self.assertIsNone(trig.process(tone, t + FD))
        self.assertIsNone(trig.process(tone, t + 2 * FD))
        # A 1.5 s gap: the source was stale; persistence restarts.
        self.assertIsNone(trig.process(tone, t + 1.5))
        self.assertIsNone(trig.process(tone, t + 1.5 + FD))
        self.assertIsNotNone(trig.process(tone, t + 1.5 + 2 * FD))

    def test_non_finite_and_wrong_size_frames_ignored(self):
        trig = EnergyTrigger(SR, FRAME)
        bad = np.full(FRAME, np.nan, dtype=np.float32)
        self.assertIsNone(trig.process(bad, 0.1))
        self.assertIsNone(trig.process(np.zeros(10, dtype=np.float32), 0.2))
        self.assertIsNone(trig.last_rx)
        self.assertEqual(trig.bad_frames, 2)

    def test_design_values(self):
        trig = EnergyTrigger(SR, FRAME)
        self.assertEqual((trig.band_lo, trig.band_hi), (1500.0, 6000.0))
        self.assertEqual(trig.ratio, 4.0)
        self.assertEqual(trig.persist, 3)
        self.assertEqual(trig.rms_floor, 1e-4)
        self.assertEqual(trig.stale_s, 1.0)


class TestMicSource(unittest.TestCase):
    def test_missing_sounddevice_is_clear(self):
        with mock.patch.dict(sys.modules, {"sounddevice": None}):
            src = MicAudioSource(FakeClock(0.0))
            with self.assertRaises(MicUnavailable) as cm:
                src.start()
        self.assertIn(".venv/bin/python -m pip install sounddevice", str(cm.exception))

    def test_try_mic_exits_cleanly_without_sounddevice(self):
        import try_mic
        out, err = io.StringIO(), io.StringIO()
        with mock.patch.dict(sys.modules, {"sounddevice": None}):
            with redirect_stdout(out), redirect_stderr(err):
                code = try_mic.main(["--seconds", "1"])
        self.assertEqual(code, 2)
        self.assertIn("pip install sounddevice", err.getvalue())

    def test_try_mic_synthetic_labels_every_line(self):
        import try_mic
        out = io.StringIO()
        with redirect_stdout(out):
            code = try_mic.main(["--synthetic", "--seconds", "4"])
        self.assertEqual(code, 0)
        text = out.getvalue().strip().splitlines()
        self.assertTrue(text)
        self.assertTrue(all(line.startswith("SYNTHETIC") for line in text), text)
        self.assertTrue(any("trigger" in line for line in text))


class _ZeroStartMic:
    """Fake mic: the first 4 frames are digital zero (as the MacBook Air
    built-in mic gave on Sat Nov 14), then low room noise. SYNTHETIC."""

    instances = []

    def __init__(self, clock, sr=SR, frame=FRAME, device=None):
        self.clock, self.sr, self.frame, self.device = clock, sr, frame, device
        self.k = 0
        self.rng = np.random.default_rng(0)
        _ZeroStartMic.instances.append(self)

    def start(self):
        self.t0 = self.clock.now()

    def stop(self):
        pass

    def poll(self):
        out = []
        due = int((self.clock.now() - self.t0) / FD + 1e-9)
        while self.k < due:
            if self.k < 4:
                x = np.zeros(self.frame, dtype=np.float32)
            else:
                x = (1e-3 * self.rng.standard_normal(self.frame)).astype(np.float32)
            self.k += 1
            # Never stamped after the clock, as the real callback is.
            out.append((min(self.t0 + self.k * FD, self.clock.now()), x))
        return out


class TryMicWarmupTest(unittest.TestCase):
    def _run_mic(self, argv):
        import try_mic
        clock = FakeClock(100.0)
        _ZeroStartMic.instances = []
        out = io.StringIO()
        with mock.patch.object(try_mic, "MicAudioSource", _ZeroStartMic), \
                mock.patch.object(try_mic, "MonotonicClock", lambda: clock), \
                mock.patch.object(try_mic.time, "sleep", clock.advance), \
                redirect_stdout(out):
            code = try_mic.main(argv)
        self.assertEqual(code, 0)
        return out.getvalue()

    def test_default_warmup_drops_startup_zero_frames(self):
        text = self._run_mic(["--seconds", "3"])
        self.assertIn("0 silent frames", text)
        # Frames end-stamped at 32 ms steps: 7 of them end before 0.25 s.
        self.assertIn("7 warm-up frames discarded", text)
        self.assertIn("warm-up 0.25 s", text)

    def test_warmup_zero_counts_startup_frames_as_silent(self):
        text = self._run_mic(["--seconds", "3", "--warmup", "0"])
        self.assertIn("4 silent frames", text)
        self.assertIn("0 warm-up frames discarded", text)

    def test_numeric_device_is_an_index_and_text_is_a_name(self):
        self._run_mic(["--seconds", "1", "--device", "0"])
        self.assertEqual(_ZeroStartMic.instances[-1].device, 0)
        self._run_mic(["--seconds", "1", "--device", "MacBook Air Microphone"])
        self.assertEqual(_ZeroStartMic.instances[-1].device, "MacBook Air Microphone")
        self._run_mic(["--seconds", "1"])
        self.assertIsNone(_ZeroStartMic.instances[-1].device)

    def _rejects(self, argv, needle):
        import try_mic
        err = io.StringIO()
        with redirect_stderr(err), self.assertRaises(SystemExit):
            try_mic.main(argv)
        self.assertIn(needle, err.getvalue())

    def test_negative_warmup_is_rejected(self):
        self._rejects(["--synthetic", "--warmup", "-1"],
                      "warm-up must be 0 or more seconds")

    def test_warmup_that_drops_every_frame_is_rejected(self):
        self._rejects(["--synthetic", "--warmup", "inf"], "finite")
        self._rejects(["--synthetic", "--seconds", "2", "--warmup", "2"],
                      "shorter than --seconds")

    def test_non_ascii_digit_device_is_a_name_not_a_crash(self):
        import try_mic
        self.assertEqual(try_mic._device("²"), "²")
        self.assertEqual(try_mic._device(" 3 "), 3)

    def test_summary_counts_processed_frames(self):
        text = self._run_mic(["--seconds", "3"])
        made = _ZeroStartMic.instances[-1].k
        self.assertGreater(made, 90)
        self.assertIn("7 warm-up frames discarded, %d frames processed" % (made - 7), text)
        self.assertNotIn("stale", text)

    def test_overridden_warmup_is_not_labelled_design(self):
        self.assertIn("warm-up 0.25 s (DESIGN)", self._run_mic(["--seconds", "1"]))
        text = self._run_mic(["--seconds", "1", "--warmup", "0"])
        self.assertIn("warm-up 0.00 s (set by --warmup)", text)


if __name__ == "__main__":
    unittest.main()
