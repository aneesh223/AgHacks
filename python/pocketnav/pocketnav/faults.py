"""Challenge 1 scored-core scenarios.

The friend's rework of the entry (adopted Fri Nov 13, 10:20pm CT)
defines the scored core: a filter fusing GPS, wheel odometry, and
IMU, with a TREAT / HOLD / STOP gate on the 95 percent position
error versus a tolerance, scored by wrong-target rate under fault
injection on real robot runs against RTK ground truth.

All fault windows start at the same clock time (FAULT_START_S) so
scenarios are directly comparable: the same targets, the same
trajectory segment, only the fault differs. The window sits inside
the evaluation region (after the 200 s calibration segment) with
margin on both sides, so the filter is in steady state when the
fault hits and has time to recover before the run ends.

Scenarios:
- baseline: no fault.
- gps_outage_10s / 30s / 60s: GPS fixes dropped (gps_denial).
- gps_multipath_60s: GPS fixes biased 8 m with 6 m noise and a
  30 m reported accuracy radius. Included because it is the fault
  the integrity layer is built to catch: corrupt but self-reporting.
- vio_dropout_60s: propagation blackout (zero increments, tracking
  not_available). In the CitrusFarm framing the propagation stream
  is wheel odometry, so this is an odometry blackout.
- wheel_slip_60s: odometry increments scaled by 1.15 (DESIGN).
  Silent to the health monitor: the odometry keeps reporting.
- imu_drift_60s: bias ramp on the propagation increments at
  0.0005 m/s per horizontal axis (DESIGN). Also silent. There is no
  separate IMU stream in this eval (the CitrusFarm IMU lives in the
  10.2 GB base bags, not downloaded), so the drift is applied to the
  stream it would corrupt.

FAULT_SOURCE maps each fault kind to the health-monitor source it
should trip, for detection-latency measurement. A fault that never
trips its source has detection latency None, which the report shows
as "not detected", not as zero.
"""

from __future__ import annotations

from pocketnav.degradation import DegradationWindow, Scenario

# All fault windows start here (seconds into the sequence). The
# calibration segment is [0, 200 s); targets start at 200 s; the
# sequence runs to 1286.7 s.
FAULT_START_S = 500.0

# Fault parameters (DESIGN, stated, not tuned to the test set).
SLIP_SCALE = 1.15
DRIFT_RATE_M_PER_S = 0.0005
MULTIPATH_BIAS_M = 8.0
MULTIPATH_NOISE_SIGMA_M = 6.0
MULTIPATH_ACCURACY_M = 30.0

CHALLENGE1_SCENARIOS: dict[str, Scenario] = {
    "baseline": Scenario("baseline", "No injected fault."),
    "gps_outage_10s": Scenario(
        "gps_outage_10s",
        "GPS fixes dropped 500-510 s.",
        [DegradationWindow("gps", 500.0, 510.0, "gps_denial")],
    ),
    "gps_outage_30s": Scenario(
        "gps_outage_30s",
        "GPS fixes dropped 500-530 s.",
        [DegradationWindow("gps", 500.0, 530.0, "gps_denial")],
    ),
    "gps_outage_60s": Scenario(
        "gps_outage_60s",
        "GPS fixes dropped 500-560 s.",
        [DegradationWindow("gps", 500.0, 560.0, "gps_denial")],
    ),
    "gps_multipath_60s": Scenario(
        "gps_multipath_60s",
        "GPS fixes biased 8 m with 6 m noise, 30 m reported accuracy, "
        "500-560 s.",
        [DegradationWindow(
            "gps", 500.0, 560.0, "gps_multipath",
            gps_bias_m=MULTIPATH_BIAS_M,
            gps_noise_sigma_m=MULTIPATH_NOISE_SIGMA_M,
            gps_accuracy_m=MULTIPATH_ACCURACY_M,
        )],
    ),
    "vio_dropout_60s": Scenario(
        "vio_dropout_60s",
        "Propagation blackout (zero increments, tracking "
        "not_available) 500-560 s. Odometry blackout in the "
        "CitrusFarm framing.",
        [DegradationWindow("vio", 500.0, 560.0, "vio_dropout")],
    ),
    "wheel_slip_60s": Scenario(
        "wheel_slip_60s",
        "Odometry increments scaled by 1.15, 500-560 s. Silent to the "
        "health monitor.",
        [DegradationWindow(
            "vio", 500.0, 560.0, "wheel_slip", slip_scale=SLIP_SCALE
        )],
    ),
    "imu_drift_60s": Scenario(
        "imu_drift_60s",
        "Bias ramp 0.0005 m/s per horizontal axis on the propagation "
        "increments, 500-560 s. Silent to the health monitor.",
        [DegradationWindow(
            "vio", 500.0, 560.0, "imu_drift",
            drift_rate_m_per_s=DRIFT_RATE_M_PER_S,
        )],
    ),
}

# Which health-monitor source each fault kind should trip. Used for
# detection-latency measurement.
FAULT_SOURCE: dict[str, str] = {
    "gps_denial": "gps",
    "gps_multipath": "gps",
    "vio_dropout": "vio",
    "wheel_slip": "vio",
    "imu_drift": "vio",
    "lidar_dropout": "lidar",
}

SCENARIO_ORDER = [
    "baseline",
    "gps_outage_10s",
    "gps_outage_30s",
    "gps_outage_60s",
    "gps_multipath_60s",
    "vio_dropout_60s",
    "wheel_slip_60s",
    "imu_drift_60s",
]
