# pest_audio: broad insect acoustic presence screen

`audio_screen.py` answers one narrow question about a short clip: does it
sound like insects (ESC-50 categories `insects`, `crickets`) or like one of
eight predeclared background categories (`rain`, `wind`, `engine`,
`chainsaw`, `footsteps`, `hand_saw`, `pouring_water`, `thunderstorm`)?

It is NOT species ID, NOT Illinois crop pest ID, and NOT pesticide or
treatment advice. Its score is a raw model score, not a calibrated
probability. Inference never outputs a species.

A completed local training run is retained in [models/esc50_local](models/esc50_local/results.json). Validation selected a newly trained CNN, but no cutoff met the declared precision and support policy. The frozen operational threshold is null, so the CLI returns `uncertain` for every input. Forced classification metrics are research diagnostics and do not prove a useful operational detector. Specifications below are DESIGN; measured outputs are COMPUTED in the saved results and root TRUTH.md.

## Commands (from the repo root)

```bash
.venv/bin/python python/pest_audio/audio_screen.py fetch --data-dir python/pest_audio/data
.venv/bin/python python/pest_audio/audio_screen.py train --data-dir python/pest_audio/data --out-dir python/pest_audio/models/esc50_local
.venv/bin/python python/pest_audio/audio_screen.py infer --model-dir python/pest_audio/models/esc50_local --audio clip.wav
(cd python/pest_audio && ../../.venv/bin/python -m unittest test_audio_screen -v)
```

## Data (fetch)

- Source: `karolpiczak/ESC-50`. The head commit SHA is read once from the
  GitHub API and recorded; every file is then fetched from
  `raw.githubusercontent.com/karolpiczak/ESC-50/<sha>/...`. A data dir that
  already has a manifest stays pinned to its commit.
- Every file (`meta/esc50.csv`, `LICENSE`, `README.md`, and each clip in the
  ten categories) is checked against the git blob SHA1 and size from the
  pinned commit tree, then SHA256 is recorded. Downloads go to an owned temp
  file, are verified, then renamed. An existing file is kept only if it
  verifies, and it is never overwritten. That is how resume works.
- Up to 4 urllib workers (DESIGN), with retries and backoff. No downloaded
  code is executed.
- Everything goes under `python/pest_audio/data/` (gitignored by `data/`):
  `meta/`, `audio/` (waveforms untouched), `cache/`, `manifest.json`.
- Each manifest row holds filename, URL, SHA256, git blob SHA1, bytes,
  src_file, take, target, category, fold, label, and the per-clip
  attribution and license parsed from LICENSE. The LICENSE key drops the
  target and uses `.ogg`, so `1-100032-A-0.wav` maps to `1-100032-A.ogg`.

`validate_manifest(rows, check_files=False, data_dir=None)` rejects:
unsafe or non-exact basenames, fold outside 1..5 or disagreeing with the
filename, a category/target/label mismatch, a non-pinned URL or mixed
commits, malformed hashes, duplicate filenames or duplicate content, a
src_file in more than one fold or with both labels, any fold missing
positive or negative support, and (with files) a size, SHA256, or git blob
mismatch. It returns per-fold clip and source counts.

## Splits

Official grouped folds only: 1, 2, 3 train; 4 validation; 5 test
(`split_rows`). Whole clips only, never random windows.

## Features (DESIGN)

Mono (channel mean), `resample_poly` to 16 kHz (up/down by gcd), then a
librosa mel spectrogram with 64 mels, n_fft 512, hop 512, fmin 50, fmax 8000,
power 2, center with constant padding. Then `power_to_db(ref=max, top_db=80)`
scaled to [0, 1]. The output shape is 64 x 157.

Input rules (training and inference): sample rate at least 16 kHz, length
1 to 30 s. The model sees exactly one deterministic segment: the center
5 s, with 1 to 5 s inputs zero padded symmetrically. Inference returns
`uncertain` with no score for empty, unreadable, nonfinite, silent (peak
below 1e-4), clipped (more than 0.1 percent of samples at or above 0.999),
too short, too long, or low-rate input. Training clips must be exactly 5 s.
A silent, empty, or nonfinite ESC clip stops training; it is never silently
dropped from a split. The prepared mono segment is also validated, so anti-phase
stereo or a silent selected center returns `uncertain` with a null score. A
nonfinite model score also returns a null score. Clipped ESC clips are kept for
the forced model-only benchmark and listed in `frozen.json`; operational
metrics count them as quality abstentions, matching inference.

Feature cache: `data/cache/features_<hash>.npz`, loaded with
`allow_pickle=False`. The name and embedded provenance cover the
(filename, SHA256) list, the feature spec, the feature code hash, and the
library versions. The code hash includes the prepared-segment guard and the
recording feature loader. Any mismatch in provenance, order, shape, dtype, or
range means a recompute.

## Models (DESIGN)

- Baseline: per-mel mean and std over time (128 values), StandardScaler fit
  on train only, LogisticRegression C=1, `class_weight=balanced`, seed 0.
  Arithmetic is float64. Saved as numeric JSON (`logistic.json`), no pickle.
- CNN: the `WingbeatCNN` architecture (3 conv blocks, global pool, 2 way
  head) imported from `python/wingbeat/train.py` by file path under a unique
  module name, with `sys.path` and `sys.modules["features"]` restored.
  The wingbeat code and checkpoints are not modified. It is trained from
  scratch on CPU in float32 with deterministic algorithms, 4 threads, seeds
  0, 1, 2. AdamW (lr 0.001, wd 0.0001), class weighted CE, batch 16, up to
  25 epochs, patience 5 on validation macro F1, and a fixed shuffle
  generator per seed. No augmentation. Each seed's best `state_dict` is
  saved as `cnn_seed<k>.pt`.
- Selection: validation macro F1 only. A tie goes to the baseline. No
  ensemble.

## Decision policy (DESIGN)

The threshold is chosen on validation for the selected model: precision at
least 0.90 with at least 3 predicted positives. Among those, maximum
recall, then maximum precision, then the highest threshold, and it must be
above 0.10. If no threshold qualifies, the threshold is null and every
operational output is `uncertain`. A score of 0.10 or below is
`background`, and anything between is `uncertain`.

## Run protocol

1. `train` refuses an existing `--out-dir`.
2. Before any test prediction it writes `inference.json` (selected model,
   file SHA256, threshold) and `frozen.json`. `frozen.json` holds all
   validation metrics, the selection, the threshold policy, the manifest
   and source code hashes, the model file hashes, the SYNTHETIC mixture
   schema with every pair, the full ESC-50 LICENSE text, and the per-clip
   attribution for the selected clips.
3. Test (fold 5) is then scored once. `results.json` reports forced binary
   metrics (score above 0.5) for the baseline and the best CNN seed; this
   comparison is descriptive only. It also reports operational metrics
   for the selected model with abstentions counted separately (no
   operational accuracy), per-clip predictions with src_file, and
   original-recording metrics from the mean score per src_file. Operational
   source aggregation uses accepted clips only and abstains when none remain;
   every true source stays in the recall denominator.
4. SYNTHETIC diagnostic: deterministic pairs of fold 5 positive clips with
   fold 5 background clips (round robin across categories), mixed at SNR -5,
   0, 5, and 10 dB, plus noise-only controls. Every pair records both
   source IDs. The synthetic n is not measured n, and a handful of sources
   cannot show species or noise robustness.

`load_model` checks the card schema, classes, feature spec, threshold
range, safe filename, and SHA256 before loading anything. Logistic JSON
must be finite with the exact shapes. A CNN loads only through
`torch.load(weights_only=True, map_location="cpu")` and must match
`WingbeatCNN(2)` keys, shapes, and dtypes, with finite values.

## Attribution

ESC-50 by Karol J. Piczak, CC BY-NC 3.0 (ESC-10 subset CC BY 3.0). Clips
derive from Freesound recordings; per-clip authors and licenses are in
`data/manifest.json` and the run's `frozen.json`.

## Retained evidence

- [Frozen settings, validation selection, license, and hashes](models/esc50_local/frozen.json)
- [Complete input manifest with per-clip URLs and checksums](models/esc50_local/data_manifest.json)
- [Held-out and separate SYNTHETIC diagnostic results](models/esc50_local/results.json)
- [Inference card](models/esc50_local/inference.json)
- [Predeclared USDA external examples](usda_external_manifest.json) and [external diagnostic](results/usda_external.json)
- [Illinois crop relevance and dataset research](../../docs/research/ILLINOIS-PEST-AUDIO.md)

The USDA diagnostic retains only examples whose inventory explicitly identifies
a microphone. It is positive-only, includes legacy decoder/quality rejections,
and does not establish specificity, species accuracy, or Illinois field
performance. Its raw audio and the ESC source waveforms remain under ignored
`data/`; no source recordings are redistributed in Git. No cutoff was relaxed
after looking at the held-out or external results.
