"""Prepare the wingbeat dataset: grouped split, windowing, log-mel features.

Input: HumBugDB audio (wav files named by CSV id) + metadata CSV.
Output: data/features/*.npy (one log-mel array per 2 s window),
  train/val/test manifests, classes.json, data_report.json, demo clips.

Grouping rule (the anti-leakage rule): CSV rows are segments cut from
longer original recordings, and several segments can share one original
recording (the CSV `name` field). All segments from one original recording
go into the SAME split. Splits are stratified by species at the group level:
within each species, groups are shuffled and dealt 70/15/15 to
train/val/test. Never random rows.

Windowing: 2.0 s windows, 1.0 s hop for train (50 percent overlap),
2.0 s hop for val/test (no overlap). At most 30 windows per file per split,
evenly spaced, so one 2-minute recording cannot dominate a class.

Features: log-mel via features.py (8 kHz, 64 bins, 2 s). Stored as float16
on disk to save space, cast to float32 on load in training.

Usage:
  python prepare_data.py --audio-dir data/dev_audio --csv data/humbugdb_zenodo_0_0_2.csv \
      --classes "an arabiensis" "culex quinquefasciatus" --out-dir dev_run/data
"""

import argparse
import csv
import json
import shutil
import sys
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
from features import load_wav_mono, windows_from_audio, logmel_window, SR

MAX_WINDOWS_PER_FILE = 30


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--audio-dir", required=True)
    ap.add_argument("--csv", required=True)
    ap.add_argument("--classes", nargs="+", required=True)
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--demo-dir", default=None,
                    help="export 2 test wav clips per class here")
    args = ap.parse_args()

    rng = np.random.RandomState(args.seed)
    classes = sorted(args.classes)
    label_of = {c: i for i, c in enumerate(classes)}
    out_dir = Path(args.out_dir)
    feat_dir = out_dir / "features"
    feat_dir.mkdir(parents=True, exist_ok=True)

    rows = {}
    with open(args.csv) as f:
        for r in csv.DictReader(f):
            rows[r["id"]] = r

    # Collect usable files: mosquito rows with a target species.
    audio_dir = Path(args.audio_dir)
    wav_paths = sorted(audio_dir.rglob("*.wav"))
    print(f"found {len(wav_paths)} wav files under {audio_dir}")
    usable = []  # (path, row)
    skipped = Counter()
    for p in wav_paths:
        r = rows.get(p.stem)
        if r is None:
            skipped["no_csv_row"] += 1
            continue
        if r["sound_type"] != "mosquito" or not r["species"]:
            skipped["not_species_mosquito"] += 1
            continue
        if r["species"] not in label_of:
            skipped["species_not_in_target"] += 1
            continue
        usable.append((p, r))
    print(f"usable species files: {len(usable)}; skipped: {dict(skipped)}")

    # Group by original recording (CSV `name`). A group with mixed species
    # (rare) is assigned to its majority species and minority segments drop.
    groups = defaultdict(list)
    for p, r in usable:
        groups[r["name"]].append((p, r))
    group_species = {}
    dropped_minority = 0
    for name, items in groups.items():
        sp = Counter(r["species"] for _, r in items).most_common(1)[0][0]
        group_species[name] = sp
        for p, r in items:
            if r["species"] != sp:
                dropped_minority += 1
    print(f"groups (original recordings): {len(groups)}; "
          f"minority-species segments dropped: {dropped_minority}")

    # Stratified group split: within each species, shuffle groups, deal 70/15/15.
    by_species = defaultdict(list)
    for name, sp in group_species.items():
        by_species[sp].append(name)
    split_of_group = {}
    for sp, names in by_species.items():
        names = list(names)
        rng.shuffle(names)
        n = len(names)
        n_test = max(1, int(round(0.15 * n)))
        n_val = max(1, int(round(0.15 * n)))
        n_train = n - n_val - n_test
        for name in names[:n_train]:
            split_of_group[name] = "train"
        for name in names[n_train:n_train + n_val]:
            split_of_group[name] = "val"
        for name in names[n_train + n_val:]:
            split_of_group[name] = "test"
        print(f"  {sp}: {n} groups -> train {n_train}, val {n_val}, test {n_test}")

    # Window, featurize, save.
    manifests = {"train": [], "val": [], "test": []}
    win_counts = Counter()
    file_counts = Counter()
    test_files_by_class = defaultdict(list)
    for p, r in usable:
        sp = r["species"]
        name = r["name"]
        if group_species[name] != sp:
            continue  # minority segment of a mixed group
        split = split_of_group[name]
        y = load_wav_mono(p, sr=SR)
        hop = 1.0 if split == "train" else 2.0
        windows = windows_from_audio(y, hop_sec=hop)
        if len(windows) > MAX_WINDOWS_PER_FILE:
            idx = np.linspace(0, len(windows) - 1,
                              MAX_WINDOWS_PER_FILE).round().astype(int)
            sel = [(int(i), windows[i]) for i in idx]
        else:
            sel = list(enumerate(windows))
        for wi, w in sel:
            clip_id = f"{p.stem}_w{wi}.npy"
            feat = logmel_window(w)
            np.save(feat_dir / clip_id, feat.astype(np.float16))
            manifests[split].append({
                "clip_id": clip_id, "file": p.stem, "group": name,
                "start_sec": round(wi * hop, 2), "species": sp,
                "label": label_of[sp],
            })
            win_counts[(split, sp)] += 1
        file_counts[(split, sp)] += 1
        if split == "test":
            test_files_by_class[sp].append(p)

    for split in ("train", "val", "test"):
        with open(out_dir / f"{split}_manifest.csv", "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=["clip_id", "file", "group",
                                              "start_sec", "species", "label"])
            w.writeheader()
            w.writerows(manifests[split])
        print(f"{split}: {len(manifests[split])} windows, "
              f"{len(set(m['file'] for m in manifests[split]))} files")

    with open(out_dir / "classes.json", "w") as f:
        json.dump(classes, f, indent=2)

    report = {
        "label": "COMPUTED: dataset preparation report. Splits are grouped by "
                 "original recording (CSV name field), stratified by species.",
        "classes": classes,
        "windows_per_split_species": {
            f"{s}|{sp}": c for (s, sp), c in sorted(win_counts.items())},
        "files_per_split_species": {
            f"{s}|{sp}": c for (s, sp), c in sorted(file_counts.items())},
        "total_windows": sum(len(m) for m in manifests.values()),
        "total_files": len(usable) - dropped_minority,
        "total_groups": len(groups),
        "skipped": dict(skipped),
        "minority_segments_dropped": dropped_minority,
        "max_windows_per_file": MAX_WINDOWS_PER_FILE,
        "seed": args.seed,
    }
    with open(out_dir / "data_report.json", "w") as f:
        json.dump(report, f, indent=2)

    # Demo clips: first 10 s of 2 test files per class, copied as wav.
    if args.demo_dir:
        demo_dir = Path(args.demo_dir)
        demo_dir.mkdir(parents=True, exist_ok=True)
        for sp, files in test_files_by_class.items():
            for i, p in enumerate(files[:2]):
                dst = demo_dir / f"{sp.replace(' ', '_')}_{p.stem}.wav"
                shutil.copy(p, dst)
                print(f"demo clip: {dst.name}")
    print("done.")


if __name__ == "__main__":
    main()
