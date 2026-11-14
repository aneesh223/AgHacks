"""Mono audio sources and the insect band energy trigger.

AudioSource interface: start(), poll() -> list of (rx_time, frame), stop().
Frames are float32 mono arrays of `frame` samples at `sr` Hz; rx_time is
on the controller's injected clock.

- SyntheticAudioSource: SYNTHETIC seeded noise plus in-band tone bursts
  with a known onset, generated on the injected clock. Never a recording.
- MicAudioSource: the laptop default microphone through sounddevice,
  imported lazily. If it is missing, start() raises MicUnavailable with
  the install command. UNTESTED: no real-mic result is claimed.

EnergyTrigger (all values DESIGN): band energy in 1.5 to 6 kHz (the jar
listening band in python/push/acoustic) from a Hann windowed FFT of each
frame, compared with the median of the last 32 quiet frames. It fires
once when the ratio is at least 4.0 for 3 consecutive frames, after at
least 8 background frames, and re-arms after 3 quiet frames. A frame
with RMS under 1e-4 is silent: it never counts and never updates the
background. A gap of more than 1.0 s between frames (stale source)
restarts the persistence count, and with no frames nothing can fire.
active(now) is True while the sound is still on (persistence met on the
latest fresh frames), whether or not the one-shot event has re-armed.
"""

import math
import threading
from collections import deque
from dataclasses import dataclass

import numpy as np

from .protocol import is_num

SOUNDDEVICE_HINT = ("sounddevice is not installed. Install it into the repo "
                    "venv: .venv/bin/python -m pip install sounddevice")

SR = 16000       # DESIGN
FRAME = 512      # DESIGN, 32 ms at 16 kHz


class MicUnavailable(RuntimeError):
    pass


@dataclass(frozen=True)
class TriggerEvent:
    t: float          # rx time of the frame that completed persistence
    ratio: float      # band energy over background at that frame
    band_energy: float


class EnergyTrigger:
    def __init__(self, sr=SR, frame=FRAME, band=(1500.0, 6000.0), ratio=4.0,
                 persist=3, rms_floor=1e-4, stale_s=1.0, bg_frames=32,
                 warmup=8):
        self.sr, self.frame = int(sr), int(frame)
        self.band_lo, self.band_hi = float(band[0]), float(band[1])
        self.ratio, self.persist = float(ratio), int(persist)
        self.rms_floor, self.stale_s = float(rms_floor), float(stale_s)
        self.warmup = int(warmup)
        self.bg = deque(maxlen=int(bg_frames))
        freqs = np.fft.rfftfreq(self.frame, 1.0 / self.sr)
        self._band = (freqs >= self.band_lo) & (freqs <= self.band_hi)
        self._win = np.hanning(self.frame).astype(np.float64)
        self.count = 0
        self.armed = True
        self.quiet_run = 0
        self.last_rx = None        # any frame
        self.last_live_rx = None   # last non-silent frame
        self.last_above_rx = None  # latest above-ratio frame meeting persistence
        self.silent_frames = 0
        self.bad_frames = 0
        self.events = 0

    def fresh(self, now):
        return self.last_rx is not None and 0 <= now - self.last_rx <= self.stale_s

    def active(self, now):
        """True while the sound is on: the last persist or more frames were
        all above the ratio and the last of them is fresh. Lets SEARCH pick
        up a sound that is still on after a fault, with no new edge."""
        return (self.count >= self.persist and self.last_live_rx is not None
                and 0 <= now - self.last_live_rx <= self.stale_s)

    def band_energy(self, x):
        spec = np.fft.rfft(x * self._win)
        return float(np.sum(np.abs(spec[self._band]) ** 2) / self.frame)

    def process(self, frame, rx):
        """Feed one frame received at rx. Returns TriggerEvent or None."""
        x = np.asarray(frame, dtype=np.float64).reshape(-1)
        if (x.size != self.frame or not np.all(np.isfinite(x))
                or not is_num(rx)):
            self.bad_frames += 1
            return None
        if self.last_rx is not None and rx - self.last_rx > self.stale_s:
            self.count = 0  # stale gap: persistence restarts
        self.last_rx = rx
        rms = float(np.sqrt(np.mean(x * x)))
        if rms < self.rms_floor:
            self.silent_frames += 1
            self.count = 0
            return None
        self.last_live_rx = rx
        e = self.band_energy(x)
        if len(self.bg) < self.warmup:
            self.bg.append(e)
            return None
        bg = max(float(np.median(self.bg)), 1e-20)
        r = e / bg
        if r >= self.ratio:
            self.quiet_run = 0
            self.count += 1
            if self.count >= self.persist:
                self.last_above_rx = rx
            if self.armed and self.count >= self.persist:
                self.armed = False
                self.events += 1
                return TriggerEvent(rx, r, e)
            return None
        self.count = 0
        self.quiet_run += 1
        if self.quiet_run >= self.persist:
            self.armed = True
        self.bg.append(e)
        return None


class SyntheticAudioSource:
    """SYNTHETIC audio on the injected clock.

    Frame k covers [t0 + k*fd, t0 + (k+1)*fd) after start() at t0 and is
    delivered once the clock passes its end, stamped with that end time.
    White noise of RMS noise_amp; from onset_s (seconds after start) a
    burst_hz tone of amplitude burst_amp, on for burst_on_s and off for
    burst_off_s, repeating. silent=True delivers zeros. stop_at_s (seconds
    after start) stops delivery: a stale source.
    """

    label = "SYNTHETIC"

    def __init__(self, clock, sr=SR, frame=FRAME, seed=0, onset_s=None,
                 burst_hz=3000.0, burst_amp=0.05, noise_amp=0.01,
                 burst_on_s=0.3, burst_off_s=0.2, silent=False, stop_at_s=None,
                 max_frames_per_poll=256):
        self.clock = clock
        self.sr, self.frame = int(sr), int(frame)
        self.rng = np.random.default_rng(seed)
        self.onset_s, self.burst_hz = onset_s, float(burst_hz)
        self.burst_amp, self.noise_amp = float(burst_amp), float(noise_amp)
        self.burst_on_s, self.burst_off_s = float(burst_on_s), float(burst_off_s)
        self.silent, self.stop_at_s = silent, stop_at_s
        self.max_frames = int(max_frames_per_poll)
        self.t0 = None
        self.k = 0

    def start(self):
        self.t0 = self.clock.now()
        self.k = 0

    def stop(self):
        self.stop_at_s = -1.0

    def _frame(self, k):
        n = np.arange(self.frame) + k * self.frame
        t = n / self.sr
        if self.silent:
            return np.zeros(self.frame, dtype=np.float32)
        x = self.noise_amp * self.rng.standard_normal(self.frame)
        if self.onset_s is not None:
            rel = t - self.onset_s
            period = self.burst_on_s + self.burst_off_s
            on = (rel >= 0) & (np.mod(np.maximum(rel, 0), period)
                               < self.burst_on_s - 1e-12)
            x = x + on * self.burst_amp * np.sin(2 * np.pi * self.burst_hz * t)
        return x.astype(np.float32)

    def poll(self):
        if self.t0 is None:
            return []
        fd = self.frame / self.sr
        now = self.clock.now() - self.t0
        due = int(math.floor(now / fd + 1e-9))
        if self.stop_at_s is not None:
            due = min(due, int(math.floor(self.stop_at_s / fd + 1e-9)))
        if due - self.k > self.max_frames:
            self.k = due - self.max_frames
        out = []
        clock_now = self.clock.now()
        while self.k < due:
            # Stamped at its end time, never later than the clock (float noise).
            rx = min(self.t0 + (self.k + 1) * fd, clock_now)
            out.append((rx, self._frame(self.k)))
            self.k += 1
        return out


class MicAudioSource:
    """Laptop default microphone (UNTESTED). Each frame is stamped with the
    injected clock in the capture callback, and poll() returns that capture
    time, so frames queued before a loop stall still look as old as they
    are; a bounded queue drops the oldest."""

    label = "UNTESTED"

    def __init__(self, clock, sr=SR, frame=FRAME, device=None, max_queue=64):
        self.clock = clock
        self.sr, self.frame, self.device = int(sr), int(frame), device
        self.q = deque(maxlen=int(max_queue))
        self.lock = threading.Lock()
        self.stream = None
        self.status_errors = 0

    def start(self):
        try:
            import sounddevice as sd  # lazy: tests run without it
        except ImportError:
            raise MicUnavailable(SOUNDDEVICE_HINT)
        if sd is None:
            raise MicUnavailable(SOUNDDEVICE_HINT)

        def callback(indata, frames, time_info, status):
            if status:
                self.status_errors += 1
            rx = self.clock.now()
            with self.lock:
                self.q.append((rx, np.array(indata[:, 0], dtype=np.float32,
                                            copy=True)))

        self.stream = sd.InputStream(samplerate=self.sr, channels=1,
                                     blocksize=self.frame, dtype="float32",
                                     device=self.device, callback=callback)
        self.stream.start()

    def poll(self):
        with self.lock:
            frames = list(self.q)
            self.q.clear()
        return frames

    def stop(self):
        if self.stream is not None:
            self.stream.stop()
            self.stream.close()
            self.stream = None
