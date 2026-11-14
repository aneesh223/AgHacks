#!/usr/bin/env python3
"""PocketNav end-to-end run script.

Usage:
  python3 run.py                          KITTI sequences 00 and 05
  python3 run.py --sequences 00           one sequence only
  python3 run.py --scenarios baseline gps_multipath
  python3 run.py --organizer-dir data/organizer
                                          real organizer logs (CSV schema,
                                          see pocketnav/organizer.py)
  python3 run.py --synthetic-gt          fallback lawnmower trajectory
                                          (SYNTHETIC ground truth)

Prints the ATE table (with and without quarantine) and writes:
  results/ate_table.csv   one row per run (sequence x scenario x mode)
  results/ate_table.md    same table in Markdown, modes side by side
  results/metrics.json    full per-run metrics plus config and provenance
  examples/organizer_format/  example organizer-format CSVs (KITTI 04)

Labels: ground truth MEASURED (KITTI or organizer logs), sensor
streams SYNTHETIC unless --organizer-dir is used, metrics COMPUTED.
Nothing here is PROVED. Phone numbers never transfer to the robot.
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
import time
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from pocketnav.datasets import (  # noqa: E402
    SynthesisConfig,
    find_kitti_poses,
    load_kitti_poses,
    synthesize_sensors,
    synthetic_trajectory,
)
from pocketnav.degradation import SCENARIOS  # noqa: E402
from pocketnav.evaluate import run_all, summarize  # noqa: E402
from pocketnav.organizer import export_example, load_organizer_csv  # noqa: E402


def build_bases(args) -> tuple[list, dict]:
    """Build one SensorStreams per sequence. Returns (bases, provenance)."""
    synth_cfg = SynthesisConfig()
    if args.organizer_dir:
        streams, report = load_organizer_csv(args.organizer_dir, "organizer")
        provenance = {
            "ground_truth": "MEASURED (organizer logs)",
            "sensors": "MEASURED (organizer logs)",
            "organizer_report": report,
        }
        return [streams], provenance
    if args.synthetic_gt:
        times, pos = synthetic_trajectory()
        streams = synthesize_sensors(
            times, pos, synth_cfg,
            gt_label="SYNTHETIC (lawnmower fallback)", sequence="synthetic",
        )
        provenance = {
            "ground_truth": "SYNTHETIC (lawnmower fallback)",
            "sensors": "SYNTHETIC (noise models in datasets.py)",
            "note": "KITTI poses unavailable; fallback trajectory used.",
        }
        return [streams], provenance
    poses_dir = find_kitti_poses(HERE / "data")
    bases = []
    for seq in args.sequences:
        times, pos = load_kitti_poses(poses_dir / f"{seq}.txt")
        bases.append(
            synthesize_sensors(
                times, pos, synth_cfg,
                gt_label="MEASURED (KITTI)",
                sequence=f"kitti_{seq}",
            )
        )
    provenance = {
        "ground_truth": "MEASURED (KITTI odometry poses)",
        "sensors": "SYNTHETIC (noise models in datasets.py)",
        "sequences": [f"kitti_{s}" for s in args.sequences],
        "path_lengths_m": {
            b.sequence: round(
                float(
                    np.linalg.norm(
                        np.diff(b.gt_positions, axis=0), axis=1
                    ).sum()
                ),
                1,
            )
            for b in bases
        },
    }
    return bases, provenance


def print_table(rows: list[dict]) -> None:
    print()
    print("PocketNav ATE table: quarantine mode vs naive mode")
    print("Ground truth MEASURED (KITTI). Sensors SYNTHETIC. Metrics COMPUTED.")
    print()
    header = (
        f"{'sequence':<10} {'scenario':<14} {'ATE RMSE q':>11} "
        f"{'ATE RMSE n':>11} {'impr.':>7} {'ATE max q':>10} "
        f"{'ATE max n':>10} {'n':>6}"
    )
    print(header)
    print("-" * len(header))
    for r in rows:
        print(
            f"{r['sequence']:<10} {r['scenario']:<14} "
            f"{r['ate_rmse_quarantine_m']:>11.3f} "
            f"{r['ate_rmse_naive_m']:>11.3f} "
            f"{r['ate_rmse_improvement_m']:>7.3f} "
            f"{r['ate_max_quarantine_m']:>10.3f} "
            f"{r['ate_max_naive_m']:>10.3f} {r['ate_n']:>6}"
        )
    print()
    print("q = quarantine (PocketNav), n = naive (no integrity layer).")
    print("All errors in metres. n = number of compared poses per run.")
    print("Improvement = naive ATE RMSE minus quarantine ATE RMSE;")


def write_outputs(results, rows, provenance, total_runtime_s) -> None:
    results_dir = HERE / "results"
    results_dir.mkdir(exist_ok=True)

    per_run = [r.as_row() for r in results]
    with open(results_dir / "ate_table.csv", "w", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(per_run[0].keys()))
        writer.writeheader()
        writer.writerows(per_run)

    lines = [
        "# PocketNav ATE table: quarantine vs naive",
        "",
        "Ground truth MEASURED (KITTI). Sensors SYNTHETIC. Metrics COMPUTED.",
        "One run is one whole sequence; splits are grouped by sequence.",
        "",
        "| sequence | scenario | ATE RMSE quarantine (m) | ATE RMSE naive (m) | "
        "improvement (m) | ATE max quarantine (m) | ATE max naive (m) | "
        "RPE RMSE quarantine (m) | RPE RMSE naive (m) | n (ATE) | n (RPE) |",
        "|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for r in rows:
        lines.append(
            f"| {r['sequence']} | {r['scenario']} | "
            f"{r['ate_rmse_quarantine_m']:.3f} | {r['ate_rmse_naive_m']:.3f} | "
            f"{r['ate_rmse_improvement_m']:.3f} | "
            f"{r['ate_max_quarantine_m']:.3f} | {r['ate_max_naive_m']:.3f} | "
            f"{r['rpe_rmse_quarantine_m']:.3f} | {r['rpe_rmse_naive_m']:.3f} | "
            f"{r['ate_n']} | {r['rpe_n']} |"
        )
    lines += [
        "",
        "Improvement = naive ATE RMSE minus quarantine ATE RMSE; positive "
        "means quarantine helped. RPE delta is 10 steps (1.0 s at 10 Hz).",
    ]
    (results_dir / "ate_table.md").write_text("\n".join(lines) + "\n")

    payload = {
        "provenance": provenance,
        "total_runtime_s": round(total_runtime_s, 3),
        "n_runs": len(results),
        "scenarios": list(SCENARIOS.keys()),
        "per_run": [
            {**r.as_row(), "filter_stats": r.filter_stats,
             "health_summary": r.health_summary,
             "degradation_log": r.degradation_log}
            for r in results
        ],
        "summary": rows,
    }
    (results_dir / "metrics.json").write_text(json.dumps(payload, indent=2) + "\n")


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="PocketNav end-to-end run.")
    parser.add_argument("--sequences", nargs="+", default=["00", "05"])
    parser.add_argument("--scenarios", nargs="+", default=list(SCENARIOS.keys()))
    parser.add_argument("--organizer-dir", default=None)
    parser.add_argument("--synthetic-gt", action="store_true")
    args = parser.parse_args(argv)

    unknown = [s for s in args.scenarios if s not in SCENARIOS]
    if unknown:
        print(f"unknown scenarios: {unknown}; choose from {list(SCENARIOS)}")
        return 2

    t_start = time.perf_counter()
    bases, provenance = build_bases(args)
    for b in bases:
        print(
            f"sequence {b.sequence}: {len(b.times)} poses, "
            f"{float(b.times[-1]):.1f} s, gt {b.gt_label}"
        )

    results = run_all(bases, scenario_names=args.scenarios)
    rows = summarize(results)
    total_runtime = time.perf_counter() - t_start

    print_table(rows)
    write_outputs(results, rows, provenance, total_runtime)
    print(f"total runtime: {total_runtime:.2f} s for {len(results)} runs")
    print("wrote results/ate_table.csv, results/ate_table.md, results/metrics.json")

    # Example organizer-format CSVs from short KITTI sequence 04, so
    # the swap path can be tested before real logs arrive.
    try:
        poses_dir = find_kitti_poses(HERE / "data")
        times04, pos04 = load_kitti_poses(poses_dir / "04.txt")
        ex = synthesize_sensors(
            times04, pos04, SynthesisConfig(),
            gt_label="MEASURED (KITTI)", sequence="kitti_04",
        )
        info = export_example(ex, HERE / "examples" / "organizer_format")
        print(f"wrote example organizer CSVs: {info['directory']}")
        loaded, report = load_organizer_csv(HERE / "examples" / "organizer_format")
        assert len(loaded.times) == len(ex.times), "organizer roundtrip failed"
        print(
            f"organizer roundtrip OK: {report['n_vio_rows']} VIO rows, "
            f"{report['n_gps_rows']} GPS rows reloaded"
        )
    except FileNotFoundError:
        print("skipped organizer example: KITTI poses not present")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
