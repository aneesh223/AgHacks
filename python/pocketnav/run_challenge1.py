#!/usr/bin/env python3
"""Challenge 1 scored-core eval driver.

Usage (from python/pocketnav):
  python3 run_challenge1.py --output-dir <new dir>
  python3 run_challenge1.py --organizer-dir <csv dir> \
      [--sequence <id>] --output-dir <new dir> [--overwrite]
  python3 run_challenge1.py --quick ...  baseline, gps_outage_60s,
                                         wheel_slip_60s only

Loads organizer-format CSVs (default: the CitrusFarm sequence 01
conversion), validates that the sequence holds the frozen schedule,
sizes the propagation sigma and the GPS / odometry consistency
threshold from the calibration segment [0, 200 s) only, samples
targets every 30 s from 200 s to 1250 s (first timestamp at or
after each scheduled time), and runs every scenario in three modes
(quarantine, naive, odometry-only) with loop closures dropped.
A secondary run keeps loop closures for the quarantine mode only,
to quantify what the ArUco checkpoints would buy. Every run of one
scenario uses the same injection seed (scenario_seed).

Sequence identity: --sequence, else derived from the input
directory (organizer_csv -> citrusfarm_01, organizer_csv_03 ->
citrusfarm_03, otherwise the directory name).

Writes into --output-dir (default results/challenge1, which already
holds the historical artifacts, so the default refuses to run
unless --overwrite is given):
  challenge1.json   full per-run results
  decisions.jsonl   every gate decision, with sequence and run_id
  challenge1.md     summary tables

Labels: stream labels come only from the input's
conversion_summary.json (for the CitrusFarm conversions: ground
truth and odometry MEASURED, GPS noise / loop closures / LiDAR
confidence SYNTHETIC, see DATASETS.md). Without that metadata every
stream is UNVERIFIED. Faults SYNTHETIC injection, metrics COMPUTED.
Source lineage (conversion_summary.json sequence, else known
identity aliases) is kept separate from the display sequence; any
sequence 01 lineage keeps the retrospective-diagnostic caveat.
"""

from __future__ import annotations

import argparse
import dataclasses
import json
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from pocketnav.challenge1 import (  # noqa: E402
    CALIB_END_S,
    HORIZ_AXES,
    MODES,
    TARGET_EVERY_S,
    TARGET_LAST_S,
    TARGET_START_S,
    calibrate_sigma,
    run_scenario,
    sample_targets,
    scenario_seed,
    segment_sort_key,
    validate_schedule,
)
from pocketnav.consistency import (  # noqa: E402
    ConsistencyConfig,
    calibrate_consistency,
)
from pocketnav.faults import SCENARIO_ORDER  # noqa: E402
from pocketnav.fusion import FilterConfig  # noqa: E402
from pocketnav.gate import INTERVAL_MULTIPLIER, GateConfig  # noqa: E402
from pocketnav.organizer import load_organizer_csv  # noqa: E402

CITRUSFARM_DIR = (
    HERE.parent.parent / "datasets" / "citrusfarm" / "organizer_csv"
)
RESULTS_DIR = HERE / "results" / "challenge1"
OUTPUT_FILES = ("challenge1.json", "decisions.jsonl", "challenge1.md")

QUICK_SCENARIOS = ["baseline", "gps_outage_60s", "wheel_slip_60s"]

# Documented CitrusFarm conversion directories (datasets/citrusfarm).
KNOWN_SEQUENCE_DIRS = {
    "organizer_csv": "citrusfarm_01",
    "organizer_csv_03": "citrusfarm_03",
}

INTERVAL_PROVENANCE = (
    "DESIGN stopgap. 5.15 is the inflation the historical CitrusFarm "
    "sequence 01 baseline quarantine trace needed for 95 percent "
    "coverage (CHALLENGE1-EVAL.md Finding 1, n = 10868 steps), fitted "
    "on that sequence's scored time. Applied once to err95, read by "
    "both the gate and the coverage report. Sequence 01 results with "
    "it are a retrospective diagnostic, not independent calibration."
)


def sequence_id(organizer_dir: Path, explicit: str | None) -> str:
    """Sequence identity: the explicit argument, else a documented
    CitrusFarm directory, else the directory name."""
    if explicit:
        return explicit
    name = Path(organizer_dir).name
    if Path(organizer_dir).parent.name == "citrusfarm":
        return KNOWN_SEQUENCE_DIRS.get(name, name)
    return name


# Known source identities, lower-cased alias -> canonical sequence.
SEQUENCE_ALIASES = {
    "citrusfarm_01": "citrusfarm_01",
    "citrusfarm_01_13b_jackal": "citrusfarm_01",
    "citrusfarm_03": "citrusfarm_03",
    "citrusfarm_03_13b_jackal": "citrusfarm_03",
}
# Provenance key -> conversion_summary.json label key.
LABEL_KEYS = {
    "ground_truth": "ground_truth",
    "odometry": "vio_increments",
    "gps_noise": "gps_noise",
    "lidar_confidence": "lidar_confidence",
    "loop_closures": "loop_closures",
}
UNVERIFIED = "UNVERIFIED (no conversion metadata label; lineage unknown)"


def _canonical(name: str | None) -> str | None:
    return SEQUENCE_ALIASES.get(name.lower()) if name else None


def read_conversion_summary(organizer_dir: Path) -> dict | None:
    """The input's conversion_summary.json, None when absent. Raises
    ValueError when present but malformed, so nothing is mislabeled."""
    path = Path(organizer_dir) / "conversion_summary.json"
    if not path.exists():
        return None
    try:
        summary = json.loads(path.read_text(encoding="utf-8"))
    except (ValueError, UnicodeDecodeError) as exc:
        raise ValueError(f"malformed {path}: {exc}") from exc
    if not isinstance(summary, dict):
        raise ValueError(f"malformed {path}: not a JSON object")
    seq = summary.get("sequence")
    if not isinstance(seq, str) or not seq.strip():
        raise ValueError(f"malformed {path}: missing string 'sequence'")
    labels = summary.get("labels", {})
    if not isinstance(labels, dict) or not all(
        isinstance(k, str) and isinstance(v, str) for k, v in labels.items()
    ):
        raise ValueError(f"malformed {path}: 'labels' must map str to str")
    return summary


def input_lineage(organizer_dir: Path, display: str) -> dict:
    """Source lineage and stream labels of the input, separate from
    the display sequence. Source identity: conversion_summary.json
    when present, else a known identity alias of the directory or
    display name. Any sequence 01 indication keeps the caveat."""
    summary = read_conversion_summary(organizer_dir)
    dir_alias = _canonical(sequence_id(organizer_dir, None))
    display_alias = _canonical(display)
    if summary is not None:
        source_sequence = summary["sequence"]
        source = _canonical(source_sequence)
        basis = "conversion_summary.json"
        raw = summary.get("labels", {})
    else:
        source_sequence = None
        source = dir_alias or display_alias
        basis = "identity alias, no conversion metadata" if source else None
        raw = {}
    labels = {
        k: f"{raw[src]} per conversion_summary.json" if src in raw
        else UNVERIFIED
        for k, src in LABEL_KEYS.items()
    }
    if "citrusfarm_01" in (source, dir_alias, display_alias):
        retro = True
        status = (
            "RETROSPECTIVE DIAGNOSTIC: the interval multiplier was fitted "
            "on CitrusFarm sequence 01 scored time and this input is "
            "sequence 01 lineage, so its coverage here is not independent "
            "held-out calibration."
        )
    elif source is not None:
        retro = False
        status = (
            f"Interval multiplier fitted on CitrusFarm sequence 01, not on "
            f"this input ({source}); its coverage here is a check of a "
            "DESIGN stopgap, not validated calibration."
        )
    else:
        retro = None
        status = (
            "Input lineage unknown: the interval multiplier was fitted on "
            "CitrusFarm sequence 01; if this input derives from sequence "
            "01 its coverage is not independent calibration. Not "
            "validated calibration either way."
        )
    return {
        "source_sequence": source_sequence,
        "source_identity": source,
        "lineage_basis": basis,
        "labels": labels,
        "retrospective_diagnostic": retro,
        "status": status,
    }


def existing_outputs(out_dir: Path) -> list[str]:
    return [f for f in OUTPUT_FILES if (Path(out_dir) / f).exists()]


def fmt_rate(x) -> str:
    if x is None:
        return "n/a"
    return f"{x:.3f}"


def print_main_table(results: list[dict], lineage: dict) -> None:
    labels = lineage["labels"]
    print()
    print("Challenge 1 scored core: TREAT/HOLD/STOP gate, tolerance 5.0 m")
    print(f"Ground truth: {labels['ground_truth']}.")
    print(f"Odometry: {labels['odometry']}.")
    print(lineage["status"])
    print("Loop closures DROPPED (scored core fuses GPS + odometry only).")
    print()
    header = (
        f"{'scenario':<18} {'mode':<11} {'treat':>6} {'wrong':>7} "
        f"{'n_treat':>7} {'cov':>6} {'err95':>6} {'ATE':>6} {'falseQ':>6} "
        f"{'lat(s)':>7}"
    )
    print(header)
    print("-" * len(header))
    for r in results:
        if r["keep_loop_closures"] or r.get("sigma_diagnostic"):
            continue
        s = r["scores"]
        c = r["calibration"]
        lat = r["detection_latency_s"]
        lat_s = (
            ",".join(
                f"{k}:{v:.1f}" if v is not None else f"{k}:ND"
                for k, v in lat.items()
            )
            if lat
            else "-"
        )
        print(
            f"{r['scenario']:<18} {r['mode']:<11} "
            f"{s['treat_rate']:>6.3f} {fmt_rate(s['wrong_target_rate']):>7} "
            f"{s['n_treat']:>7} {c['coverage']:>6.3f} "
            f"{c['mean_err95_m']:>6.2f} {r['ate_rmse_m']:>6.2f} "
            f"{r['n_false_quarantines']:>6} {lat_s:>7}"
        )
    print()
    print("treat = treat rate (fraction of targets treated).")
    print("wrong = wrong-target rate (fraction of TREAT decisions with")
    print("  true error over tolerance). n/a means nothing was treated.")
    print("cov = 95% interval coverage on held-out steps (target 0.95).")
    print("err95 = mean 95% interval width in metres.")
    print("falseQ = quarantine onsets not explained by a fault window.")
    print("lat = detection latency per fault kind; ND = not detected.")


def write_markdown(out_dir, sequence, results, calib, cons_cal, targets,
                   provenance, runtime_s, lineage) -> None:
    labels = lineage["labels"]
    lines = [
        f"# Challenge 1 scored-core results: {sequence}",
        "",
        f"COMPUTED on sequence {sequence} from the organizer-format CSVs "
        f"in {provenance['organizer_report']['directory']}. Source "
        f"lineage: {lineage['source_sequence'] or lineage['source_identity'] or 'unknown'}"
        f" ({lineage['lineage_basis'] or 'no conversion metadata'}). "
        f"Data labels: ground truth {labels['ground_truth']}; odometry "
        f"{labels['odometry']}; GPS noise {labels['gps_noise']}; LiDAR "
        f"confidence {labels['lidar_confidence']}; loop closures "
        f"{labels['loop_closures']}. Fault injection is SYNTHETIC. Loop "
        "closures DROPPED unless a row says otherwise.",
        "",
        lineage["status"],
        "",
        f"- Interval multiplier: {INTERVAL_MULTIPLIER} (DESIGN). "
        + INTERVAL_PROVENANCE,
        "- Tolerance: 5.0 m (DESIGN, from the map3d pin radius).",
        f"- Targets: {len(targets)}, every {TARGET_EVERY_S:.0f} s from "
        f"{TARGET_START_S:.0f} s to {TARGET_LAST_S:.0f} s (first "
        "timestamp at or after each scheduled time).",
        f"- Calibration segment [0, {CALIB_END_S:.0f} s): sigma = "
        f"{calib['recommended_sigma_m']:.3f} m "
        f"(axis 0 std {calib['axis_0_std_m']:.3f} m, "
        f"axis 1 std {calib['axis_1_std_m']:.3f} m, "
        f"n = {calib['n_moving_steps']} moving steps).",
        f"- GPS / odometry consistency threshold: "
        f"{cons_cal['threshold_m']:.3f} m (COMPUTED on the calibration "
        f"segment, n = {cons_cal['n_checks']} checks, no ground truth "
        "used). A flag means disagreement, not an identified faulty "
        "sensor; odometry is excluded while it is up (DESIGN policy).",
        "- Injection seed per scenario: scenario_seed(scenario), shared "
        "by every mode and variant of that scenario.",
        f"- Total runtime: {runtime_s:.1f} s for {len(results)} runs.",
        "",
        "## Main table (loop closures dropped)",
        "",
        "| scenario | mode | treat rate | wrong-target rate | n_treat | "
        "n_wrong | coverage | unscaled coverage | mean err95 (m) | "
        "ATE RMSE (m) | false quarantines | detection latency (s) |",
        "|---|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for r in results:
        if r["keep_loop_closures"] or r.get("sigma_diagnostic"):
            continue
        s = r["scores"]
        c = r["calibration"]
        lat = r["detection_latency_s"]
        cause = r["detection_cause"]
        lat_s = (
            ", ".join(
                f"{k}: {v:.1f} ({cause.get(k)})" if v is not None
                else f"{k}: not detected"
                for k, v in lat.items()
            )
            if lat
            else "-"
        )
        wtr = (
            f"{s['wrong_target_rate']:.3f}"
            if s["wrong_target_rate"] is not None
            else "n/a (0 treated)"
        )
        lines.append(
            f"| {r['scenario']} | {r['mode']} | {s['treat_rate']:.3f} | "
            f"{wtr} | {s['n_treat']} | {s['n_wrong_target']} | "
            f"{c['coverage']:.3f} | "
            f"{r['calibration_unscaled']['coverage']:.3f} | "
            f"{c['mean_err95_m']:.2f} | "
            f"{r['ate_rmse_m']:.3f} | {r['n_false_quarantines']} | {lat_s} |"
        )
    lines += [
        "",
        "## Tolerance sensitivity (same traces, gate re-applied)",
        "",
        "| scenario | mode | tol 3 m treat | tol 3 m wrong | "
        "tol 5 m treat | tol 5 m wrong | tol 8 m treat | tol 8 m wrong |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for r in results:
        if r["keep_loop_closures"] or r.get("sigma_diagnostic"):
            continue
        s = r["scores"]
        t3 = r["tolerance_sensitivity"]["3m"]
        t8 = r["tolerance_sensitivity"]["8m"]

        def w(x):
            return f"{x:.3f}" if x is not None else "n/a"

        lines.append(
            f"| {r['scenario']} | {r['mode']} | {t3['treat_rate']:.3f} | "
            f"{w(t3['wrong_target_rate'])} | {s['treat_rate']:.3f} | "
            f"{w(s['wrong_target_rate'])} | {t8['treat_rate']:.3f} | "
            f"{w(t8['wrong_target_rate'])} |"
        )
    lines += [
        "",
        "## Loop closures kept (quarantine mode only)",
        "",
        "Same scenarios, loop closures from the input loop_closure.csv "
        f"kept ({labels['loop_closures']}). Shows what absolute "
        "checkpoints like these would buy.",
        "",
        "| scenario | treat rate | wrong-target rate | n_treat | "
        "coverage | ATE RMSE (m) |",
        "|---|---|---|---|---|---|",
    ]
    for r in results:
        if not r["keep_loop_closures"]:
            continue
        s = r["scores"]
        c = r["calibration"]
        wtr = (
            f"{s['wrong_target_rate']:.3f}"
            if s["wrong_target_rate"] is not None
            else "n/a (0 treated)"
        )
        lines.append(
            f"| {r['scenario']} | {s['treat_rate']:.3f} | {wtr} | "
            f"{s['n_treat']} | {c['coverage']:.3f} | "
            f"{r['ate_rmse_m']:.3f} |"
        )
    lines += [
        "",
        "## Per-segment wrong-target counts (quarantine mode, no loops)",
        "",
        "Grouped reporting: each cell is wrong/treat in that time "
        "segment. The fault window (500-560 s) sits in [400,600).",
        "",
    ]
    segs = sorted(
        {
            seg
            for r in results
            if r["mode"] == "quarantine" and not r["keep_loop_closures"]
            and not r.get("sigma_diagnostic")
            for seg in r["segments"]
        },
        key=segment_sort_key,
    )
    scen_names = [
        r["scenario"]
        for r in results
        if r["mode"] == "quarantine" and not r["keep_loop_closures"]
        and not r.get("sigma_diagnostic")
    ]
    lines.append("| segment | " + " | ".join(scen_names) + " |")
    lines.append("|---|" + "---|" * len(scen_names))
    by_scen = {
        r["scenario"]: r["segments"]
        for r in results
        if r["mode"] == "quarantine" and not r["keep_loop_closures"]
        and not r.get("sigma_diagnostic")
    }
    for seg in segs:
        cells = []
        for sn in scen_names:
            cell = by_scen[sn].get(seg, {"n_treat": 0, "n_wrong": 0})
            cells.append(f"{cell['n_wrong']}/{cell['n_treat']}")
        lines.append(f"| {seg} | " + " | ".join(cells) + " |")
    lines += [
        "",
        "## Sigma diagnostic (NOT a valid eval, quarantine mode only)",
        "",
        "Same scenarios with vio_step_sigma_m = 0.15 m, the "
        "full-sequence per-step odometry error std of CitrusFarm "
        "sequence 01. On sequence 01 this sizing uses data the eval "
        "then scores on, so it violates the split: do not quote these "
        "numbers as results. Shown only to separate the sigma VALUE "
        "from the noise MODEL FORM as causes of the miscalibration.",
        "",
        "| scenario | treat rate | wrong-target rate | n_treat | "
        "coverage | mean err95 (m) | ATE RMSE (m) |",
        "|---|---|---|---|---|---|---|",
    ]
    for r in results:
        if not r.get("sigma_diagnostic"):
            continue
        s = r["scores"]
        c = r["calibration"]
        wtr = (
            f"{s['wrong_target_rate']:.3f}"
            if s["wrong_target_rate"] is not None
            else "n/a (0 treated)"
        )
        lines.append(
            f"| {r['scenario']} | {s['treat_rate']:.3f} | {wtr} | "
            f"{s['n_treat']} | {c['coverage']:.3f} | "
            f"{c['mean_err95_m']:.2f} | {r['ate_rmse_m']:.3f} |"
        )
    lines += [
        "",
        "## Provenance",
        "",
        "```json",
        json.dumps(provenance, indent=2),
        "```",
        "",
    ]
    (Path(out_dir) / "challenge1.md").write_text(
        "\n".join(lines) + "\n", encoding="utf-8"
    )


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        description="Challenge 1 scored-core eval."
    )
    parser.add_argument("--quick", action="store_true")
    parser.add_argument(
        "--organizer-dir", default=str(CITRUSFARM_DIR),
        help="organizer-format CSV directory (default: CitrusFarm 01)",
    )
    parser.add_argument(
        "--sequence", default=None,
        help="sequence id (default: derived from --organizer-dir)",
    )
    parser.add_argument(
        "--output-dir", default=str(RESULTS_DIR),
        help="where to write results (default: results/challenge1)",
    )
    parser.add_argument(
        "--overwrite", action="store_true",
        help="allow replacing existing result files in --output-dir",
    )
    args = parser.parse_args(argv)

    out_dir = Path(args.output_dir)
    clash = existing_outputs(out_dir)
    if clash and not args.overwrite:
        print(
            f"refusing to overwrite {', '.join(clash)} in {out_dir}; pass "
            "a new --output-dir, or --overwrite to replace them",
            file=sys.stderr,
        )
        return 2

    t_start = time.perf_counter()
    organizer_dir = Path(args.organizer_dir)
    sequence = sequence_id(organizer_dir, args.sequence)
    lineage = input_lineage(organizer_dir, sequence)
    streams, report = load_organizer_csv(organizer_dir, sequence)
    print(
        f"loaded {report['n_vio_rows']} rows, "
        f"{report['duration_s']:.1f} s, sequence {sequence}"
    )
    print(lineage["status"])
    scenarios = QUICK_SCENARIOS if args.quick else SCENARIO_ORDER
    gate_cfg = GateConfig()
    validate_schedule(streams, scenarios, gate_cfg)

    calib = calibrate_sigma(streams)
    print(
        f"calibration [0, 200 s): axis 0 std "
        f"{calib['axis_0_std_m']:.3f} m, axis 1 std "
        f"{calib['axis_1_std_m']:.3f} m, "
        f"axis 0 mean {calib['axis_0_mean_m']:.4f} m, "
        f"axis 1 mean {calib['axis_1_mean_m']:.4f} m, "
        f"n = {calib['n_moving_steps']} moving steps; "
        f"sigma = {calib['recommended_sigma_m']:.3f} m"
    )
    filter_cfg = FilterConfig(
        vio_step_sigma_m=calib["recommended_sigma_m"]
    )
    cons_cal = calibrate_consistency(
        streams, ConsistencyConfig(horiz_axes=HORIZ_AXES),
        calib_end_s=CALIB_END_S,
    )
    cons_cfg = ConsistencyConfig(
        horiz_axes=HORIZ_AXES, threshold_m=cons_cal["threshold_m"]
    )
    print(
        f"consistency threshold {cons_cal['threshold_m']:.3f} m from "
        f"{cons_cal['n_checks']} calibration checks"
    )
    targets = sample_targets(streams)
    print(f"sampled {len(targets)} targets, "
          f"{targets[0].t_s:.0f} s to {targets[-1].t_s:.0f} s")

    common = dict(
        interval_multiplier=INTERVAL_MULTIPLIER,
        consistency_cfg=cons_cfg,
        sequence=sequence,
    )
    results: list[dict] = []
    for scen in scenarios:
        for mode in MODES:
            r = run_scenario(
                streams, scen, mode, targets, gate_cfg, filter_cfg,
                seed=scenario_seed(scen), keep_loop_closures=False,
                variant="main", **common,
            )
            r["sigma_diagnostic"] = False
            results.append(r)
            s = r["scores"]
            print(
                f"  {scen:<18} {mode:<11} treat={s['treat_rate']:.3f} "
                f"wrong={fmt_rate(s['wrong_target_rate'])} "
                f"cov={r['calibration']['coverage']:.3f}"
            )
    # Secondary: quarantine mode with loop closures kept.
    for scen in scenarios:
        r = run_scenario(
            streams, scen, "quarantine", targets, gate_cfg, filter_cfg,
            seed=scenario_seed(scen), keep_loop_closures=True,
            variant="loops", **common,
        )
        r["sigma_diagnostic"] = False
        results.append(r)
        s = r["scores"]
        print(
            f"  {scen:<18} quarantine+loops treat={s['treat_rate']:.3f} "
            f"wrong={fmt_rate(s['wrong_target_rate'])} "
            f"cov={r['calibration']['coverage']:.3f}"
        )
    # Diagnostic (NOT a valid eval): quarantine mode with sigma 0.15 m,
    # the full-sequence per-step odometry error std. This sizing uses
    # data the eval then scores on, so it violates the split and must
    # never be quoted as a result. It is shown only to separate two
    # mechanisms: how much of the miscalibration is the sigma VALUE
    # (sized on the easy first 200 s) versus the noise MODEL FORM
    # (white noise cannot capture systematic yaw drift).
    diag_cfg = FilterConfig(vio_step_sigma_m=0.15)
    for scen in scenarios:
        r = run_scenario(
            streams, scen, "quarantine", targets, gate_cfg, diag_cfg,
            seed=scenario_seed(scen), keep_loop_closures=False,
            variant="sigma_diagnostic", **common,
        )
        r["sigma_diagnostic"] = True
        results.append(r)
        s = r["scores"]
        print(
            f"  {scen:<18} quarantine/sigma0.15* treat={s['treat_rate']:.3f} "
            f"wrong={fmt_rate(s['wrong_target_rate'])} "
            f"cov={r['calibration']['coverage']:.3f}"
        )

    runtime = time.perf_counter() - t_start
    out_dir.mkdir(parents=True, exist_ok=True)
    provenance = {
        "sequence": sequence,
        "source_sequence": lineage["source_sequence"],
        "source_identity": lineage["source_identity"],
        "lineage_basis": lineage["lineage_basis"],
        "ground_truth": "from the input CSVs; "
                        + lineage["labels"]["ground_truth"],
        "odometry": "from the input CSVs; " + lineage["labels"]["odometry"],
        "gps_noise": "from the input CSVs; " + lineage["labels"]["gps_noise"],
        "lidar_confidence": "from the input CSVs; "
                            + lineage["labels"]["lidar_confidence"],
        "loop_closures": "DROPPED in the main eval (scored core fuses "
                         "GPS + odometry only); input loop_closure.csv "
                         "kept only in the secondary quarantine run; "
                         + lineage["labels"]["loop_closures"],
        "faults": "SYNTHETIC injection (see pocketnav/faults.py)",
        "filter": "repo ComplementaryFilter + HealthMonitor, written "
                  "this weekend in this repo",
        "calibration": calib,
        "consistency_calibration": cons_cal,
        "consistency_config": dataclasses.asdict(cons_cfg),
        "consistency_policy": "DESIGN: persistent GPS / odometry "
                              "disagreement excludes odometry; it does "
                              "not identify the faulty sensor",
        "interval_multiplier": {
            "value": INTERVAL_MULTIPLIER,
            "label": "DESIGN",
            "provenance": INTERVAL_PROVENANCE,
            "retrospective_diagnostic": lineage["retrospective_diagnostic"],
            "status": lineage["status"],
        },
        "seed_rule": "scenario_seed(scenario) = 2000 + 10 * index in "
                     "SCENARIO_ORDER, shared by every mode and variant",
        "organizer_report": report,
        "gate": dataclasses.asdict(gate_cfg),
        "total_runtime_s": round(runtime, 2),
    }
    payload = {"provenance": provenance, "results": results}
    (out_dir / "challenge1.json").write_text(
        json.dumps(payload, indent=2) + "\n", encoding="utf-8"
    )
    with open(out_dir / "decisions.jsonl", "w", encoding="utf-8") as fh:
        for r in results:
            for d in r["decisions"]:
                fh.write(json.dumps({
                    "sequence": r["sequence"],
                    "run_id": r["run_id"],
                    "scenario": r["scenario"],
                    "mode": r["mode"],
                    "keep_loop_closures": r["keep_loop_closures"],
                    "sigma_diagnostic": r["sigma_diagnostic"],
                    "seed": r["seed"],
                    "interval_multiplier": r["interval_multiplier"],
                    **d,
                }) + "\n")
    write_markdown(out_dir, sequence, results, calib, cons_cal, targets,
                   provenance, runtime, lineage)
    print_main_table(results, lineage)
    print(f"\ntotal runtime: {runtime:.2f} s for {len(results)} runs")
    print(f"wrote {out_dir}/challenge1.json, decisions.jsonl, "
          "challenge1.md")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
