#!/usr/bin/env python3
"""Rerun replay of the pocketnav pipeline on held-out CitrusFarm sequence 03,
scenario GPS denial 60 s (500 to 560 s).

Everything shown is produced by the repository's own pipeline
(python/pocketnav) from the organizer-format CSVs of sequence 03. Nothing is
synthesized, smoothed or invented here. The setup repeats run_challenge1.py:
propagation sigma and consistency threshold from the calibration segment
[0, 200 s), loop closures dropped, injection seed scenario_seed(scenario),
default gate, DESIGN interval multiplier.

Usage (from the repository root):
  python3 tools/rerun_replay.py --organizer-dir datasets/citrusfarm/organizer_csv_03
  python3 tools/rerun_replay.py --organizer-dir <dir> --save replay.rrd   (no viewer)
  python3 tools/rerun_replay.py --organizer-dir <dir> --check-only        (numbers only)

The organizer directory is not in git. Build it with the repository's
converter from the downloaded sequence:
  python3 datasets/citrusfarm/convert_citrusfarm.py \
    --gt data/citrusfarm/03_13B_Jackal/gt.csv \
    --odom data/citrusfarm/03_13B_Jackal/odom_2023-07-16-19-17-20.bag \
    --out datasets/citrusfarm/organizer_csv_03 --sequence citrusfarm_03_13B_Jackal

Labels: ground truth and wheel odometry MEASURED, GPS noise SYNTHETIC, the
GPS denial SYNTHETIC injection, metrics COMPUTED. The uncertainty drawn
around our estimate is the 95 percent radial bound the gate reads (the
filter's sigma is one number per step, so it is a circle).
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "python" / "pocketnav"))

from pocketnav.challenge1 import (  # noqa: E402
    CALIB_END_S,
    HORIZ_AXES,
    MODES,
    calibrate_sigma,
    drop_loop_closures,
    run_trace,
    sample_targets,
    scenario_seed,
    validate_schedule,
)
from pocketnav.consistency import ConsistencyConfig, calibrate_consistency  # noqa: E402
from pocketnav.degradation import inject_degradation  # noqa: E402
from pocketnav.faults import CHALLENGE1_SCENARIOS  # noqa: E402
from pocketnav.fusion import FilterConfig  # noqa: E402
from pocketnav.gate import INTERVAL_MULTIPLIER, GateConfig, apply_gate  # noqa: E402
from pocketnav.metrics import ate_metrics  # noqa: E402
from pocketnav.organizer import load_organizer_csv  # noqa: E402

SCENARIO = "gps_outage_60s"
SEQUENCE = "citrusfarm_03"
SUMMARY = ROOT / "python" / "pocketnav" / "results" / "integrity_followup_summary.json"
NOTE = (
    "REPLAY of recorded CitrusFarm sequence 03. GPS faults injected in software. "
    "Not live robot footage."
)
NAMES = {"quarantine": "ours", "naive": "naive fusion", "odometry": "wheel odometry only"}
KEYS = {"quarantine": "ours", "naive": "naive_fusion", "odometry": "wheel_odometry_only"}
COLORS = {
    "quarantine": (120, 220, 90),
    "naive": (245, 160, 60),
    "odometry": (110, 150, 255),
}
GT_COLOR = (235, 235, 235)
GPS_COLOR = (255, 230, 120)
DECISION_COLORS = {
    "TREAT": (80, 220, 110),
    "HOLD": (245, 190, 70),
    "STOP": (240, 90, 80),
    "pending": (150, 150, 150),
}


def compute(organizer_dir: Path) -> dict:
    """Run the three modes of the scenario exactly as run_scenario does and
    keep the traces, which run_scenario does not return."""
    streams, _report = load_organizer_csv(organizer_dir, SEQUENCE)
    gate_cfg = GateConfig()
    validate_schedule(streams, [SCENARIO], gate_cfg)
    calib = calibrate_sigma(streams)
    filter_cfg = FilterConfig(vio_step_sigma_m=calib["recommended_sigma_m"])
    cons_cal = calibrate_consistency(
        streams, ConsistencyConfig(horiz_axes=HORIZ_AXES), calib_end_s=CALIB_END_S
    )
    cons_cfg = ConsistencyConfig(horiz_axes=HORIZ_AXES, threshold_m=cons_cal["threshold_m"])
    targets = sample_targets(streams)
    scenario = CHALLENGE1_SCENARIOS[SCENARIO]
    target_pairs = [(t.target_id, t.t_s) for t in targets]

    out = {
        "targets": targets,
        "windows": [(w.start_s, w.end_s, w.kind) for w in scenario.windows],
        "traces": {},
        "decisions": {},
        "ate": {},
        "n_treat": {},
        "injected": None,
    }
    for mode in MODES:
        rng = np.random.default_rng(scenario_seed(SCENARIO))
        injected, _log = inject_degradation(drop_loop_closures(streams), scenario, rng)
        trace = run_trace(
            injected, mode, filter_cfg,
            interval_multiplier=INTERVAL_MULTIPLIER, consistency_cfg=cons_cfg,
        )
        decisions = apply_gate(
            list(trace.times), list(trace.err95), list(trace.true_err),
            [len(q) for q in trace.quarantined], [set(q) for q in trace.quarantined],
            target_pairs, gate_cfg,
        )
        ate = ate_metrics(trace.est, injected.gt_positions)
        out["traces"][mode] = trace
        out["decisions"][mode] = decisions
        out["ate"][mode] = float(ate["ate_rmse_m"])
        out["n_treat"][mode] = sum(1 for d in decisions if d.decision == "TREAT")
        if out["injected"] is None:
            out["injected"] = injected
    out["times"] = np.asarray(out["injected"].times, dtype=float)
    out["gt"] = np.asarray(out["injected"].gt_positions, dtype=float)
    return out


def check(result: dict) -> bool:
    """Compare against the frozen summary. Report only; never adjust."""
    summary = json.loads(SUMMARY.read_text())
    rows = [
        r for r in summary["updated_matrices"]["heldout03"]["rows"] if r["scenario"] == SCENARIO
    ]
    ok = True
    print("Sanity check against integrity_followup_summary.json, scenario " + SCENARIO)
    for mode in MODES:
        ref = next(r for r in rows if r["mode"] == mode)
        got = result["ate"][mode]
        want = float(ref["ate_rmse_m"])
        same = abs(got - want) < 5e-4
        treat_same = result["n_treat"][mode] == ref["scores"]["n_treat"]
        ok = ok and same and treat_same
        print(
            f"  {NAMES[mode]:<22} ATE RMSE {got:9.3f} m  (summary {want:9.3f} m)  "
            f"{'MATCH' if same else 'MISMATCH'}   TREAT {result['n_treat'][mode]} of "
            f"{len(result['targets'])} (summary {ref['scores']['n_treat']})  "
            f"{'MATCH' if treat_same else 'MISMATCH'}"
        )
    print("  result: " + ("all values match" if ok else "MISMATCH, nothing was adjusted"))
    return ok


def circle(center_xy: np.ndarray, radius: float, n: int = 48) -> np.ndarray:
    ang = np.linspace(0.0, 2.0 * math.pi, n + 1)
    pts = np.zeros((n + 1, 3))
    pts[:, 0] = center_xy[0] + radius * np.cos(ang)
    pts[:, 1] = center_xy[1] + radius * np.sin(ang)
    return pts


def flat(points: np.ndarray) -> np.ndarray:
    """Horizontal plane only: keep the two horizontal axes, height zero."""
    p = np.zeros((len(points), 3))
    p[:, 0] = points[:, HORIZ_AXES[0]]
    p[:, 1] = points[:, HORIZ_AXES[1]]
    return p


def log_rerun(result: dict, spawn: bool, save: str | None, step: int, gps_hold_s: float) -> None:
    import rerun as rr
    import rerun.blueprint as rrb

    rr.init("aghacks_replay", spawn=spawn)
    if save:
        rr.save(save)

    rr.send_blueprint(
        rrb.Blueprint(
            rrb.Horizontal(
                rrb.Spatial3DView(origin="world", name="CitrusFarm sequence 03, top view"),
                rrb.Vertical(
                    rrb.TimeSeriesView(origin="error", name="Position error against RTK (m)"),
                    rrb.TextDocumentView(origin="note", name="What this is"),
                    row_shares=[3, 1],
                ),
                column_shares=[3, 2],
            ),
            collapse_panels=True,
        )
    )

    times = result["times"]
    gt = flat(result["gt"])
    inj = result["injected"]
    gps_t = np.asarray(inj.gps_times, dtype=float)
    gps_p = flat(np.asarray(inj.gps_positions, dtype=float))
    est = {m: flat(result["traces"][m].est) for m in MODES}
    err = {m: np.asarray(result["traces"][m].true_err, dtype=float) for m in MODES}
    err95 = np.asarray(result["traces"]["quarantine"].err95, dtype=float)

    rr.log("note", rr.TextDocument(NOTE), static=True)
    rr.log("world/ground_truth_rtk", rr.LineStrips3D([gt], colors=[GT_COLOR], radii=0.12), static=True)
    for m in MODES:
        rr.log(f"error/{KEYS[m]}", rr.SeriesLines(colors=[COLORS[m]], names=[NAMES[m]]), static=True)

    targets = result["targets"]
    t_pos = flat(np.array([t.position for t in targets]))
    decided: dict[str, str] = {}
    final = sorted(result["decisions"]["quarantine"], key=lambda d: d.decision_t_s)
    d_idx = 0

    def log_targets() -> None:
        labels, colors = [], []
        for t in targets:
            dec = decided.get(t.target_id, "pending")
            labels.append(f"{t.target_id} {dec}" if dec != "pending" else t.target_id)
            colors.append(DECISION_COLORS.get(dec, DECISION_COLORS["pending"]))
        rr.log("world/targets", rr.Points3D(t_pos, colors=colors, radii=0.9, labels=labels))

    for i in range(0, len(times), step):
        t = float(times[i])
        rr.set_time("t", duration=t)
        while d_idx < len(final) and final[d_idx].decision_t_s <= t:
            decided[final[d_idx].target_id] = final[d_idx].decision
            d_idx += 1
        if i == 0 or (d_idx and final[d_idx - 1].decision_t_s > t - step * 0.1 - 1e-9):
            log_targets()
        for m in MODES:
            rr.log(f"world/path/{KEYS[m]}", rr.LineStrips3D([est[m][: i + 1 : step]], colors=[COLORS[m]], radii=0.18))
            rr.log(f"world/now/{KEYS[m]}", rr.Points3D([est[m][i]], colors=[COLORS[m]], radii=0.8))
            rr.log(f"error/{KEYS[m]}", rr.Scalars(float(err[m][i])))
        rr.log("world/now/ground_truth", rr.Points3D([gt[i]], colors=[GT_COLOR], radii=0.6))
        rr.log(
            "world/ours_95_percent_bound",
            rr.LineStrips3D([circle(est["quarantine"][i][:2], float(err95[i]))], colors=[COLORS["quarantine"]], radii=0.08),
        )
        recent = (gps_t <= t) & (gps_t > t - gps_hold_s)
        rr.log("world/gps_fixes", rr.Points3D(gps_p[recent], colors=[GPS_COLOR], radii=0.35))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--organizer-dir", default=str(ROOT / "datasets" / "citrusfarm" / "organizer_csv_03"))
    ap.add_argument("--save", default=None, help="write an .rrd file here instead of opening the viewer")
    ap.add_argument("--check-only", action="store_true", help="run the pipeline and the sanity check, no rerun")
    ap.add_argument("--step", type=int, default=5, help="log every Nth 10 Hz step (default 5, so 2 Hz)")
    ap.add_argument("--gps-hold-s", type=float, default=10.0, help="how long a GPS fix stays on screen")
    args = ap.parse_args(argv)

    organizer_dir = Path(args.organizer_dir)
    if not (organizer_dir / "ground_truth.csv").exists():
        print(
            f"missing {organizer_dir}/ground_truth.csv. Sequence 03 has not been converted on this "
            "machine; see the converter command at the top of this file.",
            file=sys.stderr,
        )
        return 2
    result = compute(organizer_dir)
    ok = check(result)
    if args.check_only:
        return 0 if ok else 1
    log_rerun(result, spawn=args.save is None, save=args.save, step=args.step, gps_hold_s=args.gps_hold_s)
    print("timeline 't' is in seconds. GPS denial window: 500 to 560 s.")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
