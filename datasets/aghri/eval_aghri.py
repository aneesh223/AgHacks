#!/usr/bin/env python3
"""Run the PocketGuard tracker eval on AGHRI sequences.

Inputs: pocketguard_csv/<seq>/gt.csv + detections.csv produced by
convert_aghri.py (MEASURED 3D trajectories, SYNTHETIC detector).

Runs the UNMODIFIED PocketGuard tracker (default shared 3D
TrackParams) and the SSM governor over each sequence, then aggregates
with the module's own metrics code (mode "dist", 1.0 m threshold,
MOTChallenge definitions).

Labels:
  Trajectories MEASURED (AGHRI 3D annotations, robot frame, metres).
  Detections SYNTHETIC (GT plus noise, occlusion-driven dropout, 10
  percent random misses, zero false positives by design).
  Metrics COMPUTED. Governor behavior COMPUTED on real trajectories
  with ASSUMED SSM parameters (latency 0.25 s, deceleration
  2.0 m/s^2, intrusion distance 0.15 m) from SHARED_PARAMS.md.

Usage (from this directory):
  PYTHONPATH=<repo>/build/pocketguard/python python3 eval_aghri.py

Writes results.json, results.md, and README.md into
<repo>/build/pocketguard/python/results/aghri/.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
BUILD = HERE.parent.parent
RESULTS = BUILD / "pocketguard" / "python" / "results" / "aghri"

sys.path.insert(0, str(BUILD / "pocketguard" / "python"))

from dropout import run_governor_over_sequence  # noqa: E402
from loader import load_organizer_csv  # noqa: E402
from metrics import aggregate_results, evaluate_sequence  # noqa: E402
from run_eval import governor_summary, run_tracker  # noqa: E402
from ssm import SSMParams  # noqa: E402
from tracker import TrackParams  # noqa: E402

SEQUENCES = [
    "in_vine_1push_3pick_1carry_diff_st_ly_11_06_2024_3",
    "in_straw_3push_diff_mv_11_07_2024_1",
]


def main() -> None:
    RESULTS.mkdir(parents=True, exist_ok=True)
    per_seq = []
    payload: dict = {
        "label_key": {
            "MEASURED": "AGHRI 3D annotations (robot frame, metres)",
            "SYNTHETIC": "detector: GT plus noise, occlusion dropout, "
                         "10 percent misses, zero false positives",
            "COMPUTED": "PocketGuard tracker and metrics code, unmodified",
            "ASSUMED": "SSM governor parameters from SHARED_PARAMS.md",
        },
        "tracker_params": "default shared 3D TrackParams (unmodified)",
        "matching": "mode dist, threshold 1.0 m, gt_class 1",
        "fps": 10.0,
        "per_sequence": [],
    }
    for seq_name in SEQUENCES:
        csv_dir = HERE / "pocketguard_csv" / seq_name
        seq = load_organizer_csv(csv_dir, fps=10.0, name=seq_name)
        hyp_frames, outputs, deleted, _ = run_tracker(seq, TrackParams())
        res = evaluate_sequence(
            seq.name, seq.gt_boxes, hyp_frames,
            mode="dist", threshold=1.0, gt_class=1,
        )
        gov = run_governor_over_sequence(
            outputs, deleted, seq.frames, seq.fps, SSMParams()
        )
        gov_summary = governor_summary(gov)
        gov.close()
        per_seq.append(res)
        conv = json.loads(
            (csv_dir / "conversion_summary.json").read_text()
        )
        payload["per_sequence"].append({
            "sequence": seq_name,
            "conversion": conv,
            "metrics": res.to_dict(),
            "governor": gov_summary,
        })
        print(f"{seq_name}: MOTA {res.mota:.3f}, IDF1 {res.idf1:.3f}, "
              f"IDSW {res.idsw}, FP {res.fp}, FN {res.fn} "
              f"(n_frames {res.n_frames}, n_ids {res.n_gt_ids}, "
              f"n_gt {res.n_gt_boxes})")
        print(f"  governor: mean v_max "
              f"{gov_summary['mean_v_max_mps']:.2f} m/s, inhibit "
              f"fraction {gov_summary['inhibit_fraction']:.3f}, "
              f"stop fraction {gov_summary['stop_fraction']:.3f}")

    overall = aggregate_results("AGHRI-overall", per_seq)
    payload["overall"] = overall.to_dict()
    print(f"AGHRI overall: MOTA {overall.mota:.3f}, "
          f"IDF1 {overall.idf1:.3f}, IDSW {overall.idsw}, "
          f"FP {overall.fp}, FN {overall.fn} "
          f"(n_frames {overall.n_frames}, n_ids {overall.n_gt_ids}, "
          f"n_gt {overall.n_gt_boxes})")

    (RESULTS / "results.json").write_text(
        json.dumps(payload, indent=2, default=str) + "\n",
        encoding="utf-8",
    )

    lines = [
        "# PocketGuard AGHRI evaluation results",
        "",
        "Trajectories MEASURED (AGHRI 3D annotations, robot frame, "
        "metres). Detections SYNTHETIC (GT plus noise, occlusion "
        "dropout, 10 percent misses, zero false positives by design). "
        "Metrics COMPUTED with the unmodified PocketGuard tracker "
        "(default shared 3D TrackParams) and metrics code, mode "
        "dist, 1.0 m threshold. Governor behavior COMPUTED on real "
        "trajectories with ASSUMED SSM parameters.",
        "",
        "| sequence | n_frames | n_ids | n_gt | MOTA | IDF1 | IDSW | "
        "FP | FN | MT | PT | ML |",
        "|---|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for entry in payload["per_sequence"]:
        m = entry["metrics"]
        lines.append(
            f"| {entry['sequence'][:28]} | {m['n_frames']} | "
            f"{m['n_gt_ids']} | {m['n_gt_boxes']} | {m['mota']:.3f} | "
            f"{m['idf1']:.3f} | {m['idsw']} | {m['fp']} | {m['fn']} | "
            f"{m['mt']} | {m['pt']} | {m['ml']} |"
        )
    o = payload["overall"]
    lines.append(
        f"| OVERALL | {o['n_frames']} | {o['n_gt_ids']} | "
        f"{o['n_gt_boxes']} | {o['mota']:.3f} | {o['idf1']:.3f} | "
        f"{o['idsw']} | {o['fp']} | {o['fn']} | {o['mt']} | {o['pt']} | "
        f"{o['ml']} |"
    )
    lines += [
        "",
        "## Governor behavior on real farm trajectories",
        "",
    ]
    for entry in payload["per_sequence"]:
        g = entry["governor"]
        lines.append(
            f"- {entry['sequence'][:28]}: mean v_max "
            f"{g['mean_v_max_mps']:.2f} m/s, min v_max "
            f"{g['min_v_max_mps']:.2f} m/s, inhibit fraction "
            f"{g['inhibit_fraction']:.3f}, stop fraction "
            f"{g['stop_fraction']:.3f}, zone frames {g['zone_frame_counts']}, "
            f"inhibit transitions {g['n_inhibit_transitions']}."
        )
    lines += [
        "",
        "## What this eval does and does not show",
        "",
        "- It shows the tracker holding IDs through REAL farm-worker "
        "motion (picking, pushing, carrying, walking) and REAL "
        "occlusion events from the AGHRI occlusion log, on a moving "
        "robot (strawberry) and a still robot (vineyard).",
        "- It does not show real detector performance: detections are "
        "SYNTHETIC (GT plus noise). A real 3D detector would add its "
        "own false negatives and false positives.",
        "- False positives are zero by construction (none were "
        "synthesized). MOTA here is driven by FN and ID switches.",
        "- The occlusion dropout is driven by the ZED-camera occlusion "
        "log as a CONSERVATIVE proxy: the 360-degree LiDAR would often "
        "still see a person the front camera loses.",
        "- The governor numbers use ASSUMED SSM parameters. They show "
        "the interlock responding to real proximity, not a certified "
        "safety distance.",
    ]
    (RESULTS / "results.md").write_text(
        "\n".join(lines) + "\n", encoding="utf-8"
    )
    print(f"wrote {RESULTS / 'results.json'} and results.md")


if __name__ == "__main__":
    main()
