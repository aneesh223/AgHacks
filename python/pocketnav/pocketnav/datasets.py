"""Datasets and SYNTHETIC sensor synthesis.

Ground truth (MEASURED): KITTI odometry poses, sequences 00-10, from
the official KITTI odometry benchmark (Geiger et al.). Poses are
3x4 row-major matrices, one per line, at 10 Hz. Downloaded from the
KITTI S3 mirror: data_odometry_poses.zip (1.3 MB). Sequence 00 is the
primary evaluation sequence (4,541 poses, 3,724 m); sequence 05 is
the held-out second sequence (2,761 poses, 2,206 m). Splits are
grouped by sequence, never by random rows: a run is always one whole
sequence.

Sensor streams (SYNTHETIC, derived from ground truth). Noise models,
stated in full; change them in SynthesisConfig, not in code:
- VIO deltas: gt step delta scaled by (1 + vio_scale_bias) with a
  slowly varying per-axis bias random walk (vio_bias_walk_sigma_m per
  step, clipped to +-vio_bias_clip_m) plus white noise
  vio_noise_sigma_m per axis per step. Default scale bias 0.002
  (0.2 percent) produces several metres of drift over a full KITTI
  sequence if never corrected, which is the drift the filter must
  correct with absolute fixes. VIO tracking state is "normal" with
  feature counts drawn around 120 (healthy) unless a degradation
  window overrides it.
- GPS fixes: 1 Hz subsample of ground truth plus Gaussian noise,
  sigma gps_sigma_horizontal_m per horizontal axis and
  gps_sigma_vertical_m on the vertical axis. Default 1.0 m horizontal
  matches phone GPS in open sky (0.5-1.8 m). Reported accuracy radius
  is gps_accuracy_m (1.5 m healthy). Phone GPS is far worse than RTK.
- Loop closures: one absolute fix every loop_closure_every_steps
  steps (default 200, i.e. every 20 s), Gaussian noise sigma
  loop_sigma_m (0.15 m), standing in for an ArUco checkpoint sighting.
- LiDAR confidence: per-step fraction drawn around 0.85 (healthy)
  with sigma 0.05, clipped to [0, 1]. iPhone LiDAR range is about
  5 m; this stream models depth confidence only, not range.

Fallback: synthetic_trajectory() generates a deterministic lawnmower
trajectory (SYNTHETIC ground truth) if KITTI poses are unavailable.
The evaluation runner uses KITTI when present and says so in its
output; it never silently substitutes synthetic ground truth.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

KITTI_HZ = 10.0


@dataclass
class SynthesisConfig:
    seed: int = 7
    vio_scale_bias: float = 0.002
    vio_bias_walk_sigma_m: float = 0.0005
    vio_bias_clip_m: float = 0.01
    vio_noise_sigma_m: float = 0.003
    vio_features_mean: int = 120
    vio_features_sigma: int = 25
    vio_features_min: int = 60
    gps_hz: float = 1.0
    gps_sigma_horizontal_m: float = 1.0
    gps_sigma_vertical_m: float = 2.0
    gps_accuracy_m: float = 1.5
    loop_closure_every_steps: int = 200
    loop_sigma_m: float = 0.15
    lidar_conf_mean: float = 0.85
    lidar_conf_sigma: float = 0.05
    # Extra VIO step noise sigma inside a LiDAR dropout window.
    # Stated SYNTHETIC coupling, see degradation.py.
    lidar_dropout_vio_sigma_m: float = 0.02


@dataclass
class SensorStreams:
    times: np.ndarray  # (n,) seconds, 10 Hz
    gt_positions: np.ndarray  # (n, 3) MEASURED ground truth
    vio_deltas: np.ndarray  # (n, 3) SYNTHETIC, step 0 is zeros
    vio_tracking: list  # (n,) "normal" / "limited" / "not_available"
    vio_features: np.ndarray  # (n,) feature-count proxy
    gps_times: np.ndarray  # (m,) SYNTHETIC fix times
    gps_positions: np.ndarray  # (m, 3) SYNTHETIC fixes
    gps_accuracy_m: np.ndarray  # (m,) reported accuracy radius
    loop_times: np.ndarray  # (k,) SYNTHETIC checkpoint times
    loop_positions: np.ndarray  # (k, 3) SYNTHETIC checkpoint fixes
    lidar_confidence: np.ndarray  # (n,) depth-confidence fraction
    synth_cfg: SynthesisConfig = field(default_factory=SynthesisConfig)
    gt_label: str = "MEASURED (KITTI)"
    sequence: str = ""


def load_kitti_poses(path: str | Path) -> tuple[np.ndarray, np.ndarray]:
    """Load one KITTI odometry pose file.

    Returns (times_s, positions) with times at 10 Hz starting at 0.
    Positions are the translation column of each 3x4 pose matrix.
    """
    raw = np.loadtxt(path, dtype=float)
    if raw.ndim == 1:
        raw = raw.reshape(1, -1)
    if raw.shape[1] != 12:
        raise ValueError(f"expected 12 columns per pose, got {raw.shape[1]}")
    poses = raw.reshape(-1, 3, 4)
    positions = poses[:, :, 3].copy()
    times = np.arange(len(positions), dtype=float) / KITTI_HZ
    return times, positions


def find_kitti_poses(data_dir: str | Path | None = None) -> Path:
    """Locate dataset/poses under data_dir (default: package data/)."""
    if data_dir is None:
        data_dir = Path(__file__).resolve().parent.parent / "data"
    poses = Path(data_dir) / "dataset" / "poses"
    if not poses.is_dir():
        raise FileNotFoundError(
            f"KITTI poses not found at {poses}. Download "
            "data_odometry_poses.zip from the KITTI S3 mirror and unzip "
            "it under data/, or use synthetic_trajectory() instead."
        )
    return poses


def synthesize_sensors(
    times: np.ndarray,
    gt_positions: np.ndarray,
    cfg: SynthesisConfig | None = None,
    gt_label: str = "MEASURED (KITTI)",
    sequence: str = "",
) -> SensorStreams:
    """Build SYNTHETIC sensor streams from ground truth. Deterministic
    given cfg.seed. See the module docstring for the noise models."""
    cfg = cfg or SynthesisConfig()
    rng = np.random.default_rng(cfg.seed)
    n = len(times)
    gt = np.asarray(gt_positions, dtype=float)

    # VIO deltas: scaled gt steps plus bias random walk plus white noise.
    gt_steps = np.zeros_like(gt)
    gt_steps[1:] = gt[1:] - gt[:-1]
    bias = np.zeros(3)
    vio_deltas = np.zeros_like(gt)
    for i in range(1, n):
        bias = bias + rng.normal(0.0, cfg.vio_bias_walk_sigma_m, size=3)
        bias = np.clip(bias, -cfg.vio_bias_clip_m, cfg.vio_bias_clip_m)
        noise = rng.normal(0.0, cfg.vio_noise_sigma_m, size=3)
        vio_deltas[i] = gt_steps[i] * (1.0 + cfg.vio_scale_bias) + bias + noise

    vio_tracking = ["normal"] * n
    feats = rng.normal(
        cfg.vio_features_mean, cfg.vio_features_sigma, size=n
    ).astype(int)
    vio_features = np.clip(feats, cfg.vio_features_min, 250)

    # GPS: 1 Hz subsample plus Gaussian noise.
    gps_every = max(1, int(round(KITTI_HZ / cfg.gps_hz)))
    gps_idx = np.arange(0, n, gps_every)
    gps_noise = rng.normal(0.0, 1.0, size=(len(gps_idx), 3))
    gps_noise[:, 0] *= cfg.gps_sigma_horizontal_m
    gps_noise[:, 1] *= cfg.gps_sigma_vertical_m
    gps_noise[:, 2] *= cfg.gps_sigma_horizontal_m
    gps_positions = gt[gps_idx] + gps_noise
    gps_accuracy = np.full(len(gps_idx), cfg.gps_accuracy_m)

    # Loop closures: sparse absolute fixes (ArUco checkpoint style).
    loop_idx = np.arange(0, n, cfg.loop_closure_every_steps)
    loop_positions = gt[loop_idx] + rng.normal(
        0.0, cfg.loop_sigma_m, size=(len(loop_idx), 3)
    )

    lidar_conf = np.clip(
        rng.normal(cfg.lidar_conf_mean, cfg.lidar_conf_sigma, size=n), 0.0, 1.0
    )

    return SensorStreams(
        times=np.asarray(times, dtype=float),
        gt_positions=gt,
        vio_deltas=vio_deltas,
        vio_tracking=vio_tracking,
        vio_features=vio_features,
        gps_times=np.asarray(times[gps_idx], dtype=float),
        gps_positions=gps_positions,
        gps_accuracy_m=gps_accuracy,
        loop_times=np.asarray(times[loop_idx], dtype=float),
        loop_positions=loop_positions,
        lidar_confidence=lidar_conf,
        synth_cfg=cfg,
        gt_label=gt_label,
        sequence=sequence,
    )


def synthetic_trajectory(
    n_steps: int = 2000, dt_s: float = 0.1, seed: int = 7
) -> tuple[np.ndarray, np.ndarray]:
    """Deterministic lawnmower trajectory. SYNTHETIC ground truth.

    Use only when KITTI poses are unavailable. The runner labels runs
    built on this trajectory as SYNTHETIC GT in every output file.
    """
    rng = np.random.default_rng(seed)
    times = np.arange(n_steps, dtype=float) * dt_s
    pos = np.zeros((n_steps, 3))
    # Lawnmower: 10 m rows along x, 6 m steps in z, constant speed.
    # Rows are 6 m apart so a 3 m hotspot radius never spans rows.
    x, z, direction = 0.0, 0.0, 1.0
    speed = 1.0  # m/s
    for i in range(1, n_steps):
        x += direction * speed * dt_s
        if x >= 10.0:
            x, direction, z = 10.0, -1.0, z + 6.0
        elif x <= 0.0:
            x, direction, z = 0.0, 1.0, z + 6.0
        pos[i] = (x, 0.0, z)
    # Small smooth vertical undulation so z is not degenerate.
    pos[:, 1] = 0.1 * np.sin(times * 0.5)
    return times, pos
