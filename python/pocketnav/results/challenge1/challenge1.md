# Challenge 1 scored-core results (CitrusFarm stand-in)

COMPUTED on MEASURED CitrusFarm seq 01 ground truth (RTK) and MEASURED wheel-odometry increments, with SYNTHETIC GPS noise (seed 7, KITTI model), SYNTHETIC LiDAR confidence, and SYNTHETIC fault injection. Loop closures DROPPED unless a row says otherwise. Organizer data replaces this stand-in when it arrives.

- Tolerance: 5.0 m (DESIGN, from the map3d pin radius).
- Targets: 36, every 30 s from 200 s to 1250 s.
- Calibration segment [0, 200 s): sigma = 0.103 m (axis 0 std 0.082 m, axis 1 std 0.103 m, n = 1938 moving steps).
- Total runtime: 30.6 s for 40 runs.

## Main table (loop closures dropped)

| scenario | mode | treat rate | wrong-target rate | n_treat | n_wrong | coverage | mean err95 (m) | ATE RMSE (m) | detection latency (s) |
|---|---|---|---|---|---|---|---|---|---|
| baseline | quarantine | 1.000 | 0.028 | 36 | 1 | 0.102 | 1.21 | 4.171 | - |
| baseline | naive | 1.000 | 0.472 | 36 | 17 | 0.094 | 1.39 | 5.283 | - |
| baseline | odometry | 0.000 | n/a (0 treated) | 0 | 0 | 0.000 | 21.36 | 135.108 | - |
| gps_outage_10s | quarantine | 1.000 | 0.028 | 36 | 1 | 0.102 | 1.22 | 4.363 | gps_denial: 2.1 |
| gps_outage_10s | naive | 1.000 | 0.472 | 36 | 17 | 0.094 | 1.40 | 5.349 | - |
| gps_outage_10s | odometry | 0.000 | n/a (0 treated) | 0 | 0 | 0.000 | 21.36 | 135.108 | - |
| gps_outage_30s | quarantine | 1.000 | 0.056 | 36 | 2 | 0.102 | 1.28 | 6.952 | gps_denial: 2.1 |
| gps_outage_30s | naive | 1.000 | 0.472 | 36 | 17 | 0.094 | 1.45 | 6.955 | - |
| gps_outage_30s | odometry | 0.000 | n/a (0 treated) | 0 | 0 | 0.000 | 21.36 | 135.108 | - |
| gps_outage_60s | quarantine | 1.000 | 0.056 | 36 | 2 | 0.103 | 1.39 | 10.737 | gps_denial: 2.1 |
| gps_outage_60s | naive | 1.000 | 0.472 | 36 | 17 | 0.096 | 1.56 | 10.854 | - |
| gps_outage_60s | odometry | 0.000 | n/a (0 treated) | 0 | 0 | 0.000 | 21.36 | 135.108 | - |
| gps_multipath_60s | quarantine | 1.000 | 0.056 | 36 | 2 | 0.103 | 1.39 | 10.737 | gps_multipath: 1.0 |
| gps_multipath_60s | naive | 1.000 | 0.444 | 36 | 16 | 0.096 | 1.39 | 5.621 | - |
| gps_multipath_60s | odometry | 0.000 | n/a (0 treated) | 0 | 0 | 0.000 | 21.36 | 135.108 | - |
| vio_dropout_60s | quarantine | 1.000 | 0.028 | 36 | 1 | 0.159 | 1.31 | 4.052 | vio_dropout: 0.1 |
| vio_dropout_60s | naive | 1.000 | 0.417 | 36 | 15 | 0.094 | 1.39 | 5.160 | - |
| vio_dropout_60s | odometry | 0.000 | n/a (0 treated) | 0 | 0 | 0.000 | 21.36 | 141.560 | - |
| wheel_slip_60s | quarantine | 1.000 | 0.028 | 36 | 1 | 0.102 | 1.21 | 4.193 | wheel_slip: not detected |
| wheel_slip_60s | naive | 1.000 | 0.472 | 36 | 17 | 0.094 | 1.39 | 5.312 | - |
| wheel_slip_60s | odometry | 0.000 | n/a (0 treated) | 0 | 0 | 0.000 | 21.36 | 134.297 | - |
| imu_drift_60s | quarantine | 1.000 | 0.028 | 36 | 1 | 0.102 | 1.21 | 4.177 | imu_drift: not detected |
| imu_drift_60s | naive | 1.000 | 0.472 | 36 | 17 | 0.094 | 1.39 | 5.292 | - |
| imu_drift_60s | odometry | 0.000 | n/a (0 treated) | 0 | 0 | 0.000 | 21.36 | 141.645 | - |

## Tolerance sensitivity (same traces, gate re-applied)

| scenario | mode | tol 3 m treat | tol 3 m wrong | tol 5 m treat | tol 5 m wrong | tol 8 m treat | tol 8 m wrong |
|---|---|---|---|---|---|---|---|
| baseline | quarantine | 1.000 | 0.639 | 1.000 | 0.028 | 1.000 | 0.000 |
| baseline | naive | 1.000 | 0.750 | 1.000 | 0.472 | 1.000 | 0.000 |
| baseline | odometry | 0.000 | n/a | 0.000 | n/a | 0.000 | n/a |
| gps_outage_10s | quarantine | 1.000 | 0.639 | 1.000 | 0.028 | 1.000 | 0.000 |
| gps_outage_10s | naive | 1.000 | 0.750 | 1.000 | 0.472 | 1.000 | 0.000 |
| gps_outage_10s | odometry | 0.000 | n/a | 0.000 | n/a | 0.000 | n/a |
| gps_outage_30s | quarantine | 1.000 | 0.639 | 1.000 | 0.056 | 1.000 | 0.028 |
| gps_outage_30s | naive | 1.000 | 0.750 | 1.000 | 0.472 | 1.000 | 0.028 |
| gps_outage_30s | odometry | 0.000 | n/a | 0.000 | n/a | 0.000 | n/a |
| gps_outage_60s | quarantine | 0.972 | 0.629 | 1.000 | 0.056 | 1.000 | 0.056 |
| gps_outage_60s | naive | 0.972 | 0.743 | 1.000 | 0.472 | 1.000 | 0.056 |
| gps_outage_60s | odometry | 0.000 | n/a | 0.000 | n/a | 0.000 | n/a |
| gps_multipath_60s | quarantine | 0.972 | 0.629 | 1.000 | 0.056 | 1.000 | 0.056 |
| gps_multipath_60s | naive | 1.000 | 0.750 | 1.000 | 0.444 | 1.000 | 0.028 |
| gps_multipath_60s | odometry | 0.000 | n/a | 0.000 | n/a | 0.000 | n/a |
| vio_dropout_60s | quarantine | 1.000 | 0.583 | 1.000 | 0.028 | 1.000 | 0.000 |
| vio_dropout_60s | naive | 1.000 | 0.750 | 1.000 | 0.417 | 1.000 | 0.000 |
| vio_dropout_60s | odometry | 0.000 | n/a | 0.000 | n/a | 0.000 | n/a |
| wheel_slip_60s | quarantine | 1.000 | 0.639 | 1.000 | 0.028 | 1.000 | 0.000 |
| wheel_slip_60s | naive | 1.000 | 0.750 | 1.000 | 0.472 | 1.000 | 0.000 |
| wheel_slip_60s | odometry | 0.000 | n/a | 0.000 | n/a | 0.000 | n/a |
| imu_drift_60s | quarantine | 1.000 | 0.639 | 1.000 | 0.028 | 1.000 | 0.000 |
| imu_drift_60s | naive | 1.000 | 0.750 | 1.000 | 0.472 | 1.000 | 0.000 |
| imu_drift_60s | odometry | 0.000 | n/a | 0.000 | n/a | 0.000 | n/a |

## Loop closures kept (quarantine mode only)

Same scenarios, SYNTHETIC loop closures (GT every 20 s, sigma 0.15 m) kept. Shows what the ArUco checkpoints would buy.

| scenario | treat rate | wrong-target rate | n_treat | coverage | ATE RMSE (m) |
|---|---|---|---|---|---|
| baseline | 1.000 | 0.028 | 36 | 0.117 | 3.970 |
| gps_outage_10s | 1.000 | 0.028 | 36 | 0.117 | 4.193 |
| gps_outage_30s | 1.000 | 0.056 | 36 | 0.117 | 4.998 |
| gps_outage_60s | 1.000 | 0.056 | 36 | 0.117 | 6.275 |
| gps_multipath_60s | 1.000 | 0.056 | 36 | 0.117 | 6.275 |
| vio_dropout_60s | 1.000 | 0.028 | 36 | 0.174 | 3.858 |
| wheel_slip_60s | 1.000 | 0.028 | 36 | 0.117 | 3.992 |
| imu_drift_60s | 1.000 | 0.028 | 36 | 0.117 | 3.976 |

## Per-segment wrong-target counts (quarantine mode, no loops)

Grouped reporting: each cell is wrong/treat in that time segment. The fault window (500-560 s) sits in [400,600).

| segment | baseline | gps_outage_10s | gps_outage_30s | gps_outage_60s | gps_multipath_60s | vio_dropout_60s | wheel_slip_60s | imu_drift_60s |
|---|---|---|---|---|---|---|---|---|
| [200,400) | 0/7 | 0/7 | 0/7 | 0/7 | 0/7 | 0/7 | 0/7 | 0/7 |
| [400,600) | 1/7 | 1/7 | 2/7 | 2/7 | 2/7 | 1/7 | 1/7 | 1/7 |
| [600,800) | 0/7 | 0/7 | 0/7 | 0/7 | 0/7 | 0/7 | 0/7 | 0/7 |
| [800,1000) | 0/6 | 0/6 | 0/6 | 0/6 | 0/6 | 0/6 | 0/6 | 0/6 |
| [1000,1200) | 0/7 | 0/7 | 0/7 | 0/7 | 0/7 | 0/7 | 0/7 | 0/7 |
| [1200,1400) | 0/2 | 0/2 | 0/2 | 0/2 | 0/2 | 0/2 | 0/2 | 0/2 |

## Sigma diagnostic (NOT a valid eval, quarantine mode only)

Same scenarios with vio_step_sigma_m = 0.15 m, the full-sequence per-step odometry error std. This sizing uses data the eval then scores on, so it violates the split: do not quote these numbers as results. Shown only to separate the sigma VALUE from the noise MODEL FORM as causes of the miscalibration.

| scenario | treat rate | wrong-target rate | n_treat | coverage | mean err95 (m) | ATE RMSE (m) |
|---|---|---|---|---|---|---|
| baseline | 1.000 | 0.000 | 36 | 0.178 | 1.47 | 3.177 |
| gps_outage_10s | 1.000 | 0.000 | 36 | 0.178 | 1.49 | 3.466 |
| gps_outage_30s | 1.000 | 0.000 | 36 | 0.178 | 1.57 | 6.588 |
| gps_outage_60s | 0.972 | 0.000 | 35 | 0.179 | 1.75 | 10.679 |
| gps_multipath_60s | 0.972 | 0.000 | 35 | 0.179 | 1.75 | 10.679 |
| vio_dropout_60s | 1.000 | 0.000 | 36 | 0.235 | 1.55 | 3.108 |
| wheel_slip_60s | 1.000 | 0.000 | 36 | 0.178 | 1.47 | 3.192 |
| imu_drift_60s | 1.000 | 0.000 | 36 | 0.178 | 1.47 | 3.181 |

## Provenance

```json
{
  "ground_truth": "MEASURED (CitrusFarm gt.csv, RTK-derived)",
  "odometry": "MEASURED (Jackal wheel odometry, one fixed yaw rotation into GT frame)",
  "gps_noise": "SYNTHETIC (sigma 1.0 m horiz, 2.0 m vert, seed 7, KITTI model)",
  "lidar_confidence": "SYNTHETIC (mean 0.85, sigma 0.05, seed 7)",
  "loop_closures": "DROPPED in the main eval (scored core fuses GPS + odometry only); SYNTHETIC GT every 20 s kept only in the secondary quarantine run",
  "faults": "SYNTHETIC injection (see pocketnav/faults.py)",
  "filter": "repo ComplementaryFilter + HealthMonitor, written this weekend in this repo",
  "calibration": {
    "n_total_steps": 2001,
    "n_moving_steps": 1938,
    "axis_0_mean_m": 0.020201160474716203,
    "axis_0_std_m": 0.0816853813794983,
    "axis_1_mean_m": 0.0038137136222910215,
    "axis_1_std_m": 0.10306793659498283,
    "recommended_sigma_m": 0.10306793659498283
  },
  "organizer_report": {
    "directory": "/home/hatch/workspace/hackathon-digital-ag-2026/build/datasets/citrusfarm/organizer_csv",
    "n_vio_rows": 12869,
    "n_gt_rows": 12869,
    "n_gps_rows": 1287,
    "n_lidar_rows": 12869,
    "n_loop_rows": 65,
    "loop_sigma_m": 0.15,
    "time_range_s": [
      0.0,
      1286.720131
    ],
    "duration_s": 1286.720131
  },
  "gate": {
    "tolerance_m": 5.0,
    "relocalize_wait_s": 10.0,
    "max_holds": 2
  },
  "total_runtime_s": 30.62
}
```
