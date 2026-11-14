#!/usr/bin/env python3
"""Convert AGHRI 3D annotations into PocketGuard interim CSV format.

Inputs (in this directory):
  annotations/<seq>_lidar_ann.json   3D human boxes, MEASURED.
    Records: {"Timestamp": unix s, "File": "<ts>.pcd",
    "Labels": [{"Class": "01", "BoundingBoxes":
    [x, y, z, dx, dy, dz, rx, ry, rz]}]}. Box center (x, y, z) is in
    the LiDAR (robot) frame in metres. Class is the participant
    global ID, consistent across sequences.
  occlusion_log.csv                  ZED-view occlusion events,
    MEASURED (manual inspection). Columns include Sequence Name,
    Human ID (global), Start (s), Ocl Duration, Type of occlusion
    (Partial / Total / Total out of frame).

Outputs (per sequence, under pocketguard_csv/<seq>/):
  gt.csv          frame,id,x,y,z,class (MEASURED 3D box centers)
  detections.csv  frame,id,x,y,z,sigma,score,channel (SYNTHETIC
                  detector: see below)

Frame numbering: frame = round((Timestamp - t0) * 10), so frames are
10 Hz indices on the LiDAR clock and gaps in the annotation file
become empty frames (the tracker coasts through them by time).

SYNTHETIC detector (stated parameters, seed 7):
  - Base: every GT box becomes a detection with probability 0.90
    (10 percent independent miss rate), plus Gaussian noise sigma
    0.10 m per axis. The detection carries sigma 0.10 m, matching
    the noise actually added.
  - Partial occlusion (ZED view): the detection is kept with sigma
    0.30 m, matching the larger added noise.
  - Total occlusion (ZED view): the detection is dropped. This is a
    CONSERVATIVE proxy: the occlusion log describes the front ZED
    camera view, while the 360-degree LiDAR would often still see
    the person. The test therefore measures tracker behavior under
    detection loss, not real LiDAR visibility.
  - Total out of frame: the detection is kept (out of the ZED field
    of view is not out of the LiDAR field of view).
  - No synthetic false positives are added, by design: the eval
    measures association, ID stability, and FN behavior under
    detection loss, not FP rejection. MOTA here is driven by FN and
    ID switches, never by invented false alarms.

Usage:
  python3 convert_aghri.py
"""

from __future__ import annotations

import csv
import json
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
OUT = HERE / "pocketguard_csv"

SEED = 7
FPS = 10.0
BASE_SIGMA_M = 0.10
PARTIAL_SIGMA_M = 0.30
MISS_RATE = 0.10

SEQUENCES = {
    "in_vine_1push_3pick_1carry_diff_st_ly_11_06_2024_3": (
        "in_vine_1push_3pick_1carry_diff_st_ly_11_06_2024_3"
        "_lidar_ann.json"
    ),
    "in_straw_3push_diff_mv_11_07_2024_1": (
        "in_straw_3push_diff_mv_11_07_2024_1_lidar_ann.json"
    ),
}


def load_occlusions() -> dict:
    """Map (sequence label, human id) to [(start_s, end_s, type)]."""
    events: dict = {}
    path = HERE / "occlusion_log.csv"
    with open(path, newline="") as fh:
        for row in csv.DictReader(fh):
            seq = row["Sequence Name"]
            if not seq.endswith("_label"):
                continue
            key = (seq[: -len("_label")], int(row["Human ID (global)"]))
            start = float(row["Start (s)"])
            dur = float(row["Ocl Duration"].rstrip("s"))
            events.setdefault(key, []).append(
                (start, start + dur, row["Type of occlusion"].strip())
            )
    return events


def occlusion_at(events: list, t_s: float) -> str | None:
    """Return the occlusion type active at t_s, or None."""
    for start, end, typ in events:
        if start <= t_s < end:
            return typ
    return None


def convert_sequence(seq_name: str, ann_file: str,
                     occlusions: dict, rng: np.random.Generator) -> dict:
    records = json.loads(
        (HERE / "annotations" / ann_file).read_text(encoding="utf-8")
    )
    t0 = float(records[0]["Timestamp"])
    t1 = float(records[-1]["Timestamp"])
    duration = t1 - t0

    gt_rows: list[tuple] = []
    det_rows: list[tuple] = []
    n_total = n_missed = n_total_dropped = n_partial = 0
    frames_seen: set[int] = set()

    for rec in records:
        t_rel = float(rec["Timestamp"]) - t0
        frame = int(round(t_rel * FPS))
        frames_seen.add(frame)
        for label in rec.get("Labels", []):
            cls = str(label.get("Class", "")).strip()
            if not cls.isdigit() or int(cls) <= 0:
                continue
            box = label.get("BoundingBoxes")
            if isinstance(box, list) and len(box) == 2 and all(
                isinstance(b, list) and len(b) == 9 for b in box
            ):
                box = box[0]
            if not isinstance(box, list) or len(box) != 9:
                continue
            pid = int(cls)
            x, y, z = (float(box[0]), float(box[1]), float(box[2]))
            gt_rows.append((frame, pid, x, y, z, 1))
            n_total += 1
            occ = occlusion_at(
                occlusions.get((seq_name, pid), []), t_rel
            )
            if occ == "Total":
                n_total_dropped += 1
                continue
            if rng.random() < MISS_RATE:
                n_missed += 1
                continue
            sigma = PARTIAL_SIGMA_M if occ == "Partial" else BASE_SIGMA_M
            if occ == "Partial":
                n_partial += 1
            nx, ny, nz = rng.normal(0.0, sigma, size=3)
            det_rows.append(
                (frame, pid, x + nx, y + ny, z + nz, sigma, 1.0, "lidar")
            )

    out_dir = OUT / seq_name
    out_dir.mkdir(parents=True, exist_ok=True)
    with open(out_dir / "gt.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["frame", "id", "x", "y", "z", "class"])
        w.writerows(sorted(gt_rows))
    with open(out_dir / "detections.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(
            ["frame", "id", "x", "y", "z", "sigma", "score", "channel"]
        )
        w.writerows(sorted(det_rows))

    summary = {
        "sequence": seq_name,
        "n_records": len(records),
        "duration_s": round(duration, 2),
        "measured_record_rate_hz": round(len(records) / duration, 2),
        "n_frames": len(frames_seen),
        "frame_range": [min(frames_seen), max(frames_seen)],
        "n_gt_boxes": n_total,
        "n_gt_ids": len({r[1] for r in gt_rows}),
        "n_detections": len(det_rows),
        "n_missed_random": n_missed,
        "n_dropped_total_occlusion": n_total_dropped,
        "n_partial_noisy": n_partial,
        "detector": {
            "label": "SYNTHETIC",
            "base_sigma_m": BASE_SIGMA_M,
            "partial_sigma_m": PARTIAL_SIGMA_M,
            "miss_rate": MISS_RATE,
            "false_positives": 0,
            "seed": SEED,
        },
    }
    (out_dir / "conversion_summary.json").write_text(
        json.dumps(summary, indent=2) + "\n", encoding="utf-8"
    )
    return summary


def main() -> None:
    rng = np.random.default_rng(SEED)
    occlusions = load_occlusions()
    summaries = []
    for seq_name, ann_file in SEQUENCES.items():
        s = convert_sequence(seq_name, ann_file, occlusions, rng)
        summaries.append(s)
        print(f"{seq_name}: {s['n_records']} records, "
              f"{s['duration_s']} s, {s['n_gt_boxes']} GT boxes, "
              f"{s['n_detections']} detections "
              f"({s['n_missed_random']} random misses, "
              f"{s['n_dropped_total_occlusion']} Total-occlusion drops, "
              f"{s['n_partial_noisy']} Partial-noisy)")
    (OUT / "conversion_summary.json").write_text(
        json.dumps(summaries, indent=2) + "\n", encoding="utf-8"
    )
    print(f"wrote {OUT}")


if __name__ == "__main__":
    main()
