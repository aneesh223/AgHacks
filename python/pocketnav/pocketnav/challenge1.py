"""Challenge 1 scored-core evaluation.

Runs the TREAT / HOLD / STOP gate over the CitrusFarm sequence
under fault injection, and scores it against RTK ground truth.

Splits (grouped by time segment, never by random rows)
------------------------------------------------------
- Calibration segment [0, CALIB_END_S): used ONLY to size the
  filter's propagation sigma from the MEASURED per-step odometry
  error. No decision is ever scored here.
- Evaluation segments: the rest of the sequence, split into
  SEGMENT_LEN_S chunks. Targets are sampled here, faults are
  injected here, and every reported number is scored here.

Filter configuration
--------------------
The filter is the repo's own ComplementaryFilter plus
HealthMonitor (written this weekend in this repo; no pre-built
filter is imported). The propagation sigma comes from the
calibration segment, not from a default: wheel odometry error is
near 0.15 m per step, and the module default 0.01 m is sized for
visual odometry (see DATASETS.md sensitivity analysis).

Loop closures are DROPPED for this eval (DESIGN, stated): the
reworked design fuses GPS plus wheel odometry plus IMU only, and
the loop closures in the CitrusFarm conversion are SYNTHETIC
(GT every 20 s, sigma 0.15 m), which would mask the fault effects
the eval exists to measure. A secondary run with loop closures
kept quantifies what the ArUco checkpoints would buy.

Modes
-----
- quarantine: PocketNav, health-driven covariance inflation plus
  exclusion of quarantined sources.
- naive: fusion trusting all sensors, fixed nominal covariances.
- odometry: wheel odometry alone. Dead reckoning from the first
  GPS fix, no absolute updates ever. Uncertainty grows without
  bound, so the gate is expected to HOLD then STOP.

Metrics per (scenario, mode)
----------------------------
- treat_rate: fraction of targets ending TREAT.
- wrong_target_rate: fraction of TREAT decisions where the true
  horizontal error at decision time exceeded the tolerance.
  None when nothing was treated.
- detection_latency_s: time from fault-window start to a NEW
  quarantine onset of the affected source (quarantine mode only).
  A quarantine already in place at the window start is not
  credited. None means the fault was never detected, which is a
  finding, not a zero. detection_cause names what raised the
  detecting quarantine (self_report, stale, or
  gps_odometry_disagreement).
- false_quarantines: quarantine onsets not explained by a fault
  window on that source (plus grace). In baseline every onset is
  false. Reported with time and cause.
- calibration coverage: fraction of evaluation steps where the
  true horizontal radial error falls inside the 95 percent
  interval, plus the mean interval width. Reported honestly even
  when bad.
- ATE RMSE for context (same metric as the main eval).
"""

from __future__ import annotations

import dataclasses
import math
from dataclasses import dataclass, field

import numpy as np

from pocketnav.consistency import ConsistencyConfig
from pocketnav.degradation import inject_degradation
from pocketnav.evaluate import run_filter
from pocketnav.faults import CHALLENGE1_SCENARIOS, FAULT_SOURCE, SCENARIO_ORDER
from pocketnav.fusion import ComplementaryFilter, FilterConfig
from pocketnav.gate import (  # noqa: E402
    INTERVAL_MULTIPLIER,
    RADIAL_95_FACTOR,
    GateConfig,
    GateDecision,
    apply_gate,
)
from pocketnav.health import HealthConfig
from pocketnav.metrics import ate_metrics

# Split boundaries (DESIGN, stated). The calibration segment sizes
# the noise model; nothing is scored there.
CALIB_END_S = 200.0
TARGET_START_S = 200.0
TARGET_EVERY_S = 30.0
# Last target leaves room for two HOLD waits (2 x 10 s) plus margin
# before the 1286.7 s run ends. Targets fall on the 200 + 30k grid,
# so the last target is at 1250 s.
TARGET_LAST_S = 1250.0
SEGMENT_LEN_S = 200.0

# Horizontal axes in the CitrusFarm local frame: x and y are
# horizontal, z is up (GT z range is -0.56 to 2.93 m; x and y span
# tens to hundreds of metres). KITTI uses (0, 2); this eval runs on
# CitrusFarm only, so (0, 1) is correct here.
HORIZ_AXES = (0, 1)

MODES = ("quarantine", "naive", "odometry")


@dataclass
class Target:
    target_id: str
    t_s: float
    position: np.ndarray  # (3,) GT position at t_s


@dataclass
class Trace:
    """One recorded filter run: per-step estimates, uncertainty,
    quarantined sources, and true horizontal error."""

    times: np.ndarray  # (n,)
    est: np.ndarray  # (n, 3)
    sigma: np.ndarray  # (n,) raw per-axis 1-sigma, metres (unscaled)
    # (n,) 95 percent radial error, metres: RADIAL_95_FACTOR *
    # interval_multiplier * sigma. The gate and the coverage report
    # both read this one array, so the multiplier applies once.
    err95: np.ndarray
    quarantined: list  # (n,) frozenset of quarantined sources
    true_err: np.ndarray  # (n,) true horizontal radial error, metres
    filter_stats: dict = field(default_factory=dict)
    health_summary: dict = field(default_factory=dict)
    interval_multiplier: float = 1.0
    # Health and consistency events (time, source, event, cause).
    events: list = field(default_factory=list)


def horizontal_error(est: np.ndarray, gt: np.ndarray) -> np.ndarray:
    """Horizontal radial error per step, using HORIZ_AXES."""
    d = np.asarray(est, dtype=float)[:, HORIZ_AXES] - np.asarray(
        gt, dtype=float
    )[:, HORIZ_AXES]
    return np.linalg.norm(d, axis=1)


def calibrate_sigma(streams, calib_end_s: float = CALIB_END_S) -> dict:
    """Size the propagation sigma from MEASURED odometry error on
    the calibration segment only.

    Compares wheel-odometry increments against GT increments on
    moving steps (GT step length above 0.005 m) with t below
    calib_end_s. Returns per-axis mean/std and the recommended
    sigma: the larger horizontal per-axis std, so the filter's
    single scalar sigma covers the worse axis. The mean bias is
    reported too: it is the systematic scale/yaw component the
    white-noise filter model does not capture.
    """
    times = np.asarray(streams.times, dtype=float)
    gt = np.asarray(streams.gt_positions, dtype=float)
    vio = np.asarray(streams.vio_deltas, dtype=float)
    gt_steps = np.zeros_like(gt)
    gt_steps[1:] = gt[1:] - gt[:-1]
    err = vio - gt_steps
    moving = np.linalg.norm(gt_steps, axis=1) > 0.005
    calib = (times < calib_end_s) & moving
    n_total = int((times < calib_end_s).sum())
    n_moving = int(calib.sum())
    stats = {"n_total_steps": n_total, "n_moving_steps": n_moving}
    stds = []
    for ax in HORIZ_AXES:
        vals = err[calib, ax]
        stats[f"axis_{ax}_mean_m"] = float(np.mean(vals))
        stats[f"axis_{ax}_std_m"] = float(np.std(vals))
        stds.append(float(np.std(vals)))
    stats["recommended_sigma_m"] = float(max(stds))
    return stats


def scenario_seed(scenario_name: str, base: int = 2000) -> int:
    """Deterministic injection seed for a scenario. Depends only on
    the scenario, so every mode, the loop-closure run, and the sigma
    diagnostic see identical injected inputs, and --quick matches
    the full run."""
    return base + 10 * SCENARIO_ORDER.index(scenario_name)


def validate_schedule(streams, scenario_names, gate_cfg: GateConfig) -> None:
    """Fail loudly before running if the sequence cannot hold the
    frozen schedule: a calibration segment, every fault window
    outside calibration and inside the run, and every target plus
    its full HOLD budget inside the run."""
    times = np.asarray(streams.times, dtype=float)
    t0, t1 = float(times[0]), float(times[-1])
    if t0 >= CALIB_END_S:
        raise ValueError(
            f"sequence starts at {t0:.1f} s, no calibration segment "
            f"before {CALIB_END_S:.0f} s"
        )
    for name in scenario_names:
        for w in CHALLENGE1_SCENARIOS[name].windows:
            if w.start_s < CALIB_END_S:
                raise ValueError(
                    f"scenario {name} fault window starts at {w.start_s} s, "
                    f"inside calibration [0, {CALIB_END_S:.0f} s)"
                )
            if w.end_s > t1:
                raise ValueError(
                    f"scenario {name} fault window ends at {w.end_s} s but "
                    f"the sequence ends at {t1:.1f} s"
                )
    need = TARGET_LAST_S + gate_cfg.max_holds * gate_cfg.relocalize_wait_s
    if t1 < need:
        raise ValueError(
            f"sequence ends at {t1:.1f} s; the target schedule plus HOLD "
            f"budget needs {need:.1f} s"
        )


def sample_targets(streams) -> list[Target]:
    """Targets every TARGET_EVERY_S from TARGET_START_S to
    TARGET_LAST_S. Each target uses the first timestamp at or after
    its scheduled time (never before, so never inside calibration).
    A schedule time past the end of the run raises instead of
    clamping. Each target is the GT position at its time: the robot
    is AT the target when it decides, by construction, and the gate
    scores localization quality at that moment."""
    times = np.asarray(streams.times, dtype=float)
    gt = np.asarray(streams.gt_positions, dtype=float)
    targets: list[Target] = []
    t = TARGET_START_S
    k = 0
    while t <= TARGET_LAST_S + 1e-9:
        idx = int(np.searchsorted(times, t - 1e-9, side="left"))
        if idx >= len(times):
            raise ValueError(
                f"target {k} scheduled at {t:.1f} s is past the end of the "
                f"sequence ({times[-1]:.1f} s)"
            )
        targets.append(
            Target(
                target_id=f"T{k:02d}",
                t_s=float(times[idx]),
                position=gt[idx].copy(),
            )
        )
        k += 1
        t += TARGET_EVERY_S
    return targets


def drop_loop_closures(streams):
    """Return a copy of the streams with loop closures removed.

    The Challenge 1 scored core fuses GPS plus odometry plus IMU
    only; the CitrusFarm loop closures are SYNTHETIC and would mask
    fault effects. The copy is shallow on arrays except the loop
    fields, which are replaced with empty arrays.
    """
    import copy

    out = copy.copy(streams)
    out.loop_times = np.zeros(0)
    out.loop_positions = np.zeros((0, 3))
    return out


def run_trace(
    streams,
    mode: str,
    filter_cfg: FilterConfig,
    health_cfg: HealthConfig | None = None,
    interval_multiplier: float = INTERVAL_MULTIPLIER,
    consistency_cfg: ConsistencyConfig | None = None,
) -> Trace:
    """Run one filter mode over one stream set, recording a Trace.

    interval_multiplier (default the DESIGN INTERVAL_MULTIPLIER) is
    applied here, once, to build err95 from the raw sigma.
    """
    health_cfg = health_cfg or HealthConfig()
    if mode in ("quarantine", "naive"):
        use_q = mode == "quarantine"
        sigmas: list[float] = []
        quars: list[frozenset] = []

        def on_step(t_s, pose, sigma, quarantined):
            sigmas.append(float(sigma))
            quars.append(frozenset(quarantined))

        events: list[dict] = []
        est, stats, health = run_filter(
            streams, use_q, health_cfg, filter_cfg, step_callback=on_step,
            consistency_cfg=consistency_cfg if use_q else None,
            events_out=events,
        )
        sigma_arr = np.array(sigmas, dtype=float)
        return Trace(
            times=np.asarray(streams.times, dtype=float),
            est=est,
            sigma=sigma_arr,
            err95=RADIAL_95_FACTOR * interval_multiplier * sigma_arr,
            quarantined=quars,
            true_err=horizontal_error(est, streams.gt_positions),
            filter_stats=stats,
            health_summary=health,
            interval_multiplier=float(interval_multiplier),
            events=events,
        )
    if mode == "odometry":
        return _run_odometry_trace(streams, filter_cfg, interval_multiplier)
    raise ValueError(f"unknown mode: {mode}")


def _run_odometry_trace(
    streams, filter_cfg: FilterConfig, interval_multiplier: float
) -> Trace:
    """Wheel odometry alone: dead reckoning from the first GPS fix.

    No absolute updates ever. Uncertainty grows by the propagation
    step variance on every step, so the gate is expected to HOLD
    then STOP once the error bound exceeds the tolerance.
    """
    times = np.asarray(streams.times, dtype=float)
    vio = np.asarray(streams.vio_deltas, dtype=float)
    gt = np.asarray(streams.gt_positions, dtype=float)
    n = len(times)
    filt = ComplementaryFilter(filter_cfg)
    # Initialize exactly like run_filter does in naive mode: first
    # GPS fix, nominal sigma.
    filt.init_from_fix(
        np.asarray(streams.gps_positions[0], dtype=float),
        filter_cfg.gps_nominal_sigma_m,
    )
    est = np.zeros((n, 3))
    sigma = np.zeros(n)
    est[0] = filt.position()
    sigma[0] = float(np.sqrt(np.max(filt.var)))
    for i in range(1, n):
        filt.propagate(vio[i], 1.0)
        est[i] = filt.position()
        sigma[i] = float(np.sqrt(np.max(filt.var)))
    return Trace(
        times=times,
        est=est,
        sigma=sigma,
        err95=RADIAL_95_FACTOR * interval_multiplier * sigma,
        quarantined=[frozenset() for _ in range(n)],
        true_err=horizontal_error(est, gt),
        filter_stats=filt.stats(),
        health_summary={},
        interval_multiplier=float(interval_multiplier),
    )


def quarantine_onsets(trace: Trace) -> list[tuple[float, str]]:
    """(time, source) for every step where a source becomes
    quarantined that was not quarantined on the previous step."""
    out: list[tuple[float, str]] = []
    prev: frozenset = frozenset()
    for t, q in zip(trace.times, trace.quarantined):
        for s in sorted(set(q) - set(prev)):
            out.append((float(t), s))
        prev = q
    return out


def onset_cause(trace: Trace, t_s: float, source: str) -> str | None:
    """Cause of the quarantine event for source at t_s, or None."""
    for e in trace.events:
        if (e.get("event") == "quarantine" and e.get("source") == source
                and abs(e["t_s"] - t_s) < 1e-9):
            return e.get("cause")
    return None


def _first_onset(trace, window_start_s, window_end_s, source, grace_s):
    for t, s in quarantine_onsets(trace):
        if s == source and window_start_s <= t <= window_end_s + grace_s:
            return t
    return None


def detection_latency(
    trace: Trace,
    window_start_s: float,
    window_end_s: float,
    source: str,
    grace_s: float = 30.0,
) -> float | None:
    """Time from fault-window start to the first NEW quarantine
    onset of the affected source inside the window plus grace. A
    quarantine already in place at the window start is not credited.
    None: the fault was not detected."""
    t = _first_onset(trace, window_start_s, window_end_s, source, grace_s)
    return None if t is None else float(t - window_start_s)


def false_quarantines(trace: Trace, windows, grace_s: float = 30.0) -> list[dict]:
    """Quarantine onsets not explained by a fault window on the same
    source (window plus grace). With no windows, every onset is
    false."""
    out: list[dict] = []
    for t, s in quarantine_onsets(trace):
        explained = any(
            FAULT_SOURCE.get(w.kind) == s
            and w.start_s <= t <= w.end_s + grace_s
            for w in windows
        )
        if not explained:
            out.append({"t_s": t, "source": s,
                        "cause": onset_cause(trace, t, s)})
    return out


def calibration_coverage(
    trace: Trace, start_s: float = CALIB_END_S
) -> dict:
    """95 percent interval coverage on held-out steps (t >= start_s).

    coverage = fraction of steps where the true horizontal radial
    error falls inside the 95 percent interval. A calibrated filter
    scores near 0.95. Below means overconfident (dangerous: the
    gate TREATs on an interval that lies). Above means conservative
    (safe but the gate HOLDs more than it must). Mean interval width
    is reported alongside, because a huge interval can cover 95
    percent while being useless.
    """
    times = np.asarray(trace.times, dtype=float)
    mask = times >= start_s
    n = int(mask.sum())
    inside = trace.true_err[mask] <= trace.err95[mask]
    return {
        "coverage": float(np.mean(inside)) if n else float("nan"),
        "mean_err95_m": float(np.mean(trace.err95[mask])) if n else float("nan"),
        "mean_true_err_m": float(np.mean(trace.true_err[mask])) if n else float("nan"),
        "n_steps": n,
    }


def unscaled_view(trace: Trace) -> Trace:
    """The same trace with the raw (multiplier 1.0) interval, for
    reporting coverage before inflation. Never fed to the gate."""
    return dataclasses.replace(
        trace, err95=RADIAL_95_FACTOR * trace.sigma, interval_multiplier=1.0
    )


def tolerance_variant(cfg: GateConfig, tolerance_m: float) -> GateConfig:
    """A copy of cfg with only the tolerance changed, so a
    sensitivity sweep carries every other gate field."""
    return dataclasses.replace(cfg, tolerance_m=float(tolerance_m))


def score_decisions(decisions: list[GateDecision]) -> dict:
    """Aggregate one decision list into the headline metrics."""
    n = len(decisions)
    treats = [d for d in decisions if d.decision == "TREAT"]
    stops = [d for d in decisions if d.decision == "STOP"]
    wrong = [d for d in treats if d.is_wrong_target]
    reasons: dict[str, int] = {}
    for d in stops:
        reasons[d.reason] = reasons.get(d.reason, 0) + 1
    return {
        "n_targets": n,
        "n_treat": len(treats),
        "n_stop": len(stops),
        "n_holds_total": int(sum(d.n_holds for d in decisions)),
        "treat_rate": (len(treats) / n) if n else float("nan"),
        "n_wrong_target": len(wrong),
        "wrong_target_rate": (
            (len(wrong) / len(treats)) if treats else None
        ),
        "stop_reasons": reasons,
    }


def segment_of(t_s: float) -> str:
    """Evaluation segment label for a target time.

    Segments are [200,400), [400,600), ... . A target time a hair
    below 200 s (the nearest grid time to 200.0 can be 199.97)
    clamps to the first segment rather than a bogus [-0,200).
    """
    idx = int((t_s - CALIB_END_S) // SEGMENT_LEN_S)
    idx = max(idx, 0)
    lo = CALIB_END_S + idx * SEGMENT_LEN_S
    hi = lo + SEGMENT_LEN_S
    return f"[{lo:.0f},{hi:.0f})"


def segment_sort_key(label: str) -> float:
    """Numeric lower bound of a segment label, for ordering."""
    return float(label.split(",")[0].strip("[ "))


def run_scenario(
    base_streams,
    scenario_name: str,
    mode: str,
    targets: list[Target],
    gate_cfg: GateConfig,
    filter_cfg: FilterConfig,
    seed: int = 0,
    keep_loop_closures: bool = False,
    interval_multiplier: float = INTERVAL_MULTIPLIER,
    consistency_cfg: ConsistencyConfig | None = None,
    sequence: str = "",
    variant: str = "main",
) -> dict:
    """One (scenario, mode) run: inject, filter, gate, score.

    The base streams are never modified (injection works on a deep
    copy). consistency_cfg applies to quarantine mode only."""
    scenario = CHALLENGE1_SCENARIOS[scenario_name]
    rng = np.random.default_rng(seed)
    streams = base_streams if keep_loop_closures else drop_loop_closures(base_streams)
    injected, deg_log = inject_degradation(streams, scenario, rng)
    trace = run_trace(
        injected, mode, filter_cfg, interval_multiplier=interval_multiplier,
        consistency_cfg=consistency_cfg,
    )
    target_pairs = [(t.target_id, t.t_s) for t in targets]
    decisions = apply_gate(
        list(trace.times),
        list(trace.err95),
        list(trace.true_err),
        [len(q) for q in trace.quarantined],
        [set(q) for q in trace.quarantined],
        target_pairs,
        gate_cfg,
    )
    scores = score_decisions(decisions)
    calib = calibration_coverage(trace)
    calib_unscaled = calibration_coverage(unscaled_view(trace))
    ate = ate_metrics(trace.est, injected.gt_positions)

    # Tolerance sensitivity on the same trace: re-apply the gate at
    # 3 m and 8 m to show the treat-rate versus wrong-target-rate
    # tradeoff without re-running the filter.
    tol_sensitivity: dict[str, dict] = {}
    for tol in (3.0, 8.0):
        alt_cfg = tolerance_variant(gate_cfg, tol)
        alt_decisions = apply_gate(
            list(trace.times),
            list(trace.err95),
            list(trace.true_err),
            [len(q) for q in trace.quarantined],
            [set(q) for q in trace.quarantined],
            target_pairs,
            alt_cfg,
        )
        alt = score_decisions(alt_decisions)
        tol_sensitivity[f"{tol:.0f}m"] = {
            "treat_rate": alt["treat_rate"],
            "wrong_target_rate": alt["wrong_target_rate"],
            "n_treat": alt["n_treat"],
            "n_wrong_target": alt["n_wrong_target"],
        }

    # Detection latency per fault window (quarantine mode only; the
    # other modes have no health monitor).
    latencies: dict[str, float | None] = {}
    causes: dict[str, str | None] = {}
    if mode == "quarantine":
        for w in scenario.windows:
            src = FAULT_SOURCE.get(w.kind)
            if src is None:
                continue
            latencies[w.kind] = detection_latency(
                trace, w.start_s, w.end_s, src
            )
            t_on = _first_onset(trace, w.start_s, w.end_s, src, 30.0)
            causes[w.kind] = (
                None if t_on is None else onset_cause(trace, t_on, src)
            )
    false_q = false_quarantines(trace, scenario.windows)

    # Per-segment wrong-target counts (grouped reporting).
    segments: dict[str, dict] = {}
    for d in decisions:
        seg = segment_of(d.target_t_s)
        cell = segments.setdefault(
            seg, {"n_targets": 0, "n_treat": 0, "n_wrong": 0}
        )
        cell["n_targets"] += 1
        if d.decision == "TREAT":
            cell["n_treat"] += 1
            if d.is_wrong_target:
                cell["n_wrong"] += 1

    return {
        "sequence": sequence,
        "run_id": f"{sequence}/{scenario_name}/{mode}/{variant}",
        "variant": variant,
        "scenario": scenario_name,
        "mode": mode,
        "keep_loop_closures": keep_loop_closures,
        "consistency_enabled": bool(
            consistency_cfg is not None and mode == "quarantine"
        ),
        "seed": int(seed),
        "interval_multiplier": trace.interval_multiplier,
        "scores": scores,
        "tolerance_sensitivity": tol_sensitivity,
        "calibration": calib,
        "calibration_unscaled": calib_unscaled,
        "ate_rmse_m": ate["ate_rmse_m"],
        "ate_n": ate["n"],
        "detection_latency_s": latencies,
        "detection_cause": causes,
        "n_false_quarantines": len(false_q),
        "false_quarantines": false_q,
        "events": trace.events,
        "segments": segments,
        "degradation_log": deg_log,
        "filter_stats": trace.filter_stats,
        "decisions": [d.as_row() for d in decisions],
    }
