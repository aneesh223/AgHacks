"""Causal GPS / odometry motion-consistency check.

The health monitor scores each source on its own self-report, so
faults that keep reporting normally (wheel slip, drift) are silent
to it. This check compares two sources against each other: over a
trailing window, the displacement implied by raw odometry
increments versus the displacement between two GPS fixes.

Causality and inputs
--------------------
- Uses only current and past samples. Never ground truth, never a
  future sample.
- GPS: only fixes that self-report healthy accuracy
  (accuracy_m <= gps_max_accuracy_m) and are fresh (processed
  within max_fix_age_s of their timestamp). A window whose
  reference fix is missing (outage, bad accuracy) is not checked:
  no evidence, so the state does not change.
- Odometry: the raw delivered increments, independent of whether
  the filter is currently fusing them, so recovery never requires
  fusing a quarantined source. A window that contains any step
  where odometry self-reported unhealthy is not checked; the
  self-report path already handles that case.

What a flag means
-----------------
A flag means the two sources DISAGREE persistently. It does not
identify which one is faulty. The integration in
evaluate.run_filter excludes odometry while the flag is up (DESIGN
policy: GPS is the only absolute anchor in this design, and a GPS
fault that self-reports healthy accuracy would also raise this
flag). Every flag is logged as an event so false flags are
reportable.

Parameters (DESIGN unless noted)
--------------------------------
- window_s 30 s: long enough that a scale or drift fault grows
  above the fixed GPS noise of the two endpoint fixes.
- persist_checks 3 consecutive disagreeing checks (1 Hz GPS, so
  about 3 s) before flagging: one outlier fix touches two
  non-consecutive checks (as the current fix and, one window later,
  as the reference) and cannot flag alone.
- recover_checks 10 consecutive agreeing checks before clearing.
- threshold_m: COMPUTED by calibrate_consistency on the
  calibration segment only, as margin (1.5, DESIGN) times the 0.99
  quantile of the healthy disagreement there, floor 1.0 m. The
  default inf never flags, so the check is strictly opt-in.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from pocketnav.health import HealthConfig, vio_score


@dataclass
class ConsistencyConfig:
    window_s: float = 30.0
    # The reference fix must lie in [t - window_s - ref_tolerance_s,
    # t - window_s].
    ref_tolerance_s: float = 1.5
    max_fix_age_s: float = 0.5
    gps_max_accuracy_m: float = 2.0
    threshold_m: float = math.inf
    persist_checks: int = 3
    recover_checks: int = 10
    horiz_axes: tuple = (0, 1)


class ConsistencyMonitor:
    """Feed on_step once per filter step (i > 0) and on_fix for each
    GPS fix as it is processed."""

    def __init__(self, cfg: ConsistencyConfig):
        self.cfg = cfg
        self._cum = np.zeros(3)
        self._n_bad = 0
        self._fixes: list[tuple[float, np.ndarray, np.ndarray, int]] = []
        self._n_dis = 0
        self._n_agree = 0
        self.active = False
        self.n_checks = 0
        self.n_disagree_checks = 0
        self.disagreements: list[tuple[float, float]] = []
        self.events: list[dict] = []

    def on_step(self, delta, odo_healthy: bool) -> None:
        self._cum = self._cum + np.asarray(delta, dtype=float)
        if not odo_healthy:
            self._n_bad += 1

    def on_fix(self, t_step: float, t_fix: float, position, accuracy_m: float):
        """Returns the disagreement in metres, or None if no check ran."""
        cfg = self.cfg
        acc = float(accuracy_m)
        age = float(t_step) - float(t_fix)
        if not (math.isfinite(acc) and 0.0 < acc <= cfg.gps_max_accuracy_m):
            return None
        if not (0.0 <= age <= cfg.max_fix_age_s):
            return None
        pos = np.asarray(position, dtype=float)
        lo = t_fix - cfg.window_s - cfg.ref_tolerance_s
        hi = t_fix - cfg.window_s
        ref = None
        for f in reversed(self._fixes):
            if f[0] <= hi:
                if f[0] >= lo:
                    ref = f
                break
        self._fixes.append((float(t_fix), pos, self._cum.copy(), self._n_bad))
        self._fixes = [f for f in self._fixes if f[0] >= lo - 1.0]
        if ref is None or ref[3] != self._n_bad:
            return None
        ax = list(cfg.horiz_axes)
        gps_disp = pos[ax] - ref[1][ax]
        odo_disp = self._cum[ax] - ref[2][ax]
        d = float(np.linalg.norm(gps_disp - odo_disp))
        self.n_checks += 1
        self.disagreements.append((float(t_step), d))
        if d > cfg.threshold_m:
            self.n_disagree_checks += 1
            self._n_dis += 1
            self._n_agree = 0
            if not self.active and self._n_dis >= cfg.persist_checks:
                self.active = True
                self.events.append({"t_s": float(t_step),
                                    "event": "disagreement_on",
                                    "disagreement_m": d})
        else:
            self._n_agree += 1
            self._n_dis = 0
            if self.active and self._n_agree >= cfg.recover_checks:
                self.active = False
                self.events.append({"t_s": float(t_step),
                                    "event": "disagreement_off",
                                    "disagreement_m": d})
        return d


def odometry_healthy(tracking: str, features: int, health_cfg: HealthConfig) -> bool:
    """Odometry self-report alone (not the monitor state, which also
    carries consistency holds), so the check is never circular."""
    return vio_score(tracking, int(features), health_cfg) >= health_cfg.healthy_score


def replay_consistency(
    streams,
    cfg: ConsistencyConfig,
    health_cfg: HealthConfig | None = None,
    t_end: float | None = None,
) -> ConsistencyMonitor:
    """Run the check over raw streams with the same step / fix order
    as evaluate.run_filter, stopping before t_end if given."""
    health_cfg = health_cfg or HealthConfig()
    mon = ConsistencyMonitor(cfg)
    gps_t = np.asarray(streams.gps_times, dtype=float)
    ptr = 0
    for i, t in enumerate(np.asarray(streams.times, dtype=float)):
        if t_end is not None and t >= t_end:
            break
        if i > 0:
            mon.on_step(
                streams.vio_deltas[i],
                odometry_healthy(streams.vio_tracking[i],
                                 streams.vio_features[i], health_cfg),
            )
        while ptr < len(gps_t) and gps_t[ptr] <= t + 1e-9:
            mon.on_fix(t, gps_t[ptr], streams.gps_positions[ptr],
                       streams.gps_accuracy_m[ptr])
            ptr += 1
    return mon


def calibrate_consistency(
    streams,
    cfg: ConsistencyConfig,
    health_cfg: HealthConfig | None = None,
    calib_end_s: float = 200.0,
    quantile: float = 0.99,
    margin: float = 1.5,
    floor_m: float = 1.0,
    min_checks: int = 20,
) -> dict:
    """Size threshold_m on the calibration segment only (t <
    calib_end_s). Reads GPS and odometry, never ground truth."""
    mon = replay_consistency(streams, cfg, health_cfg, t_end=calib_end_s)
    d = np.array([v for _, v in mon.disagreements], dtype=float)
    if len(d) < min_checks:
        raise ValueError(
            f"consistency calibration needs {min_checks} checks before "
            f"{calib_end_s} s, got {len(d)}"
        )
    q = float(np.quantile(d, quantile))
    return {
        "n_checks": int(len(d)),
        "quantile": quantile,
        "quantile_m": q,
        "max_m": float(d.max()),
        "margin": margin,
        "floor_m": floor_m,
        "threshold_m": max(floor_m, margin * q),
        "calib_end_s": calib_end_s,
    }
