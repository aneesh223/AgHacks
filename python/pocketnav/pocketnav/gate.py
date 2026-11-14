"""TREAT / HOLD / STOP decision gate for Challenge 1.

At every target the robot asks one question: is my position good
enough to treat THIS spot? The gate answers from the filter's own
uncertainty estimate, not from ground truth (which the robot never
has). Ground truth is used only afterwards, by the eval, to score
whether the gate's TREAT decisions were right.

The 95 percent position error
------------------------------
The filter keeps a diagonal covariance with identical per-axis
values by construction (scalar step variance in propagate, scalar
measurement variance in _update), so the step-callback sigma is the
per-axis 1-sigma for every axis, including the horizontal ones.
The 95 percent radial error bound for a 2D isotropic Gaussian is

    err95 = sqrt(-2 * ln(0.05)) * sigma = 2.4477 * sigma

where sigma is the horizontal per-axis 1-sigma. That is the number
the gate compares to the tolerance. The calibration report in
challenge1.py measures how often the true position actually falls
inside this interval on held-out data; if the filter is
miscalibrated the coverage number says so out loud.

Tolerance (DESIGN)
------------------
Default 5.0 m, taken from the map3d pin radius (radiusM, default
5.0 m in build/map3d/HOTSPOT-CONTRACT.md and in every demo hotspot
in build/map3d/hotspots.json). The pin is a circle of radius 5 m,
not a point: the robot treats the circle. If the 95 percent error
exceeds the pin radius, the robot cannot be confident it is
treating the right spot, so it must not treat. The tolerance is a
parameter, and the eval reports a sensitivity sweep (3, 5, 8 m) so
the team can see the treat-rate versus wrong-target-rate tradeoff.

Interval multiplier (DESIGN)
-----------------------------
INTERVAL_MULTIPLIER = 5.15 inflates the 95 percent interval:
err95 = 2.4477 * 5.15 * sigma. Provenance: 5.15 is the inflation
the historical CitrusFarm sequence 01 baseline quarantine trace
needed for its 95 percent interval to cover 95 percent of true
errors (CHALLENGE1-EVAL.md Finding 1, n = 10868 steps). It was
fitted on that sequence's SCORED time, so any sequence 01 result
that uses it is a retrospective diagnostic, not independent
held-out calibration. It is a stopgap for a white-noise model that
cannot represent systematic odometry drift, not a model fix. The
eval applies it exactly once, when a trace's err95 is built (see
challenge1.run_trace); the gate and the coverage report both read
that one array. err95_m() defaults to multiplier 1.0 so other
consumers keep the unscaled interval unless they opt in.

Gate rules (applied in order)
------------------------------
1. Uncertainty unavailable (err95 not finite, filter not
   initialized): STOP, reason "uncertainty unavailable". A gate
   that cannot measure its error must not treat. A negative err95
   is invalid input: STOP, reason "uncertainty invalid".
2. Two or more sources quarantined: STOP, reason "two or more
   sources quarantined". With two sensors dead the position is not
   trustworthy regardless of what the covariance number currently
   says, because covariance lags the fault. This rule also covers
   the case where a second sensor dies during a HOLD wait: the
   retry decision sees two quarantined sources and stops.
2b. GPS quarantined (passed explicitly by identity, never inferred
   from the count): HOLD, reason "GPS quarantined; wait for GPS
   recovery", regardless of err95, because the covariance lags the
   fault (historical T11: TREAT on err95 4.50 m with true error
   54.9 m during a GPS outage). Once the HOLD budget is spent:
   STOP, reason "GPS quarantined; retries exhausted". If GPS has
   recovered at a retry, the normal rules below apply.
3. err95 within tolerance: TREAT, reason "95% error within
   tolerance".
4. err95 exceeds tolerance:
   a. First attempt at this target: HOLD, reason "95% error
      exceeds tolerance; re-localize and retry". The robot waits
      relocalize_wait_s (default 10 s, DESIGN) for the filter to
      re-localize on fresh absolute fixes, then re-decides at the
      same target.
   b. On a retry, if err95 grew since the previous attempt:
      STOP, reason "uncertainty growing across retries". Recovery
      is failing; waiting longer will not help.
   c. On a retry, if the HOLD budget is spent (max_holds retries
      used): STOP, reason "retries exhausted".
   d. Otherwise: HOLD again.

Every decision is logged with its target, time, err95, true error
(eval only), number of HOLDs taken, quarantined sources, and
reason. The log is the treatment ledger the entry outputs.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

# sqrt(-2 * ln(0.05)): the 95 percent radial bound factor for a 2D
# isotropic Gaussian.
RADIAL_95_FACTOR = 2.447746830680816

# DESIGN interval inflation, provenance in the module docstring.
INTERVAL_MULTIPLIER = 5.15


@dataclass
class GateConfig:
    """Decision-gate parameters. All lengths in metres, times in s."""

    # Tolerance: treat only if err95 is at or below this value.
    # Default from the map3d pin radius (DESIGN).
    tolerance_m: float = 5.0
    # Wait between a HOLD and its retry, while the filter
    # re-localizes on fresh absolute fixes (DESIGN).
    relocalize_wait_s: float = 10.0
    # Maximum HOLD retries per target before STOP (DESIGN).
    max_holds: int = 2


@dataclass
class GateDecision:
    target_id: str
    # Time of the first decision attempt at this target.
    target_t_s: float
    # Time of the final decision (after any HOLD waits).
    decision_t_s: float
    decision: str  # "TREAT", "HOLD" (never final), or "STOP"
    err95_m: float
    # True horizontal radial error at the final decision time.
    # Eval-only: the robot never sees this. None if unavailable.
    true_error_m: float | None
    reason: str
    n_holds: int
    quarantined_sources: list = field(default_factory=list)
    # err95 at each attempt, first to last, for audit.
    err95_history_m: list = field(default_factory=list)

    @property
    def is_wrong_target(self) -> bool | None:
        """True if the gate said TREAT but the true error exceeded
        the tolerance. None when the true error is unavailable or
        the decision was not TREAT."""
        if self.decision != "TREAT" or self.true_error_m is None:
            return None
        return self.true_error_m > self._tolerance_m

    # Tolerance the decision was scored against, set by apply_gate.
    _tolerance_m: float = 5.0

    def as_row(self) -> dict:
        return {
            "target_id": self.target_id,
            "target_t_s": round(self.target_t_s, 2),
            "decision_t_s": round(self.decision_t_s, 2),
            "decision": self.decision,
            "err95_m": round(self.err95_m, 3),
            "true_error_m": (
                round(self.true_error_m, 3)
                if self.true_error_m is not None
                else None
            ),
            "reason": self.reason,
            "n_holds": self.n_holds,
            "quarantined_sources": list(self.quarantined_sources),
        }


def err95_m(sigma_m: float, multiplier: float = 1.0) -> float:
    """95 percent radial position error from per-axis 1-sigma,
    times an interval multiplier (1.0 = unscaled)."""
    return RADIAL_95_FACTOR * float(multiplier) * float(sigma_m)


def decide_gate(
    err95: float,
    n_quarantined: int,
    holds_used: int,
    prev_err95: float | None,
    cfg: GateConfig,
    gps_quarantined: bool = False,
) -> tuple[str, str]:
    """One gate decision. Returns (decision, reason).

    decide_gate is pure: it takes the current uncertainty, the
    number of quarantined sources, whether GPS is one of them, and
    the retry state, and returns the decision. The caller owns
    advancing time on HOLD.
    """
    if gps_quarantined and n_quarantined < 1:
        raise ValueError("gps_quarantined requires n_quarantined >= 1")
    if not math.isfinite(err95):
        return "STOP", "uncertainty unavailable"
    if err95 < 0:
        return "STOP", "uncertainty invalid"
    if n_quarantined >= 2:
        return "STOP", "two or more sources quarantined"
    if gps_quarantined:
        if holds_used >= cfg.max_holds:
            return "STOP", "GPS quarantined; retries exhausted"
        return "HOLD", "GPS quarantined; wait for GPS recovery"
    if err95 <= cfg.tolerance_m:
        return "TREAT", "95% error within tolerance"
    # err95 exceeds the tolerance.
    if holds_used == 0:
        return "HOLD", "95% error exceeds tolerance; re-localize and retry"
    if prev_err95 is not None and err95 > prev_err95:
        return "STOP", "uncertainty growing across retries"
    if holds_used >= cfg.max_holds:
        return "STOP", "retries exhausted"
    return "HOLD", "95% error exceeds tolerance; re-localize and retry"


def apply_gate(
    trace_times: list,
    trace_err95: list,
    trace_true_err: list,
    trace_n_quarantined: list,
    trace_quarantined: list,
    targets: list,
    cfg: GateConfig,
) -> list[GateDecision]:
    """Apply the gate to every target over one recorded trace.

    targets is a list of (target_id, target_t_s). All trace lists
    are parallel, one entry per filter step, times ascending.
    trace_true_err holds the true horizontal radial error per step
    (eval-only); pass None entries when ground truth is unavailable.

    On HOLD, the retry reads the trace at target time plus
    relocalize_wait_s per HOLD taken. If the retry time runs past
    the end of the trace, the decision is STOP with reason "retry
    window beyond trace end". The replay simplification, stated
    plainly: in the recorded run the robot keeps moving during a
    HOLD wait, while a real robot would wait at the target. The
    gate scores localization quality at the retry time, which is
    the quantity the gate actually decides on; mission-level delay
    from HOLD waits is not modeled.
    """
    import bisect

    for n_q, q in zip(trace_n_quarantined, trace_quarantined):
        if int(n_q) != len(q):
            raise ValueError(
                "trace_n_quarantined disagrees with trace_quarantined"
            )
    times = list(trace_times)
    decisions: list[GateDecision] = []
    for target_id, target_t in targets:
        idx = bisect.bisect_left(times, target_t)
        if idx >= len(times):
            decisions.append(GateDecision(
                target_id=target_id,
                target_t_s=float(target_t),
                decision_t_s=float(target_t),
                decision="STOP",
                err95_m=float("inf"),
                true_error_m=None,
                reason="target beyond trace end",
                n_holds=0,
                quarantined_sources=[],
                err95_history_m=[],
            ))
            continue
        holds = 0
        prev_err95 = None
        history: list[float] = []
        decision_t = float(target_t)
        while True:
            e95 = float(trace_err95[idx])
            history.append(e95)
            n_q = int(trace_n_quarantined[idx])
            decision, reason = decide_gate(
                e95, n_q, holds, prev_err95, cfg,
                gps_quarantined="gps" in trace_quarantined[idx],
            )
            if decision in ("TREAT", "STOP"):
                true_err = trace_true_err[idx]
                decisions.append(GateDecision(
                    target_id=target_id,
                    target_t_s=float(target_t),
                    decision_t_s=float(times[idx]),
                    decision=decision,
                    err95_m=e95,
                    true_error_m=(
                        float(true_err) if true_err is not None else None
                    ),
                    reason=reason,
                    n_holds=holds,
                    quarantined_sources=sorted(trace_quarantined[idx]),
                    err95_history_m=history,
                ))
                decisions[-1]._tolerance_m = cfg.tolerance_m
                break
            # HOLD: advance by one wait and re-decide.
            holds += 1
            prev_err95 = e95
            decision_t = float(target_t) + holds * cfg.relocalize_wait_s
            idx = bisect.bisect_left(times, decision_t)
            if idx >= len(times):
                decisions.append(GateDecision(
                    target_id=target_id,
                    target_t_s=float(target_t),
                    decision_t_s=float(target_t),
                    decision="STOP",
                    err95_m=e95,
                    true_error_m=None,
                    reason="retry window beyond trace end",
                    n_holds=holds,
                    quarantined_sources=[],
                    err95_history_m=history,
                ))
                decisions[-1]._tolerance_m = cfg.tolerance_m
                break
    return decisions
