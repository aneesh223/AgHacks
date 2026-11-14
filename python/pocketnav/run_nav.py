#!/usr/bin/env python3
"""PocketNav navigation end-to-end run (BiteCount Auto).

Loads hotspots (real build/map3d/hotspots.json when it exists, else
the sample file with a loud SAMPLE log line), orders the route,
replays the KITTI stand-in trajectory through the integrity-layer
filter with one degradation injected mid-route, confirms arrivals
with the contract dwell time, and writes spray handoff events.

Usage:
  python3 run_nav.py
      KITTI 00, vio_dropout 200-260 s, both filter modes
  python3 run_nav.py --sequence 05 --scenario gps_multipath --mode quarantine
  python3 run_nav.py --hotspots <path> --frame-origin "<exact string>"
  python3 run_nav.py --dwell 2.0

Outputs:
  ../spray_events.jsonl        contract handoff file, quarantine run
  results/spray_events_naive.jsonl   naive run events, for comparison
  results/nav_report.json      per-hotspot arrivals, errors, runtimes
  results/nav_report.md        same report in Markdown

Labels: ground truth MEASURED (KITTI), sensors SYNTHETIC, hotspots
SAMPLE unless the real map3d file exists, metrics COMPUTED. The
spray events are logged handoffs, not spraying: on stage there is no
chemical, no sprayer, and no spraying. safety_clear is always false;
only the dispatch layer may clear a zone.
"""

from __future__ import annotations

import argparse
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
)
from pocketnav.degradation import SCENARIOS, inject_degradation  # noqa: E402
from pocketnav.evaluate import run_filter  # noqa: E402
from pocketnav.metrics import ate_metrics  # noqa: E402
from pocketnav.navigation import (  # noqa: E402
    DEFAULT_SPRAY_EVENTS,
    SAMPLE_FRAME_ORIGIN,
    Navigator,
    load_hotspots_with_fallback,
    order_route,
    write_spray_events,
)


def run_nav_once(
    base_streams,
    scenario_name: str,
    use_quarantine: bool,
    hotspot_list,
    ordered,
    dwell_s: float,
) -> dict:
    """One navigation replay. Returns a report dict."""
    scenario = SCENARIOS[scenario_name]
    rng = np.random.default_rng(4242)
    streams, deg_log = inject_degradation(base_streams, scenario, rng)

    nav = Navigator(
        ordered,
        dwell_s=dwell_s,
        base_time=hotspot_list.generated_at,
        frame=hotspot_list.frame,
        geo_origin=None,
    )

    def on_step(t_s, pose, sigma_m, quarantined):
        nav.step(t_s, pose, sigma_m, quarantined)

    t0 = time.perf_counter()
    est, stats, health = run_filter(
        streams, use_quarantine, step_callback=on_step
    )
    runtime = time.perf_counter() - t0
    nav.finish(float(streams.times[-1]))

    ate = ate_metrics(est, streams.gt_positions)
    gt = streams.gt_positions
    times = streams.times

    per_hotspot = []
    for status in nav.report():
        row = {
            "hotspot_id": status.hotspot_id,
            "priority": status.priority,
            "radius_m": status.radius_m,
            "status": status.status,
            "arrival_t_s": status.arrival_t_s,
            "pose_uncertainty_m": status.pose_uncertainty_m,
            "reason": status.reason,
        }
        if status.status == "confirmed" and status.arrival_t_s is not None:
            idx = int(np.argmin(np.abs(times - status.arrival_t_s)))
            err = float(np.linalg.norm(status.arrival_pose - gt[idx]))
            row["error_vs_gt_m"] = round(err, 3)
        else:
            row["error_vs_gt_m"] = None
        per_hotspot.append(row)

    n_confirmed = sum(1 for r in per_hotspot if r["status"] == "confirmed")
    return {
        "mode": "quarantine" if use_quarantine else "naive",
        "scenario": scenario_name,
        "sequence": base_streams.sequence,
        "degradation_log": deg_log,
        "ate_rmse_m": round(ate["ate_rmse_m"], 3),
        "ate_max_m": round(ate["ate_max_m"], 3),
        "ate_n": ate["n"],
        "runtime_s": round(runtime, 3),
        "n_hotspots": len(per_hotspot),
        "n_confirmed": n_confirmed,
        "all_confirmed": n_confirmed == len(per_hotspot),
        "filter_stats": stats,
        "health_summary": health,
        "per_hotspot": per_hotspot,
        "events": nav.events,
    }


def print_report(report: dict) -> None:
    print()
    print(
        f"mode={report['mode']} scenario={report['scenario']} "
        f"sequence={report['sequence']} "
        f"ATE RMSE {report['ate_rmse_m']} m (n={report['ate_n']}) "
        f"runtime {report['runtime_s']} s"
    )
    print(
        f"hotspots confirmed: {report['n_confirmed']}/{report['n_hotspots']} "
        f"(all_confirmed={report['all_confirmed']})"
    )
    print(f"{'id':<8} {'pri':>3} {'status':<11} {'arrival_s':>9} "
          f"{'err_vs_gt_m':>11} {'sigma_m':>8}  reason")
    for r in report["per_hotspot"]:
        arr = f"{r['arrival_t_s']:.1f}" if r["arrival_t_s"] is not None else "-"
        err = f"{r['error_vs_gt_m']:.3f}" if r["error_vs_gt_m"] is not None else "-"
        sig = (f"{r['pose_uncertainty_m']:.3f}"
               if r["pose_uncertainty_m"] is not None else "-")
        print(f"{r['hotspot_id']:<8} {r['priority']:>3} {r['status']:<11} "
              f"{arr:>9} {err:>11} {sig:>8}  {r['reason']}")


def write_nav_outputs(reports: list[dict], hotspot_list, used_sample: bool,
                      ordered) -> None:
    results_dir = HERE / "results"
    results_dir.mkdir(exist_ok=True)
    payload = {
        "hotspot_source": hotspot_list.source_path,
        "hotspot_is_sample": used_sample,
        "hotspot_schema": hotspot_list.schema,
        "hotspot_is_demo": hotspot_list.is_demo,
        "hotspot_skipped": [
            {"hotspot_id": hid, "reason": reason}
            for hid, reason in hotspot_list.skipped
        ],
        "hotspot_frame": hotspot_list.frame,
        "hotspot_generated_at": hotspot_list.generated_at.isoformat(),
        "route_order": [h.hotspot_id for h in ordered],
        "runs": [{k: v for k, v in r.items() if k != "events"}
                 for r in reports],
    }
    (results_dir / "nav_report.json").write_text(
        json.dumps(payload, indent=2) + "\n"
    )
    lines = [
        "# BiteCount Auto navigation report",
        "",
        f"Hotspot source: {hotspot_list.source_path} "
        f"({'SAMPLE' if used_sample else 'real map3d list'})",
        f"Frame: {hotspot_list.frame}, "
        f"generated_at: {hotspot_list.generated_at.isoformat()}",
        f"Route order: "
        f"{', '.join(payload['route_order'])}",
        "",
    ]
    for r in reports:
        lines += [
            f"## mode={r['mode']} scenario={r['scenario']}",
            "",
            f"ATE RMSE {r['ate_rmse_m']} m, ATE max {r['ate_max_m']} m "
            f"(n={r['ate_n']}), runtime {r['runtime_s']} s.",
            f"Confirmed {r['n_confirmed']}/{r['n_hotspots']} hotspots.",
            "",
            "| hotspot | priority | status | arrival (s) | error vs GT (m) | "
            "sigma (m) | reason |",
            "|---|---|---|---|---|---|---|",
        ]
        for h in r["per_hotspot"]:
            arr = f"{h['arrival_t_s']:.1f}" if h["arrival_t_s"] is not None else "-"
            err = (f"{h['error_vs_gt_m']:.3f}"
                   if h["error_vs_gt_m"] is not None else "-")
            sig = (f"{h['pose_uncertainty_m']:.3f}"
                   if h["pose_uncertainty_m"] is not None else "-")
            lines.append(
                f"| {h['hotspot_id']} | {h['priority']} | {h['status']} | "
                f"{arr} | {err} | {sig} | {h['reason']} |"
            )
        lines.append("")
    (results_dir / "nav_report.md").write_text("\n".join(lines))
    print("wrote results/nav_report.json, results/nav_report.md")


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="PocketNav navigation run.")
    parser.add_argument("--sequence", default="00")
    parser.add_argument("--scenario", default="vio_dropout",
                        choices=list(SCENARIOS.keys()))
    parser.add_argument("--mode", default="both",
                        choices=["both", "quarantine", "naive"])
    parser.add_argument("--hotspots", default=None,
                        help="hotspot list path; default: --hotspot-source "
                        "decides (sample file or real map3d file)")
    parser.add_argument("--hotspot-source", default="sample",
                        choices=["sample", "auto"],
                        help="sample: the sample file on the KITTI path "
                        "(default for the replay test). auto: the real "
                        "map3d file when present, else sample. Real "
                        "hotspots live in the Champaign ENU frame, not "
                        "the KITTI frame, so auto refuses on frame "
                        "mismatch in the replay; use auto on the real "
                        "robot run with --frame-origin set to the ENU "
                        "frame string.")
    parser.add_argument("--frame-origin", default=SAMPLE_FRAME_ORIGIN)
    parser.add_argument("--dwell", type=float, default=2.0)
    args = parser.parse_args(argv)

    if args.hotspots:
        from pocketnav.navigation import HotspotError, load_hotspot_list

        try:
            hotspot_list = load_hotspot_list(
                args.hotspots, expected_frame_origin=args.frame_origin
            )
        except HotspotError as exc:
            print(f"REFUSED hotspot list: {exc}")
            return 1
        used_sample = "sample" in str(args.hotspots)
    elif args.hotspot_source == "sample":
        from pocketnav.navigation import (
            DEFAULT_SAMPLE_HOTSPOTS,
            HotspotError,
            load_hotspot_list,
        )

        try:
            hotspot_list = load_hotspot_list(
                DEFAULT_SAMPLE_HOTSPOTS,
                expected_frame_origin=args.frame_origin,
                allow_stale=True,
                is_sample=True,
            )
        except HotspotError as exc:
            print(f"REFUSED hotspot list: {exc}")
            return 1
        used_sample = True
    else:
        from pocketnav.navigation import HotspotError

        try:
            hotspot_list, used_sample = load_hotspots_with_fallback(
                expected_frame_origin=args.frame_origin
            )
        except HotspotError as exc:
            print(f"REFUSED hotspot list: {exc}")
            return 1
    if used_sample:
        print("SAMPLE HOTSPOTS IN USE: using examples/sample_hotspots.json "
              "(sample hotspots on the KITTI 00 path). Sample data is never "
              "presented as measured hotspots.")
    else:
        print(f"using real hotspot list: {hotspot_list.source_path} "
              f"(schema: {hotspot_list.schema})")
    if hotspot_list.is_demo:
        print("DEMO DATA: this hotspot list is demo data, not real "
              "measurements.")
    for hid, reason in hotspot_list.skipped:
        print(f"skipped hotspot {hid}: {reason}")
    print(f"list generated_at: {hotspot_list.generated_at.isoformat()}, "
          f"frame: {hotspot_list.frame}, "
          f"hotspots: {len(hotspot_list.hotspots)}")

    poses_dir = find_kitti_poses(HERE / "data")
    times, pos = load_kitti_poses(poses_dir / f"{args.sequence}.txt")
    base = synthesize_sensors(
        times, pos, SynthesisConfig(),
        gt_label="MEASURED (KITTI)", sequence=f"kitti_{args.sequence}",
    )
    print(f"sequence {base.sequence}: {len(times)} poses, "
          f"{float(times[-1]):.1f} s, gt MEASURED (KITTI)")

    # Route from the robot's initial belief: the first GPS fix.
    ordered = order_route(hotspot_list.hotspots, base.gps_positions[0])
    print("route order: " + ", ".join(
        f"{h.hotspot_id}(p{h.priority})" for h in ordered))

    modes = {"both": [True, False], "quarantine": [True],
             "naive": [False]}[args.mode]
    reports = []
    for use_q in modes:
        report = run_nav_once(
            base, args.scenario, use_q, hotspot_list, ordered, args.dwell
        )
        reports.append(report)
        print_report(report)

    # Contract handoff file: written from the quarantine run when one
    # ran, since that is the real system. A naive-only run still
    # writes it, loudly labeled, so dispatch always has a file.
    canonical = next(
        (r for r in reports if r["mode"] == "quarantine"), reports[0]
    )
    write_spray_events(canonical["events"], DEFAULT_SPRAY_EVENTS)
    print(f"wrote {DEFAULT_SPRAY_EVENTS} "
          f"({len(canonical['events'])} events, mode={canonical['mode']}, "
          f"safety_clear=false on every event)")
    naive = next((r for r in reports if r["mode"] == "naive"), None)
    if naive is not None:
        write_spray_events(naive["events"],
                           HERE / "results" / "spray_events_naive.jsonl")
        print(f"wrote results/spray_events_naive.jsonl "
              f"({len(naive['events'])} events, comparison only)")
    write_nav_outputs(reports, hotspot_list, used_sample, ordered)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
