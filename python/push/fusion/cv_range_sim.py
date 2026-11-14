#!/usr/bin/env python3
"""Range-only localization needs a motion model: constant-velocity test.

range_fusion.py showed that a single UWB range to one anchor does NOT
bound the error of the position-only PocketNav filter when VIO and GPS
die: the range constrains one dimension, the coast model pins the other
two, and the estimate sits on the near side of the range circle while
the truth drives away (final error about 29 m vs about 25 m coasting).

This file tests the two fixes, both SYNTHETIC:

  Fix 1, a velocity state. A constant-velocity filter keeps a velocity
  estimate, so the range history plus motion makes the position
  observable (classic range-only tracking: a moving observer with
  range-only measurements to a fixed beacon is observable when the
  observer maneuvers). This is a standalone prototype; folding a
  velocity state into pocketnav/fusion.py is Saturday work, scoped in
  PUSH.md.

  Fix 2, a second anchor. Two ranges intersect at two points, and the
  motion prior disambiguates them. The second anchor would be Phone 3
  placed on the ground at a known position instead of riding the cart
  as the sun compass. That is a real trade-off, decided in PUSH.md.

Labels: SYNTHETIC means generated data, never a measurement. No em
dashes in this file, by team rule.
"""

from __future__ import annotations

import math

import numpy as np


class CVFilter:
    """Constant-velocity filter, state [x, y, z, vx, vy, vz].

    Full 6x6 covariance. Predict with constant velocity plus process
    noise on velocity. Range update with the linearized measurement
    Jacobian H = [-u, 0, 0, 0] (gradient of range wrt position, zero
    wrt velocity). GPS update is a direct position observation.
    """

    def __init__(self, q_vel: float = 0.05):
        self.x: np.ndarray | None = None
        self.P: np.ndarray | None = None
        self.q_vel = q_vel

    def init(self, pos, vel, pos_sigma: float = 1.0, vel_sigma: float = 0.5):
        self.x = np.concatenate([np.asarray(pos, float), np.asarray(vel, float)])
        self.P = np.diag(
            [pos_sigma**2] * 3 + [vel_sigma**2] * 3
        )

    def predict(self, dt: float) -> None:
        assert self.x is not None and self.P is not None
        F = np.eye(6)
        F[0, 3] = dt
        F[1, 4] = dt
        F[2, 5] = dt
        self.x = F @ self.x
        Q = np.zeros((6, 6))
        q = (self.q_vel * dt) ** 2
        Q[3, 3] = q
        Q[4, 4] = q
        Q[5, 5] = q
        self.P = F @ self.P @ F.T + Q

    def update_range(self, anchor, range_m: float, sigma_m: float) -> bool:
        assert self.x is not None and self.P is not None
        anchor = np.asarray(anchor, dtype=float)
        to_anchor = anchor - self.x[:3]
        r_pred = float(np.linalg.norm(to_anchor))
        if r_pred < 1e-6:
            return False
        u = to_anchor / r_pred
        H = np.zeros(6)
        H[:3] = -u
        residual = float(range_m) - r_pred
        S = float(H @ self.P @ H) + sigma_m**2
        K = (self.P @ H) / S
        self.x = self.x + K * residual
        self.P = self.P - np.outer(K, H @ self.P)
        return True

    def update_gps(self, pos, sigma_m: float) -> None:
        assert self.x is not None and self.P is not None
        H = np.zeros((3, 6))
        H[0, 0] = 1.0
        H[1, 1] = 1.0
        H[2, 2] = 1.0
        residual = np.asarray(pos, dtype=float) - self.x[:3]
        S = H @ self.P @ H.T + (sigma_m**2) * np.eye(3)
        K = self.P @ H.T @ np.linalg.inv(S)
        self.x = self.x + K @ residual
        self.P = self.P - K @ H @ self.P

    def position(self) -> np.ndarray:
        assert self.x is not None
        return self.x[:3].copy()


def simulate_cv(
    duration_s: float = 60.0,
    dt: float = 0.1,
    speed_mps: float = 0.5,
    kill_at_s: float = 10.0,
    anchors=((15.0, -5.0, 0.0),),
    range_hz: float = 5.0,
    range_sigma_m: float = 0.10,
    seed: int = 0,
) -> dict:
    """Same dead-drive scenario as range_fusion.simulate_dead_drive,
    but with the constant-velocity filter. Before the kill the filter
    gets GPS at 1 Hz (which also lets it learn the velocity); after
    the kill it gets range measurements only.
    """
    rng = np.random.default_rng(seed)
    n_steps = int(duration_s / dt)
    kill_step = int(kill_at_s / dt)
    range_every = max(1, int(round(1.0 / (range_hz * dt))))
    anchor_vs = [np.array(a, dtype=float) for a in anchors]

    filt = CVFilter()
    filt.init(np.zeros(3), np.zeros(3))

    errors = []
    for step in range(n_steps):
        t = step * dt
        truth = np.array([speed_mps * t, 0.0, 0.0])
        filt.predict(dt)
        if step < kill_step:
            if step % 10 == 0:
                gps = truth + rng.normal(0.0, 1.0, size=3)
                filt.update_gps(gps, 1.0)
        else:
            if step % range_every == 0:
                for anchor_v in anchor_vs:
                    true_range = float(np.linalg.norm(anchor_v - truth))
                    measured = true_range + rng.normal(0.0, range_sigma_m)
                    filt.update_range(anchor_v, measured, range_sigma_m)
        if step >= kill_step:
            errors.append(float(np.linalg.norm(filt.position() - truth)))
    errors = np.array(errors)
    return {
        "final_error_m": float(errors[-1]),
        "max_error_m": float(errors.max()),
        "rms_error_m": float(np.sqrt(np.mean(errors**2))),
    }


def main() -> int:
    print("Constant-velocity filter, VIO and GPS killed at t=10 s.")
    print("Robot drives +x at 0.5 m/s. Range sigma 0.10 m (UWB), 5 Hz.")
    print()
    modes = [
        ("CV, coast only (no range)", dict(anchors=(), range_hz=0.0)),
        ("CV, one anchor at (15, -5)", dict(anchors=((15.0, -5.0, 0.0),))),
        (
            "CV, two anchors at (15, -5) and (25, 6)",
            dict(anchors=((15.0, -5.0, 0.0), (25.0, 6.0, 0.0))),
        ),
        (
            "CV, one anchor, acoustic sigma 0.20 m",
            dict(anchors=((15.0, -5.0, 0.0),), range_sigma_m=0.20),
        ),
    ]
    for name, kwargs in modes:
        finals, maxes, rms = [], [], []
        for seed in range(5):
            if kwargs.get("range_hz", 5.0) == 0.0:
                # No range measurements at all: pass an empty anchor
                # list and a range rate that never fires.
                r = simulate_cv(seed=seed, anchors=(), range_hz=1e-9)
            else:
                r = simulate_cv(seed=seed, **kwargs)
            finals.append(r["final_error_m"])
            maxes.append(r["max_error_m"])
            rms.append(r["rms_error_m"])
        print(f"{name}:")
        print(f"  final error m: mean {np.mean(finals):.2f}, "
              f"min {np.min(finals):.2f}, max {np.max(finals):.2f}")
        print(f"  max error m:   mean {np.mean(maxes):.2f}")
        print(f"  RMS error m:   mean {np.mean(rms):.2f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
