"""Controller state machine (DESIGN, pure: no I/O, no clock reads).

States: SEARCH, TRIGGERED, APPROACH, ARRIVED, HOLD. Boot state HOLD.

Each step takes a snapshot of inputs with their receive times on the
laptop's injected monotonic clock, plus `now` on that clock, and returns
the state, the Mega command (TREAT, HOLD, or STOP), and a drive command
or None.

Rules, in order:
1. Any required input stale, missing, malformed, or non-finite, phone
   tracking_state not normal, health recommendation stop, the clock going
   backwards, or the Mega's decision reply disagreeing with the last
   command for more than reply_disagree_s, or no decision reply for
   reply_fresh_s while the command is TREAT: HOLD. Core inputs (pose,
   health, Mega link, audio source) are always required; APPROACH also
   requires bearing and sonar; ARRIVED requires bearing, sonar, and the
   gate message.
2. HOLD is left only after hold_exit_s of every core input fresh, into
   SEARCH.
3. SEARCH to TRIGGERED on an audio trigger.
   PROPOSED opt in (Inputs.await_confirm, set only by --confirm-classifier):
   while True, TRIGGERED, APPROACH and ARRIVED all emit TRIGGERED and HOLD.
4. TRIGGERED to APPROACH only with a fresh bearing of confidence at least
   bearing_min_conf. Otherwise stay TRIGGERED: no direction is invented.
5. APPROACH turns toward the bearing sign; a bearing below the
   confidence threshold drops back to TRIGGERED. A valid sonar reading at
   or under arrive_cm means ARRIVED.
6. ARRIVED: the Mega command is the gate decision. TREAT therefore only
   leaves the controller in ARRIVED with every input fresh. Sonar beyond
   arrive_cm or no echo goes back to APPROACH; a bearing below the
   confidence threshold goes back to TRIGGERED.

The Mega command is HOLD in every state but ARRIVED. Drive commands are
produced only when enable_drive is True (default False; no motor base
exists, so they are UNTESTED and only logged).
"""

import math
from dataclasses import dataclass
from typing import Any, Optional

from .protocol import DECISIONS, is_num

SEARCH = "SEARCH"
TRIGGERED = "TRIGGERED"
APPROACH = "APPROACH"
ARRIVED = "ARRIVED"
HOLD = "HOLD"
STATES = (SEARCH, TRIGGERED, APPROACH, ARRIVED, HOLD)

TRACKING_STATES = ("normal", "limited", "not_available")


@dataclass(frozen=True)
class Config:
    # Staleness on the laptop clock, seconds (DESIGN, docs/INTERFACES.md).
    pose_stale_s: float = 0.5
    health_stale_s: float = 2.0
    mega_stale_s: float = 2.0
    audio_stale_s: float = 1.0
    bearing_stale_s: float = 1.0
    sonar_stale_s: float = 0.5
    gate_stale_s: float = 1.0
    hold_exit_s: float = 2.0          # DESIGN, all fresh before leaving HOLD
    reply_disagree_s: float = 0.5     # DESIGN
    reply_fresh_s: float = 1.5        # DESIGN, repeat period 1.0 s + 0.5 s margin
    arrive_cm: float = 50.0           # DESIGN
    bearing_min_conf: float = 0.6     # DESIGN
    turn_deadband_deg: float = 10.0   # DESIGN, within it drive forward
    enable_drive: bool = False


@dataclass(frozen=True)
class Stamped:
    value: Any
    rx: float  # receive time on the controller's clock


@dataclass(frozen=True)
class SonarReading:
    distance_cm: Optional[float]
    valid: bool


@dataclass(frozen=True)
class Inputs:
    pose: Optional[Stamped] = None
    health: Optional[Stamped] = None
    mega_rx: Optional[float] = None        # last valid Mega line, any type
    mega_reply: Optional[Stamped] = None   # last decision reply state
    audio_rx: Optional[float] = None       # last audio frame
    trigger: bool = False                  # audio trigger fired this step
    sonar: Optional[Stamped] = None        # Stamped(SonarReading)
    bearing: Optional[Stamped] = None      # Stamped(bearing record)
    gate: Optional[Stamped] = None         # Stamped(gate record)
    await_confirm: bool = False            # PROPOSED opt in: trigger not yet confirmed


@dataclass(frozen=True)
class Output:
    state: str
    mega_cmd: str
    drive: Optional[dict]
    reasons: tuple = ()


def _fresh_time(rx, now, limit):
    """None if rx is a valid receive time within limit, else a reason."""
    if rx is None:
        return "missing"
    if not is_num(rx):
        return "non-finite receive time"
    age = now - rx
    if age < -1e-9:  # tolerance for float noise only
        return "received in the future"
    if age > limit + 1e-9:  # tolerance for float noise only
        return "stale"
    return None


def _vec(v, n):
    return (isinstance(v, (list, tuple)) and len(v) == n
            and all(is_num(x) for x in v))


def _check_pose(rec):
    if not isinstance(rec, dict):
        return "malformed"
    if not (_vec(rec.get("pos"), 3) and _vec(rec.get("quat"), 4)
            and _vec(rec.get("euler"), 3)):
        return "malformed or non-finite"
    if rec.get("tracking_state") != "normal":
        return "tracking_state not normal"
    return None


def _check_health(rec):
    if not isinstance(rec, dict) or not is_num(rec.get("sigma_m")):
        return "malformed or non-finite"
    if rec.get("recommendation") not in ("go", "slow", "stop"):
        return "malformed recommendation"
    if rec.get("recommendation") == "stop":
        return "recommendation stop"
    return None


def _check_sonar(r):
    if not isinstance(r, SonarReading) or not isinstance(r.valid, bool):
        return "malformed"
    if r.valid and (not is_num(r.distance_cm) or r.distance_cm < 0):
        return "non-finite distance"
    if not r.valid and r.distance_cm is not None:
        return "malformed"
    return None


def _check_bearing(rec):
    if not isinstance(rec, dict):
        return "malformed"
    b, c = rec.get("bearing_deg"), rec.get("confidence")
    if not (is_num(b) and -90.0 <= b <= 90.0 and is_num(c) and 0.0 <= c <= 1.0):
        return "malformed or non-finite"
    return None


def _check_gate(rec):
    if not isinstance(rec, dict):
        return "malformed"
    if not isinstance(rec.get("decision"), str) or rec["decision"] not in DECISIONS:
        return "bad decision"
    return None


class StateMachine:
    def __init__(self, cfg=None):
        self.cfg = cfg or Config()
        self.state = HOLD
        self.last_cmd = "HOLD"
        self.last_now = None
        self.hold_clear_since = None
        self.disagree_since = None

    # -- helpers ---------------------------------------------------------
    def _stamped_fault(self, name, st, now, limit, check):
        if st is None:
            return "%s missing" % name
        if not isinstance(st, Stamped):
            return "%s malformed" % name
        why = _fresh_time(st.rx, now, limit)
        if why:
            return "%s %s" % (name, why)
        why = check(st.value)
        return ("%s %s" % (name, why)) if why else None

    def _faults(self, inp, now, need):
        c = self.cfg
        out = []
        if self.last_now is not None and now < self.last_now:
            out.append("clock went backwards")
        f = self._stamped_fault("pose", inp.pose, now, c.pose_stale_s, _check_pose)
        f and out.append(f)
        f = self._stamped_fault("health", inp.health, now, c.health_stale_s,
                                _check_health)
        f and out.append(f)
        f = _fresh_time(inp.mega_rx, now, c.mega_stale_s)
        f and out.append("mega link " + f)
        f = _fresh_time(inp.audio_rx, now, c.audio_stale_s)
        f and out.append("audio " + f)
        # Reply agreement with the last command actually sent.
        reply = inp.mega_reply.value if isinstance(inp.mega_reply, Stamped) else None
        if reply == self.last_cmd:
            self.disagree_since = None
        else:
            if self.disagree_since is None:
                self.disagree_since = now
            if now - self.disagree_since > c.reply_disagree_s:
                out.append("mega reply %r disagrees with %s" % (reply, self.last_cmd))
        if self.last_cmd == "TREAT":
            # While commanding TREAT the Mega must keep confirming it: each
            # 1.0 s repeat gets a reply, so none for reply_fresh_s is a fault.
            rx = inp.mega_reply.rx if isinstance(inp.mega_reply, Stamped) else None
            why = _fresh_time(rx, now, c.reply_fresh_s)
            if why:
                out.append("mega decision reply " + why + " while commanding TREAT")
        if "bearing" in need:
            f = self._stamped_fault("bearing", inp.bearing, now, c.bearing_stale_s,
                                    _check_bearing)
            f and out.append(f)
        if "sonar" in need:
            f = self._stamped_fault("sonar", inp.sonar, now, c.sonar_stale_s,
                                    _check_sonar)
            f and out.append(f)
        if "gate" in need:
            f = self._stamped_fault("gate", inp.gate, now, c.gate_stale_s,
                                    _check_gate)
            f and out.append(f)
        return out

    def _drive(self, action):
        if not self.cfg.enable_drive:
            return None
        return {"type": "drive", "action": action}

    def _bearing_ok(self, inp, now):
        st = inp.bearing
        if self._stamped_fault("bearing", st, now, self.cfg.bearing_stale_s,
                               _check_bearing):
            return False
        return st.value["confidence"] >= self.cfg.bearing_min_conf

    def _emit(self, state, cmd, drive, reasons, now):
        if cmd != self.last_cmd:
            # The reply cannot agree yet; the disagreement clock starts now.
            self.disagree_since = now
        self.state = state
        self.last_cmd = cmd
        if self.last_now is None or now > self.last_now:
            self.last_now = now
        return Output(state, cmd, drive, tuple(reasons))

    def force_hold(self, now, reasons):
        """HOLD now, from outside the step rules (a component failed). The
        2.0 s all-fresh exit timer restarts."""
        self.hold_clear_since = None
        if not is_num(now):
            now = self.last_now or 0.0
        return self._emit(HOLD, "HOLD", self._drive("stop"), list(reasons), now)

    # -- step --------------------------------------------------------------
    def step(self, inp, now):
        c = self.cfg
        if not is_num(now):
            return self._emit(HOLD, "HOLD", self._drive("stop"),
                              ["clock non-finite"], self.last_now or 0.0)
        need = {APPROACH: ("bearing", "sonar"),
                ARRIVED: ("bearing", "sonar", "gate")}.get(self.state, ())
        faults = self._faults(inp, now, need)
        if faults:
            self.hold_clear_since = None
            return self._emit(HOLD, "HOLD", self._drive("stop"), faults, now)

        if self.state == HOLD:
            if self.hold_clear_since is None:
                self.hold_clear_since = now
            if now - self.hold_clear_since >= c.hold_exit_s:
                self.hold_clear_since = None
                return self._emit(SEARCH, "HOLD", self._drive("stop"),
                                  ["inputs fresh for hold_exit_s"], now)
            return self._emit(HOLD, "HOLD", self._drive("stop"),
                              ["waiting for inputs fresh"], now)

        if self.state == SEARCH:
            if inp.trigger is True:
                return self._emit(TRIGGERED, "HOLD", self._drive("stop"),
                                  ["audio trigger"], now)
            return self._emit(SEARCH, "HOLD", self._drive("stop"), [], now)

        if inp.await_confirm is True:
            # PROPOSED --confirm-classifier: no approach, arrival or TREAT
            # until the classifier confirms the trigger.
            return self._emit(TRIGGERED, "HOLD", self._drive("stop"),
                              ["waiting for classifier confirmation"], now)

        if self.state == TRIGGERED:
            if not self._bearing_ok(inp, now):
                return self._emit(TRIGGERED, "HOLD", self._drive("stop"),
                                  ["no fresh confident bearing"], now)
            f = self._stamped_fault("sonar", inp.sonar, now, c.sonar_stale_s,
                                    _check_sonar)
            if f:
                return self._emit(TRIGGERED, "HOLD", self._drive("stop"),
                                  ["confident bearing but " + f], now)
            return self._approach(inp, now)

        if self.state == APPROACH:
            return self._approach(inp, now)

        # ARRIVED (_approach drops to TRIGGERED on a low-confidence bearing)
        s = inp.sonar.value
        if (not s.valid or s.distance_cm > c.arrive_cm
                or not self._bearing_ok(inp, now)):
            return self._approach(inp, now)
        return self._emit(ARRIVED, inp.gate.value["decision"], self._drive("stop"),
                          ["gate " + inp.gate.value["decision"]], now)

    def _approach(self, inp, now):
        c = self.cfg
        if not self._bearing_ok(inp, now):
            return self._emit(TRIGGERED, "HOLD", self._drive("stop"),
                              ["bearing confidence below threshold"], now)
        s = inp.sonar.value
        if s.valid and s.distance_cm <= c.arrive_cm:
            # Arrival needs the gate; without it this step HOLDs.
            f = self._stamped_fault("gate", inp.gate, now, c.gate_stale_s,
                                    _check_gate)
            if f:
                self.hold_clear_since = None
                return self._emit(HOLD, "HOLD", self._drive("stop"), [f], now)
            return self._emit(ARRIVED, inp.gate.value["decision"],
                              self._drive("stop"),
                              ["arrived; gate " + inp.gate.value["decision"]], now)
        deg = inp.bearing.value["bearing_deg"]
        if abs(deg) <= c.turn_deadband_deg:
            action = "forward"
        elif deg > 0:
            action = "turn_right"
        else:
            action = "turn_left"
        return self._emit(APPROACH, "HOLD", self._drive(action),
                          ["approach bearing %.1f" % deg], now)
