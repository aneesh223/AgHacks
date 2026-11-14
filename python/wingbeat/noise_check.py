#!/usr/bin/env python3
"""Non-biological control probe for the wingbeat ensemble. BENCHMARK ONLY.

What it measures: how the installed 6-class MOSQUITO ensemble behaves
on SYNTHETIC non-biological controls (silence, white and pink-ish
noise, 60 Hz mains hum, pure tones, a clipped tone, a very quiet
tone, NaN, empty) and on a synthetic harmonic tone mixed with noise.
It reports top confidence and how often the sidecar's 0.50 rule
would name a mosquito species for a signal that contains no insect.
That is a false biological label rate on controls. It is NOT species
accuracy, NOT robustness on real field audio, and the "mixed" tone
is a 480 Hz harmonic series, not a mosquito recording.

It runs the production path: each control is written to a float WAV
at 44.1 kHz (the sidecar warmup rate) and passed to infer.predict_wav,
which resamples to 8 kHz, windows, and averages the 3-seed softmax.

input_check and bandpass are benchmark helpers. Neither is wired into
infer.py or sidecar.py; the raw signal is always kept and scored
separately from the filtered copy. Adding either to production needs
a re-evaluation on the grouped held-out set, which is BLOCKED until
python/wingbeat/data exists.

Usage (from python/wingbeat):
  ../../.venv/bin/python noise_check.py probe --ensemble out --seeds 0 1 2 \
      --json-out /tmp/noise_probe.json
  ../../.venv/bin/python noise_check.py splits --data-dir data

No em dashes in this file, by team rule.
"""

import argparse
import csv
import hashlib
import json
import math
import sys
import tempfile
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
from scipy.signal import butter, sosfiltfilt

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from features import WIN_SEC  # noqa: E402

PROBE_SR = 44100          # DESIGN: same rate as the sidecar warmup tone
DUR_S = 4.0               # DESIGN: 3 windows at the sidecar's 1 s hop
THRESHOLD = 0.50          # mirrors sidecar.CONFIDENCE_THRESHOLD
LOW_ENERGY_DBFS = -60.0   # DESIGN benchmark gate
CLIP_LEVEL = 0.999        # DESIGN
CLIP_FRACTION = 0.001     # DESIGN
BAND_HZ = (150.0, 3500.0)  # DESIGN benchmark band, inside the 50 to 4000 Hz mel range

# name -> make_control kwargs. Levels are DESIGN choices.
CONDITIONS = {
    "silence": {"kind": "silence"},
    "empty": {"kind": "empty"},
    "nan": {"kind": "nan"},
    "white": {"kind": "white"},
    "pink": {"kind": "pink"},
    "hum60": {"kind": "hum"},
    "tone480": {"kind": "tone", "freq_hz": 480.0},
    "tone1000": {"kind": "tone", "freq_hz": 1000.0},
    "tone3000": {"kind": "tone", "freq_hz": 3000.0},
    "clipped480": {"kind": "clipped"},
    "low_energy480": {"kind": "tone", "freq_hz": 480.0, "level_dbfs": -100.0},
    "mixed_snr20": {"kind": "mixed", "snr_db": 20.0},
    "mixed_snr10": {"kind": "mixed", "snr_db": 10.0},
    "mixed_snr0": {"kind": "mixed", "snr_db": 0.0},
    "mixed_snr-10": {"kind": "mixed", "snr_db": -10.0},
}
DEFAULT_RUN = (
    [("silence", None), ("empty", None), ("nan", None)]
    + [(n, lv) for n in ("white", "pink", "hum60") for lv in (-60.0, -40.0, -20.0)]
    + [("tone480", -6.0), ("tone1000", -6.0), ("tone3000", -6.0),
       ("clipped480", None), ("low_energy480", None)]
    + [(f"mixed_snr{s}", -20.0) for s in (20, 10, 0, -10)]
)


def _norm(y, level_dbfs):
    rms = float(np.sqrt(np.mean(y ** 2)))
    return y * (10 ** (level_dbfs / 20.0) / rms) if rms > 0 else y


def make_control(kind, sr=PROBE_SR, dur_s=DUR_S, level_dbfs=-20.0, seed=0,
                 freq_hz=480.0, snr_db=10.0):
    """SYNTHETIC control signal, float64, RMS at level_dbfs."""
    n = int(sr * dur_s)
    rng = np.random.default_rng(seed)
    t = np.arange(n) / sr
    if kind == "empty":
        return np.zeros(0)
    if kind == "silence":
        return np.zeros(n)
    if kind == "nan":
        y = _norm(np.sin(2 * np.pi * freq_hz * t), level_dbfs)
        y[n // 2] = np.nan
        return y
    if kind == "white":
        return _norm(rng.normal(size=n), level_dbfs)
    if kind == "pink":
        spec = np.fft.rfft(rng.normal(size=n))
        f = np.fft.rfftfreq(n, 1.0 / sr)
        spec[1:] /= np.sqrt(f[1:])
        spec[0] = 0.0
        return _norm(np.fft.irfft(spec, n), level_dbfs)
    if kind == "hum":
        ph = rng.uniform(0, 2 * np.pi, 3)
        y = sum(a * np.sin(2 * np.pi * f * t + p)
                for a, f, p in zip((1.0, 0.5, 0.25), (60, 120, 180), ph))
        return _norm(y, level_dbfs)
    if kind == "tone":
        return _norm(np.sin(2 * np.pi * freq_hz * t), level_dbfs)
    if kind == "clipped":
        return np.clip(3.0 * np.sin(2 * np.pi * freq_hz * t), -1.0, 1.0)
    if kind == "mixed":
        tone = sum(np.sin(2 * np.pi * k * freq_hz * t) / k for k in range(1, 6))
        tone = _norm(tone, 0.0)
        noise = _norm(rng.normal(size=n), -snr_db)
        return _norm(tone + noise, level_dbfs)
    raise ValueError(f"unknown control kind {kind}")


def input_check(y, sr):
    """Benchmark-only input gate. Returns a list of reasons (empty = pass)."""
    y = np.asarray(y, dtype=np.float64)
    if y.size == 0:
        return ["empty"]
    if not np.all(np.isfinite(y)):
        return ["nonfinite"]
    reasons = []
    if y.size < int(WIN_SEC * sr):
        reasons.append("too_short")
    if np.mean(np.abs(y) >= CLIP_LEVEL) > CLIP_FRACTION:
        reasons.append("clipped")
    rms = float(np.sqrt(np.mean(y ** 2)))
    if rms <= 0 or 20 * math.log10(rms) < LOW_ENERGY_DBFS:
        reasons.append("low_energy")
    return reasons


def bandpass(y, sr, band=BAND_HZ, order=4):
    """Zero-phase Butterworth band-pass copy, or None if not applicable.
    BENCHMARK ONLY; never used in the timing path or in production."""
    y = np.asarray(y, dtype=np.float64)
    if y.size == 0 or not np.all(np.isfinite(y)):
        return None
    sos = butter(order, band, btype="bandpass", fs=sr, output="sos")
    if y.size <= 3 * (2 * len(sos) + 1):
        return None
    return sosfiltfilt(sos, y)


def names_species(conf):
    """Mirror of the sidecar rule: species is nulled only if conf < 0.50,
    so NaN (comparison False) would still name a species."""
    return not (conf < THRESHOLD)


def load_models(ensemble_dir):
    from infer import load_ensemble

    return load_ensemble(ensemble_dir)


def _score(models, classes, y, sr):
    import soundfile as sf
    from infer import predict_wav

    with tempfile.TemporaryDirectory(prefix="noise-check-") as tmp:
        path = Path(tmp) / "control.wav"
        try:
            sf.write(path, np.asarray(y, dtype=np.float32), sr, subtype="FLOAT")
            r = predict_wav(models, classes, path, hop_sec=1.0)
        except Exception as exc:  # noqa: BLE001 - report, do not hide
            return {"error": f"{type(exc).__name__}: {exc}"[:200]}
    if r is None:
        return {"error": "no windows"}
    return {"prediction": r["prediction"], "confidence": r["confidence"],
            "n_windows": r["n_windows"]}


def run_probe(models, classes, seeds=(0, 1, 2), conditions=DEFAULT_RUN):
    rows = []
    for name, level in conditions:
        kw = dict(CONDITIONS[name])
        kind = kw.pop("kind")
        if level is not None:
            kw["level_dbfs"] = level
        for seed in seeds:
            raw = make_control(kind, seed=seed, **kw)
            for variant, y in (("raw", raw), ("bandpassed", bandpass(raw, PROBE_SR))):
                row = {"condition": name, "level_dbfs": kw.get("level_dbfs"),
                       "seed": seed, "variant": variant, "prediction": None,
                       "confidence": None, "names_species": False, "error": None}
                if y is None:
                    row["error"] = "filter_not_applicable"
                    rows.append(row)
                    continue
                row["input_check"] = input_check(y, PROBE_SR)
                s = _score(models, classes, y, PROBE_SR)
                row.update({k: s.get(k) for k in ("prediction", "confidence", "error")})
                if row["confidence"] is not None:
                    row["names_species"] = names_species(row["confidence"])
                rows.append(row)
    return rows


def summarize(rows):
    groups = defaultdict(list)
    for r in rows:
        groups[(r["condition"], r["level_dbfs"], r["variant"])].append(r)
    out = []
    for (cond, lvl, var), rs in groups.items():
        confs = [r["confidence"] for r in rs if r["confidence"] is not None]
        finite = [c for c in confs if not math.isnan(c)]
        out.append({
            "condition": cond, "level_dbfs": lvl, "variant": var, "n": len(rs),
            "n_names_species": sum(r["names_species"] for r in rs),
            "n_gate_rejects": sum(bool(r.get("input_check")) for r in rs),
            "n_nan_confidence": len(confs) - len(finite),
            "n_errors": sum(r["error"] is not None for r in rs),
            "mean_conf": round(float(np.mean(finite)), 4) if finite else None,
            "max_conf": round(float(np.max(finite)), 4) if finite else None,
            "labels": dict(Counter(r["prediction"] for r in rs if r["prediction"])),
            "input_check": sorted({x for r in rs for x in r.get("input_check", [])}),
        })
    return out


def check_splits(data_dir):
    """Leakage check on prepare_data.py manifests: no group and no source
    file in more than one split. Returns errors and a SHA-256 of the
    sorted test groups so a frozen test split can be re-verified."""
    data_dir = Path(data_dir)
    seen_group, seen_file, errors, counts = {}, {}, [], {}
    test_groups = set()
    for split in ("train", "val", "test"):
        path = data_dir / f"{split}_manifest.csv"
        if not path.exists():
            errors.append(f"missing {path.name}")
            continue
        with open(path) as f:
            rows = list(csv.DictReader(f))
        counts[split] = len(rows)
        for r in rows:
            for key, seen in (("group", seen_group), ("file", seen_file)):
                prev = seen.setdefault(r[key], split)
                if prev != split:
                    errors.append(f"{key} {r[key]} in {prev} and {split}")
            if split == "test":
                test_groups.add(r["group"])
    digest = hashlib.sha256("\n".join(sorted(test_groups)).encode()).hexdigest()
    return {"errors": sorted(set(errors)), "windows": counts,
            "n_test_groups": len(test_groups), "test_groups_sha256": digest}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("probe")
    p.add_argument("--ensemble", default=str(HERE / "out"))
    p.add_argument("--seeds", type=int, nargs="+", default=[0, 1, 2])
    p.add_argument("--json-out")
    s = sub.add_parser("splits")
    s.add_argument("--data-dir", default=str(HERE / "data"))
    args = ap.parse_args(argv)
    if args.cmd == "splits":
        r = check_splits(args.data_dir)
        print(json.dumps(r, indent=2))
        return 1 if r["errors"] else 0
    models, classes = load_models(args.ensemble)
    rows = run_probe(models, classes, seeds=args.seeds)
    summary = summarize(rows)
    report = {
        "label": ("SYNTHETIC non-biological controls through the installed "
                  "mosquito ensemble. Not species accuracy; no insect audio."),
        "settings": {"probe_sr": PROBE_SR, "dur_s": DUR_S, "threshold": THRESHOLD,
                     "band_hz": BAND_HZ, "low_energy_dbfs": LOW_ENERGY_DBFS,
                     "seeds": args.seeds, "ensemble": args.ensemble},
        "summary": summary, "rows": rows,
    }
    for r in summary:
        print(f"{r['condition']:>14} {str(r['level_dbfs']):>7} {r['variant']:>10} "
              f"n={r['n']} named={r['n_names_species']} nan={r['n_nan_confidence']} "
              f"err={r['n_errors']} gate={r['n_gate_rejects']} "
              f"mean={r['mean_conf']} max={r['max_conf']} {r['labels']}")
    if args.json_out:
        with open(args.json_out, "w") as f:
            json.dump(report, f, indent=2, default=str)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
