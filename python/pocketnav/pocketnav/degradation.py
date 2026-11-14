"""Degradation injection harness.

Each degradation is a time window applied to one source. Windows are
the only thing that changes between scenarios; the underlying sensor
streams and ground truth are identical, so per-scenario metric
differences are attributable to the degradation and to the filter mode.

Kinds:
- gps_denial: GPS fixes are dropped inside the window (no fix at all,
  as under a canopy or in a GPS-denied row).
- gps_multipath: GPS fixes keep arriving but with a large bias plus
  large noise, and the reported accuracy radius jumps to 30 m (the
  receiver knows the fix is bad). A naive filter that trusts fixes at
  face value is pulled off track; the health monitor quarantines them.
- vio_dropout: VIO delivers zero increments with tracking state
  not_available and 0 features (camera blackout). Loop closures are
  also dropped inside the window, because an ArUco checkpoint cannot
  be seen while the camera is blacked out. A naive filter that fuses
  the zeros as valid motion believes the robot is stationary.
  PocketNav quarantines VIO and coasts on GPS instead.
- lidar_dropout: LiDAR depth confidence collapses to 0.05. In the
  synthetic sensor model this also raises VIO step noise (depth loss
  degrades VIO scale); see datasets.SynthesisConfig.lidar_dropout_
  vio_sigma_m. That coupling is a stated SYNTHETIC modelling choice,
  not a measured fact.
- wheel_slip: wheel odometry increments are scaled by slip_scale
  inside the window (wheels spin faster than ground travel, e.g. mud
  or loose soil). The odometry keeps reporting normally, so no health
  signal changes: this fault is silent to the health monitor by
  design, which is exactly what the Challenge 1 eval measures.
- imu_drift: a linearly growing additive bias is added to the
  propagation increments inside the window, standing in for IMU
  drift corrupting dead reckoning. There is no separate IMU stream
  in this eval (the CitrusFarm IMU lives in the 10.2 GB base bags,
  not downloaded), so the drift is applied to the stream it would
  corrupt. The bias grows at drift_rate_m_per_s per horizontal axis
  from the window start, so the per-step bias at the end of a 60 s
  window is 0.03 m/step (0.3 m/s phantom velocity) and the total
  displacement error over the window is about 9 m per axis. Also
  silent to the health monitor by design.

Windows are half-open: [start_s, end_s).
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np


@dataclass
class DegradationWindow:
    source: str  # "gps", "vio", or "lidar"
    start_s: float
    end_s: float
    kind: str  # "gps_denial", "gps_multipath", "vio_dropout",
    # "lidar_dropout", "wheel_slip", "imu_drift"
    # Extra parameters per kind.
    gps_bias_m: float = 8.0  # multipath bias magnitude, horizontal
    gps_noise_sigma_m: float = 6.0  # multipath extra noise sigma
    gps_accuracy_m: float = 30.0  # reported accuracy radius under multipath
    lidar_confidence: float = 0.05  # confidence fraction under dropout
    # wheel_slip: odometry increments are multiplied by this factor
    # inside the window (DESIGN, 1.15 = wheels spin 15 percent
    # faster than ground travel).
    slip_scale: float = 1.15
    # imu_drift: additive bias ramp rate per horizontal axis
    # (DESIGN, m/s). The per-step bias at elapsed time e inside the
    # window is drift_rate_m_per_s * e.
    drift_rate_m_per_s: float = 0.0005

    def contains(self, t_s: float) -> bool:
        return self.start_s <= t_s < self.end_s


@dataclass
class Scenario:
    name: str
    description: str
    windows: list[DegradationWindow] = field(default_factory=list)


# Windows are fixed clock times in seconds. They fit every sequence
# used here (shortest evaluated sequence is KITTI 05 at 276 s).
SCENARIOS: dict[str, Scenario] = {
    "baseline": Scenario("baseline", "No injected degradation."),
    "gps_denial": Scenario(
        "gps_denial",
        "GPS fixes dropped 100-160 s.",
        [DegradationWindow("gps", 100.0, 160.0, "gps_denial")],
    ),
    "gps_multipath": Scenario(
        "gps_multipath",
        "GPS fixes biased and noisy with 30 m reported accuracy 100-160 s.",
        [DegradationWindow("gps", 100.0, 160.0, "gps_multipath")],
    ),
    "vio_dropout": Scenario(
        "vio_dropout",
        "VIO blackout (zero increments, tracking not_available) 200-260 s.",
        [DegradationWindow("vio", 200.0, 260.0, "vio_dropout")],
    ),
    "lidar_dropout": Scenario(
        "lidar_dropout",
        "LiDAR depth confidence collapse 60-120 s; VIO step noise rises.",
        [DegradationWindow("lidar", 60.0, 120.0, "lidar_dropout")],
    ),
    "combined": Scenario(
        "combined",
        "GPS multipath 100-160 s overlapping VIO blackout 120-180 s.",
        [
            DegradationWindow("gps", 100.0, 160.0, "gps_multipath"),
            DegradationWindow("vio", 120.0, 180.0, "vio_dropout"),
        ],
    ),
}


def inject_degradation(streams, scenario: Scenario, rng: np.random.Generator):
    """Apply a scenario's windows to a copy of the sensor streams.

    Returns (new_streams, log) where log lists one entry per applied
    window with the number of samples affected. The input streams are
    not modified. Ground truth is never modified.
    """
    import copy

    out = copy.deepcopy(streams)
    log: list[dict] = []
    t = out.times

    for w in scenario.windows:
        if w.kind == "gps_denial":
            keep = np.array(
                [not w.contains(float(ti)) for ti in out.gps_times], dtype=bool
            )
            n_dropped = int((~keep).sum())
            out.gps_times = out.gps_times[keep]
            out.gps_positions = out.gps_positions[keep]
            out.gps_accuracy_m = out.gps_accuracy_m[keep]
            log.append({"window": w.kind, "n_affected": n_dropped})
        elif w.kind == "gps_multipath":
            mask = np.array(
                [w.contains(float(ti)) for ti in out.gps_times], dtype=bool
            )
            n = int(mask.sum())
            if n:
                bias = np.array([w.gps_bias_m, 0.0, -w.gps_bias_m * 0.5])
                noise = rng.normal(0.0, w.gps_noise_sigma_m, size=(n, 3))
                out.gps_positions[mask] = out.gps_positions[mask] + bias + noise
                out.gps_accuracy_m[mask] = w.gps_accuracy_m
            log.append({"window": w.kind, "n_affected": n})
        elif w.kind == "vio_dropout":
            mask = np.array([w.contains(float(ti)) for ti in t], dtype=bool)
            n = int(mask.sum())
            out.vio_deltas[mask] = 0.0
            for i in np.nonzero(mask)[0]:
                out.vio_tracking[i] = "not_available"
            out.vio_features[mask] = 0
            # Camera blackout also blinds ArUco checkpoint sightings.
            loop_keep = np.array(
                [not w.contains(float(ti)) for ti in out.loop_times], dtype=bool
            )
            n_loop_dropped = int((~loop_keep).sum())
            out.loop_times = out.loop_times[loop_keep]
            out.loop_positions = out.loop_positions[loop_keep]
            log.append({"window": w.kind, "n_affected": n,
                        "n_loop_dropped": n_loop_dropped})
        elif w.kind == "lidar_dropout":
            mask = np.array([w.contains(float(ti)) for ti in t], dtype=bool)
            n = int(mask.sum())
            out.lidar_confidence[mask] = w.lidar_confidence
            # Stated SYNTHETIC coupling: depth loss degrades VIO scale,
            # so VIO step noise rises inside the window. The extra noise
            # is added to the delivered VIO deltas, and the filter in
            # quarantine mode compensates by inflating VIO covariance
            # from the LiDAR health score.
            extra = rng.normal(
                0.0, out.synth_cfg.lidar_dropout_vio_sigma_m, size=(n, 3)
            )
            out.vio_deltas[mask] = out.vio_deltas[mask] + extra
            log.append({"window": w.kind, "n_affected": n})
        elif w.kind == "wheel_slip":
            # Silent corruption: the odometry keeps reporting, so no
            # health signal changes. Only the increments are wrong.
            mask = np.array([w.contains(float(ti)) for ti in t], dtype=bool)
            n = int(mask.sum())
            out.vio_deltas[mask] = out.vio_deltas[mask] * w.slip_scale
            log.append(
                {"window": w.kind, "n_affected": n,
                 "slip_scale": w.slip_scale}
            )
        elif w.kind == "imu_drift":
            # Silent corruption: a linearly growing additive bias on
            # the horizontal propagation increments, standing in for
            # IMU drift corrupting dead reckoning. No health signal
            # changes. The bias at elapsed time e is drift_rate * e
            # per horizontal axis; over a 60 s window the per-step
            # bias reaches 0.03 m/step and the total displacement
            # error is about 9 m per axis.
            mask = np.array([w.contains(float(ti)) for ti in t], dtype=bool)
            idx = np.nonzero(mask)[0]
            n = int(len(idx))
            if n:
                elapsed = t[idx] - w.start_s
                bias = w.drift_rate_m_per_s * elapsed
                out.vio_deltas[idx, 0] = out.vio_deltas[idx, 0] + bias
                out.vio_deltas[idx, 1] = out.vio_deltas[idx, 1] + bias
            log.append(
                {"window": w.kind, "n_affected": n,
                 "drift_rate_m_per_s": w.drift_rate_m_per_s,
                 "final_bias_m_per_step": float(
                     w.drift_rate_m_per_s * (w.end_s - w.start_s)
                 )}
            )
        else:
            raise ValueError(f"unknown degradation kind: {w.kind}")
    return out, log
