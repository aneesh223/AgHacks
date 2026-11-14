"""DEMO gate adapter: pocketnav decide_gate on the phone's heuristic sigma.

Everything this module produces is DEMO, never an eval number. The
phone's sigma_m is a HealthMonitor heuristic, not the replay filter's
covariance, so a decision computed from it shows the plumbing only.
Eval numbers come only from the frozen CitrusFarm replay in TRUTH.md.

pocketnav is imported read-only (python/pocketnav added to sys.path) and
always called with GateConfig() defaults; nothing here overrides the
tolerance or any other frozen setting. Each message is a fresh first
attempt (holds_used 0, no previous err95) with the unscaled err95
(multiplier 1.0, the err95_m default).
"""

import math

from .paths import load_gate
from .protocol import is_num

LABEL = "DEMO"

_gate = load_gate()
GATE_CONFIG = _gate.GateConfig()


def demo_gate_message(health, target_id, t, holds_used=0, prev_err95=None):
    """Gate message (docs/INTERFACES.md section 2) from one health record."""
    sigma = health.get("sigma_m") if isinstance(health, dict) else None
    err95 = _gate.err95_m(sigma) if is_num(sigma) else math.inf
    q = health.get("quarantined") if isinstance(health, dict) else None
    q = sorted(set(x for x in q if isinstance(x, str))) if isinstance(q, list) else []
    decision, reason = _gate.decide_gate(
        err95, len(q), holds_used, prev_err95, _gate.GateConfig(),
        gps_quarantined="gps" in q)
    return {
        "type": "gate", "t": float(t), "target_id": str(target_id),
        "decision": decision, "reason": reason,
        # A non-finite err95 is reported as a large finite sentinel only in
        # the message; the decision for it is already STOP.
        "err95_m": round(err95, 3) if math.isfinite(err95) else 1e9,
        "quarantined": q, "label": LABEL,
    }


class DemoGateFeed:
    """Recomputes a DEMO gate message every poll from the phone feed's
    latest health, only while that health record is fresh."""

    def __init__(self, clock, phone_feed, target_id="DEMO-T1", health_stale_s=2.0):
        self.clock = clock
        self.phone = phone_feed
        self.target_id = target_id
        self.health_stale_s = health_stale_s
        self.latest = None

    def poll(self):
        from .state_machine import Stamped
        now = self.clock.now()
        h = self.phone.health
        if h is None or not (0 <= now - h.rx <= self.health_stale_s):
            self.latest = None
            return
        self.latest = Stamped(demo_gate_message(h.value, self.target_id, now), now)
