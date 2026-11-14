#!/usr/bin/env python3
"""Stdlib unittest for convert_citrusfarm.py. All data is SYNTHETIC
(small arrays and temp files); no rosbags, no real bags.

Run: python3 -m unittest test_convert_citrusfarm -v  (from this directory)
"""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import convert_citrusfarm as cc  # noqa: E402

EPOCH_01 = 1689715609.2088385  # seq01 first GT timestamp
EPOCH_03 = 1689560240.9733648  # seq03 first GT timestamp
YAW_TRUE_DEG = 10.0


def path_xy(t: np.ndarray) -> np.ndarray:
    """SYNTHETIC GT-frame path: still before 0, +x at 1 m/s for 30 s,
    then +y at 1 m/s. The corner makes a shifted calibration window
    change the heading, so clock misalignment is visible."""
    t = np.asarray(t, dtype=float)
    x = np.clip(t, 0.0, 30.0)
    y = np.clip(t - 30.0, 0.0, None)
    return np.column_stack([x, y])


def make_gt(duration_s: float = 70.0) -> tuple[np.ndarray, np.ndarray]:
    t = np.arange(0, round(duration_s * 10) + 1) / 10.0
    pos = np.column_stack([path_xy(t), np.zeros(len(t))])
    return t, pos


def make_odom(epoch: float, start_rel: float = -0.2,
              end_rel: float = 70.0 - 0.008) -> tuple[np.ndarray, np.ndarray]:
    """Odom on 50 Hz ticks (so path corners are sampled exactly) plus a
    final sample at end_rel, starting before GT and by default ending
    8 ms short of the last GT sample (as in the real seq01 and seq03
    bags), in a frame rotated by -YAW_TRUE_DEG with an arbitrary origin."""
    rel = np.r_[np.arange(round(start_rel * 50), round(end_rel * 50)) / 50.0,
                end_rel]
    xy = path_xy(rel) @ cc.rot2(np.radians(-YAW_TRUE_DEG)).T + [5.0, -3.0]
    return epoch + rel, np.column_stack([xy, np.full(len(rel), 0.4)])


def write_gt_csv(path: Path, epoch: float, t: np.ndarray, pos: np.ndarray) -> None:
    rows = np.column_stack([epoch + t, pos, np.zeros((len(t), 4))])
    with open(path, "w", encoding="utf-8") as fh:
        fh.write("# ground truth trajectory\n# file: 'synthetic'\n"
                 "# timestamp,tx,ty,tz,qx,qy,qz,qw\n")
        for r in rows:
            fh.write(",".join(repr(float(v)) for v in r) + "\n")


class EpochAlignment(unittest.TestCase):
    def test_load_gt_returns_file_epoch(self):
        t, pos = make_gt()
        with tempfile.TemporaryDirectory() as d:
            for epoch in (EPOCH_01, EPOCH_03):
                p = Path(d) / "gt.csv"
                write_gt_csv(p, epoch, t, pos)
                gt_t, gt_pos, t0 = cc.load_gt(p)
                self.assertEqual(t0, epoch)
                self.assertEqual(gt_t[0], 0.0)
                np.testing.assert_allclose(gt_t, t, atol=1e-6)
                np.testing.assert_allclose(gt_pos, pos, atol=1e-12)

    def test_distinct_epochs_align_odom(self):
        gt_t, gt_pos = make_gt()
        for epoch in (EPOCH_01, EPOCH_03):
            odom_t_unix, odom_pos = make_odom(epoch)
            yaw, grid, deltas = cc.odom_on_gt_grid(
                gt_t, gt_pos, epoch, odom_t_unix, odom_pos)
            # Common-clock calibration window recovers the true offset.
            # Tolerance 1e-4 deg covers float64 rounding of unix epoch
            # subtraction; a 0.2 s window misalignment errs by 0.19 deg.
            self.assertAlmostEqual(np.degrees(yaw), YAW_TRUE_DEG, places=4)
            # Odom rotated into GT frame lands on GT at matching times.
            np.testing.assert_allclose(grid[:-1, :2], gt_pos[:-1, :2],
                                       atol=1e-5)
            # Last GT row is 8 ms past odom end: the last odom pose is
            # held there (within COVERAGE_TOL_S), not extrapolated.
            np.testing.assert_allclose(grid[-1, :2], [30.0, 39.992],
                                       atol=1e-5)
            np.testing.assert_array_equal(deltas[0], np.zeros(3))
            np.testing.assert_allclose(deltas[1:-1, :2],
                                       np.diff(gt_pos[:-1, :2], axis=0),
                                       atol=1e-5)

    def test_wrong_epoch_fails(self):
        gt_t, gt_pos = make_gt()
        odom_t_unix, odom_pos = make_odom(EPOCH_03)
        with self.assertRaisesRegex(ValueError, "cover"):
            cc.odom_on_gt_grid(gt_t, gt_pos, EPOCH_01, odom_t_unix, odom_pos)


class SpanValidation(unittest.TestCase):
    def setUp(self):
        self.gt_t, self.gt_pos = make_gt()

    def run_grid(self, odom_t_unix, odom_pos, gt_t=None, gt_pos=None):
        return cc.odom_on_gt_grid(
            self.gt_t if gt_t is None else gt_t,
            self.gt_pos if gt_pos is None else gt_pos,
            EPOCH_01, odom_t_unix, odom_pos)

    def test_odom_starts_late_fails(self):
        with self.assertRaisesRegex(ValueError, "cover"):
            self.run_grid(*make_odom(EPOCH_01, start_rel=0.5))

    def test_odom_ends_early_fails(self):
        with self.assertRaisesRegex(ValueError, "cover"):
            self.run_grid(*make_odom(EPOCH_01, end_rel=69.0))

    def test_gt_shorter_than_calibration_window_fails(self):
        gt_t, gt_pos = make_gt(duration_s=30.0)
        with self.assertRaisesRegex(ValueError, "calibration"):
            self.run_grid(*make_odom(EPOCH_01, end_rel=30.0),
                          gt_t=gt_t, gt_pos=gt_pos)

    def test_no_motion_in_calibration_window_fails(self):
        gt_pos = np.zeros_like(self.gt_pos)
        odom_t, odom_pos = make_odom(EPOCH_01)
        with self.assertRaisesRegex(ValueError, "calibration"):
            self.run_grid(odom_t, np.zeros_like(odom_pos), gt_pos=gt_pos)

    def test_non_monotonic_odom_fails(self):
        odom_t, odom_pos = make_odom(EPOCH_01)
        odom_t[100] = odom_t[99]
        with self.assertRaisesRegex(ValueError, "increasing"):
            self.run_grid(odom_t, odom_pos)

    def test_non_finite_odom_fails(self):
        odom_t, odom_pos = make_odom(EPOCH_01)
        odom_pos[100, 0] = np.nan
        with self.assertRaisesRegex(ValueError, "finite"):
            self.run_grid(odom_t, odom_pos)

    def test_non_monotonic_gt_file_fails(self):
        t, pos = make_gt()
        t[5] = t[4]
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "gt.csv"
            write_gt_csv(p, EPOCH_01, t, pos)
            with self.assertRaisesRegex(ValueError, "increasing"):
                cc.load_gt(p)

    def test_non_finite_gt_file_fails(self):
        t, pos = make_gt()
        pos[5, 1] = np.inf
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "gt.csv"
            write_gt_csv(p, EPOCH_01, t, pos)
            with self.assertRaisesRegex(ValueError, "finite"):
                cc.load_gt(p)


class CliEndToEnd(unittest.TestCase):
    def test_cli_writes_sequence_outputs(self):
        t, pos = make_gt()
        odom = make_odom(EPOCH_03)
        with tempfile.TemporaryDirectory() as d:
            gt_path = Path(d) / "gt_03.csv"
            out = Path(d) / "out03"
            write_gt_csv(gt_path, EPOCH_03, t, pos)
            with mock.patch.object(cc, "load_odom_bag",
                                   return_value=odom) as load:
                cc.main(["--gt", str(gt_path), "--odom", "odom_03.bag",
                         "--out", str(out),
                         "--sequence", "citrusfarm_03_13B_Jackal"])
            load.assert_called_once_with(Path("odom_03.bag"))
            summary = json.loads(
                (out / "conversion_summary.json").read_text("utf-8"))
            self.assertEqual(summary["sequence"], "citrusfarm_03_13B_Jackal")
            self.assertEqual(summary["n_grid_rows"], len(t))
            self.assertAlmostEqual(summary["yaw_offset_deg"], YAW_TRUE_DEG,
                                   places=4)
            self.assertEqual(
                summary["labels"]["vio_increments"],
                "MEASURED (Jackal wheel odometry, "
                "one fixed yaw rotation into GT frame)")
            self.assertTrue(
                summary["labels"]["gps_noise"].startswith("SYNTHETIC"))
            vio = (out / "vio.csv").read_text("utf-8").splitlines()
            self.assertEqual(vio[0], "t,dx,dy,dz,tracking_state,feature_count")
            self.assertEqual(vio[1],
                             "0.000000,0.000000,0.000000,0.000000,normal,100")
            for name in ("ground_truth.csv", "gps.csv", "lidar.csv",
                         "loop_closure.csv"):
                self.assertTrue((out / name).is_file(), name)

    def test_cli_defaults_are_seq01(self):
        args = cc.parse_args([])
        self.assertEqual(args.gt, cc.HERE / "gt_01.csv")
        self.assertEqual(args.odom, cc.HERE / "odom_01.bag")
        self.assertEqual(args.out, cc.HERE / "organizer_csv")
        self.assertEqual(args.sequence, "citrusfarm_01_13B_Jackal")


if __name__ == "__main__":
    unittest.main()
