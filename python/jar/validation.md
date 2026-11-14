# Jar impulse counter: validation report

Module: BiteCount grain jar feeding-activity counter. Counts impulses per
minute from a phone recording of a grain jar, against a control jar.
Activity only. This module never claims species identification from a
feeding sound (Mankin 2000, USDA: insects of similarly sized species
could not be distinguished easily from each other by feeding sound).
It never claims the phone hears through soil.

Labels used throughout, no exceptions:
- PROVED: measured on data with known ground truth (synthetic impulses
  with known times, or control clips with known zero impulses).
- COMPUTED: measured on real recordings with no per-impulse ground truth
  (BugByte files, team jar recordings). Counts are reported. Accuracy is
  NOT claimed for these.

## Pipeline and parameters

1. Load WAV, resample to 48 kHz (phone recording rate).
2. Reflection-pad 1 s on each side (see the edge artifact note below).
3. Butterworth bandpass 1500 to 6000 Hz, 4th order, zero phase offline.
   The live browser version uses two causal RBJ bandpass biquads in
   series (f0 3000 Hz, Q 0.667), which approximate the same band. Counts
   from the two versions may differ by a few percent. That difference is
   expected and is stated here, not hidden.
4. Hilbert envelope, 5 ms smoothing, binned to 10 ms (max per bin).
5. Rolling threshold over a 1 s window: median + 8 * MAD, plus an
   absolute floor of 0.005 (full scale = 1.0) so digital silence never
   counts as activity. The threshold is computed on the full padded
   envelope BEFORE trimming (see the edge artifact note).
6. Peak detection with a 30 ms refractory period, so one bite is never
   counted twice. A 0.25 s safety margin is trimmed from each clip end.
   The per-minute rate is computed over the trimmed duration.

Runtime: about 3 s per 60 s clip on this VM (1.5 shared CPUs), including
synthetic signal generation. Counting alone is under 1 s per 60 s clip.

## PROVED validation: synthetic impulses with known ground truth

Method: synthetic jar audio built from damped sinusoid bursts (center
frequency uniform 2000 to 4500 Hz, decay time constant uniform 3 to 10
ms, duration 40 ms) embedded in a pink-plus-white noise background at
RMS 0.02. Two arrival modes: uniform (Poisson, minimum 50 ms gap so
ground truth is resolvable given the 30 ms refractory period) and burst
(feeding bouts of 3 to 8 impulses spaced 60 to 200 ms apart, which is
how real insects feed). SNR definition: 20*log10 of the impulse peak
amplitude divided by the background RMS, measured on the raw signal
before filtering. Each cell is a 60 s clip, mean over 5 seeds. A
detection matches a true impulse if it falls within 25 ms of it, greedy
one-to-one matching.

n: 26 cells x 5 seeds = 130 clips, 130 minutes of synthetic audio.
Groups: seeds are the groups; every number below is a mean over seeds,
with the standard deviation across seeds reported where it matters.

### Results table (mean over 5 seeds per cell)

| mode    | true rate/min | SNR dB | precision | recall | count err/min | false/min |
|---------|--------------:|-------:|----------:|-------:|--------------:|----------:|
| uniform | 0             | 12     | 1.000     | 1.000  | +0.0          | 0.00      |
| uniform | 30            | 0      | 1.000     | 0.745  | -7.4          | 0.00      |
| uniform | 30            | 6      | 1.000     | 1.000  | +0.0          | 0.00      |
| uniform | 30            | 12     | 1.000     | 1.000  | +0.0          | 0.00      |
| uniform | 30            | 20     | 1.000     | 1.000  | +0.0          | 0.00      |
| uniform | 120           | 0      | 1.000     | 0.706  | -32.4         | 0.00      |
| uniform | 120           | 6      | 1.000     | 1.000  | +0.0          | 0.00      |
| uniform | 120           | 12     | 1.000     | 1.000  | +0.0          | 0.00      |
| uniform | 120           | 20     | 1.000     | 1.000  | +0.0          | 0.00      |
| uniform | 300           | 0      | 1.000     | 0.645  | -85.2         | 0.00      |
| uniform | 300           | 6      | 1.000     | 0.999  | -0.2          | 0.00      |
| uniform | 300           | 12     | 1.000     | 1.000  | +0.0          | 0.00      |
| uniform | 300           | 20     | 1.000     | 1.000  | +0.0          | 0.00      |
| burst   | 0             | 12     | 1.000     | 1.000  | +0.0          | 0.00      |
| burst   | 30            | 0      | 1.000     | 0.623  | -13.0         | 0.00      |
| burst   | 30            | 6      | 1.000     | 0.994  | -0.2          | 0.00      |
| burst   | 30            | 12     | 1.000     | 0.994  | -0.2          | 0.00      |
| burst   | 30            | 20     | 1.000     | 0.994  | -0.2          | 0.00      |
| burst   | 120           | 0      | 1.000     | 0.561  | -60.8         | 0.00      |
| burst   | 120           | 6      | 1.000     | 0.941  | -8.4          | 0.00      |
| burst   | 120           | 12     | 1.000     | 0.942  | -8.2          | 0.00      |
| burst   | 120           | 20     | 1.000     | 0.942  | -8.2          | 0.00      |
| burst   | 300           | 0      | 1.000     | 0.468  | -180.0        | 0.00      |
| burst   | 300           | 6      | 1.000     | 0.876  | -42.0         | 0.00      |
| burst   | 300           | 12     | 1.000     | 0.884  | -39.2         | 0.00      |
| burst   | 300           | 20     | 1.000     | 0.883  | -39.6         | 0.00      |

Standard deviations across the 5 seeds: precision std 0.000 in every
cell. Recall std 0.000 in uniform mode at SNR 6 dB and above, 0.032 to
0.033 in burst mode at 120/min, 0.007 to 0.008 in burst mode at
300/min. Count error std: 0.0 in uniform mode at SNR 6 dB and above,
4.4 to 4.6 per minute in burst mode at 120/min, 1.9 to 2.0 per minute
in burst mode at 300/min. Full per-cell numbers with std are in
validation_synth.json.

### What these numbers mean

- Precision is 1.000 in every cell, and the false alarm rate is 0.00
  per minute on all 10 control clips (600 s of synthetic background,
  5 seeds x 2 modes). The detector does not invent impulses out of
  quiet-room noise. This is the number that makes the control jar
  comparison meaningful on stage.
- At SNR 6 dB and above, recall is 0.999 to 1.000 in uniform mode at
  all rates, and 0.876 to 0.994 in burst mode. Count error is within
  0.2 per minute in uniform mode, and within 8 per minute in burst
  mode up to 120/min.
- Two honest limits, both measured, both go on the slide:
  1. At 0 dB SNR (impulse peak equal to background RMS), recall falls
     to 0.47 to 0.75. Impulses at or below the background level are
     missed. The detector needs impulses at least about 6 dB above
     background RMS for reliable counting. The quiet box in the
     recording protocol exists to keep the background low.
  2. In burst mode at 300/min, the counter undercounts by about 39 to
     42 per minute (about 13 percent), because impulses inside a dense
     feeding bout merge in the envelope. Rolling vs global threshold
     was tested directly and made no difference (both gave recall
     0.81 to 0.82 at burst 300/min in a 30 s check), so the merging
     is an envelope and refractory effect, not a threshold artifact.
     At the rates a mealworm jar is likely to produce (tens to low
     hundreds per minute), this saturation is a small effect.
- The synthetic model is a model, not reality. Real feeding impulses
  vary more than damped sinusoids, real rooms have non-stationary
  transients, and the phone mic response is not flat. The synthetic
  validation proves the detector works on known signals. The team jar
  recordings tonight are the real test, and the infested vs control
  comparison is the result that matters.

## The edge artifact, found and fixed (PROVED)

During validation, the first version of the detector showed about 3.4
false alarms per minute on control clips. Investigation found two
separate edge effects, both fixed and both re-verified:

1. Hilbert edge artifact: the Hilbert transform treats the clip as
   periodic, so the start/end discontinuity elevates the envelope for
   about 0.6 s at each end. Fix: 1 s reflection padding on each side
   before filtering, so the signal is continuous at the boundary.
2. Threshold edge effect: the rolling median/MAD threshold was
   computed AFTER trimming, and median_filter with mode="nearest"
   shrinks the MAD near an array edge (repeated edge values), which
   depresses the threshold and manufactures false alarms just inside
   the trim boundary. Fix: compute the threshold on the full padded
   envelope BEFORE trimming, so every bin in the analysis window has a
   full 1 s of real context on both sides.

After both fixes, all 10 synthetic control clips (5 seeds x 2 modes,
600 s total) read exactly 0 impulses. The fix was verified, not
assumed: the control clips were re-run after each change.

## COMPUTED counts on BugByte Category A (real insect recordings)

BugByte (Mankin, USDA ARS, Ag Data Commons) is the only public dataset
of stored-product pest sounds: 95 recordings, about 23 minutes total.
The full zip was not downloadable (the Ag Data Commons CKAN API now
redirects to a landing page), so all 12 Category A recordings were
downloaded individually from the ARS sound library page
(ars.usda.gov, ARSUserFiles/3559) and saved in data/bugbyte/.

No per-impulse ground truth exists for these files, so NO accuracy is
claimed here. Counts only, per file, per sensor. Counts are NOT
comparable across sensor types: an accelerometer, a piezo disk, a PVDF
film, an ultrasonic sensor, and a microphone hear the same insect
differently.

| file | species and substrate | sensor | dur (s) | n | per min |
|------|----------------------|--------|--------:|---:|--------:|
| dfaccs11.wav | Plodia larvae, dog food | accelerometer | 30.0 | 80 | 166.8 |
| piezimm1.wav | single Plodia larva, dog food | piezo disk | 10.0 | 8 | 50.6 |
| pvdfrw1.wav | Sitophilus oryzae larvae, wheat | PVDF film | 10.0 | 20 | 126.4 |
| accelrw.wav | S. oryzae larvae, wheat | accelerometer | 10.0 | 19 | 120.1 |
| piezorw1.wav | S. oryzae larvae, wheat | piezo disk | 10.0 | 17 | 107.5 |
| sz-lm3r1_f3-0s.wav | S. zeamais larvae, maize | microphone | 20.9 | 28 | 82.4 |
| sza-mar1f5-0s.wav | S. zeamais adults, maize | microphone | 18.7 | 90 | 296.9 |
| ptr-l-m4r2f4-2s.wav | Prostephanus truncatus larvae, maize | microphone | 18.6 | 82 | 272.1 |
| ptr_adu1-72s.wav | P. truncatus adults, maize | microphone | 21.0 | 25 | 73.1 |
| roachmoves_m54524.wav | German cockroach, arena | microphone | 35.4 | 80 | 137.7 |
| w30khzrw1.wav | S. oryzae larvae, wheat | 30 kHz ultrasonic | 10.0 | 0 | 0.0 |
| w40khzrw1.wav | S. oryzae larvae, wheat | 40 kHz ultrasonic | 10.0 | 1 | 6.3 |

Notes:
- The microphone-recorded files (sz-lm3r1, sza-mar1f5, ptr-l,
  ptr_adu1, roachmoves) are the most relevant to a phone mic, and the
  counter finds 73 to 297 impulses per minute in them. That is the
  range the mealworm jar is expected to fall in.
- The single-larva file (piezimm1) gives the lowest count among the
  contact-sensor files (50.6/min), which is the expected direction:
  one larva makes fewer impulses than many larvae. A sanity check,
  not a calibration.
- The ultrasonic files read 0.0 and 6.3 per minute. That is the
  correct behavior, not a failure: their content is above 20 kHz,
  outside the 1.5 to 6 kHz band, so the bandpass rejects it. These two
  files act as an out-of-band negative control for the filter.
- Sample rates vary across files (10 kHz to 50 kHz). The counter
  resamples everything to 48 kHz before filtering. For the 10 kHz
  roach file, the effective band top is 5 kHz (Nyquist), and the
  bandpass clips accordingly. This is handled in code and stated here.

## What is still owed (tonight, by the team)

- Real jar recordings, per recording_protocol.md: interleaved
  infested and control sessions, same phone, same box, same night.
  Run: python3 jar_counter.py count jar_*.wav --json jar_counts.json
- The infested vs control comparison from those recordings is the
  result that goes on stage. Report both numbers, with n (sessions
  per jar) and the per-session numbers, never a single pooled average
  with the spread hidden.
- If the control jar counts high on real recordings, the box is
  leaking room noise. The protocol covers the fix. Do not raise the
  threshold to hide it.

## Files in this directory

- jar_counter.py: the offline counter, synthetic validation, BugByte
  report, spectrogram figures. Run python3 jar_counter.py --help.
- jar_live.html: the live browser demo. Open in Safari or Chrome,
  allow the mic, press Start listening. Same detector logic, causal
  biquad filters instead of zero-phase. Includes a synthetic test
  impulse button (labeled as synthetic, never insect data).
- recording_protocol.md: how to record the real jar audio tonight.
- validation.md: this file.
- validation_synth.json, validation_synth.txt: the PROVED numbers.
- bugbyte_counts.json: the COMPUTED BugByte numbers.
- data/bugbyte/: the 12 BugByte Category A WAV files (9.0 MB).
- data/synth_infested_120min.wav, data/synth_control.wav: 30 s
  synthetic demo clips (seed 7, burst mode, SNR 12 dB; control has
  zero impulses by construction).
- figures/: spectrograms with detected peaks for 3 BugByte files and
  the 2 synthetic clips. Every figure title states PROVED or COMPUTED.

## Do-not-pitch rules for this module

- Never claim species ID from a feeding sound. Mankin 2000.
- Never claim the phone hears through soil. The jar works because the
  insects are in grain next to a microphone, not because the phone
  hears underground.
- Never present synthetic validation numbers as real-insect accuracy.
  Synthetic proves the detector; the jar recordings prove the product.
- Never present BugByte counts as accuracy. BugByte has no ground
  truth labels. Counts only.
- Never pool BugByte counts across sensor types into one number.
- Never claim the live browser version and the offline Python version
  give identical counts. They use the same method with different
  filter implementations (causal biquad vs zero-phase Butterworth),
  and counts may differ by a few percent.
