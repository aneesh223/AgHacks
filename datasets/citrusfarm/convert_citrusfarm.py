#!/usr/bin/env python3
"""Convert a CitrusFarm sequence (default seq 01) into PocketNav
organizer-format CSVs.

Default inputs (in this directory; override with --gt and --odom):
  gt_01.csv    ground truth trajectory, MEASURED (RTK-derived, see
               DATASETS.md). Columns: timestamp,tx,ty,tz,qx,qy,qz,qw.
               Local frame in metres, 10 Hz, 12869 rows, 1286.7 s.
  odom_01.bag  wheel odometry, MEASURED. Single topic
               /jackal_velocity_controller/odom, nav_msgs/Odometry,
               64330 messages, about 50 Hz, 1286.9 s.

Outputs (organizer_csv/ by default; override with --out):
  ground_truth.csv, gps.csv, vio.csv, lidar.csv, loop_closure.csv
  in the schema pocketnav/organizer.py expects (see that module).

What is MEASURED and what is SYNTHETIC (labels matter, read this):
  MEASURED: ground truth positions (RTK-derived GT file) and the
    wheel-odometry increments (real Jackal odometry, real slip and
    yaw drift included). Odom unix times are put on the GT clock by
    subtracting the GT file's first timestamp; odom must cover the GT
    span to within COVERAGE_TOL_S or the run fails. The odometry frame
    is rotated into the GT frame by ONE fixed yaw offset R0, estimated
    from the first 60 s of motion on that common clock (see
    estimate_yaw_offset). Only rotation is applied:
    no translation, no scale, no drift removal. The remaining
    disagreement between odometry and GT is the real odometry error.
  SYNTHETIC: GPS fixes are the MEASURED RTK positions subsampled to
    1 Hz plus Gaussian noise (sigma 1.0 m horizontal, 2.0 m vertical,
    seed 7), exactly the KITTI synthesis noise model, because the
    filter's GPS input is meant to be phone-grade, not RTK-grade.
    Loop closures are GT positions every 20 s plus sigma 0.15 m
    noise (KITTI model). LiDAR confidence is 0.85 plus sigma 0.05
    noise (KITTI model): no LiDAR confidence stream was extracted,
    because the LiDAR lives in the 10.2 GB base bags and the filter
    only uses confidence to inflate VIO covariance.
  The "vio" stream is wheel odometry, not visual odometry. It is
    called vio.csv only because the organizer schema names the
    propagation stream that way. tracking_state is "normal" and
    feature_count is a constant 100 on every row: odometry health
    is presence-based (it either reports or it does not), so the
    health monitor keys on staleness, not on a feature count that
    does not exist for wheel encoders. The vio_dropout scenario is
    therefore an odometry blackout in this run.

Why only these two files (see DATASETS.md for the full reasoning):
  the S3 layout splits each sequence into per-sensor-group ROS bags
  of 4.25 GB each, so per-topic selective download is impossible
  without pulling whole bags. gt.csv (1.2 MB) plus the odom bag
  (49.6 MB) is the complete input the PocketNav eval consumes.
  The filter does not consume raw IMU or images.

Usage:
  python3 convert_citrusfarm.py                       (seq 01 defaults)
  python3 convert_citrusfarm.py --gt GT.csv --odom ODOM.bag \
      --out OUT_DIR --sequence citrusfarm_03_13B_Jackal
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
OUT = HERE / "organizer_csv"

SEED = 7
GPS_HZ = 1.0
GPS_SIGMA_H_M = 1.0
GPS_SIGMA_V_M = 2.0
GPS_ACCURACY_M = 1.5
LOOP_EVERY_S = 20.0
LOOP_SIGMA_M = 0.15
LIDAR_CONF_MEAN = 0.85
LIDAR_CONF_SIGMA = 0.05
YAW_WINDOW_S = 60.0
# DESIGN: max unsupported GT edge, under one 10 Hz grid step. The real
# seq 01 and 03 odom bags end 8 ms and 6 ms before the last GT sample;
# np.interp holds the edge odom pose there. Larger gaps fail.
COVERAGE_TOL_S = 0.05
# DESIGN: minimum calibration-window displacement for a defined heading.
MIN_CAL_DISP_M = 1.0


def check_series(name: str, t: np.ndarray, pos: np.ndarray) -> None:
    """Fail on short, non-finite, or not strictly increasing series."""
    if len(t) < 2 or not np.all(np.isfinite(t)) or np.any(np.diff(t) <= 0):
        raise ValueError(f"{name} timestamps must be finite and strictly "
                         f"increasing (n={len(t)})")
    if not np.all(np.isfinite(pos)):
        raise ValueError(f"{name} positions must be finite")


def load_gt(path: Path) -> tuple[np.ndarray, np.ndarray, float]:
    """Return (times_s relative, positions (n, 3), first timestamp unix)
    from gt.csv."""
    data = np.loadtxt(path, delimiter=",", skiprows=3, ndmin=2)
    check_series("GT", data[:, 0], data[:, 1:4])
    t = data[:, 0] - data[0, 0]
    pos = data[:, 1:4].copy()
    return t, pos, float(data[0, 0])


def load_odom_bag(path: Path) -> tuple[np.ndarray, np.ndarray]:
    """Return (times_s unix, positions (n, 3)) from the odom bag."""
    from rosbags.rosbag1 import Reader
    from rosbags.typesys import Stores, get_typestore

    typestore = get_typestore(Stores.ROS1_NOETIC)
    ts: list[float] = []
    pos: list[tuple[float, float, float]] = []
    with Reader(path) as reader:
        for conn, t_ns, raw in reader.messages():
            msg = typestore.deserialize_ros1(raw, conn.msgtype)
            p = msg.pose.pose.position
            ts.append(t_ns / 1e9)
            pos.append((p.x, p.y, p.z))
    return np.array(ts), np.array(pos)


def estimate_yaw_offset(
    gt_t: np.ndarray,
    gt_pos: np.ndarray,
    odom_t: np.ndarray,
    odom_pos: np.ndarray,
    window_s: float = YAW_WINDOW_S,
) -> float:
    """Estimate the fixed yaw offset between the odom frame and the GT
    frame from the first window_s seconds of motion.

    Displacement direction in each frame over the SAME GT-clock
    interval, from the first GT sample to the last GT sample at or
    before gt_t[0] + window_s; odom (already on the GT clock) is
    interpolated at those two instants. No GT after the window is
    used. The angle between the two directions is the frame offset.
    Yaw drift is zero at the start by definition, so the first window
    is the cleanest estimate. Returns radians, to rotate odom vectors
    into GT frame.
    """
    if gt_t[-1] - gt_t[0] < window_s:
        raise ValueError(f"GT span {gt_t[-1] - gt_t[0]:.1f} s is shorter "
                         f"than the {window_s:.0f} s calibration window")
    i_end = int(np.searchsorted(gt_t, gt_t[0] + window_s, side="right")) - 1
    t_a, t_b = gt_t[0], gt_t[i_end]
    gt_disp = gt_pos[i_end, :2] - gt_pos[0, :2]
    odom_disp = np.array([
        np.interp(t_b, odom_t, odom_pos[:, k])
        - np.interp(t_a, odom_t, odom_pos[:, k]) for k in (0, 1)
    ])
    if min(np.linalg.norm(gt_disp), np.linalg.norm(odom_disp)) < MIN_CAL_DISP_M:
        raise ValueError("calibration window displacement under "
                         f"{MIN_CAL_DISP_M} m; heading is undefined")

    gt_heading = np.arctan2(gt_disp[1], gt_disp[0])
    odom_heading = np.arctan2(odom_disp[1], odom_disp[0])
    return float(gt_heading - odom_heading)


def rot2(theta: float) -> np.ndarray:
    c, s = np.cos(theta), np.sin(theta)
    return np.array([[c, -s], [s, c]])


def odom_on_gt_grid(
    gt_t: np.ndarray,
    gt_pos: np.ndarray,
    gt_t0_unix: float,
    odom_t_unix: np.ndarray,
    odom_pos: np.ndarray,
) -> tuple[float, np.ndarray, np.ndarray]:
    """Return (yaw, odom grid positions, grid increments) on the GT grid."""
    check_series("odom", odom_t_unix, odom_pos)
    # Odom timestamps are unix; GT timestamps are unix too (first row
    # is the epoch seconds). Align odom onto the GT clock by offset.
    odom_t = odom_t_unix - gt_t0_unix
    gap = max(odom_t[0] - gt_t[0], gt_t[-1] - odom_t[-1])
    if gap > COVERAGE_TOL_S:
        raise ValueError(
            f"odom [{odom_t[0]:.3f}, {odom_t[-1]:.3f}] s does not cover GT "
            f"[{gt_t[0]:.3f}, {gt_t[-1]:.3f}] s on the GT clock "
            f"(gap {gap:.3f} s > {COVERAGE_TOL_S} s)")

    yaw = estimate_yaw_offset(gt_t, gt_pos, odom_t, odom_pos)

    # Rotate odom positions (relative to first odom pose) into the GT
    # frame, then interpolate onto the GT 10 Hz grid.
    rel = odom_pos[:, :2] - odom_pos[0, :2]
    rot = rel @ rot2(yaw).T
    odom_x = np.interp(gt_t, odom_t, rot[:, 0])
    odom_y = np.interp(gt_t, odom_t, rot[:, 1])
    odom_grid = np.column_stack([odom_x, odom_y, np.zeros_like(odom_x)])

    # Increments on the grid. Step 0 is zeros by schema.
    deltas = np.zeros_like(odom_grid)
    deltas[1:] = np.diff(odom_grid, axis=0)
    return yaw, odom_grid, deltas


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--gt", type=Path, default=HERE / "gt_01.csv")
    ap.add_argument("--odom", type=Path, default=HERE / "odom_01.bag")
    ap.add_argument("--out", type=Path, default=OUT)
    ap.add_argument("--sequence", default="citrusfarm_01_13B_Jackal")
    return ap.parse_args(argv)


def main(argv: list[str] | None = None) -> None:
    args = parse_args(argv)
    out = args.out
    rng = np.random.default_rng(SEED)
    gt_t, gt_pos, gt_t0_unix = load_gt(args.gt)
    odom_t_unix, odom_pos = load_odom_bag(args.odom)

    yaw, odom_grid, deltas = odom_on_gt_grid(
        gt_t, gt_pos, gt_t0_unix, odom_t_unix, odom_pos)
    print(f"yaw offset odom frame to GT frame: {np.degrees(yaw):.2f} deg")

    # Honest drift report: where odometry thinks the robot ended vs GT.
    odom_end = odom_grid[-1] - odom_grid[0]
    gt_end = gt_pos[-1] - gt_pos[0]
    end_err = float(np.linalg.norm(odom_end[:2] - gt_end[:2]))
    path_gt = float(np.linalg.norm(np.diff(gt_pos, axis=0), axis=1).sum())
    path_odom = float(np.linalg.norm(np.diff(odom_grid, axis=0), axis=1).sum())
    print(f"GT path length: {path_gt:.1f} m; odom path length: {path_odom:.1f} m")
    print(f"odometry endpoint error vs GT: {end_err:.1f} m "
          f"({100 * end_err / path_gt:.1f}% of path length)")
    print(f"mean |increment| per 0.1 s step: "
          f"{np.linalg.norm(deltas, axis=1).mean():.3f} m")

    out.mkdir(parents=True, exist_ok=True)

    np.savetxt(
        out / "ground_truth.csv",
        np.column_stack([gt_t, gt_pos]),
        delimiter=",", header="t,x,y,z", comments="", fmt="%.6f",
    )

    # GPS: 1 Hz subsample of GT plus phone-grade noise.
    gps_idx = np.arange(0, len(gt_t), int(round(1.0 / GPS_HZ / 0.1)))
    gps_noise = rng.normal(0.0, 1.0, size=(len(gps_idx), 3))
    gps_noise[:, 0] *= GPS_SIGMA_H_M
    gps_noise[:, 1] *= GPS_SIGMA_H_M
    gps_noise[:, 2] *= GPS_SIGMA_V_M
    gps_pos = gt_pos[gps_idx] + gps_noise
    np.savetxt(
        out / "gps.csv",
        np.column_stack([
            gt_t[gps_idx], gps_pos,
            np.full(len(gps_idx), GPS_ACCURACY_M),
        ]),
        delimiter=",", header="t,x,y,z,accuracy_m", comments="",
        fmt="%.6f",
    )

    # VIO file carries wheel-odometry increments (see header note).
    with open(out / "vio.csv", "w", encoding="utf-8") as fh:
        fh.write("t,dx,dy,dz,tracking_state,feature_count\n")
        for i in range(len(gt_t)):
            d = deltas[i]
            fh.write(f"{gt_t[i]:.6f},{d[0]:.6f},{d[1]:.6f},{d[2]:.6f},"
                     f"normal,100\n")

    # LiDAR confidence: SYNTHETIC healthy stream (KITTI model).
    lidar_conf = np.clip(
        rng.normal(LIDAR_CONF_MEAN, LIDAR_CONF_SIGMA, size=len(gt_t)),
        0.0, 1.0,
    )
    np.savetxt(
        out / "lidar.csv",
        np.column_stack([gt_t, lidar_conf]),
        delimiter=",", header="t,confidence", comments="", fmt="%.6f",
    )

    # Loop closures: every 20 s from GT plus sigma 0.15 m noise.
    loop_idx = np.arange(0, len(gt_t), int(round(LOOP_EVERY_S / 0.1)))
    loop_pos = gt_pos[loop_idx] + rng.normal(
        0.0, LOOP_SIGMA_M, size=(len(loop_idx), 3)
    )
    np.savetxt(
        out / "loop_closure.csv",
        np.column_stack([
            gt_t[loop_idx], loop_pos,
            np.full(len(loop_idx), LOOP_SIGMA_M),
        ]),
        delimiter=",", header="t,x,y,z,sigma_m", comments="",
        fmt="%.6f",
    )

    summary = {
        "sequence": args.sequence,
        "n_grid_rows": int(len(gt_t)),
        "duration_s": float(gt_t[-1] - gt_t[0]),
        "grid_hz": 10.0,
        "yaw_offset_deg": float(np.degrees(yaw)),
        "gt_path_length_m": round(path_gt, 1),
        "odom_path_length_m": round(path_odom, 1),
        "odom_endpoint_error_m": round(end_err, 1),
        "n_gps_fixes": int(len(gps_idx)),
        "n_loop_closures": int(len(loop_idx)),
        "seed": SEED,
        "labels": {
            "ground_truth": "MEASURED (CitrusFarm gt.csv, RTK-derived)",
            "vio_increments": "MEASURED (Jackal wheel odometry, "
                              "one fixed yaw rotation into GT frame)",
            "gps_noise": "SYNTHETIC (sigma 1.0 m horiz, 2.0 m vert, "
                         "seed 7, KITTI model)",
            "loop_closures": "SYNTHETIC (GT every 20 s, sigma 0.15 m, "
                             "seed 7, KITTI model)",
            "lidar_confidence": "SYNTHETIC (mean 0.85, sigma 0.05, "
                                "seed 7, KITTI model)",
        },
    }
    (out / "conversion_summary.json").write_text(
        json.dumps(summary, indent=2) + "\n", encoding="utf-8"
    )
    print(f"wrote {out} ({len(gt_t)} grid rows, "
          f"{len(gps_idx)} GPS fixes, {len(loop_idx)} loop closures)")


if __name__ == "__main__":
    main()
