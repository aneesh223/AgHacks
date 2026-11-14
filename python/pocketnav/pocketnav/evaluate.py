"""Evaluation harness: run every scenario in both filter modes.

One run = one whole sequence x one scenario x one filter mode.
Splits are grouped by sequence, never by random rows. Both modes see
identical sensor streams within a run, so the ATE difference between
modes is attributable to the integrity layer.

Filter modes:
- quarantine (PocketNav): health-driven covariance inflation plus
  exclusion of quarantined sources.
- naive (baseline): fixed nominal covariances, every delivered sample
  fused, no exclusion. This is fusion without an integrity layer.

VIO / LiDAR coupling in quarantine mode: the VIO step variance
multiplier is the product of the VIO health multiplier and the LiDAR
health multiplier (capped). LiDAR is a corroborator, not a gate: a
quarantined LiDAR caps at max_variance_multiplier instead of
excluding VIO outright. A quarantined VIO excludes VIO outright and
the filter coasts (holds position, grows uncertainty) on GPS alone.
"""

from __future__ import annotations

import time
from dataclasses import dataclass

import numpy as np

from pocketnav.consistency import (
    ConsistencyConfig,
    ConsistencyMonitor,
    odometry_healthy,
)
from pocketnav.datasets import SensorStreams, SynthesisConfig
from pocketnav.degradation import SCENARIOS, Scenario, inject_degradation
from pocketnav.fusion import ComplementaryFilter, FilterConfig
from pocketnav.health import HealthConfig, HealthMonitor, HealthState
from pocketnav.metrics import ate_metrics, rpe_metrics


@dataclass
class RunResult:
    sequence: str
    scenario: str
    mode: str  # "quarantine" or "naive"
    gt_label: str
    ate_rmse_m: float
    ate_max_m: float
    ate_mean_m: float
    ate_n: int
    rpe_rmse_m: float
    rpe_mean_m: float
    rpe_n: int
    runtime_s: float
    filter_stats: dict
    health_summary: dict
    degradation_log: list

    def as_row(self) -> dict:
        return {
            "sequence": self.sequence,
            "scenario": self.scenario,
            "mode": self.mode,
            "gt_label": self.gt_label,
            "ate_rmse_m": round(self.ate_rmse_m, 3),
            "ate_max_m": round(self.ate_max_m, 3),
            "ate_mean_m": round(self.ate_mean_m, 3),
            "ate_n": self.ate_n,
            "rpe_rmse_m": round(self.rpe_rmse_m, 3),
            "rpe_mean_m": round(self.rpe_mean_m, 3),
            "rpe_n": self.rpe_n,
            "runtime_s": round(self.runtime_s, 3),
        }


def run_filter(
    streams: SensorStreams,
    use_quarantine: bool,
    health_cfg: HealthConfig | None = None,
    filter_cfg: FilterConfig | None = None,
    step_callback=None,
    consistency_cfg: ConsistencyConfig | None = None,
    events_out: list | None = None,
) -> tuple[np.ndarray, dict, dict]:
    """Run the filter over one stream set. Returns (estimates, stats,
    health_summary). Estimates are (n, 3), one per input timestamp.

    step_callback, when given, is called after every step with
    (t_s, pose, sigma_m, quarantined_sources), where sigma_m is the
    conservative 1-sigma position uncertainty sqrt(max per-axis
    variance) and quarantined_sources is the set of sources currently
    quarantined (empty in naive mode). The navigation layer uses it
    to watch arrivals live instead of replaying stored poses.

    consistency_cfg (quarantine mode only, opt-in): run the causal
    GPS / odometry consistency check (pocketnav.consistency) and
    hold odometry quarantined while it flags persistent
    disagreement. None keeps the previous behavior exactly.
    events_out, when given, receives the health and consistency
    events (time, source, event, cause) sorted by time.
    """
    health_cfg = health_cfg or HealthConfig()
    filter_cfg = filter_cfg or FilterConfig()
    monitor = HealthMonitor(health_cfg) if use_quarantine else None
    consistency = (
        ConsistencyMonitor(consistency_cfg)
        if use_quarantine and consistency_cfg is not None
        else None
    )
    filt = ComplementaryFilter(filter_cfg)

    times = streams.times
    n = len(times)
    est = np.zeros((n, 3))

    gps_ptr = 0
    loop_ptr = 0
    n_gps = len(streams.gps_times)
    n_loop = len(streams.loop_times)

    for i in range(n):
        t = float(times[i])

        if not filt.initialized:
            # Initialize from the first GPS fix if one exists at or
            # before this step, else at the origin with wide covariance.
            if n_gps > 0 and float(streams.gps_times[0]) <= t:
                if use_quarantine and monitor is not None:
                    h = monitor.observe_gps(
                        t, float(streams.gps_accuracy_m[0])
                    )
                    sigma = float(streams.gps_accuracy_m[0]) / 2.0
                    filt.init_from_fix(streams.gps_positions[0], sigma)
                else:
                    filt.init_from_fix(
                        streams.gps_positions[0],
                        filter_cfg.gps_nominal_sigma_m,
                    )
                gps_ptr = 1
            else:
                filt.init_at_origin()

        if use_quarantine and monitor is not None:
            monitor.check_stale(t)
            vio_h = monitor.observe_vio(
                t, streams.vio_tracking[i], int(streams.vio_features[i])
            )
            lidar_h = monitor.observe_lidar(t, float(streams.lidar_confidence[i]))
            if i > 0:
                if vio_h.state == HealthState.QUARANTINED:
                    filt.coast()
                    filt.n_skipped_vio += 1
                else:
                    lidar_mult = lidar_h.variance_multiplier
                    if not np.isfinite(lidar_mult):
                        # LiDAR is a corroborator, not a gate.
                        lidar_mult = filter_cfg.vio_multiplier_cap
                    combined = min(
                        vio_h.variance_multiplier * lidar_mult,
                        filter_cfg.vio_multiplier_cap,
                    )
                    filt.propagate(streams.vio_deltas[i], combined)
        else:
            if i > 0:
                # Naive mode: fuse every delivered VIO delta at face
                # value, including zeros during a blackout.
                filt.propagate(streams.vio_deltas[i], 1.0)

        if consistency is not None and i > 0:
            # Raw increments, fused or not: recovery is never circular.
            consistency.on_step(
                streams.vio_deltas[i],
                odometry_healthy(streams.vio_tracking[i],
                                 streams.vio_features[i], health_cfg),
            )

        # GPS updates due at this step.
        while gps_ptr < n_gps and float(streams.gps_times[gps_ptr]) <= t + 1e-9:
            if use_quarantine and monitor is not None:
                acc = float(streams.gps_accuracy_m[gps_ptr])
                h = monitor.observe_gps(t, acc)
                filt.update_gps(
                    streams.gps_positions[gps_ptr],
                    sigma_m=acc / 2.0,
                    variance_multiplier=h.variance_multiplier,
                )
                if consistency is not None:
                    was = consistency.active
                    consistency.on_fix(
                        t, float(streams.gps_times[gps_ptr]),
                        streams.gps_positions[gps_ptr], acc,
                    )
                    if consistency.active and not was:
                        monitor.set_hold("vio", t, "gps_odometry_disagreement")
                    elif was and not consistency.active:
                        monitor.clear_hold("vio", t)
            else:
                filt.update_gps(
                    streams.gps_positions[gps_ptr],
                    sigma_m=filter_cfg.gps_nominal_sigma_m,
                    variance_multiplier=1.0,
                )
            gps_ptr += 1

        # Loop-closure updates due at this step (both modes alike:
        # checkpoints are verified detections in v1).
        while loop_ptr < n_loop and float(streams.loop_times[loop_ptr]) <= t + 1e-9:
            filt.update_loop_closure(
                streams.loop_positions[loop_ptr],
                sigma_m=filter_cfg.loop_sigma_m,
                variance_multiplier=1.0,
            )
            loop_ptr += 1

        est[i] = filt.position()

        if step_callback is not None:
            sigma = float(np.sqrt(np.max(filt.var))) if filt.var is not None else float("inf")
            if monitor is not None:
                quarantined = {
                    s
                    for s, h in monitor.sources.items()
                    if h.state == HealthState.QUARANTINED
                }
            else:
                quarantined = set()
            step_callback(t, est[i].copy(), sigma, quarantined)

    if events_out is not None:
        evs = list(monitor.events) if monitor is not None else []
        if consistency is not None:
            evs += [{"source": "gps_vs_odometry", "cause": "consistency",
                     **e} for e in consistency.events]
        events_out.extend(sorted(evs, key=lambda e: e["t_s"]))
    health_summary = monitor.summary() if monitor is not None else {}
    return est, filt.stats(), health_summary


def run_experiment(
    base_streams: SensorStreams,
    scenario: Scenario,
    use_quarantine: bool,
    seed: int = 0,
    health_cfg: HealthConfig | None = None,
    filter_cfg: FilterConfig | None = None,
) -> RunResult:
    """One run: inject the scenario, filter it, score it."""
    rng = np.random.default_rng(seed)
    streams, deg_log = inject_degradation(base_streams, scenario, rng)
    t0 = time.perf_counter()
    est, stats, health = run_filter(
        streams, use_quarantine, health_cfg, filter_cfg
    )
    runtime = time.perf_counter() - t0
    ate = ate_metrics(est, streams.gt_positions)
    rpe = rpe_metrics(est, streams.gt_positions, delta_steps=10)
    return RunResult(
        sequence=base_streams.sequence,
        scenario=scenario.name,
        mode="quarantine" if use_quarantine else "naive",
        gt_label=base_streams.gt_label,
        ate_rmse_m=ate["ate_rmse_m"],
        ate_max_m=ate["ate_max_m"],
        ate_mean_m=ate["ate_mean_m"],
        ate_n=ate["n"],
        rpe_rmse_m=rpe["rpe_rmse_m"],
        rpe_mean_m=rpe["rpe_mean_m"],
        rpe_n=rpe["n"],
        runtime_s=runtime,
        filter_stats=stats,
        health_summary=health,
        degradation_log=deg_log,
    )


def run_all(
    bases: list[SensorStreams],
    scenario_names: list[str] | None = None,
    health_cfg: HealthConfig | None = None,
    filter_cfg: FilterConfig | None = None,
) -> list[RunResult]:
    """Every sequence x scenario x mode. Deterministic seeds derived
    from the sequence and scenario index, so reruns reproduce."""
    names = scenario_names or list(SCENARIOS.keys())
    results: list[RunResult] = []
    for si, base in enumerate(bases):
        duration = float(base.times[-1] - base.times[0])
        for ci, name in enumerate(names):
            scenario = SCENARIOS[name]
            for w in scenario.windows:
                if w.end_s > duration:
                    raise ValueError(
                        f"scenario {name} window ends at {w.end_s}s but "
                        f"sequence {base.sequence} lasts {duration:.1f}s"
                    )
            seed = 1000 + si * 100 + ci
            for use_q in (True, False):
                results.append(
                    run_experiment(
                        base, scenario, use_q, seed=seed,
                        health_cfg=health_cfg, filter_cfg=filter_cfg,
                    )
                )
    return results


def summarize(results: list[RunResult]) -> list[dict]:
    """One row per (sequence, scenario) with both modes side by side,
    plus the quarantine improvement in ATE RMSE."""
    rows: list[dict] = []
    by_key: dict[tuple[str, str], dict[str, RunResult]] = {}
    for r in results:
        by_key.setdefault((r.sequence, r.scenario), {})[r.mode] = r
    for (seq, scen), modes in sorted(by_key.items()):
        q = modes.get("quarantine")
        nv = modes.get("naive")
        if q is None or nv is None:
            continue
        improvement = nv.ate_rmse_m - q.ate_rmse_m
        rows.append(
            {
                "sequence": seq,
                "scenario": scen,
                "ate_rmse_quarantine_m": round(q.ate_rmse_m, 3),
                "ate_rmse_naive_m": round(nv.ate_rmse_m, 3),
                "ate_rmse_improvement_m": round(improvement, 3),
                "ate_max_quarantine_m": round(q.ate_max_m, 3),
                "ate_max_naive_m": round(nv.ate_max_m, 3),
                "rpe_rmse_quarantine_m": round(q.rpe_rmse_m, 3),
                "rpe_rmse_naive_m": round(nv.rpe_rmse_m, 3),
                "ate_n": q.ate_n,
                "rpe_n": q.rpe_n,
            }
        )
    return rows
