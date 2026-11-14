"""Train the BiteCount wingbeat species classifier.

Reads precomputed log-mel windows from prepare_data.py output
(data/features/{train,val,test}/ + manifests), trains a small CNN over
multiple seeds, and writes honest aggregated metrics.

Best principles enforced here:
  - Grouped splits only (done in prepare_data.py, by source recording file).
    This script never re-splits rows.
  - No single-run numbers: every reported metric is mean +- std across
    --seeds independent training runs (default 3).
  - Precisions recorded: float32 throughout, stated in results.json.
  - Runtimes recorded per seed and in total.
  - Class weights (balanced) so the majority species cannot win by volume.

Usage:
  python train.py --data-dir data --out-dir out --epochs 25 --seeds 0 1 2
"""

import argparse
import json
import time
from pathlib import Path

import numpy as np
import torch
import torch.nn as nn
from torch.utils.data import Dataset, DataLoader
from sklearn.metrics import (
    accuracy_score, precision_recall_fscore_support, confusion_matrix,
)
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from features import SR, WIN_SEC, N_MELS, N_FFT, HOP, FMIN, FMAX


class MelDataset(Dataset):
    def __init__(self, feat_dir, manifest):
        self.items = []
        for row in manifest:
            self.items.append((feat_dir / row["clip_id"], int(row["label"])))

    def __len__(self):
        return len(self.items)

    def __getitem__(self, i):
        path, label = self.items[i]
        x = np.load(path).astype(np.float32)
        # Add the channel dim: (64, 126) -> (1, 64, 126). Without it the
        # DataLoader batch (32, 64, 126) is misread as unbatched (C=32).
        return torch.from_numpy(x).unsqueeze(0), label


class WingbeatCNN(nn.Module):
    """Small CNN: 3 conv blocks, global average pool, linear head.

    Input (1, 64, 63). About 24k parameters. Deliberately small: it must
    train on a shared CPU in minutes and run on a phone via Core ML later.
    Slim channels (16/32/64) because the signal is a quasi-stationary tone:
    the discriminative information is a handful of harmonic peaks, not
    texture, so wide channels buy nothing but compute.
    """

    def __init__(self, n_classes):
        super().__init__()
        self.net = nn.Sequential(
            nn.Conv2d(1, 16, 3, padding=1), nn.BatchNorm2d(16), nn.ReLU(),
            nn.MaxPool2d(2),
            nn.Conv2d(16, 32, 3, padding=1), nn.BatchNorm2d(32), nn.ReLU(),
            nn.MaxPool2d(2),
            nn.Conv2d(32, 64, 3, padding=1), nn.BatchNorm2d(64), nn.ReLU(),
            nn.MaxPool2d(2),
            nn.AdaptiveAvgPool2d((1, 1)),
        )
        self.head = nn.Linear(64, n_classes)

    def forward(self, x):
        x = self.net(x).flatten(1)
        return self.head(x)


def load_manifest(path):
    import csv
    with open(path) as f:
        return list(csv.DictReader(f))


def train_one_seed(seed, train_dl, val_dl, n_classes, class_weights, epochs,
                   patience, device):
    torch.manual_seed(seed)
    np.random.seed(seed)
    model = WingbeatCNN(n_classes).to(device)
    opt = torch.optim.AdamW(model.parameters(), lr=1e-3, weight_decay=1e-4)
    sched = torch.optim.lr_scheduler.CosineAnnealingLR(opt, T_max=epochs)
    crit = nn.CrossEntropyLoss(weight=class_weights.to(device))
    best_val, best_state, bad = -1.0, None, 0
    history = []
    t0 = time.time()
    for epoch in range(epochs):
        model.train()
        for x, y in train_dl:
            x, y = x.to(device), y.to(device)
            opt.zero_grad()
            loss = crit(model(x), y)
            loss.backward()
            opt.step()
        sched.step()
        val_acc = evaluate(model, val_dl, device)[0]
        history.append({"epoch": epoch + 1, "val_acc": round(val_acc, 4)})
        if val_acc > best_val:
            best_val = val_acc
            best_state = {k: v.cpu().clone() for k, v in model.state_dict().items()}
            bad = 0
        else:
            bad += 1
            if bad >= patience:
                break
    model.load_state_dict(best_state)
    return model, best_val, history, time.time() - t0


@torch.no_grad()
def evaluate(model, dl, device):
    model.eval()
    ys, ps = [], []
    for x, y in dl:
        logits = model(x.to(device))
        ys.extend(y.numpy())
        ps.extend(logits.argmax(1).cpu().numpy())
    ys, ps = np.array(ys), np.array(ps)
    return accuracy_score(ys, ps), ys, ps


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data-dir", default="data")
    ap.add_argument("--out-dir", default="out")
    ap.add_argument("--epochs", type=int, default=25)
    ap.add_argument("--patience", type=int, default=6)
    ap.add_argument("--batch-size", type=int, default=32)
    ap.add_argument("--seeds", type=int, nargs="+", default=[0, 1, 2])
    ap.add_argument("--threads", type=int, default=2,
                    help="Torch CPU threads. On a contended shared VM, 2 beats "
                    "4: extra threads thrash when only ~1 core is free.")
    ap.add_argument("--max-train-per-class", type=int, default=0,
                    help="If >0, subsample the training manifest to at most "
                    "this many windows per class (stratified, seed 123). "
                    "Val/test are never subsampled. Recorded in results.json.")
    args = ap.parse_args()

    data_dir = Path(args.data_dir)
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    device = torch.device("cpu")
    torch.set_num_threads(args.threads)
    torch.set_num_interop_threads(1)

    with open(data_dir / "classes.json") as f:
        classes = json.load(f)
    n_classes = len(classes)

    train_man = load_manifest(data_dir / "train_manifest.csv")
    val_man = load_manifest(data_dir / "val_manifest.csv")
    test_man = load_manifest(data_dir / "test_manifest.csv")
    feat_dir = data_dir / "features"

    n_train_before = len(train_man)
    if args.max_train_per_class > 0:
        rng = np.random.RandomState(123)
        by_label = {}
        for r in train_man:
            by_label.setdefault(int(r["label"]), []).append(r)
        kept = []
        for lab, rows_ in by_label.items():
            idx = rng.permutation(len(rows_))[: args.max_train_per_class]
            kept.extend(rows_[i] for i in idx)
        train_man = kept
        print(f"train subsampled: {n_train_before} -> {len(train_man)} windows "
              f"(cap {args.max_train_per_class} per class)")

    train_ds = MelDataset(feat_dir, train_man)
    val_ds = MelDataset(feat_dir, val_man)
    test_ds = MelDataset(feat_dir, test_man)
    train_dl = DataLoader(train_ds, batch_size=args.batch_size, shuffle=True,
                          num_workers=0)
    val_dl = DataLoader(val_ds, batch_size=64, num_workers=0)
    test_dl = DataLoader(test_ds, batch_size=64, num_workers=0)

    counts = np.bincount([int(r["label"]) for r in train_man],
                         minlength=n_classes).astype(np.float64)
    class_weights = torch.tensor(len(train_man) / (n_classes * counts),
                                 dtype=torch.float32)
    print(f"train windows={len(train_ds)} val={len(val_ds)} test={len(test_ds)}")
    print(f"train class counts={counts.tolist()}")
    print(f"class weights={class_weights.numpy().round(3).tolist()}")

    per_seed = []
    best_overall = None
    t_all = time.time()
    for seed in args.seeds:
        model, best_val, history, runtime = train_one_seed(
            seed, train_dl, val_dl, n_classes, class_weights,
            args.epochs, args.patience, device)
        test_acc, ys, ps = evaluate(model, test_dl, device)
        prec, rec, f1, sup = precision_recall_fscore_support(
            ys, ps, labels=list(range(n_classes)), zero_division=0)
        seed_result = {
            "seed": seed, "val_acc_best": round(best_val, 4),
            "test_acc": round(test_acc, 4),
            "per_class_f1": [round(v, 4) for v in f1],
            "per_class_precision": [round(v, 4) for v in prec],
            "per_class_recall": [round(v, 4) for v in rec],
            "runtime_sec": round(runtime, 1),
            "history": history,
        }
        per_seed.append(seed_result)
        # Per-seed checkpoint: a VM reboot mid-run must cost at most one
        # seed, never the whole run. The final aggregation can be rebuilt
        # from these files plus a re-evaluation of the best checkpoint.
        torch.save({
            "state_dict": model.state_dict(),
            "classes": classes,
            "n_classes": n_classes,
            "arch": "WingbeatCNN-3block-GAP-slim-16-32-64",
            "feature_params": {
                "sr": SR, "win_sec": WIN_SEC, "n_mels": N_MELS,
                "n_fft": N_FFT, "hop": HOP, "fmin": FMIN, "fmax": FMAX,
                "dtype": "float32",
            },
        }, out_dir / f"seed_{seed}.pt")
        with open(out_dir / f"seed_{seed}.json", "w") as f:
            json.dump(seed_result, f, indent=2)
        print(f"seed {seed}: val_acc={best_val:.4f} test_acc={test_acc:.4f} "
              f"runtime={runtime:.0f}s (checkpoint saved)")
        # model.pt is chosen on validation accuracy only; ties go to the
        # lowest seed id. Test accuracy is reported, never used to choose.
        key = (best_val, -seed)
        if best_overall is None or key > best_overall[0]:
            best_overall = (key, seed, best_val, model, ys, ps)

    _, sel_seed, sel_val, best_model, ys, ps = best_overall
    selection = {
        "criterion": "val_acc_best", "tie_break": "lowest seed id",
        "seed": sel_seed, "val_acc_best": round(sel_val, 4),
        "test_used_for_selection": False,
    }
    cm = confusion_matrix(ys, ps, labels=list(range(n_classes)))
    prec, rec, f1, sup = precision_recall_fscore_support(
        ys, ps, labels=list(range(n_classes)), zero_division=0)

    accs = np.array([s["test_acc"] for s in per_seed])
    f1s = np.array([s["per_class_f1"] for s in per_seed])
    macro_f1s = f1s.mean(axis=1)

    torch.save({
        "state_dict": best_model.state_dict(),
        "classes": classes,
        "n_classes": n_classes,
        "arch": "WingbeatCNN-3block-GAP-slim-16-32-64",
        "feature_params": {
            "sr": SR, "win_sec": WIN_SEC, "n_mels": N_MELS,
            "n_fft": N_FFT, "hop": HOP, "fmin": FMIN, "fmax": FMAX,
            "dtype": "float32",
        },
        "selection": selection,
    }, out_dir / "model.pt")
    with open(out_dir / "classes.json", "w") as f:
        json.dump(classes, f, indent=2)

    results = {
        "label": "COMPUTED: model trained and evaluated on HumBugDB ComParE 2022 dev partition, grouped split by source recording file. Not a field trial.",
        "n_windows": {"train": len(train_ds), "val": len(val_ds),
                      "test": len(test_ds)},
        "n_test_files": len(set(r["file"] for r in test_man)),
        "test_support_per_class": {classes[i]: int(sup[i])
                                   for i in range(n_classes)},
        "test_accuracy_mean": round(float(accs.mean()), 4),
        "test_accuracy_std": round(float(accs.std()), 4),
        "test_accuracy_per_seed": [round(float(a), 4) for a in accs],
        "macro_f1_mean": round(float(macro_f1s.mean()), 4),
        "macro_f1_std": round(float(macro_f1s.std()), 4),
        "macro_f1_per_seed": [round(float(v), 4) for v in macro_f1s],
        "per_class": {
            classes[i]: {
                "precision_selected_seed": round(float(prec[i]), 4),
                "recall_selected_seed": round(float(rec[i]), 4),
                "f1_mean_across_seeds": round(float(f1s[:, i].mean()), 4),
                "f1_std_across_seeds": round(float(f1s[:, i].std()), 4),
            } for i in range(n_classes)
        },
        "confusion_matrix_selected_seed": {
            "rows_true": classes, "cols_pred": classes,
            "matrix": cm.tolist(),
        },
        "model_pt_selection": selection,
        "per_seed": per_seed,
        "hyperparameters": {
            "epochs_max": args.epochs, "patience": args.patience,
            "batch_size": args.batch_size, "optimizer": "AdamW lr=1e-3 wd=1e-4",
            "scheduler": "cosine", "loss": "CrossEntropyLoss balanced class weights",
            "precision": "float32",
            "max_train_per_class": args.max_train_per_class,
            "n_train_windows_before_subsample": n_train_before,
            "torch_threads": args.threads,
        },
        "total_runtime_sec": round(time.time() - t_all, 1),
        "device": "CPU, 4 threads",
    }
    with open(out_dir / "results.json", "w") as f:
        json.dump(results, f, indent=2)

    print(f"\nTest accuracy: {accs.mean():.4f} +- {accs.std():.4f} "
          f"across {len(accs)} seeds (n_test={len(test_ds)} windows, "
          f"{len(set(r['file'] for r in test_man))} files)")
    print(f"Macro F1: {macro_f1s.mean():.4f} +- {macro_f1s.std():.4f}")
    for i, c in enumerate(classes):
        print(f"  {c}: F1 {f1s[:, i].mean():.3f} +- {f1s[:, i].std():.3f} "
              f"(support {int(sup[i])})")


if __name__ == "__main__":
    main()
