# Outdoor robustness suite (pre-registered)

Purpose: decide whether `pest-sound-m3` holds up when a recorded cricket or cicada clip
plays from a small speaker on a campus lawn, and whether a retrain is justified. Written
and committed before any suite number exists; the code is `robustness.py`. All settings
below are DESIGN unless marked otherwise. Results are SYNTHETIC channel simulations on
public recordings, scored with the app pipeline on a Mac; they are not phone results and
not field results.

## Inputs

- Signal windows: app windows (non-overlapping 5 s from the start, at most 6 per file,
  a clip of at most 5 s centre padded) of every file in the M3 test split, the same
  windows as the M3 headline. Cricket and cicada test windows are reported separately;
  "all named classes" means every foreground class the app can name (all classes
  except the background classes and the never-name classes deer and wild boar).
- Non-animal inputs: app windows of every M3 test file whose class is a background class
  (rain, wind, machinery, human, other_background).
- Scoring: the shipped app rule, temperature 1.162, threshold 0.69, never-name deer and
  wild boar, each window scored alone (the M3 headline unit).

## Unseen noise (additive)

Local non-animal recordings from the M3 test split. They were never used for training,
for training noise, for validation, or to choose any rule: M3 trained on ESC-50 folds 1
to 3 and LibriSpeech dev-clean only, and its rules came from fold 4 and dev-clean
validation speakers. Four types:

| type | files (M3 test split) | why unseen |
|---|---|---|
| wind | ESC-50 fold 5 `wind` (8 clips) | fold 5 is the test fold |
| engine or traffic | ESC-50 fold 5 `engine`, `train`, `airplane`, `helicopter` (32 clips) | test fold |
| speech babble | LibriSpeech test-clean, 4 random utterances from different speakers summed per draw (160 utterances, 40 speakers) | test-clean speakers are disjoint from dev-clean |
| footsteps or rustle | ESC-50 fold 5 `footsteps` (8 clips) | test fold |

Each signal window gets one noise draw: type chosen round robin by window index, file and
crop chosen with a seeded generator (seed 4100 plus the condition index). A non-animal
input never gets noise from its own file. SNR is measured on the processed signal and the
noise crop before mixing; the mixture is scaled down to peak 0.999, never clipped.

## Channel (signal path only; noise is added at the microphone, unfiltered)

- B, small speaker band limit: high pass 300 Hz, low pass 8 kHz (brick wall FFT).
- L, level drop with distance: minus 20 dB gain (about ten times the distance, DESIGN).
- R, mild reverb: convolution with a seeded exponentially decaying noise impulse response,
  RT60 0.4 s, direct path kept, wet energy minus 6 dB relative to dry (seed 4200).
- Order: band limit, then reverb, then level, then noise.

## Conditions

clean; B; L; R; N at 20, 10, 5, 0 dB; B plus N at 20, 10, 5, 0 dB; full (B plus R plus L
of minus 12 dB plus N) at 20, 10, 5, 0 dB. 16 conditions (corrected before any result
existed: the first commit miscounted them as 15).

## Metrics, per condition

- Cricket test windows, cicada test windows, all named-class windows: share named
  correctly, share named wrongly (any other class named), share No call.
- Non-animal inputs: share named as an animal (any foreground class named).

## Decision for m3 (step 3)

Keep m3 and stop if cricket and cicada each stay named correctly on at least 0.90 of
windows under B plus N at 20, 10 and 5 dB, and the non-animal animal-name share does not
rise under those conditions relative to clean (by more than 0.005, DESIGN tolerance for
the 2 decimal noise of one draw). Otherwise train one candidate.

## Acceptance rule for any new model (fixed now)

A candidate replaces m3 only if all hold:
1. Clean test split, app windows, its own validation-fit rules: accuracy when answering
   at least m3 minus 0.01 (m3: 0.9588, COMPUTED) and coverage at least m3 minus 0.03 (m3:
   0.7662, COMPUTED).
2. Strictly fewer animal names on non-animal inputs than m3, summed over all 16 suite
   conditions.
3. Better on the stress suite for cricket and cicada: higher share named correctly summed
   over the 15 non-clean conditions, for each of the two classes, and no lower share
   named correctly than m3 under B plus N at 5 dB for either.
4. The over-the-air bench (Jabra SPEAK 510 speaker to Anker PowerConf C200 microphone, 9 s
   clips at peak 0.5 full scale, the setup in the earlier demo bench) still names cricket
   and cicada.

Candidate training (if needed): same M3 splits and recipe, plus training-split-only
augmentations for the speaker channel (band limit, reverb, level drop); training noise
stays ESC-50 folds 1 to 3 and LibriSpeech dev-clean, disjoint from the suite noise;
temperature, threshold and never-name re-fit on validation only; one test read.
