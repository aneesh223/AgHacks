"""Fusion: complementary filter with Kalman-style absolute updates.

Design choice: a correct simple filter beats a broken fancy one. This
is a position-only complementary filter, not a full error-state EKF:
- Prediction (high rate): integrate VIO relative increments. VIO is
  cm-level locally but drifts, so the prediction step grows covariance.
- Update (low rate): GPS fixes and absolute loop-closure fixes
  (ArUco checkpoint style) correct the position with a Kalman gain
  computed from the current covariance and the inflated measurement
  covariance. GPS is a coarse global anchor, not a precise fix.
- LiDAR role in v1: LiDAR does not produce a pose here. It is a VIO
  corroborator. When LiDAR depth confidence is low, the VIO step
  covariance is inflated (depth loss degrades VIO scale), so the
  filter leans more on absolute fixes. No LiDAR odometry is claimed.

State: position p (3,) and a diagonal covariance P (3,) stored as
per-axis variances. Orientation is not estimated in v1; VIO increments
arrive already expressed in the world frame (ARKit provides world-frame
camera motion; the organizer SLAM provides world-frame odometry).

Two modes, for the ablation in the evaluation harness:
- use_quarantine=True (PocketNav): health-driven covariance inflation
  plus exclusion of quarantined sources. This is the real system.
- use_quarantine=False (naive baseline): fixed nominal covariances,
  every delivered sample fused, no exclusion. This is what happens
  without an integrity layer. It exists only as a comparison point.

Both modes see identical sensor streams, so the ATE difference between
them is attributable to the integrity layer, not to different inputs.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np


@dataclass
class FilterConfig:
    """Nominal (healthy) noise parameters. All sigmas in metres."""

    # VIO per-step increment sigma, per axis, when healthy.
    vio_step_sigma_m: float = 0.01
    # Extra process noise added on every propagation step.
    process_sigma_m: float = 0.002
    # Position sigma growth per step while coasting with no VIO
    # (VIO quarantined: hold position, grow uncertainty). 0.5 m per
    # 0.1 s step assumes unknown velocity up to about 5 m/s. A farm
    # robot moves near 1 m/s, so this is conservative for the robot;
    # the KITTI car moves near 8 m/s, so it is, if anything, too
    # small there. The point is that coasting must grow uncertainty
    # fast enough for 1 Hz GPS to actually correct the estimate:
    # with a 0.05 m coast sigma the GPS gain stays near 0.1 and the
    # estimate lags a moving vehicle by tens of metres.
    coast_sigma_m: float = 0.5
    # Cap on the combined VIO step variance multiplier (VIO health x
    # LiDAR corroboration). Smaller than the health monitor cap: a
    # dead LiDAR means VIO scale is uncorroborated, not that VIO is
    # worthless, so 25x (5x sigma) is the most VIO is ever distrusted
    # while still being fused.
    vio_multiplier_cap: float = 25.0
    # GPS measurement sigma when healthy (phone GPS 0.5-1.8 m open sky;
    # 1.0 m nominal). The filter uses the reported accuracy radius in
    # quarantine mode, this value only in naive mode and at init.
    gps_nominal_sigma_m: float = 1.0
    # Loop-closure (ArUco checkpoint) measurement sigma.
    loop_sigma_m: float = 0.15
    # Initial covariance (variance) per axis when no GPS fix is
    # available at startup.
    init_variance: float = 25.0


class ComplementaryFilter:
    def __init__(self, cfg: FilterConfig | None = None):
        self.cfg = cfg or FilterConfig()
        self.p: np.ndarray | None = None
        self.var: np.ndarray | None = None  # per-axis variance, shape (3,)
        self.n_propagations = 0
        self.n_gps_updates = 0
        self.n_loop_updates = 0
        self.n_coast_steps = 0
        self.n_skipped_gps = 0
        self.n_skipped_vio = 0

    @property
    def initialized(self) -> bool:
        return self.p is not None

    def init_from_fix(self, z: np.ndarray, sigma_m: float) -> None:
        """Initialize position from the first absolute fix."""
        self.p = np.asarray(z, dtype=float).copy()
        self.var = np.full(3, float(sigma_m) ** 2)

    def init_at_origin(self) -> None:
        self.p = np.zeros(3)
        self.var = np.full(3, self.cfg.init_variance)

    def propagate(self, delta: np.ndarray, vio_variance_multiplier: float) -> None:
        """Integrate one VIO increment, growing covariance.

        vio_variance_multiplier comes from the health monitor: 1.0 when
        VIO and LiDAR are healthy, larger when either is degraded.
        """
        if not self.initialized:
            return
        assert self.p is not None and self.var is not None
        mult = vio_variance_multiplier
        if not math.isfinite(mult):
            # Infinite multiplier means quarantined: do not propagate.
            self.coast()
            return
        step_var = (self.cfg.vio_step_sigma_m ** 2) * mult
        step_var += self.cfg.process_sigma_m ** 2
        self.p = self.p + np.asarray(delta, dtype=float)
        self.var = self.var + step_var
        self.n_propagations += 1

    def coast(self) -> None:
        """No trustworthy motion input: hold position, grow uncertainty."""
        if not self.initialized:
            return
        assert self.var is not None
        self.var = self.var + self.cfg.coast_sigma_m ** 2
        self.n_coast_steps += 1

    def _update(self, z: np.ndarray, sigma_m: float, variance_multiplier: float) -> bool:
        """One diagonal Kalman update. Returns False if excluded."""
        if not self.initialized:
            return False
        assert self.p is not None and self.var is not None
        if not math.isfinite(variance_multiplier):
            return False
        r_var = (float(sigma_m) ** 2) * variance_multiplier
        gain = self.var / (self.var + r_var)
        self.p = self.p + gain * (np.asarray(z, dtype=float) - self.p)
        self.var = (1.0 - gain) * self.var
        return True

    def update_gps(
        self, z: np.ndarray, sigma_m: float, variance_multiplier: float
    ) -> bool:
        ok = self._update(z, sigma_m, variance_multiplier)
        if ok:
            self.n_gps_updates += 1
        else:
            self.n_skipped_gps += 1
        return ok

    def update_loop_closure(
        self, z: np.ndarray, sigma_m: float, variance_multiplier: float = 1.0
    ) -> bool:
        ok = self._update(z, sigma_m, variance_multiplier)
        if ok:
            self.n_loop_updates += 1
        return ok

    def position(self) -> np.ndarray:
        assert self.p is not None
        return self.p.copy()

    def stats(self) -> dict:
        return {
            "n_propagations": self.n_propagations,
            "n_gps_updates": self.n_gps_updates,
            "n_loop_updates": self.n_loop_updates,
            "n_coast_steps": self.n_coast_steps,
            "n_skipped_gps": self.n_skipped_gps,
            "n_skipped_vio": self.n_skipped_vio,
        }
