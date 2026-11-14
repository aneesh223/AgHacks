#!/usr/bin/env python3
"""CitrusFarm sensitivity analysis for PocketNav.

The as-is eval (run.py --organizer-dir) shows baseline ATE RMSE near
17 m for both filter modes, because the filter's VIO noise model
(vio_step_sigma_m 0.01 m per step) is sized for visual odometry, while
the MEASURED Jackal wheel-odometry increments carry per-step errors
near 0.15 m (std) plus an 11 percent scale bias and large yaw drift
(see conversion_summary.json and DATASETS.md). With the noise model
that small, the filter's covariance stays tiny, the 1 Hz GPS gain
stays near 0.001, and the estimate follows dead-reckoned odometry.

This driver re-runs the same eval with vio_step_sigma_m sized to the
MEASURED odometry error, to answer: does the filter architecture work
when its noise model matches reality? It imports the pocketnav modules
without modifying them. Configs:
  as_is  vio_step_sigma_m 0.01 (module default; reproduces run.py)
  s05    vio_step_sigma_m 0.05
  s15    vio_step_sigma_m 0.15 (measured per-step error std)

Usage (from this directory):
  PYTHONPATH=<repo>/build/pocketnav/python python3 sensitivity.py

Writes sensitivity.json and sensitivity.md into
<repo>/build/pocketnav/python/results/citrusfarm/.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
BUILD = HERE.parent.parent
RESULTS = BUILD / "pocketnav" / "python" / "results" / "citrusfarm"

sys.path.insert(0, str(BUILD / "pocketnav" / "python"))

from pocketnav.evaluate import run_all, summarize  # noqa: E402
from pocketnav.fusion import FilterConfig  # noqa: E402
from pocketnav.organizer import load_organizer_csv  # noqa: E402

CONFIGS = {
    "as_is_0.01": FilterConfig(),
    "s05_0.05": FilterConfig(vio_step_sigma_m=0.05),
    "s15_0.15": FilterConfig(vio_step_sigma_m=0.15),
}


def main() -> None:
    streams, report = load_organizer_csv(
        HERE / "organizer_csv", sequence="citrusfarm_01"
    )
    print(f"loaded {report['n_vio_rows']} rows, "
          f"{report['duration_s']:.1f} s, sequence citrusfarm_01")
    RESULTS.mkdir(parents=True, exist_ok=True)

    all_rows: dict[str, list[dict]] = {}
    for name, cfg in CONFIGS.items():
        results = run_all([streams], filter_cfg=cfg)
        rows = summarize(results)
        all_rows[name] = rows
        print(f"\n== {name} (vio_step_sigma_m={cfg.vio_step_sigma_m}) ==")
        for r in rows:
            print(f"  {r['scenario']:<14} q={r['ate_rmse_quarantine_m']:7.3f} "
                  f"n={r['ate_rmse_naive_m']:7.3f} "
                  f"impr={r['ate_rmse_improvement_m']:6.3f}")

    (RESULTS / "sensitivity.json").write_text(
        json.dumps(all_rows, indent=2) + "\n", encoding="utf-8"
    )

    lines = [
        "# CitrusFarm sensitivity: vio_step_sigma_m",
        "",
        "COMPUTED on MEASURED CitrusFarm seq 01 ground truth and MEASURED "
        "wheel-odometry increments, with SYNTHETIC GPS noise, loop "
        "closures, and LiDAR confidence (see DATASETS.md). n = 12869 "
        "poses per run, 1286.7 s.",
        "",
        "The as-is column reproduces run.py with the module default "
        "vio_step_sigma_m of 0.01 m. The s05 and s15 columns resize the "
        "VIO step sigma to 0.05 m and 0.15 m, matching the MEASURED "
        "per-step odometry error (std about 0.15 m on x, 0.11 m on y).",
        "",
        "| scenario | as-is q | as-is n | s05 q | s05 n | s15 q | s15 n |",
        "|---|---|---|---|---|---|---|",
    ]
    scenarios = [r["scenario"] for r in all_rows["as_is_0.01"]]
    for scen in scenarios:
        cells = [scen]
        for name in CONFIGS:
            row = next(r for r in all_rows[name] if r["scenario"] == scen)
            cells.append(f"{row['ate_rmse_quarantine_m']:.3f}")
            cells.append(f"{row['ate_rmse_naive_m']:.3f}")
        lines.append("| " + " | ".join(cells) + " |")
    lines += [
        "",
        "q = quarantine (PocketNav), n = naive. All values ATE RMSE in "
        "metres. Improvement and RPE are in sensitivity.json and the "
        "as-is ate_table files.",
    ]
    (RESULTS / "sensitivity.md").write_text(
        "\n".join(lines) + "\n", encoding="utf-8"
    )
    print(f"\nwrote {RESULTS / 'sensitivity.json'} and sensitivity.md")


if __name__ == "__main__":
    main()
