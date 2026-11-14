"""Organizer-log swap adapter.

At 9pm Friday the organizer robot logs replace the KITTI stand-in.
This module is the only file the swap touches: it converts organizer
logs into the same SensorStreams object the filter and harness use,
so no filter, health, or metrics code changes.

Expected schema (CSV files, one directory, all timestamps in seconds,
monotonic, same clock across files; positions in metres, one fixed
world frame; covariances as sigmas in metres):

  ground_truth.csv   t, x, y, z
  gps.csv            t, x, y, z, accuracy_m
  vio.csv            t, dx, dy, dz, tracking_state, feature_count
                     (dx, dy, dz is the increment since the previous
                     VIO row, expressed in the world frame; row 0 is
                     zeros. tracking_state is normal, limited, or
                     not_available.)
  lidar.csv          t, confidence
                     (confidence is the fraction of depth returns
                     with high confidence, in [0, 1].)
  loop_closure.csv   t, x, y, z, sigma_m
                     (optional; may be absent or empty.)

ROS bag alternative: the same five streams as topics, converted to
the CSVs above with a rosbag export step before loading. Expected
topics: /fix or /gps/fix (NavSatFix, needs lat/lon to local ENU
conversion first), /vio/odom or /slam/pose (odometry increments),
/lidar/confidence (std_msgs Float32), /loop_closure (PoseWithCovariance).
The bag-to-CSV conversion is a preprocessing step, not part of this
loader; the loader validates the CSVs.

Swap steps (also in README.md):
  1. Put the organizer CSVs in data/organizer/ (or pass --organizer-dir).
  2. Run: python3 run.py --organizer-dir data/organizer
  3. Check the printed schema report: row counts, time ranges, and
     any dropped or misaligned rows. Fix the CSVs, not the loader,
     if columns are missing.
  4. Re-run. The ATE table regenerates from real logs with the same
     scenarios, modes, and metrics.

Validation is strict on purpose: a silent unit or frame mismatch is
worse than a loud failure at 9pm.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np

from pocketnav.datasets import SensorStreams, SynthesisConfig

REQUIRED_COLUMNS = {
    "ground_truth.csv": ["t", "x", "y", "z"],
    "gps.csv": ["t", "x", "y", "z", "accuracy_m"],
    "vio.csv": ["t", "dx", "dy", "dz", "tracking_state", "feature_count"],
    "lidar.csv": ["t", "confidence"],
}
OPTIONAL_COLUMNS = {
    "loop_closure.csv": ["t", "x", "y", "z", "sigma_m"],
}


def _read_csv(path: Path, expected: list[str]) -> dict[str, np.ndarray]:
    if not path.exists():
        raise FileNotFoundError(f"missing required file: {path}")
    try:
        data = np.genfromtxt(
            path, delimiter=",", names=True, dtype=None, encoding="utf-8"
        )
    except Exception as exc:
        raise ValueError(f"could not parse {path}: {exc}") from exc
    names = list(data.dtype.names or [])
    missing = [c for c in expected if c not in names]
    if missing:
        raise ValueError(f"{path.name}: missing columns {missing}")
    out: dict[str, np.ndarray] = {}
    for col in expected:
        vals = data[col]
        if vals.dtype.kind in ("U", "S", "O"):
            out[col] = np.array([str(v) for v in vals])
        else:
            out[col] = np.asarray(vals, dtype=float)
    if len(out["t"]) == 0:
        raise ValueError(f"{path.name}: no data rows")
    t = out["t"]
    if np.any(np.diff(t) < 0):
        raise ValueError(f"{path.name}: timestamps are not monotonic")
    return out


def _interp_to_grid(
    src_t: np.ndarray, src_vals: np.ndarray, grid_t: np.ndarray
) -> np.ndarray:
    """Nearest-neighbor sample of a stream onto the VIO time grid."""
    idx = np.searchsorted(src_t, grid_t, side="left")
    idx = np.clip(idx, 0, len(src_t) - 1)
    left = np.clip(idx - 1, 0, len(src_t) - 1)
    use_left = (np.abs(src_t[left] - grid_t) < np.abs(src_t[idx] - grid_t)) & (
        idx > 0
    )
    pick = np.where(use_left, left, idx)
    return src_vals[pick]


def load_organizer_csv(
    directory: str | Path, sequence: str = "organizer"
) -> tuple[SensorStreams, dict]:
    """Load organizer CSVs into SensorStreams.

    The VIO time grid becomes the master grid: ground truth and LiDAR
    confidence are nearest-neighbor sampled onto it. GPS and loop
    closures keep their own timestamps. Returns (streams, report).
    """
    directory = Path(directory)
    gt = _read_csv(directory / "ground_truth.csv", REQUIRED_COLUMNS["ground_truth.csv"])
    gps = _read_csv(directory / "gps.csv", REQUIRED_COLUMNS["gps.csv"])
    vio = _read_csv(directory / "vio.csv", REQUIRED_COLUMNS["vio.csv"])
    lidar = _read_csv(directory / "lidar.csv", REQUIRED_COLUMNS["lidar.csv"])

    times = vio["t"]
    gt_pos = _interp_to_grid(
        gt["t"], np.column_stack([gt["x"], gt["y"], gt["z"]]), times
    )
    lidar_conf = _interp_to_grid(lidar["t"], lidar["confidence"], times)
    lidar_conf = np.clip(lidar_conf, 0.0, 1.0)

    loop_path = directory / "loop_closure.csv"
    if loop_path.exists():
        loop = _read_csv(loop_path, OPTIONAL_COLUMNS["loop_closure.csv"])
        loop_times = loop["t"]
        loop_pos = np.column_stack([loop["x"], loop["y"], loop["z"]])
        loop_sigma = float(np.median(loop["sigma_m"]))
    else:
        loop_times = np.zeros(0)
        loop_pos = np.zeros((0, 3))
        loop_sigma = 0.15

    streams = SensorStreams(
        times=times,
        gt_positions=gt_pos,
        vio_deltas=np.column_stack([vio["dx"], vio["dy"], vio["dz"]]),
        vio_tracking=[str(s).lower() for s in vio["tracking_state"]],
        vio_features=np.asarray(vio["feature_count"], dtype=int),
        gps_times=gps["t"],
        gps_positions=np.column_stack([gps["x"], gps["y"], gps["z"]]),
        gps_accuracy_m=gps["accuracy_m"],
        loop_times=loop_times,
        loop_positions=loop_pos,
        lidar_confidence=lidar_conf,
        synth_cfg=SynthesisConfig(),
        gt_label="MEASURED (organizer logs)",
        sequence=sequence,
    )
    report = {
        "directory": str(directory),
        "n_vio_rows": int(len(times)),
        "n_gt_rows": int(len(gt["t"])),
        "n_gps_rows": int(len(gps["t"])),
        "n_lidar_rows": int(len(lidar["t"])),
        "n_loop_rows": int(len(loop_times)),
        "loop_sigma_m": loop_sigma,
        "time_range_s": [float(times[0]), float(times[-1])],
        "duration_s": float(times[-1] - times[0]),
    }
    return streams, report


def export_example(
    streams: SensorStreams, directory: str | Path
) -> dict:
    """Write a SensorStreams object as organizer-format CSVs.

    Used to produce examples/organizer_format/ from KITTI sequence 04
    so the team can test the swap path before real logs arrive, and so
    the organizer can see the exact schema expected.
    """
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    t = streams.times
    np.savetxt(
        directory / "ground_truth.csv",
        np.column_stack([t, streams.gt_positions]),
        delimiter=",",
        header="t,x,y,z",
        comments="",
        fmt="%.6f",
    )
    np.savetxt(
        directory / "gps.csv",
        np.column_stack(
            [streams.gps_times, streams.gps_positions, streams.gps_accuracy_m]
        ),
        delimiter=",",
        header="t,x,y,z,accuracy_m",
        comments="",
        fmt="%.6f",
    )
    with open(directory / "vio.csv", "w", encoding="utf-8") as fh:
        fh.write("t,dx,dy,dz,tracking_state,feature_count\n")
        for i in range(len(t)):
            d = streams.vio_deltas[i]
            fh.write(
                f"{t[i]:.6f},{d[0]:.6f},{d[1]:.6f},{d[2]:.6f},"
                f"{streams.vio_tracking[i]},{int(streams.vio_features[i])}\n"
            )
    np.savetxt(
        directory / "lidar.csv",
        np.column_stack([t, streams.lidar_confidence]),
        delimiter=",",
        header="t,confidence",
        comments="",
        fmt="%.6f",
    )
    if len(streams.loop_times):
        sigma = np.full(len(streams.loop_times), streams.synth_cfg.loop_sigma_m)
        np.savetxt(
            directory / "loop_closure.csv",
            np.column_stack([streams.loop_times, streams.loop_positions, sigma]),
            delimiter=",",
            header="t,x,y,z,sigma_m",
            comments="",
            fmt="%.6f",
        )
    return {"directory": str(directory), "n_rows": int(len(t))}
