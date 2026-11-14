"""Regression: train.py must pick the exported model.pt seed by validation
accuracy, never by test accuracy.

Drives the real train.main() on a tiny fake data dir. train_one_seed and
evaluate are patched so no training or feature loading happens: each fake
model carries its seed in head.bias, and the patched evaluate returns a
fixed test accuracy per seed. Validation and test ranks are built opposite
to each other, so a test-based choice and a val-based choice disagree.

torch.set_num_threads and set_num_interop_threads are patched too, because
the interop setting can only be applied once per process.

Run: (cd python/wingbeat && ../../.venv/bin/python test_train_selection.py)
"""

import csv
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np
import torch

sys.path.insert(0, str(Path(__file__).parent))
import train  # noqa: E402

CLASSES = ["a", "b"]


def make_data_dir(root):
    root = Path(root)
    (root / "features").mkdir()
    with open(root / "classes.json", "w") as f:
        json.dump(CLASSES, f)
    for split in ("train", "val", "test"):
        with open(root / f"{split}_manifest.csv", "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=["clip_id", "label", "file"])
            w.writeheader()
            w.writerow({"clip_id": f"{split}0.npy", "label": 0, "file": f"{split}_f0"})
            w.writerow({"clip_id": f"{split}1.npy", "label": 1, "file": f"{split}_f1"})
    return root


def run_main(seeds, val_by_seed, test_by_seed):
    """Run train.main() with patched training. Returns (exported seed, results)."""
    def fake_train(seed, *args, **kwargs):
        model = train.WingbeatCNN(len(CLASSES))
        with torch.no_grad():
            model.head.bias.fill_(float(seed))
        return model, val_by_seed[seed], [], 0.0

    def fake_eval(model, dl, device):
        seed = int(round(float(model.head.bias[0])))
        ys = np.array([0, 1])
        return test_by_seed[seed], ys, ys.copy()

    with tempfile.TemporaryDirectory() as data, tempfile.TemporaryDirectory() as out:
        make_data_dir(data)
        argv = ["train.py", "--data-dir", data, "--out-dir", out,
                "--seeds", *[str(s) for s in seeds]]
        with mock.patch.object(train, "train_one_seed", fake_train), \
                mock.patch.object(train, "evaluate", fake_eval), \
                mock.patch.object(sys, "argv", argv), \
                mock.patch.object(train.torch, "set_num_threads"), \
                mock.patch.object(train.torch, "set_num_interop_threads"), \
                mock.patch("builtins.print"):
            train.main()
        ckpt = torch.load(Path(out) / "model.pt", weights_only=False)
        exported = int(round(float(ckpt["state_dict"]["head.bias"][0])))
        with open(Path(out) / "results.json") as f:
            results = json.load(f)
        return exported, ckpt, results


class ExportSelection(unittest.TestCase):
    def test_best_val_wins_over_best_test(self):
        # val ranks 1 > 2 > 0, test ranks 0 > 2 > 1 (opposite).
        exported, ckpt, results = run_main(
            [0, 1, 2],
            val_by_seed={0: 0.60, 1: 0.70, 2: 0.65},
            test_by_seed={0: 0.90, 1: 0.50, 2: 0.80})
        self.assertEqual(exported, 1)
        sel = results["model_pt_selection"]
        self.assertEqual(sel["criterion"], "val_acc_best")
        self.assertEqual(sel["seed"], 1)
        self.assertFalse(sel["test_used_for_selection"])
        self.assertEqual(ckpt["selection"], sel)
        # Test numbers stay reported, as evaluations, for every seed.
        self.assertEqual(results["test_accuracy_per_seed"], [0.9, 0.5, 0.8])

    def test_val_tie_breaks_to_lowest_seed_not_test(self):
        # Seeds 2 and 1 tie on val; seed 2 is listed first and has the
        # higher test accuracy. Lowest seed id (1) must win.
        exported, _, results = run_main(
            [2, 1, 0],
            val_by_seed={0: 0.50, 1: 0.70, 2: 0.70},
            test_by_seed={0: 0.99, 1: 0.40, 2: 0.95})
        self.assertEqual(exported, 1)
        self.assertEqual(results["model_pt_selection"]["seed"], 1)

    def test_all_val_tied_is_order_independent(self):
        val = {0: 0.6, 1: 0.6, 2: 0.6}
        test = {0: 0.1, 1: 0.2, 2: 0.9}
        for seeds in ([0, 1, 2], [2, 1, 0], [1, 2, 0]):
            exported, _, _ = run_main(seeds, val, test)
            self.assertEqual(exported, 0, seeds)


if __name__ == "__main__":
    unittest.main(verbosity=2)
