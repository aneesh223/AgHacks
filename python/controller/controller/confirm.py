"""PROPOSED opt in classifier confirmation of the energy trigger.

UNTESTED on a live microphone, outdoors, and against the phone. Off unless
run.py or try_mic.py gets --confirm-classifier; without it the Runner never
creates a Confirmer and nothing here runs.

After the energy trigger fires (the machine is already TRIGGERED and the stop
is already immediate), the Confirmer collects the next WINDOW_S of audio
(frames received after the trigger frame), hands the samples to an injected
classifier off the control loop, and reports one ConfirmResult:

- CONFIRMED: the classifier named a class (its own frozen abstain rule passed)
  that is on the target allowlist (DEFAULT_TARGETS, the insect classes, or
  --confirm-labels). The Runner stays TRIGGERED and allows APPROACH.
- SECOND_WINDOW: the first window was No call with reason below_threshold
  (only that reason). One more WINDOW_S is collected from the poll time and
  classified with the same rule; its result is final. Worst case wait from the
  trigger: 2 * (WINDOW_S + TIMEOUT_S) plus one loop tick.
- NOT_CONFIRMED: No call for any reason, a class off the allowlist
  (not_a_target:<label>), a classifier error, a malformed
  verdict, a busy worker, a hole of more than MAX_GAP_S between frames (never
  classified), or no result by start + WINDOW_S + TIMEOUT_S. The
  Runner returns TRIGGERED to SEARCH.
  A result found after its window's deadline is a timeout, even if the job
  finished during a loop stall.
- CANCELLED: the machine left TRIGGERED first (HOLD on stale or missing audio,
  or an operator resume). No state change comes from it.

The classifier is a callable (samples float32 mono, sample_rate) -> Verdict.
It runs through `submit(fn) -> Future`: thread_submit (live: a daemon thread,
the loop only polls done()) or inline_submit (SYNTHETIC simulation on a
FakeClock, and tests). At most one classification runs at a time; a window
that fills while an old job is still running is NOT_CONFIRMED ("classifier
busy"), never queued.
"""

import math
import threading
import time
from collections import Counter
from concurrent.futures import Future
from dataclasses import dataclass
from typing import Optional

import numpy as np

WINDOW_S = 5.0    # DESIGN, one pest-sound-m3 model window
TIMEOUT_S = 2.0   # DESIGN, after the window's audio is due
MAX_GAP_S = 0.25  # DESIGN, a larger hole between frames (dropped audio) is not one window
HOLDOFF_S = 10.0  # DESIGN, after a release "sound still on" alone does not retrigger
HOLDOFF_QUIET_S = 1.0  # DESIGN, during the hold off an event needs this long without a persistent frame
# The insect classes pest-sound-m3 names (PestSoundLabels.json); a test keeps
# them in the labels file and off the never-name list.
DEFAULT_TARGETS = ("cicada", "cricket", "flying_insect", "grasshopper", "katydid")
# From apps/ios/Models/PestSoundLabels.json abstain.never_name (a test keeps
# them equal). Checked again here so no classifier can confirm them.
NEVER_NAME = ("deer", "wild_boar")

CONFIRMED = "CONFIRMED"
NOT_CONFIRMED = "NOT_CONFIRMED"
CANCELLED = "CANCELLED"
SECOND_WINDOW = "SECOND_WINDOW"

IDLE, COLLECTING, INFERRING, DONE = "idle", "collecting", "inferring", "confirmed"


@dataclass(frozen=True)
class Verdict:
    """An injected classifier's answer. label None means No call."""
    label: Optional[str]
    name: Optional[str]           # display name
    probability: Optional[float]  # calibrated, 0 to 1
    reason: Optional[str]         # why No call


@dataclass(frozen=True)
class ConfirmResult:
    outcome: str
    label: Optional[str]
    name: Optional[str]
    probability: Optional[float]
    reason: Optional[str]
    window_s: float               # audio seconds handed to the classifier
    infer_s: Optional[float]      # wall seconds inside the classifier
    t_start: float                # trigger time on the controller clock
    t_result: float
    window_index: int = 1         # 1, or 2 for the second window


def inline_submit(fn):
    """Run fn now (SYNTHETIC simulation and tests only)."""
    f = Future()
    try:
        f.set_result(fn())
    except BaseException as e:  # reported as a classifier error
        f.set_exception(e)
    return f


def thread_submit(fn):
    """Run fn on a daemon thread; a stuck classifier never blocks exit."""
    f = Future()

    def work():
        try:
            f.set_result(fn())
        except BaseException as e:
            f.set_exception(e)

    threading.Thread(target=work, name="confirm-classifier", daemon=True).start()
    return f


def _check_verdict(v):
    """None if v is a well formed Verdict, else what is wrong."""
    if not isinstance(v, Verdict):
        return "not a Verdict: %s" % type(v).__name__
    if v.label is None:
        return None
    if not isinstance(v.label, str) or not v.label:
        return "bad label"
    p = v.probability
    if isinstance(p, bool) or not isinstance(p, (int, float)) or not math.isfinite(p) \
            or not 0.0 <= p <= 1.0:
        return "bad probability %r" % (p,)
    return None


class Confirmer:
    def __init__(self, classify, sr, window_s=WINDOW_S, timeout_s=TIMEOUT_S,
                 submit=thread_submit, model="pest-sound-m3", targets=DEFAULT_TARGETS,
                 second_window=True):
        self.classify = classify
        self.sr = int(sr)
        self.window_s, self.timeout_s = float(window_s), float(timeout_s)
        self.n = int(round(self.window_s * self.sr))
        self.submit = submit
        self.model = model
        self.targets = tuple(targets)
        if not self.targets or any(t in NEVER_NAME for t in self.targets):
            raise ValueError("targets must be non-empty and never a never-name class: %r"
                             % (self.targets,))
        self.second_window = bool(second_window)
        self.state = IDLE
        self.counts = Counter()
        self._job = None        # the last submitted Future, possibly still running
        self._fail = None       # NOT_CONFIRMED reason known without classifying
        self._reset_window()

    def _reset_window(self):
        self.t0 = None          # this window's start
        self.t_trigger = None
        self.window_index = 1
        self.last_rx = None
        self.chunks, self.have = [], 0
        self.samples = None

    @property
    def pending(self):
        return self.state in (COLLECTING, INFERRING)

    @property
    def confirmed(self):
        return self.state == DONE

    def start(self, t0, frames=()):
        """Begin a window at trigger time t0. frames: (rx, frame) already
        polled this tick; only those received after t0 are kept."""
        if self.state != IDLE:
            return False
        self._reset_window()
        self.t0 = self.last_rx = self.t_trigger = float(t0)
        self.state = COLLECTING
        for rx, frame in frames:
            self.feed(rx, frame)
        return True

    def feed(self, rx, frame):
        if self.state != COLLECTING or not rx > self.t0:
            return
        gap = rx - self.last_rx > MAX_GAP_S + 1e-9
        self.last_rx = rx
        if gap:
            self.state, self._fail = INFERRING, "audio gap"
            return
        x = np.asarray(frame, dtype=np.float32).reshape(-1)
        take = min(len(x), self.n - self.have)
        self.chunks.append(x[:take])
        self.have += take
        if self.have >= self.n:
            self._submit()

    def _submit(self):
        self.samples = np.concatenate(self.chunks)
        self.chunks = []
        self.state = INFERRING
        if self._job is not None and not self._job.done():
            self._fail = "classifier busy"
            return
        samples, sr, classify = self.samples, self.sr, self.classify

        def job():
            t = time.perf_counter()
            v = classify(samples, sr)
            return v, time.perf_counter() - t

        self._job = self.submit(job)

    def _finish(self, now, outcome, verdict=None, reason=None, infer_s=None):
        v = verdict
        res = ConfirmResult(
            outcome=outcome,
            label=v.label if outcome == CONFIRMED else None,
            name=v.name if outcome == CONFIRMED else None,
            probability=float(v.probability) if outcome == CONFIRMED else None,
            reason=reason,
            window_s=(self.have if self.samples is None else len(self.samples)) / self.sr,
            infer_s=infer_s, t_start=self.t_trigger, t_result=now,
            window_index=self.window_index)
        self.counts[outcome] += 1
        if outcome == NOT_CONFIRMED:
            self.counts["reason " + str(reason).split(":")[0]] += 1
        if outcome == SECOND_WINDOW:
            # Keep the trigger time; collect a fresh window from now.
            self.t0 = self.last_rx = now
            self.chunks, self.have, self.samples = [], 0, None
            self.window_index = 2
            self.state = COLLECTING
            return res
        self.state = DONE if outcome == CONFIRMED else IDLE
        self._fail = None
        self._reset_window()
        return res

    def poll(self, now):
        """The result once it is known, else None."""
        if not self.pending:
            return None
        if self.state == INFERRING and self._fail:
            return self._finish(now, NOT_CONFIRMED, reason=self._fail)
        if now - self.t0 >= self.window_s + self.timeout_s - 1e-9:
            # Checked first: a result found after the deadline is overdue.
            return self._finish(now, NOT_CONFIRMED, reason="timeout")
        if self.state == INFERRING and self._job.done():
            try:
                v, infer_s = self._job.result()
            except Exception as e:
                return self._finish(now, NOT_CONFIRMED,
                                    reason="classifier error: %r" % (e,))
            why = _check_verdict(v)
            if why:
                return self._finish(now, NOT_CONFIRMED, reason="classifier error: " + why,
                                    infer_s=infer_s)
            if v.label is None:
                if (v.reason == "below_threshold" and self.second_window
                        and self.window_index == 1):
                    return self._finish(now, SECOND_WINDOW, reason=v.reason,
                                        infer_s=infer_s)
                return self._finish(now, NOT_CONFIRMED, reason=v.reason or "no_call",
                                    infer_s=infer_s)
            if v.label in NEVER_NAME:
                return self._finish(now, NOT_CONFIRMED, reason="unreliable_class",
                                    infer_s=infer_s)
            if v.label not in self.targets:
                return self._finish(now, NOT_CONFIRMED, reason="not_a_target:" + v.label,
                                    infer_s=infer_s)
            return self._finish(now, CONFIRMED, verdict=v, infer_s=infer_s)
        return None

    def cancel(self, now, reason):
        """The machine left TRIGGERED: drop a pending window (a late result is
        ignored). A held confirmation is cleared silently."""
        if self.state == DONE:
            self.state = IDLE
            return None
        if not self.pending:
            return None
        return self._finish(now, CANCELLED, reason=reason)


def format_result(label, now, res):
    pct = "-" if res.probability is None else "%.1f" % (100.0 * res.probability)
    infer = "-" if res.infer_s is None else "%.3f s" % res.infer_s
    return ("%s classifier %s name=%s percent=%s reason=%s window=%.2f s infer=%s t=%.2f "
            "window_index=%d" % (label, res.outcome, res.name or "-", pct, res.reason or "-",
                                 res.window_s, infer, now, res.window_index))


def record(label, now, res, released, model):
    return {"type": "classifier_confirm", "label": label, "t_clock": now,
            "model": model, "outcome": res.outcome, "class": res.label,
            "name": res.name,
            "percent": None if res.probability is None else 100.0 * res.probability,
            "reason": res.reason, "window_s": res.window_s, "infer_s": res.infer_s,
            "t_trigger": res.t_start, "window_index": res.window_index,
            "released": released}
