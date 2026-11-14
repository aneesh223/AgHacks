"""Evaluate the 3-seed ensemble (mean softmax) on the held-out test set.

The three seed checkpoints already exist from training, so the ensemble
costs no extra training. Averaging softmax probabilities across seeds is
the standard way to convert multi-seed runs into a better single predictor,
and it directly addresses the per-epoch val instability seen in training.

Usage:
  python eval_ensemble.py --data-dir data --out-dir out
Writes out/ensemble_results.json and prints accuracy plus per-class F1.
"""

import argparse
import csv
import json
from pathlib import Path

import numpy as np
import torch
from torch.utils.data import DataLoader

import sys
sys.path.insert(0, str(Path(__file__).parent))
from train import MelDataset, WingbeatCNN
from sklearn.metrics import (
    accuracy_score, precision_recall_fscore_support, confusion_matrix,
)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data-dir", default="data")
    ap.add_argument("--out-dir", default="out")
    args = ap.parse_args()
    data_dir = Path(args.data_dir)
    out_dir = Path(args.out_dir)
    torch.set_num_threads(2)

    with open(data_dir / "classes.json") as f:
        classes = json.load(f)
    n_classes = len(classes)
    with open(data_dir / "test_manifest.csv") as f:
        test_man = list(csv.DictReader(f))
    test_dl = DataLoader(MelDataset(data_dir / "features", test_man),
                         batch_size=64, num_workers=0)

    models = []
    for seed in (0, 1, 2):
        ckpt = torch.load(out_dir / f"seed_{seed}.pt", map_location="cpu",
                          weights_only=False)
        m = WingbeatCNN(ckpt["n_classes"])
        m.load_state_dict(ckpt["state_dict"])
        m.eval()
        models.append(m)
    print(f"loaded {len(models)} seed checkpoints")

    ys, all_probs = [], []
    with torch.no_grad():
        for x, y in test_dl:
            probs = torch.zeros(x.size(0), n_classes)
            for m in models:
                probs += torch.softmax(m(x), dim=1)
            probs /= len(models)
            ys.extend(y.numpy())
            all_probs.append(probs.numpy())
    ys = np.array(ys)
    probs = np.concatenate(all_probs)
    ps = probs.argmax(1)
    acc = accuracy_score(ys, ps)
    prec, rec, f1, sup = precision_recall_fscore_support(
        ys, ps, labels=list(range(n_classes)), zero_division=0)
    cm = confusion_matrix(ys, ps, labels=list(range(n_classes)))

    print(f"Ensemble test accuracy: {acc:.4f} (n={len(ys)} windows, "
          f"{len(set(r['file'] for r in test_man))} files)")
    print(f"Ensemble macro F1: {f1.mean():.4f}")
    for i, c in enumerate(classes):
        print(f"  {c}: P {prec[i]:.3f} R {rec[i]:.3f} F1 {f1[i]:.3f} "
              f"(support {int(sup[i])})")

    results = {
        "label": "COMPUTED: 3-seed ensemble (mean softmax) on the held-out "
                 "test set, grouped split by original recording.",
        "test_accuracy": round(float(acc), 4),
        "macro_f1": round(float(f1.mean()), 4),
        "n_test_windows": len(ys),
        "n_test_files": len(set(r["file"] for r in test_man)),
        "per_class": {
            classes[i]: {
                "precision": round(float(prec[i]), 4),
                "recall": round(float(rec[i]), 4),
                "f1": round(float(f1[i]), 4),
                "support": int(sup[i]),
            } for i in range(n_classes)
        },
        "confusion_matrix": {
            "rows_true": classes, "cols_pred": classes,
            "matrix": cm.tolist(),
        },
    }
    with open(out_dir / "ensemble_results.json", "w") as f:
        json.dump(results, f, indent=2)
    print("wrote out/ensemble_results.json")


if __name__ == "__main__":
    main()
