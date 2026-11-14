"""Inference for the BiteCount wingbeat species classifier.

Takes a wav file (any sample rate; phone recordings arrive at 48 kHz and are
downsampled to 8 kHz), splits it into 2.0 s windows, runs the CNN on each,
and aggregates by mean probability.

Output: predicted species, confidence (mean probability of the top class),
the full per-class probability vector, and per-window predictions.

Usage:
  python infer.py --model out/model.pt --wav clip.wav
  python infer.py --model out/model.pt --wav clip.wav --json
  python infer.py --model out/model.pt --dir demo_clips/

Honest limits (also in README.md):
  - The model identifies mosquito species from wingbeat tone only. It does
    NOT identify species from feeding or chewing sounds.
  - It was trained on HumBugDB recordings, mostly lab and semi-field audio.
    A phone recording played through a speaker is a different acoustic path;
    expect some accuracy drop versus the held-out test numbers.
  - Confidence is a softmax probability, not a calibrated probability.
    Treat low-confidence outputs (under 0.5) as "uncertain, re-record".
"""

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import torch

sys.path.insert(0, str(Path(__file__).parent))
from features import load_wav_mono, windows_from_audio, mel_batch, SR, WIN_SEC
from train import WingbeatCNN


def load_model(model_path, device="cpu"):
    ckpt = torch.load(model_path, map_location=device, weights_only=False)
    model = WingbeatCNN(ckpt["n_classes"])
    model.load_state_dict(ckpt["state_dict"])
    model.eval()
    return model, ckpt["classes"]


def load_ensemble(model_dir, device="cpu"):
    """Load the 3 seed checkpoints as an ensemble (mean softmax)."""
    models = []
    classes = None
    for seed in (0, 1, 2):
        m, classes = load_model(Path(model_dir) / f"seed_{seed}.pt", device)
        models.append(m)
    return models, classes


@torch.no_grad()
def predict_wav(model, classes, wav_path, hop_sec=1.0):
    y = load_wav_mono(wav_path, sr=SR)
    windows = windows_from_audio(y, hop_sec=hop_sec)
    if not windows:
        return None
    feats = mel_batch(windows)
    x = torch.from_numpy(feats)
    if isinstance(model, (list, tuple)):
        probs = torch.zeros(x.size(0), len(classes))
        for m in model:
            probs += torch.softmax(m(x), dim=1)
        probs /= len(model)
        probs = probs.numpy()
    else:
        logits = model(x)
        probs = torch.softmax(logits, dim=1).numpy()
    mean_prob = probs.mean(axis=0)
    top = int(mean_prob.argmax())
    return {
        "file": str(wav_path),
        "duration_sec": round(len(y) / SR, 2),
        "n_windows": len(windows),
        "prediction": classes[top],
        "confidence": round(float(mean_prob[top]), 4),
        "probabilities": {classes[i]: round(float(mean_prob[i]), 4)
                          for i in range(len(classes))},
        "per_window": [
            {"window": w, "prediction": classes[int(probs[w].argmax())],
             "confidence": round(float(probs[w].max()), 4)}
            for w in range(len(windows))
        ],
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="out/model.pt")
    ap.add_argument("--ensemble", default=None,
                    help="Directory with seed_0.pt, seed_1.pt, seed_2.pt. "
                    "If given, averages the 3 models (recommended: the "
                    "ensemble beats any single seed on the test set).")
    ap.add_argument("--wav", default=None)
    ap.add_argument("--dir", default=None)
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    if args.ensemble:
        model, classes = load_ensemble(args.ensemble)
        print(f"ensemble of {len(model)} seed models from {args.ensemble}",
              file=sys.stderr)
    else:
        model, classes = load_model(args.model)
    paths = []
    if args.wav:
        paths.append(Path(args.wav))
    if args.dir:
        paths.extend(sorted(Path(args.dir).glob("*.wav")))
    if not paths:
        print("Give --wav or --dir.")
        sys.exit(1)

    results = []
    for p in paths:
        r = predict_wav(model, classes, p)
        if r is None:
            print(f"{p}: no audio windows (file empty or unreadable)")
            continue
        results.append(r)
        if not args.json:
            print(f"{p.name}: {r['prediction']} "
                  f"(confidence {r['confidence']:.2f}, "
                  f"{r['n_windows']} windows, {r['duration_sec']}s)")
            top3 = sorted(r["probabilities"].items(), key=lambda kv: -kv[1])[:3]
            print("   top 3: " + ", ".join(f"{k} {v:.2f}" for k, v in top3))
    if args.json:
        print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
