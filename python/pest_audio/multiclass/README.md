# Pest sound classifier (multiclass), model card

Model version `pest-sound-m3`. Shipped as `apps/ios/Models/PestSound.mlpackage` plus
`apps/ios/Models/PestSoundLabels.json`, run by `apps/ios/PocketNav/Audio/PestSound.swift`.

**Read this first.**
- Non-commercial demo use only: most training audio is CC BY-NC (iNaturalist, ESC-50).
- Trained and tested on public recordings, not on this team's field audio. Field
  performance is UNMEASURED.
- A listening aid, not a pest diagnosis or a treatment decision.
- Not supported: ants (no usable public airborne recordings), rats and mice (too few
  sources), mosquitoes (one recording place per split at best). White-tailed deer and
  wild boar are trained but never named (see the never-name rule).

## What it does

Takes 1 to 30 s of mono audio at 16, 32 or 48 kHz, resamples to 32 kHz, cuts
non-overlapping 5 s windows from the start (DESIGN, at most 6), computes a 128 by 500
log-mel per window, runs the Core ML model, divides logits by the validation temperature
and averages softmax probabilities over windows. It abstains (names no class) when the
calibrated top probability is below the frozen threshold, when the top class is on the
never-name list, or when the input fails a check (too short, too long, silent,
non-finite, unsupported rate). Never-name classes are removed from every ranked list,
so they are never displayed, even as a secondary prediction. The Listen card and the
assistant both list at most 3 classes, each rounding to at least 1 percent (DESIGN).

## Data sources and licences

| Source | Use | Licence | Bytes (COMPUTED) |
|---|---|---|---|
| InsectSet66 (Zenodo 8252141; contains InsectSet47) | cicada, cricket, katydid, grasshopper | Zenodo record CC BY 4.0; README says CC BY-SA 4.0, treated as CC BY-SA 4.0 | 5,235,861,204 |
| InsectSet32 (Zenodo 7072196), species absent from 66 only | cicada | CC BY 4.0 | 268,382,437 |
| ESC-50 (github.com/karoldvl/ESC-50, master) | 13 classes, noise for mixing | CC BY-NC 3.0 overall, per clip CC0, CC BY or CC BY-NC | 645,695,005 |
| iNaturalist API, research grade, licensed sounds | vertebrates, North American insects, other birds | per file in `sources.json` (mostly cc-by-nc) | 2,945,259,377 |
| LibriSpeech dev-clean and test-clean (OpenSLR 12) | human class, speech noise | CC BY 4.0 | 684,590,270 |
| EfficientAT mn10_as weights (fschmid56/EfficientAT v0.0.1) | pretrained encoder | repository MIT; no separate weight terms; AudioSet pretraining | 19,708,753 |
| SYNTHETIC negatives (`synth.py`) | other_background, train and validation only | generated here | not downloaded |

M3 uses none of the 37 (COMPUTED) iNaturalist files under no-derivatives terms
(cc-by-nd, cc-by-nc-nd); `sources.json` marks each iNaturalist file with
`used_in_shipped_model` and its M3 split. Total downloaded, including a discarded
partial HumBugDB archive (577,515,520 bytes) and small CSVs: 10,379,466,875 bytes
(COMPUTED), under the 15 GB budget.

## Splits (what changed in M3)

Grouped splits, checked by `test_splits.py` on the committed `results/split_manifest.json`:
- InsectSet: the dataset's predefined subsets; 10 (COMPUTED) observation links that span
  subsets moved to the most held-out subset they touch.
- ESC-50: folds 1 to 3 train, 4 validation, 5 test; 2 (COMPUTED) freesound source ids
  that span folds moved to test.
- iNaturalist: by observer (one person never spans splits), at most 10 observations per
  observer per query, InsectSet66 observations excluded. LibriSpeech: by speaker.
- New in M3: audio-content duplicates (`dedup.py`: exact decoded-PCM hash, band-energy
  fingerprint with offset voting confirmed by aligned spectral correlation, and a
  duration plus spectrum secondary check; thresholds DESIGN) found 26 pairs (COMPUTED),
  plus 1 pair the independent verifier confirmed that the search scored below its cut
  (merged by hand). 9 people (COMPUTED) appear both as an InsectSet66 contributor and an
  iNaturalist observer; their rows were grouped across datasets. Every connected group
  moved to its most held-out split (59 rows, COMPUTED) and 13 exact duplicates inside a
  split were dropped (COMPUTED). `results/dedup_summary.json` lists them.
- After review the fingerprint confirmation bound was lowered from 3 s to 0.7 s of overlap
  (DESIGN), below the 0.75 s of frames the shortest accepted recording (1 s) yields, so a
  short excerpt of a longer recording can no longer slip through. The rescan of every M2
  and M3 source found 0 new pairs and 0 cross-split pairs in the M3 manifest (COMPUTED); the
  model was trained before this fix, and the headline needs no restatement for it.
- Recordists still overlap inside InsectSet66's own subsets (30 of 95 contributors span
  subsets in the dataset's own split, COMPUTED; 23 recordists span the M3 splits); people
  outside the 9 matched names are not linked across datasets. `test_splits.py` states this
  gap and checks the count reported in the manifest and here.

## Protocol (fixed before the single test read)

Rules 1 to 4 were committed in `evaluate_app.py` (commit 237e214) before M3 finished
training. Rule 5 was written only in the local progress log (04:15, while M3 was still
training) and first committed with the results in 5ed826a, so it is not pre-registered in
a commit; its code (`compare_val.py`) was also committed then.
1. Headline unit: one app window (5 s, cut as the app cuts), scored alone.
2. Temperature: minimise validation NLL. Result 1.162 (COMPUTED).
3. Never-name: validation app-window F1 strictly below 0.50 (DESIGN). Result: wild_boar
   (F1 margin to the cut-off -0.305) and white-tailed deer (margin -0.047); the closest
   kept class is other_bird (+0.038) (COMPUTED).
4. Threshold: smallest 0.01 step reaching validation selective accuracy 0.95 (DESIGN)
   with at least 20 answered. Result 0.69 (COMPUTED); validation coverage 0.744 at
   selective accuracy 0.952.
5. M3 versus M2 decision on validation only (DESIGN margin 0.02 macro F1; see the note
   above on when it was written down): restated after
   review to exclude every validation source that shares a duplicate, exact or person
   group with M2 training audio (the first pool kept `esc50:198841`, a duplicate of M2
   training clip `esc50:14262`). M3 0.760 [0.722, 0.786], M2 0.772 [0.737, 0.797] on 1565
   sources, intervals resampling source ids (COMPUTED, `results/m3_vs_m2_validation.json`;
   first report: 0.760 versus 0.773 on 1575 sources). The decision is unchanged: M3 ships.
Validation includes the 200 SYNTHETIC negatives; test never does.

The M2 never-name rule was introduced after the first M2 test read; for M3 every rule
above was fixed before the test split was read once (rule 5 in the progress log only).

## Headline results (COMPUTED, untouched M3 test split, read once)

App windows, 4812 windows from 1903 test files (1527 distinct recordings). Brackets: 95
percent bootstrap resampling recordings (source ids), so edits of one recording move
together (1000 resamples, seed 31; `results/m3_restated.json`). The first report resampled
file rows and gave slightly narrower intervals.

| metric | value |
|---|---|
| accuracy | 0.8595 [0.8429, 0.8751] |
| balanced accuracy (mean recall) | 0.8201 [0.7873, 0.8467] |
| macro F1 | 0.7790 [0.7388, 0.8013] |
| coverage with the frozen rule | 0.7662 [0.7456, 0.7864] |
| accuracy when the app answers | 0.9588 [0.9473, 0.9686] |
| calibration error (ECE), uncalibrated / calibrated | 0.0115 / 0.0182 |

**Recordist confound, read with the headline.** 23 recordists (COMPUTED) have files in
more than one split; the splits do not separate recordists inside InsectSet66, whose
largest contributor is in train, validation and test. On InsectSet66 test windows
(COMPUTED, rules unchanged): recordist also in training, 1576 windows from 319
recordings, accuracy 0.925 [0.895, 0.950], balanced accuracy 0.944 [0.923, 0.961]; recordist
not in training, 540 windows from 124 recordings, accuracy 0.917 [0.878, 0.951], balanced
accuracy 0.845 [0.776, 0.910]. Insect results for a new recordist (and a new microphone and
site) are likely lower than the headline suggests; this was not retrained away, because
grouping that contributor would empty the insect splits. Recording sessions: if the
`datNNN` code in InsectSet66 file names is a recording session (ASSUMED), 75 of 105 codes
span splits and 62 touch test (COMPUTED by the independent verifier), so test windows can
share a session with training windows.

Temperature scaling made test calibration slightly worse (0.0115 to 0.0182), although it
improved validation (0.0234 to 0.0118). Secondary views: mean of a file's windows,
accuracy 0.8786, macro F1 0.8181, coverage 0.7341, accuracy when answering 0.9635;
loudest-8-windows protocol (M1 and M2 style), accuracy 0.8635, macro F1 0.7797.

Per class (COMPUTED, app windows). "Answered" counts windows the app named as that class
with the frozen rule; classes marked * have fewer than 10 test sources.

| class | train / val / test sources | test windows | precision | recall | F1 | answered as this | precision when answering | test files by dataset |
|---|---|---|---|---|---|---|---|---|
| blackbird (red-winged) | 147 / 48 / 51 | 131 | 0.649 | 0.664 | 0.657 | 64 | 0.828 | iNaturalist 51 |
| cicada | 450 / 156 / 247 | 805 | 0.935 | 0.917 | 0.926 | 678 | 0.976 | iNaturalist 50, InsectSet32 32, InsectSet66 196 |
| coyote | 170 / 59 / 71 | 268 | 0.898 | 0.787 | 0.839 | 181 | 0.989 | iNaturalist 71 |
| cricket | 262 / 92 / 119 | 405 | 0.903 | 0.961 | 0.931 | 377 | 0.979 | ESC-50 8, iNaturalist 50, InsectSet66 82 |
| crow | 161 / 56 / 55 | 104 | 0.793 | 0.923 | 0.853 | 94 | 0.947 | ESC-50 8, iNaturalist 50 |
| deer (never named) | 70 / 24 / 24 | 82 | 0.491 | 0.707 | 0.580 | 0 | n/a | iNaturalist 24 |
| dog * | 23 / 8 / 7 | 8 | 0.615 | 1.000 | 0.762 | 10 | 0.800 | ESC-50 8 |
| flying_insect * | 15 / 5 / 6 | 8 | 0.727 | 1.000 | 0.842 | 9 | 0.889 | ESC-50 8 |
| frog | 184 / 64 / 63 | 168 | 0.704 | 0.780 | 0.740 | 101 | 0.911 | ESC-50 8, iNaturalist 59 |
| grasshopper | 281 / 103 / 122 | 728 | 0.936 | 0.885 | 0.910 | 614 | 0.961 | iNaturalist 20, InsectSet66 248 |
| human | 261 / 107 / 216 | 634 | 0.989 | 0.986 | 0.987 | 610 | 0.998 | ESC-50 64, LibriSpeech 160 |
| katydid | 389 / 136 / 162 | 700 | 0.870 | 0.833 | 0.851 | 533 | 0.921 | iNaturalist 48, InsectSet66 201 |
| livestock | 81 / 23 / 23 | 41 | 0.788 | 1.000 | 0.882 | 46 | 0.848 | ESC-50 41 |
| machinery | 90 / 31 / 32 | 48 | 0.758 | 0.979 | 0.855 | 43 | 0.907 | ESC-50 48 |
| other_background | 1029 / 334 / 147 | 177 | 0.927 | 0.791 | 0.854 | 82 | 0.988 | ESC-50 177 |
| other_bird | 184 / 61 / 63 | 137 | 0.466 | 0.606 | 0.527 | 45 | 0.778 | ESC-50 8, iNaturalist 56 |
| raccoon | 110 / 41 / 39 | 171 | 0.729 | 0.643 | 0.683 | 89 | 0.955 | iNaturalist 39 |
| rain | 37 / 14 / 12 | 16 | 0.941 | 1.000 | 0.970 | 17 | 0.941 | ESC-50 16 |
| starling (European) | 142 / 50 / 52 | 142 | 0.787 | 0.753 | 0.770 | 87 | 0.977 | iNaturalist 52 |
| wild_boar (never named) | 24 / 6 / 12 | 31 | 0.296 | 0.258 | 0.276 | 0 | n/a | iNaturalist 12 |
| wind * | 16 / 5 / 4 | 8 | 0.600 | 0.750 | 0.667 | 7 | 0.714 | ESC-50 8 |

Named classes below 0.95 precision when answering (COMPUTED): blackbird 0.828, crow
0.947, dog 0.800, flying_insect 0.889, frog 0.911, katydid 0.921, livestock 0.848,
machinery 0.907, other_bird 0.778, rain 0.941, wind 0.714. Never-named classes on test:
2 of 82 deer windows and 5 of 31 wild boar windows were confidently named as another
class (crow, other_bird, livestock, coyote; COMPUTED). Most frequent confusions:
grasshopper to katydid 51, katydid to grasshopper 42, katydid to cicada 36 windows.

Dataset and class are confounded: blackbird, coyote, deer, raccoon, starling and wild
boar come only from iNaturalist; dog, flying_insect, livestock, machinery, rain, wind and
other_background only from ESC-50 (test). A model can partly learn the recording source.

## Noise robustness (SYNTHETIC mixtures)

Every foreground test file's app windows mixed with seeded crops of held-out test-split
noise (ESC-50 fold 5 rain, wind, machinery, human and other clips; LibriSpeech
test-clean speech) at a fixed SNR, the mixture scaled to peak 0.999 so the SNR holds in
what the model hears (no clipping). 3929 windows from 1430 files.

| condition | accuracy | balanced accuracy | macro F1 | coverage | accuracy when answering |
|---|---|---|---|---|---|
| clean, foreground (COMPUTED) | 0.840 | 0.795 | 0.763 | 0.744 | 0.953 |
| 20 dB (SYNTHETIC) | 0.826 | 0.771 | 0.741 | 0.714 | 0.947 |
| 10 dB (SYNTHETIC) | 0.795 | 0.751 | 0.718 | 0.663 | 0.943 |
| 5 dB (SYNTHETIC) | 0.760 | 0.724 | 0.683 | 0.619 | 0.927 |
| 0 dB (SYNTHETIC) | 0.719 | 0.652 | 0.635 | 0.583 | 0.908 |

This replaces the earlier M1 and M2 noise tables, which clamped after mixing and used
the loudest-8 protocol on a test set with duplicates.

## Red team (SYNTHETIC non-animal probes)

`redteam.py`: fresh seed 7199 (never used for training or rules), 6 kinds (steady tones,
sweeps, click trains, gated tones, AM tones, white, pink, brown or band noise), 40
probes per kind at peak -40, -20 and -6 dBFS, 720 probes, full app pipeline with the
frozen rule (COMPUTED, `results/m3_redteam.json`, `results/m2_redteam.json`).

| model | probes answered | answered as an animal | worst animal name |
|---|---|---|---|
| M2 | 230 | 63 | gated tone at -20 dBFS named katydid at 0.986 |
| M3 | 691 | 1 | band noise at -20 dBFS named cicada at 0.867 |

M3 answers these probes as other_background (a background class) instead of abstaining.
They come from the same generator family as the training negatives (different seed), so
this shows the in-distribution effect only.

Independent verifier, COMPUTED on SYNTHETIC and on-disk probes:
- Round-one probes: M3 names no animal on 0 of 453 (M2: 14). Its click and beep probes
  correlate at 0.99 or more with a training negative, so this is not an
  out-of-distribution result. M3 mostly names "Other background" instead of abstaining:
  397 of 453 probes were named some class.
- New held-out probe family: M3 names an animal or insect on 10 of 315 probes.
  Amplitude-modulated band noise is named katydid on 8 of 20 (up to 0.997, for example 6
  to 11 kHz noise modulated at 36 Hz); one messaging sound effect is named grasshopper at
  0.956 and one repeated chat sound dog at 0.989.

**The model can confidently name an insect on some non-animal sounds.** Modulated band
noise is acoustically close to stridulating insects (a katydid song is close to that), so
it was not added as a training negative; doing so would teach the model to reject real
insects.

## Before and after on the numbers the independent verifier reproduced

M2 rows are the verifier's reproduction (M2 test split, which still had duplicates);
M3 rows are the frozen M3 read on the regrouped test split. The test sets differ, so
the columns are not a paired comparison.

| quantity | M2 (verifier, COMPUTED) | M3 (COMPUTED) |
|---|---|---|
| app-window accuracy | 0.874 | 0.8595 |
| app-window balanced accuracy | 0.838 | 0.8201 |
| app-window macro F1 | 0.812 | 0.7790 |
| coverage, frozen rule | 0.810 | 0.7662 |
| accuracy when answering | 0.959 | 0.9588 |
| loudest-8 accuracy | 0.883 | 0.8635 |
| ECE uncalibrated / calibrated | 0.0148 / 0.0251 (loudest 8) | 0.0115 / 0.0182 (app windows) |
| precision when answering: other_bird / deer / machinery | 0.81 / 0.845 / 0.87 | 0.778 / never named / 0.907 |
| red team animal names (of 720) | 63 | 1 |

The M2 card also misstated the test ECE direction and said white noise abstains; both
are corrected here: temperature scaling made test ECE worse, and loud white noise is
named other_background by M3 (it was named rain by M2).

## Core ML and on-device checks

- fp32 ML program, iOS 17 target, 16,981,896 bytes (COMPUTED). Model 4,228,645
  parameters with the 21-class head (COMPUTED).
- Parity on 24 windows from 18 real held-out clips: max logit difference versus PyTorch
  1.6e-5, max calibrated probability difference 2.7e-6, top-1 agreement 1.0 (COMPUTED).
- Mac latency 1.6 ms per 5 s window, compute units ALL, M4 Pro shared (COMPUTED). Phone
  latency UNMEASURED. An fp16 export was tried at M1 and rejected: 8.5 MB, probability
  difference 0.016 (COMPUTED).
- Front end tested within 2e-3 of EfficientAT eval mode (COMPUTED); the Swift front end
  reproduces the numpy log-mel probes exactly at float32.
- `apps/ios/pest-sound-checks/run.sh` runs without external audio on 9 committed float16
  log-mel windows, 5 committed 4 s int16 PCM clips that must be named, and 2 committed
  PCM clips (16 and 48 kHz) that must abstain with below_threshold, all from cc0, cc-by
  and CC BY held-out sources; PCM clips go through `classify(samples:sampleRate:)`.
  What that proves (COMPUTED, broken-variant runs of the default check): it fails for a
  threshold of 0 (only through the 2 abstain cases), temperature 1 or 3, the M2 model,
  int8 or 2-bit weights, no preemphasis, a changed log-mel normalisation, swapped cicada and katydid
  labels, and a removed never-name list. It does not prove front-end correctness beyond
  these variants and the float32 log-mel probes, nor the threshold value beyond these
  2 abstain and 14 named cases. Attribution, source link and licence link for every
  fixture are in `apps/ios/pest-sound-checks/fixtures/NOTICE.md` and `reference.json`.

## Limits

- Public curated recordings only; a phone in a field hears quieter, farther,
  overlapping animals. Field performance UNMEASURED.
- Labels are per recording, not per window.
- Weakest named classes: other_bird, blackbird, raccoon, frog; insect family errors
  (grasshopper versus katydid versus cicada) are common.
- Rodents unsupported: Rattus research grade 14 observations with sound (12 licensed, 9
  observers), Mus musculus 1 (COMPUTED). Mosquito unsupported: HumBugDB mosquito clips
  come from 6 recording places (COMPUTED).
- Licence: non-commercial demo use only.

## Commands

Everything local (data, cache, checkpoints, fixtures, venv) lives under one directory
named by `OPENROVER_ML_DIR`; nothing there is committed, and the code stops with a
clear error when the variable is unset or points nowhere. Python 3.11, torch 2.7.0,
torchaudio 2.7.0, torchvision 0.22.0, coremltools 9.0. From this directory:

```
export OPENROVER_ML_DIR=<your ML directory>
PY="$OPENROVER_ML_DIR/venv/bin/python"
$PY -m unittest test_paths test_splits test_frontend_augment test_export
$PY fetch_inat.py                      # polite iNaturalist fetch (1 request per second)
$PY build_manifest.py --stage m2 && $PY dedup.py --stage m2
$PY build_manifest.py --stage m3       # regrouped, no-derivatives dropped, SYNTHETIC negatives
$PY train.py --stage m3 --name m3 --epochs 16 --steps_per_epoch 300
$PY compare_val.py                     # validation-only M3 versus M2 decision
$PY evaluate_app.py --stage m3 --name m3
$PY redteam.py --name m3
$PY export_coreml.py --stage m3 --name m3 --version pest-sound-m3
$PY make_sources.py
PEST_SOUND_FIXTURES="$OPENROVER_ML_DIR/runs/fixtures" ../../../apps/ios/pest-sound-checks/run.sh
```

Seeds (DESIGN): training 20261114, noise mixing 777, bootstrap 31, SYNTHETIC negatives
7101 (train) and 7102 (validation), red team 7199, iNaturalist observer split 0.
`efficientat/` is vendored from github.com/fschmid56/EfficientAT (MIT, commit
a425fdce92572e602a1d5634799bd9f1f2efa806), imports rewritten only. Earlier results are
kept in `results/m1_*.json` and `results/m2_*.json`.
