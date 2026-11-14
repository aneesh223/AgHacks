# Wingbeat noise robustness and retraining plan

Scope: the installed model is a 6-class MOSQUITO classifier trained
on HumBugDB (see README.md). It is not a broad animal, crop pest,
bird, wildlife, or livestock identifier, and feeding impulses never
yield a species (jar module). Target classes for any new model are
an open question to the user (insects vs birds/wildlife vs
livestock); until answered the default is the existing insects.

## BLOCKED in this checkout

- `python/wingbeat/data/` is absent: no held-out features or
  manifests, so no accuracy can be re-run here (eval_ensemble.py
  needs `data/test_manifest.csv` and `data/features/`).
- `demo_clips/` and `demo_clips_10s/` are absent: the 12-clip demo
  numbers cannot be re-run.
- No new labeled recordings have been supplied. No training was run
  and no checkpoint was changed.

## Non-biological control probe (SYNTHETIC, Nov 13)

`noise_check.py probe` feeds SYNTHETIC controls through the
production `infer.predict_wav` with the 3-seed ensemble in `out/`
and applies the sidecar's 0.50 rule. 4 s clips at 44.1 kHz, seeds
0, 1, 2. Full output: the evidence JSON listed in the author report.

Result, raw signals, excluding the synthetic harmonic "mixed" tone:
51 control clips, 45 scored, 6 rejected by librosa (NaN, empty).
39 of 45 scored clips (COMPUTED) would have been reported as a
named mosquito species. Examples (mean top confidence over 3 seeds):

| Control | Named species | Mean conf |
|---|---|---|
| digital silence | an arabiensis | 0.638 |
| 480 Hz tone, -6 dBFS (the sidecar warmup signal) | ae aegypti | 0.877 |
| 60 Hz hum plus harmonics, -40 dBFS | ae aegypti | 0.897 |
| pink-ish noise, -40 dBFS | culex quinquefasciatus | 0.763 |
| 480 Hz tone at -100 dBFS | an funestus ss | 0.743 |
| clipped 480 Hz tone | culex quinquefasciatus | 0.938 |
| white noise, -60, -40, or -20 dBFS (named in 2 of 3 seeds each) | an arabiensis or culex quinq. | 0.535 |
| 3 kHz tone | (none, below 0.50) | 0.404 |

Why: features.py normalizes each window to its own maximum, so
level carries no information (white noise at -60 and -20 dBFS score
the same), and the softmax has no "no insect" class, so it must
spread probability over 6 mosquitoes. The 0.50 threshold is not an
abstention mechanism for out-of-distribution sound.

Benchmark-only helpers, NOT in production:
- `input_check` (empty, nonfinite, too short, clipped, below -60
  dBFS, all DESIGN) rejects silence, clipped, and very quiet
  inputs, but still lets 30 of 36 scored named controls through
  (noise, hum, tones).
- `bandpass` (150 to 3500 Hz, zero phase, DESIGN) made it WORSE:
  42 of 45 scored bandpassed controls were named. Do not add it.

The sidecar path is safe for NaN and empty WAVs (librosa raises and
the decode step returns null). It is not safe for silence or tones.

## What would fix this (needs data and a re-evaluation)

1. Real negative recordings (room tone, fans, mains hum, speech,
   the field site with no insects) as an explicit background class,
   captured on the demo phones. prepare_data.py only keeps rows with
   `sound_type == "mosquito"`, so this needs a change by the
   wingbeat owner.
2. Then pick an abstention rule on the VALIDATION split and report
   on the frozen test split: false species rate on negatives and
   species accuracy on positives, both with n.

## Mac local training and evaluation (when inputs exist)

Run from the repo root with the root venv. Never write into `out/`
(the installed checkpoints); use a new directory.

1. Metadata CSV with at least `id,name,sound_type,species`. Audio
   files are `<id>.wav`. Set `name` (the group key) to
   `<device>_<YYYYMMDD>_<session>`, so one capture device on one day
   in one session is one group and can never be split across
   train, val, and test. prepare_data.py assigns a mixed-species
   group to its majority species and drops the rest, so record one
   species per session or accept the drop.
2. Prepare (grouped, stratified 70/15/15, seed 42):
   `(cd python/wingbeat && ../../.venv/bin/python prepare_data.py --audio-dir data_v2/audio --csv data_v2/meta.csv --classes "<class a>" "<class b>" --out-dir data_v2/prepared --seed 42)`
3. Leakage check and freeze the test split. Save the printed
   `test_groups_sha256` and copy `test_manifest.csv` next to it:
   `(cd python/wingbeat && ../../.venv/bin/python noise_check.py splits --data-dir data_v2/prepared)`
   Exit 1 means a group or file sits in two splits; stop. Adding
   recordings and re-running prepare_data reshuffles groups and
   gives a NEW hash: that is a new dataset version, and its numbers
   are never compared with the old version's.
4. Augmentation: prepare_data's only augmentation is 50 percent
   overlapping TRAIN windows, cut after the split, so no window
   crosses splits. Any added augmentation (noise mixing, gain) is
   applied to train only, and a noise recording used for mixing
   must not appear in val or test.
5. Train (CPU, this Mac reports 14 cores; train.py forces CPU):
   `(cd python/wingbeat && ../../.venv/bin/python train.py --data-dir data_v2/prepared --out-dir out_v2 --epochs 12 --patience 4 --batch-size 64 --threads 4 --seeds 0 1 2 --max-train-per-class 1000)`
6. Evaluate the ensemble on the frozen test split:
   `(cd python/wingbeat && ../../.venv/bin/python eval_ensemble.py --data-dir data_v2/prepared --out-dir out_v2)`
7. Controls: `(cd python/wingbeat && ../../.venv/bin/python noise_check.py probe --ensemble out_v2 --json-out out_v2/noise_probe.json)`
8. Record every number in TRUTH.md with label, n, test hash, and
   date. Note: train.py saves `model.pt` as the best seed BY TEST
   accuracy, so a single-model number from `model.pt` is selected
   on test; quote the 3-seed ensemble or the seed mean instead.
