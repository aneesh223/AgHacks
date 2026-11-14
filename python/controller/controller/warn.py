"""Rate-limited stderr warnings on the injected clock (DESIGN: one line
per key per 5.0 s). Counting is the caller's job; this only keeps a
persistent fault from flooding the terminal."""

import sys


class RateLimitedWarn:
    def __init__(self, clock, period_s=5.0, label=""):
        self.clock = clock
        self.period_s = period_s
        self.label = label
        self.last = {}

    def warn(self, key, msg):
        now = self.clock.now()
        t = self.last.get(key)
        if t is not None and now - t < self.period_s:
            return False
        self.last[key] = now
        prefix = (self.label + " ") if self.label else ""
        print("%swarning [%s]: %s" % (prefix, key, msg), file=sys.stderr, flush=True)
        return True
