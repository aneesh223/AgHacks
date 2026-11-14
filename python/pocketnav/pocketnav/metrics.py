"""Metrics: ATE and RPE, per run, with n always stated.

- ATE (absolute trajectory error): Euclidean distance between the
  estimated and ground truth position at each timestamp, after no
  alignment. No alignment is needed here because estimates and ground
  truth share one world frame: GPS anchors the global frame and the
  synthetic sensors are derived from ground truth in that frame.
  Reported as RMSE and max, with n = number of compared poses.
- RPE (relative pose error): translation error of motion over a fixed
  interval (default 10 steps = 1.0 s at 10 Hz). For each pair (i, j)
  with j = i + delta, err = ||(est_j - est_i) - (gt_j - gt_i)||.
  Reported as RMSE and mean, with n = number of compared pairs.

All metrics are COMPUTED from MEASURED ground truth and SYNTHETIC
sensor streams. They are not robot measurements.
"""

from __future__ import annotations

import numpy as np


def ate_metrics(est: np.ndarray, gt: np.ndarray) -> dict:
    """Absolute trajectory error. est and gt are (n, 3), same frame."""
    est = np.asarray(est, dtype=float)
    gt = np.asarray(gt, dtype=float)
    if est.shape != gt.shape:
        raise ValueError(f"shape mismatch: est {est.shape} vs gt {gt.shape}")
    if len(est) == 0:
        raise ValueError("empty trajectory")
    err = np.linalg.norm(est - gt, axis=1)
    return {
        "ate_rmse_m": float(np.sqrt(np.mean(err**2))),
        "ate_max_m": float(np.max(err)),
        "ate_mean_m": float(np.mean(err)),
        "n": int(len(err)),
    }


def rpe_metrics(
    est: np.ndarray, gt: np.ndarray, delta_steps: int = 10
) -> dict:
    """Relative pose error over pairs separated by delta_steps."""
    est = np.asarray(est, dtype=float)
    gt = np.asarray(gt, dtype=float)
    if est.shape != gt.shape:
        raise ValueError(f"shape mismatch: est {est.shape} vs gt {gt.shape}")
    n = len(est) - delta_steps
    if n <= 0:
        raise ValueError("trajectory too short for RPE delta")
    est_rel = est[delta_steps:] - est[:-delta_steps]
    gt_rel = gt[delta_steps:] - gt[:-delta_steps]
    err = np.linalg.norm(est_rel - gt_rel, axis=1)
    return {
        "rpe_rmse_m": float(np.sqrt(np.mean(err**2))),
        "rpe_mean_m": float(np.mean(err)),
        "rpe_delta_steps": int(delta_steps),
        "n": int(len(err)),
    }
