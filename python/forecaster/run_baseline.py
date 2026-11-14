"""One-command baseline run for the BiteCount greenhouse forecaster.

Usage (from the forecaster directory):
    python3 run_baseline.py

Steps:
  1. Load the AGC2 public data into the canonical weekly panel.
  2. Run leave-one-team-out CV for both models and both baselines.
  3. Fit final models on all data and save them to models/.
  4. Run the SYNTHETIC pest scenario and write the example cards.
  5. Write results/baseline_metrics.json and baseline_metrics.md.

No em dashes anywhere in this repo. See README.md for the label legend.
"""

import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from src.loader import load_agc2_weekly
from src.train import leave_one_team_out, train_final_models, write_metrics_markdown
from src.pest_scenario import run_pest_scenario


def main():
    base = Path(__file__).resolve().parent
    data_root = base / "data" / "agc2"
    results_dir = base / "results"
    models_dir = base / "models"
    results_dir.mkdir(parents=True, exist_ok=True)
    models_dir.mkdir(parents=True, exist_ok=True)

    t0 = time.time()
    print("Loading AGC2 public data...")
    panel, report = load_agc2_weekly(data_root)
    print("Panel: %d rows, %d columns. Dropped %d bad rows."
          % (len(panel), len(panel.columns), report["total_dropped"]))
    for d in report["dropped_rows"]:
        print("  dropped:", d)
    panel.to_csv(results_dir / "weekly_panel.csv", index=False)

    print("Running leave-one-team-out CV (6 folds)...")
    results = leave_one_team_out(panel)
    results["load_report"] = report
    results["total_runtime_seconds"] = round(time.time() - t0, 1)
    with open(results_dir / "baseline_metrics.json", "w") as f:
        json.dump(results, f, indent=2, default=str)
    write_metrics_markdown(results, results_dir / "baseline_metrics.md")
    print("Pooled out-of-fold metrics:")
    for name, m in results["pooled"].items():
        print("  %-22s n=%d MAE=%.4f RMSE=%.4f R2=%.4f"
              % (name, m["n"], m["mae"], m["rmse"], m["r2"]))

    print("Fitting final models on all data...")
    paths = train_final_models(panel, models_dir)
    print("Saved:", paths)

    print("Running SYNTHETIC pest scenario...")
    cards = run_pest_scenario(panel, paths["gbm"],
                              results_dir / "baseline_metrics.json",
                              results_dir)
    for c in cards:
        print("  %s -> %s (pressure %.2f, net benefit mid %.2f euro)"
              % (c["zone"], c["action"], c["pest_pressure_index"],
                 c["net_benefit_mid_scenario_eur"]))
    print("Done in %.1f s. Results in %s" % (time.time() - t0, results_dir))


if __name__ == "__main__":
    main()
