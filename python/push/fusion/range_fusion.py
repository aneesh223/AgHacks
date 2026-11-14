#!/usr/bin/env python3
"""Range updates for the PocketNav complementary filter.

A UWB range (Phone 1 to Phone 2, the watcher on a tripod at a known
position) or an acoustic two-way range (same pair, chirp instead of
radio) is a distance to a known anchor, not an absolute position.
This module adds that measurement to the existing ComplementaryFilter
without touching pocketnav code: it operates on a filter instance
through its public attributes (p, var).

Math: linearized range update, the same idea as a GPS pseudorange
update. Let u be the unit vector from the current position estimate
to the anchor, r_pred the predicted range, and r the measured range.
The residual (r - r_pred) is applied along u with a scalar Kalman
gain computed from the variance along u. The filter stores a diagonal
covariance, so the covariance update is the diagonal approximation:
var_i is scaled by (1 - K_i * u_i). That approximation is documented
here, not hidden: it slightly underestimates the cross-axis
correlation a range measurement creates, which makes the filter
marginally conservative, never overconfident. A range from one anchor
constrains the radial direction well and the tangential direction
poorly; the simulation below measures exactly how much that matters.

Health scoring for UWB follows the pattern in Apple's own Nearby
Interaction sample code (Finding devices with precision, iOS 17):
a measurement is high quality when the framework produced 8 or more
distinct measurements in the last 2 seconds and the distance is
within the extended distance measurement range. The score function
here mirrors that rule.

Labels: SYNTHETIC means generated data, never a measurement. PROVED
means measured on cited public data or a cited paper. COMPUTED means
derived from stated inputs by code in this repo. No em dashes in
this file, by team rule.
"""

from __future__ import annotations

import math
import os
import sys

import numpy as np

sys.path.insert(
    0,
    os.path.join(
        os.path.dirname(os.path.abspath(__file__)),
        "..",
        "..",
        "pocketnav",
    ),
)

from pocketnav.fusion import ComplementaryFilter  # noqa: E402


def apply_range_update(
    filt: ComplementaryFilter,
    anchor: np.ndarray,
    range_m: float,
    sigma_m: float,
    variance_multiplier: float = 1.0,
) -> bool:
    """One linearized range update. Returns False if excluded.

    anchor: known anchor position in the filter frame, shape (3,).
    range_m: measured distance from the robot to the anchor, metres.
    sigma_m: 1-sigma range noise of the measurement, metres.
    variance_multiplier: health inflation, same convention as the
      filter (inf means quarantined, excluded).
    """
    if not filt.initialized:
        return False
    if not math.isfinite(variance_multiplier):
        return False
    if not math.isfinite(range_m) or range_m < 0:
        return False
    assert filt.p is not None and filt.var is not None
    to_anchor = np.asarray(anchor, dtype=float) - filt.p
    r_pred = float(np.linalg.norm(to_anchor))
    if r_pred < 1e-6:
        # Estimate sits on the anchor; the direction is undefined.
        return False
    u = to_anchor / r_pred
    residual = float(range_m) - r_pred
    var_along = float(np.sum(filt.var * u * u))
    r_var = (float(sigma_m) ** 2) * float(variance_multiplier)
    denom = var_along + r_var
    if denom <= 0:
        return False
    # The gradient of predicted range with respect to position is -u
    # (moving toward the anchor shrinks the range), so the Kalman gain
    # carries a minus sign: p -= K * residual. The plus sign here is a
    # positive feedback loop and the estimate diverges; this was caught
    # by the dead-drive simulation, which is why the sim exists.
    k = filt.var * u / denom
    filt.p = filt.p - k * residual
    # Diagonal approximation of the covariance update, see module doc.
    filt.var = filt.var * np.maximum(0.0, 1.0 - k * u)
    return True


def apply_direction_fix(
    filt: ComplementaryFilter,
    anchor: np.ndarray,
    direction_world: np.ndarray,
    range_m: float,
    angle_sigma_rad: float,
    range_sigma_m: float,
    variance_multiplier: float = 1.0,
) -> bool:
    """Position fix from a UWB distance plus direction measurement.

    direction_world is the unit vector from the robot toward the
    anchor, already rotated into the filter frame (the phone's ARKit
    attitude does that rotation on device). The measured position is
    anchor - range * direction. The fix sigma is the larger of the
    range sigma and the lateral sigma implied by the angular error
    (range * tan(angle_sigma)), so a coarse direction cannot claim
    a precise fix. The fix enters through the filter's existing
    loop-closure update, which is the absolute-update path.
    """
    if not filt.initialized:
        return False
    if not math.isfinite(variance_multiplier):
        return False
    d = np.asarray(direction_world, dtype=float)
    norm = float(np.linalg.norm(d))
    if norm < 1e-6 or not math.isfinite(range_m) or range_m < 0:
        return False
    d = d / norm
    measured_pos = np.asarray(anchor, dtype=float) - float(range_m) * d
    lateral_sigma = float(range_m) * math.tan(float(angle_sigma_rad))
    sigma = max(float(range_sigma_m), lateral_sigma)
    return filt.update_loop_closure(measured_pos, sigma, variance_multiplier)


def uwb_health_score(
    distance_available: bool,
    n_samples_last_2s: int,
    distance_m: float | None = None,
    max_distance_m: float = 50.0,
) -> float:
    """Health score for a UWB peer session, 0.0 to 1.0.

    Mirrors the quality rule in Apple's Finding devices with precision
    sample: 8 or more distinct measurements in the last 2 seconds and
    a distance within the extended range counts as high quality.
    """
    if not distance_available:
        return 0.0
    if distance_m is not None and distance_m > max_distance_m:
        return 0.0
    if n_samples_last_2s >= 8:
        return 1.0
    if n_samples_last_2s >= 3:
        return 0.5
    return 0.0


def simulate_dead_drive(
    duration_s: float = 60.0,
    dt: float = 0.1,
    speed_mps: float = 0.5,
    kill_at_s: float = 10.0,
    anchor: tuple[float, float, float] = (15.0, -5.0, 0.0),
    range_hz: float = 5.0,
    range_sigma_m: float = 0.10,
    direction_sigma_deg: float = 10.0,
    use_range: bool = True,
    use_direction: bool = False,
    seed: int = 0,
) -> dict:
    """Drive a straight line, kill VIO and GPS at kill_at_s, and see
    whether range (and optionally direction) to a known anchor keeps
    the position bounded. SYNTHETIC throughout: the ground truth is a
    straight line, the VIO increments carry Gaussian noise, the range
    measurements carry Gaussian noise. Returns error statistics over
    the dead period (after kill_at_s).
    """
    rng = np.random.default_rng(seed)
    n_steps = int(duration_s / dt)
    kill_step = int(kill_at_s / dt)
    range_every = max(1, int(round(1.0 / (range_hz * dt))))
    anchor_v = np.array(anchor, dtype=float)
    angle_sigma = math.radians(direction_sigma_deg)

    filt = ComplementaryFilter()
    filt.init_from_fix(np.zeros(3), 1.0)

    errors = []
    truth = np.zeros(3)
    for step in range(n_steps):
        t = step * dt
        truth = np.array([speed_mps * t, 0.0, 0.0])
        if step < kill_step:
            # VIO healthy: true increment plus noise.
            delta = np.array([speed_mps * dt, 0.0, 0.0])
            delta = delta + rng.normal(0.0, 0.01, size=3)
            filt.propagate(delta, 1.0)
            if step % 10 == 0:
                gps = truth + rng.normal(0.0, 1.0, size=3)
                filt.update_gps(gps, 1.0, 1.0)
        else:
            # VIO dead and GPS dead: coast, then range updates.
            filt.coast()
            if use_range and step % range_every == 0:
                true_range = float(np.linalg.norm(anchor_v - truth))
                measured = true_range + rng.normal(0.0, range_sigma_m)
                if use_direction:
                    # True bearing from robot to anchor, plus angular noise.
                    to_anchor = anchor_v - truth
                    true_dir = to_anchor / np.linalg.norm(to_anchor)
                    # Perturb the direction by a small random rotation.
                    axis = np.array([0.0, 0.0, 1.0])
                    ang = rng.normal(0.0, angle_sigma)
                    ca, sa = math.cos(ang), math.sin(ang)
                    rot = np.array(
                        [[ca, -sa, 0.0], [sa, ca, 0.0], [0.0, 0.0, 1.0]]
                    )
                    noisy_dir = rot @ true_dir
                    apply_direction_fix(
                        filt,
                        anchor_v,
                        noisy_dir,
                        measured,
                        angle_sigma,
                        range_sigma_m,
                    )
                else:
                    apply_range_update(
                        filt, anchor_v, measured, range_sigma_m
                    )
        if step >= kill_step:
            errors.append(float(np.linalg.norm(filt.position() - truth)))
    errors = np.array(errors)
    return {
        "final_error_m": float(errors[-1]),
        "max_error_m": float(errors.max()),
        "rms_error_m": float(np.sqrt(np.mean(errors**2))),
        "mean_error_m": float(errors.mean()),
        "n_samples": int(len(errors)),
    }


def main() -> int:
    print("Dead-drive simulation, VIO and GPS killed at t=10 s.")
    print("Anchor (watcher phone) at (15, -5, 0). Robot drives +x at 0.5 m/s.")
    print("Range sigma 0.10 m (UWB), 5 Hz. Direction sigma 10 deg.")
    print()
    modes = [
        ("coast only, no range", dict(use_range=False)),
        ("UWB range only", dict(use_range=True)),
        ("UWB range + direction", dict(use_range=True, use_direction=True)),
        (
            "acoustic range only, sigma 0.20 m",
            dict(use_range=True, range_sigma_m=0.20),
        ),
    ]
    for name, kwargs in modes:
        finals, maxes, rms = [], [], []
        for seed in range(5):
            r = simulate_dead_drive(seed=seed, **kwargs)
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
