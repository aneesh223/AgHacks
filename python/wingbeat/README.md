# BiteCount wingbeat species classifier

PROVED: a mosquito's wingbeat is a tone, and different species hum at
different frequencies, so a spectrogram classifier can name the species from
sound. COMPUTED: the accuracy numbers below, measured on held-out HumBugDB
recordings with grouped splits. This module does NOT identify species from
feeding or chewing sounds (that is the jar module, and it only counts
activity), and it does NOT hear through soil.

## Context

BiteCount Auto, Precision and Digital Agriculture Hackathon, UIUC, Nov 13-15
2026. The team got the Automation track. The entry: the phone hears pests,
hotspots are pinned on a 3D map, a robot navigates to each hotspot and sprays
only that spot, with a safety interlock that never sprays a person. This
module is the ears: given a recording of a flying insect, name the species.
The species ID is what turns "something is flying here" into "this is the
pest, spray this product" versus "this is a harmless mosquito, skip it".

## Data provenance (PROVED, verifiable)

- Source: HumBugDB, Kiskin et al., NeurIPS 2021. "HumBugDB: A Large-scale
  Acoustic Mosquito Dataset." 20 hours of labelled mosquito audio, 36 species.
- Download: Zenodo record 6478589 (ComParE 2022 release, version 0.0.2),
  CC-BY-4.0 license.
  - dev.zip, 152,709,095 bytes, md5 943b91df13ecf3ba40e1bfa3a9e27a74 (verified).
  - train.zip, 4,211,500,419 bytes, md5 27c1eb97c78504dc9e38023b43bfda52
    (verified). Downloaded in 8 parallel range-request chunks.
- Combined partitions used: train (8,196 files) + dev (2,322 files).
  10,518 wav files total; 4,443 usable species-labelled files for the 6
  target classes; 1,980 original recordings (groups).
- The dev partition alone contains only 2 mosquito species (an arabiensis
  and culex quinquefasciatus), because it was built for event detection, not
  species classification. The 6-class model required the full train.zip.

## Classes (6 species)

1. ae aegypti (dengue, Zika vector; the demo-friendly one)
2. an arabiensis (malaria vector, dominant in the dataset)
3. an funestus ss (malaria vector)
4. an gambiae ss (malaria vector)
5. culex pipiens complex (West Nile vector)
6. culex quinquefasciatus (West Nile, filariasis vector)

These are mosquitoes, not crop pests. That is the honest scope of the public
data: no public dataset of crop-pest wingbeats exists at this scale. The
demo claim is "the phone identifies flying insects by wingbeat tone", proven
on mosquitoes, and the pipeline (spectrogram plus CNN) transfers to any
flying insect with a tonal wingbeat once labelled recordings exist. The team
does NOT claim this model identifies crop pests.

## Method

- Audio: resampled to 8,000 Hz mono (kaiser_fast). Wingbeat fundamentals sit
  at roughly 200 to 1,000 Hz with harmonics to about 2 to 3 kHz, so 8 kHz
  sampling (4 kHz Nyquist) keeps the fundamental plus the first few
  harmonics. Phone audio arrives at 48 kHz and is downsampled on input.
- Windows: 2.0 s, 1.0 s hop for training (50 percent overlap), 2.0 s hop for
  validation and test (no overlap). At most 30 windows per file, evenly
  spaced, so one long recording cannot dominate a class.
- Features: log-mel spectrogram, 64 mel bins, n_fft 512, hop 256 (32 ms per
  frame), fmin 50, fmax 4000, normalized to [0, 1]. Shape per window:
  (64, 63). Hop 256 instead of 128 because the wingbeat tone is
  quasi-stationary over 2 s; fine time resolution adds nothing and the
  halved frame count doubles training speed. Frequency resolution is
  unchanged, which is what separates species.
- Split: GROUPED by original recording (CSV `name` field), stratified by
  species, 70/15/15 train/val/test. All segments from one original recording
  stay in the same split. Never random rows. Split counts are in
  data/data_report.json.
- Model: WingbeatCNN, 3 conv blocks (16/32/64 channels), batch norm, ReLU,
  max pool, global average pool, linear head. About 24k parameters.
  Deliberately small: the signal is a handful of harmonic peaks, not
  texture, so wide channels buy nothing but compute.
- Training: AdamW lr 1e-3, weight decay 1e-4, cosine schedule, balanced
  class weights, batch 64, float32, CPU. Training windows capped at 1,000
  per class (stratified subsample, seed 123) to balance classes and bound
  runtime; val/test never subsampled. Early stopping on val accuracy
  (patience 4, max 12 epochs). 3 seeds (0, 1, 2); every reported metric is
  mean +- std across seeds. No single-run numbers.

## Results (COMPUTED)

All numbers measured on the held-out test split: 3,452 windows from 771
original recordings, grouped split, no recording in more than one split.
Chance accuracy for 6 classes is 16.7 percent.

- Single model, mean across 3 seeds: test accuracy 71.90 percent +- 0.68
  (per-seed 71.52, 72.86, 71.32). Macro F1 69.95 percent +- 0.28.
- ~~Best single seed (seed 1): 72.86 percent.~~ Struck: that seed was
  picked by test accuracy, so its number is selected on the test set and
  is not a held-out estimate. Quote the seed mean or the ensemble. The
  seed 1 test score stays in the per-seed list above as one evaluation.
- 3-seed ensemble (mean softmax, the recommended model): test accuracy
  73.90 percent, macro F1 72.58 percent, same test set. The ensemble beats
  every single seed and improves all six per-class F1 scores.
- Demo clips: the ensemble identifies 10 of 12 held-out 10-second clips
  correctly (83 percent). The 2 misses are both low-confidence (0.36 and
  0.43) and both inside the confused Anopheles/Culex cluster. n=12 is small;
  the 3,452-window test numbers above are the reliable measure.

Per-class F1, ensemble (with single-seed mean +- std in brackets, and test
support in windows):

| species | ensemble F1 | single-seed F1 mean +- std | test n |
|---|---|---|---|
| ae aegypti | 0.513 | 0.430 +- 0.021 | 102 |
| an arabiensis | 0.740 | 0.715 +- 0.015 | 1,313 |
| an funestus ss | 0.621 | 0.603 +- 0.021 | 481 |
| an gambiae ss | 0.978 | 0.973 +- 0.004 | 157 |
| culex pipiens complex | 0.548 | 0.523 +- 0.008 | 612 |
| culex quinquefasciatus | 0.955 | 0.954 +- 0.004 | 787 |

What the confusion matrix shows (historical `out/results.json`, the seed
that the old train.py chose by test accuracy): an gambiae ss
and culex quinquefasciatus are nearly perfectly separated (recall 0.975 and
0.971). Nearly all errors are inside one cluster: an arabiensis, an
funestus ss, culex pipiens complex, and ae aegypti confuse with each other
(e.g. 46 of 102 ae aegypti windows predicted as an funestus ss; 192 of 1,313
an arabiensis windows predicted as culex pipiens complex). These species
have overlapping wingbeat frequency ranges; that is a known published
difficulty of the HumBugDB species task, not a bug in this build.

Context on the published numbers: the often-quoted 89 to 97 percent figures
come from the Wingbeats opto-acoustic dataset (optical sensors, very high
signal-to-noise) or from fewer-species subsets, not from 6-class acoustic
classification on HumBugDB field and lab recordings. This build reports its
own measured numbers above and does not claim them.

Training cost: 3 seeds, 12 epochs max, early stopping (patience 4), total
runtime 2,379 seconds (about 40 minutes) on a shared 4-core CPU VM. Seeds
ran 12, 9, and 10 epochs (early stopping). Val accuracy was noisy across
epochs (seed 0 val history ranged 0.57 to 0.72), which is why the ensemble
and the multi-seed reporting matter: no number here comes from a single run.

2-class pipeline validation (dev partition only, arabiensis vs
quinquefasciatus, 3 epochs): 97.72 percent test accuracy on 438 windows.
That run exists to prove the pipeline; the 6-class model is the deliverable.

## How to run

Setup (one time): the venv at `venv/` has torch 2.15.0+cpu, librosa 1.0.1,
scikit-learn 1.9.1, soundfile, resampy 0.4.3. Rebuild with:
`python3 -m venv venv && venv/bin/pip install torch --index-url
https://download.pytorch.org/whl/cpu && venv/bin/pip install librosa
scikit-learn soundfile resampy`

Train:
`venv/bin/python train.py --data-dir data --out-dir out --epochs 12
--patience 4 --batch-size 64 --threads 2 --seeds 0 1 2
--max-train-per-class 1000`

Classify one recording (ensemble, recommended):
`venv/bin/python infer.py --ensemble out --wav clip.wav`
Classify a folder:
`venv/bin/python infer.py --ensemble out --dir demo_clips_10s/`
Single-seed model instead: `--model out/model.pt` in place of
`--ensemble out`. JSON output: add `--json`. Confidence under 0.5 means
"uncertain, re-record".

Model selection for new runs: `train.py` now exports `model.pt` as the
seed with the best validation accuracy (ties go to the lowest seed id)
and records the criterion and seed under `model_pt_selection` in
`results.json` and `selection` in `model.pt`. Test accuracy is reported
per seed but never used to choose. Regression test:
`../../.venv/bin/python test_train_selection.py` (no data, no
training). The committed `out/model.pt` predates this fix and was
chosen by test accuracy; it was not retrained.

Demo guidance: lead with an gambiae ss (F1 0.98) and culex
quinquefasciatus (F1 0.96), then an arabiensis (F1 0.74). The ae aegypti,
an funestus ss, and culex pipiens complex clips are the risky ones; if the
app shows low confidence on one, say so out loud ("the model is unsure
between these two sibling species") instead of hiding it. That honesty is
a feature, not a failure.

Demo clips: `demo_clips/` holds 2 held-out test recordings per species
(12 total). Play one through a speaker, record with the phone in Wide
Spectrum or measurement mode (NOT Voice Isolation, which distorts ML
features), and run the recording through infer.py.

## Files

- `features.py`: shared feature extraction (single source of truth).
- `prepare_data.py`: grouped split, windowing, log-mel extraction.
- `train.py`: training, multi-seed evaluation, results.json. Saves a
  checkpoint per seed so a reboot costs at most one seed.
- `infer.py`: wav in, species plus confidence out. `--ensemble out` uses
  the 3-seed mean softmax (recommended). `--json` for machine output.
- `eval_ensemble.py`: evaluates the 3-seed ensemble on the test set.
- `data/`: HumBugDB audio (train_audio, dev_audio), metadata CSV,
  features (30,876 windows), manifests, classes.json, data_report.json.
- `out/model.pt`: historical single-seed model, chosen by the old
  train.py on test accuracy (selection on test; do not quote its test
  score as held out), plus classes and feature params. `out/seed_0/1/2.pt`: per-seed checkpoints.
  `out/results.json`: full single-seed metrics plus confusion matrix.
  `out/ensemble_results.json`: ensemble metrics. `out/train.log`:
  training log.
- `demo_clips/`: 12 held-out test recordings, 2 per species, full length.
- `demo_clips_10s/`: same idea, trimmed to the middle 10 seconds each for
  the live demo. `demo_clip_results_ensemble.json`: ensemble predictions
  on these 12 clips (10/12 correct).
- `dev_run/`: 2-class pipeline validation (arabiensis vs quinquefasciatus
  on the dev partition only). The dev run exists to prove the pipeline; the
  6-class model in `out/` is the deliverable.

## Honest limits (read before presenting)

1. Mosquitoes, not crop pests. The model names mosquito species. It does not
   identify aphids, whiteflies, moths, or any crop pest, because no labelled
   wingbeat dataset for those exists in this build. The pipeline transfers;
   the weights do not.
2. Wingbeat only. Species ID works because wingbeat is a tone. Feeding and
   chewing sounds are broadband impulses with no species signature (Mankin
   2000). The jar module counts feeding activity; it never names a species.
3. Lab and semi-field audio. HumBugDB was recorded mostly in labs and
   semi-field cages, not in a noisy greenhouse. Accuracy on phone recordings
   in a real greenhouse will be lower than the held-out numbers. The demo
   plays dataset clips through a speaker, which is a different acoustic path
   again; expect some drop.
4. Small classes. Ae aegypti has only 50 original recordings (102 test
   windows) and an gambiae ss has 157 test windows. Their per-class metrics
   carry wide uncertainty; the numbers state n on everything.
5. Sibling species are hard. An arabiensis and an gambiae ss are sibling
   species with overlapping wingbeat frequencies; most confusion is between
   them (see the confusion matrix in results.json). That is a known
   published difficulty, not a bug.
6. Confidence is a softmax probability, not a calibrated probability. Below
   0.5, treat the output as uncertain.
7. The phone hears through air, not soil. Soil attenuates sound about
   600 dB per meter. Underground pests need the contact piezo sensor (a
   separate module), not the phone mic.

## What the team should say on stage

"Your phone just heard a mosquito and named the species. Six species, one
microphone, no lab. The same listening core hears grain pests chewing in a
jar and will hear greenhouse pests once we have their recordings. The robot
goes where the phone hears the pest, and nowhere else."
