"""Injected clocks. All controller timing goes through one of these."""

import math
import time
from typing import Protocol


class Clock(Protocol):
    def now(self) -> float:
        """Seconds on a monotonic timeline."""


class MonotonicClock:
    """The laptop's own monotonic clock (time.monotonic)."""

    def now(self):
        return time.monotonic()


class FakeClock:
    """Manual clock for tests and SYNTHETIC runs. Only moves forward."""

    def __init__(self, start=0.0):
        self._t = float(start)

    def now(self):
        return self._t

    def advance(self, dt):
        dt = float(dt)
        if not math.isfinite(dt) or dt < 0:
            raise ValueError("FakeClock.advance needs a finite dt >= 0")
        self._t += dt
        return self._t
