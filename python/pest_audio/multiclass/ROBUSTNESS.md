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

## Results: pest-sound-m3 (step 2, COMPUTED, SYNTHETIC channel, `results/robustness_m3.json`)

Model m3 (temperature 1.162, threshold 0.69). Shares are correct / wrong / No call.

| condition | cricket | cicada | all named classes | non-animal named as animal |
|---|---|---|---|---|
| clean | 0.911 / 0.003 / 0.086 | 0.822 / 0.022 / 0.155 | 0.730 / 0.034 / 0.236 | 0.0091 (8 of 883) |
| B | 0.896 / 0.012 / 0.091 | 0.635 / 0.027 / 0.338 | 0.671 / 0.046 / 0.283 | 0.0079 (7 of 883) |
| L | 0.896 / 0.022 / 0.082 | 0.643 / 0.036 / 0.321 | 0.669 / 0.043 / 0.288 | 0.0057 (5 of 883) |
| R | 0.830 / 0.030 / 0.141 | 0.842 / 0.025 / 0.133 | 0.680 / 0.060 / 0.260 | 0.0034 (3 of 883) |
| N20 | 0.904 / 0.005 / 0.091 | 0.771 / 0.032 / 0.196 | 0.703 / 0.040 / 0.257 | 0.0125 (11 of 883) |
| N10 | 0.876 / 0.007 / 0.116 | 0.686 / 0.032 / 0.282 | 0.652 / 0.040 / 0.307 | 0.0181 (16 of 883) |
| N5 | 0.842 / 0.017 / 0.141 | 0.625 / 0.041 / 0.334 | 0.605 / 0.044 / 0.351 | 0.0079 (7 of 883) |
| N0 | 0.837 / 0.007 / 0.156 | 0.585 / 0.045 / 0.370 | 0.564 / 0.047 / 0.388 | 0.0125 (11 of 883) |
| B+N20 | 0.889 / 0.020 / 0.091 | 0.565 / 0.029 / 0.406 | 0.644 / 0.042 / 0.315 | 0.0091 (8 of 883) |
| B+N10 | 0.859 / 0.025 / 0.116 | 0.508 / 0.036 / 0.456 | 0.609 / 0.043 / 0.348 | 0.0068 (6 of 883) |
| B+N5 | 0.857 / 0.017 / 0.126 | 0.436 / 0.037 / 0.527 | 0.574 / 0.043 / 0.382 | 0.0125 (11 of 883) |
| B+N0 | 0.817 / 0.017 / 0.165 | 0.364 / 0.065 / 0.571 | 0.513 / 0.048 / 0.439 | 0.0147 (13 of 883) |
| full20 | 0.788 / 0.062 / 0.151 | 0.558 / 0.034 / 0.409 | 0.599 / 0.058 / 0.343 | 0.0113 (10 of 883) |
| full10 | 0.756 / 0.044 / 0.200 | 0.488 / 0.031 / 0.481 | 0.555 / 0.055 / 0.390 | 0.0125 (11 of 883) |
| full5 | 0.731 / 0.044 / 0.225 | 0.426 / 0.036 / 0.538 | 0.520 / 0.058 / 0.422 | 0.0102 (9 of 883) |
| full0 | 0.701 / 0.035 / 0.264 | 0.353 / 0.043 / 0.604 | 0.465 / 0.055 / 0.480 | 0.0034 (3 of 883) |

Windows: cricket 405, cicada 805, all named 3816, non-animal 883.
Animal names on non-animal inputs, summed over the 16 conditions: 139.
Share named correctly summed over the 15 non-clean conditions: cricket 12.4791, cicada 8.4857.

Most losses are No call rather than wrong names: under B plus N at 5 dB, cicada is named
correctly on 0.436 of windows, wrongly on 0.037 and abstains on 0.527 (COMPUTED). The band
limit alone already drops cicada from 0.822 to 0.635 (COMPUTED); many cicada recordings
carry energy above 8 kHz.

## Decision (step 3, 15:34 Central)

The keep-m3 test fails: under B plus N at 20 dB cricket is named correctly on 0.889 and
cicada on 0.565 of windows, both below 0.90 (COMPUTED). One candidate (`m4`) is trained:
the M3 recipe, splits and seed, plus training-split-only augmentation for the speaker
channel (band limit with high pass 200 to 450 Hz and low pass 6 to 10 kHz on half the
batch, random reverb RT60 0.2 to 0.7 s on 0.3 of the batch, gain low end extended from
minus 20 to minus 30 dB; DESIGN). Training noise is unchanged (ESC-50 folds 1 to 3,
LibriSpeech dev-clean, SYNTHETIC wind and babble), disjoint from the suite noise.

## Results: candidate m4 (COMPUTED, `results/m4_eval.json`, `results/robustness_m4.json`)

Clean test split (app windows, rules fit on validation: temperature 1.176, threshold 0.72,
never-name deer and wild boar): accuracy 0.8637, balanced accuracy 0.8306, macro F1 0.7795,
coverage 0.7567, accuracy when answering 0.9569 (COMPUTED). Suite:

| condition | cricket | cicada | all named classes | non-animal named as animal |
|---|---|---|---|---|
| clean | 0.894 / 0.007 / 0.099 | 0.830 / 0.009 / 0.162 | 0.708 / 0.035 / 0.256 | 0.0091 (8 of 883) |
| B | 0.864 / 0.007 / 0.128 | 0.743 / 0.031 / 0.226 | 0.680 / 0.041 / 0.280 | 0.0079 (7 of 883) |
| L | 0.874 / 0.017 / 0.109 | 0.759 / 0.007 / 0.234 | 0.693 / 0.029 / 0.278 | 0.0034 (3 of 883) |
| R | 0.869 / 0.005 / 0.126 | 0.866 / 0.009 / 0.126 | 0.701 / 0.040 / 0.260 | 0.0023 (2 of 883) |
| N20 | 0.889 / 0.007 / 0.104 | 0.774 / 0.005 / 0.221 | 0.678 / 0.034 / 0.288 | 0.0102 (9 of 883) |
| N10 | 0.876 / 0.007 / 0.116 | 0.674 / 0.015 / 0.311 | 0.621 / 0.037 / 0.342 | 0.0227 (20 of 883) |
| N5 | 0.825 / 0.022 / 0.153 | 0.605 / 0.020 / 0.375 | 0.571 / 0.038 / 0.391 | 0.0125 (11 of 883) |
| N0 | 0.810 / 0.007 / 0.183 | 0.515 / 0.038 / 0.446 | 0.501 / 0.047 / 0.452 | 0.0170 (15 of 883) |
| B+N20 | 0.867 / 0.017 / 0.116 | 0.665 / 0.014 / 0.322 | 0.657 / 0.034 / 0.309 | 0.0079 (7 of 883) |
| B+N10 | 0.842 / 0.015 / 0.143 | 0.583 / 0.014 / 0.404 | 0.620 / 0.036 / 0.344 | 0.0159 (14 of 883) |
| B+N5 | 0.844 / 0.012 / 0.143 | 0.515 / 0.017 / 0.467 | 0.585 / 0.036 / 0.379 | 0.0125 (11 of 883) |
| B+N0 | 0.795 / 0.017 / 0.188 | 0.431 / 0.042 / 0.527 | 0.520 / 0.043 / 0.437 | 0.0125 (11 of 883) |
| full20 | 0.859 / 0.015 / 0.126 | 0.686 / 0.021 / 0.293 | 0.652 / 0.042 / 0.306 | 0.0045 (4 of 883) |
| full10 | 0.827 / 0.015 / 0.158 | 0.593 / 0.016 / 0.391 | 0.605 / 0.038 / 0.356 | 0.0125 (11 of 883) |
| full5 | 0.790 / 0.022 / 0.188 | 0.544 / 0.030 / 0.426 | 0.570 / 0.042 / 0.388 | 0.0102 (9 of 883) |
| full0 | 0.758 / 0.022 / 0.220 | 0.455 / 0.029 / 0.517 | 0.509 / 0.040 / 0.451 | 0.0079 (7 of 883) |

Windows: cricket 405, cicada 805, all named 3816, non-animal 883.
Animal names on non-animal inputs, summed over the 16 conditions: 149.
Share named correctly summed over the 15 non-clean conditions: cricket 12.5902, cicada 9.4074.

## Acceptance (pre-registered rule, `results/acceptance_m4.json`, COMPUTED)

| rule | m4 | needed | result |
|---|---|---|---|
| 1 clean accuracy when answering | 0.9569 | at least 0.9488 | pass |
| 1 clean coverage | 0.7567 | at least 0.7362 | pass |
| 2 animal names on non-animal inputs, 16 conditions | 149 | fewer than m3's 139 | fail |
| 3 cricket: summed correct over 15 stress conditions; B plus N 5 dB | 12.5902; 0.8444 | above 12.4791; at least 0.8568 | fail (B plus N 5 dB lower) |
| 3 cicada: summed correct over 15 stress conditions; B plus N 5 dB | 9.4074; 0.5155 | above 8.4857; at least 0.4360 | pass |
| 4 over-the-air bench | NOT RUN | names cricket and cicada | not run: the bench speaker and microphone are disconnected and the owner muted the built-in speakers on purpose |

**Decision: m4 rejected by the pre-registered rule, m3 kept.** m4 misses rule 2 (149
against 139 animal names on non-animal inputs) and the cricket part of rule 3 (0.844 against
0.857 under B plus N at 5 dB), so the rule as written rejects it. Those two differences are
within noise (see Independent verification): they do not show that m4 is worse on cricket
or on non-animal names. The only clear difference is cicada through the speaker band
limit, in m4's favour. No export; the bundled model stays `pest-sound-m3`.

What this means for the shoot, inside the simulation only (no real speaker was tested): with
m3, under the band limit plus unseen noise, cricket windows are named correctly on 0.889
[0.855, 0.916] at 20 dB, 0.859 [0.822, 0.890] at 10 dB and 0.857 [0.819, 0.888] at 5 dB;
cicada on 0.565 [0.531, 0.599], 0.508 [0.474, 0.542] and 0.436 [0.402, 0.471] (Wilson 95
percent intervals per window, COMPUTED by the independent verifier). Cricket is the safer
demo clip on this evidence; most cicada misses are No call.

## Independent verification

Report: `/private/tmp/openrover-port-build/audio-verify/robustness-verify.md` (run from a
detached checkout of 968e640, no audio played). Verdict: evidence sound, with caveats. All
numbers in this section are COMPUTED by the independent verifier.

- Pre-registration holds: ROBUSTNESS.md was committed before the code and the results; the
  only later change to the rule text was the condition count fix (15 to 16) 64 s later,
  before any result. No leakage: the suite noise never reached training. Every rerun
  condition reproduces the committed JSON exactly.
- m4 and m3 cannot be told apart on the two rules that rejected m4:
  - Rule 2: 149 against 139 animal names out of 14,128 non-animal window conditions (883
    windows times 16); difference plus 10, Poisson 95 percent interval minus 23 to plus 43.
  - Cricket under B plus N at 5 dB: 342 of 405 against 347 of 405; difference minus 0.012,
    95 percent interval minus 0.061 to plus 0.037.
  - The rule as written (strictly fewer, no lower) still rejects m4; "rejected by the
    pre-registered rule" is right, "m4 is worse" is not supported.
- Cicada is the only clear difference, in m4's favour: plus 0.108 under B, plus 0.099 under
  B plus N 20 dB, plus 0.075 under B plus N 10 dB, plus 0.080 under B plus N 5 dB; every
  unpaired 95 percent interval excludes 0 (lowest bound plus 0.026). These are window-level
  intervals; windows cluster within recordings, so true intervals are wider.

Limits of the suite (from the same report):
- No real speaker evidence: rule 4 (over the air) was not run.
- The level drop steps do not lower the SNR: SNR is measured on the attenuated signal, so
  the minus 20 dB and minus 12 dB gains change only absolute level and do not model
  distance; distance in noise is represented only by the fixed SNR steps.
- Signal power is taken over the whole 5 s window, so during a sparse call the SNR is
  higher than stated.
- The cricket and cicada shares pool 119 and 247 recordings (405 and 805 windows) and say
  nothing about the one clip that will be played.
- Recordist overlap between test and train: cricket, 27 of 62 InsectSet66 test recordings
  share a recordist with train and 20 share a session code (ASSUMED meaning of the code);
  cicada, 77 of 165 share a recordist.
- One seeded noise draw per condition.

## Addendum: candidate m5 (pre-registered Sat Nov 14, 17:55 Central, before training)

Owner's request: train again tonight and hand the model to the phone only if it is better.
Written and committed before m5 starts training; nothing below has been measured for m5.

**What m3 and m4 taught us.** Under the speaker band limit plus unseen noise m3 holds
cricket (0.889, 0.859, 0.857 at 20, 10, 5 dB) but cicada collapses (0.565, 0.508, 0.436),
mostly to No call (COMPUTED). m4 (m3 recipe plus speaker band, reverb and level-drop
augmentation) raised cicada under the band limit by plus 0.075 to plus 0.108 with every
interval excluding 0, while its cricket and non-animal differences were inside noise
(COMPUTED by the independent verifier). m4 itself is not eligible: its test numbers were
already read under the earlier rule.

**The one change.** m5 is the m4 recipe retrained from scratch with a new seed (20261115
instead of 20261114): the speaker channel augmentation (band limit high pass 200 to 450 Hz
and low pass 6 to 10 kHz on half of each batch, reverb RT60 0.2 to 0.7 s on 0.3, gain low
end minus 30 dB), training noise unchanged and disjoint from the suite noise, same M3
splits, 16 epochs of 300 steps, validation macro F1 selects the epoch. Reason: it is the
only change with a measured, clearly real benefit for the demo failure (cicada through a
small speaker); a fresh seed makes the result an independent replication rather than a
reread of m4. Honest expectation: the cicada gain probably replicates; whether everything
else stays within the margins below is uncertain, and "m3 stays" is an acceptable result.

**Procedure.** Temperature, threshold and never-name refit on validation only
(`evaluate_app.py`, same rules as m3), then one read of the test split, the 16-condition
suite (`robustness.py`, same seeds, so m3 and m5 see identical windows and noise draws),
and the independent verifier's 315-probe non-animal family (seed 4747, script unchanged).

**Acceptance rule for m5 versus m3 (all must hold; DESIGN margins):**
1. Clean test split, app windows: accuracy when answering at least 0.9488 (m3 0.9588 minus
   0.01), coverage at least 0.7362 (m3 0.7662 minus 0.03), macro F1 at least 0.7590 (m3
   0.7790 minus 0.02).
2. Non-animal false names: on the verifier's 315-probe family no more animal or insect
   names than m3 (10, COMPUTED by the verifier); summed over the 16 suite conditions at most
   160 (m3 139 plus 15 percent, about the width of the Poisson interval seen for m4).
3. Stress gain: cicada windows named correctly under band limit plus noise at 20, 10 and 5
   dB pooled, m5 minus m3, paired bootstrap over recordings (1000 resamples, seed 31), 95
   percent lower bound above 0. Cricket under the same pooled conditions: lower bound above
   minus 0.03 (non-inferiority).
4. Never-name set unchanged: the validation refit must give exactly deer and wild boar.
5. Hand-off checks green: Core ML parity, `apps/ios/pest-sound-checks/run.sh`, the sound
   model tests, RoverLogic tests and the controller tests including the Core ML integration
   class.

The over-the-air bench cannot run tonight (devices disconnected, speakers muted by the
owner); it is recorded as NOT RUN and an install still needs the owner's own check.

**Tie or failure:** any rule missed, or any rule that cannot be evaluated in time, keeps
m3. **Time box (Eastern clock on this laptop):** training starts by 19:05 and is expected
to end near 19:50; if it has not finished by 20:20 the run stops and the best checkpoint by
validation macro F1 so far is evaluated instead (stated in the report). Decision reported
by 21:30 Eastern (20:30 Central).

### m5 results and decision (Sat Nov 14, 19:46 Eastern)

m5 trained 16 epochs at about 155 s per epoch on this Mac (best epoch 11 by validation
macro F1 0.7729). Rules refit on validation only: temperature 1.190, threshold 0.68,
never-name deer and wild boar. One test read, suite and probes (COMPUTED;
`results/m5_eval.json`, `results/robustness_m5.json`, `results/probes315_m3_m5.json`,
`results/acceptance_m5.json`).

| rule | m5 | needed | result |
|---|---|---|---|
| 1 clean accuracy when answering | 0.9577 [0.9464, 0.9677] | at least 0.9488 | pass |
| 1 clean coverage | 0.7770 [0.7564, 0.7970] | at least 0.7362 | pass |
| 1 clean macro F1 | 0.7812 [0.7451, 0.8022] | at least 0.7590 | pass |
| 2 animal names on the 315-probe family | 8 | at most m3's 10 | pass |
| 2 animal names on non-animal inputs, 16 suite conditions | 178 | at most 160 (m3 139) | **fail** |
| 3 cicada, band limit plus 20, 10, 5 dB pooled, paired over 247 recordings | 0.6095 versus 0.5031, difference plus 0.1064 [plus 0.0805, plus 0.1323] | lower bound above 0 | pass |
| 3 cricket, same conditions, paired over 119 recordings | 0.8584 versus 0.8683, difference minus 0.0099 [minus 0.0264, plus 0.0063] | lower bound above minus 0.03 | pass |
| 4 never-name set | deer, wild boar | unchanged | pass |
| 5 hand-off checks | not run (the candidate already failed rule 2) | all green | not run |

Brackets: 95 percent bootstrap over recordings (seed 31). Suite non-animal names per
condition for m5: clean 9, B 7, L 3, R 6, N 15, 18, 13, 15, B plus N 12, 16, 14, 11, full 10,
14, 8, 7 (COMPUTED). m5 minus m3 is plus 39 names out of 14,128 non-animal window
conditions; a rough Poisson 95 percent interval for the difference is about plus 4 to plus
74 (COMPUTED from the two counts), so this increase is probably real, mostly under additive
noise without the band limit.

**Decision: m5 rejected, m3 stays.** m5 replicates the cicada gain through the speaker band
limit (clearly outside the interval) and is non-inferior on cricket and on the clean test
split, but it names an animal on non-animal inputs more often under noise, beyond the
pre-registered 160. The rule is not changed after the fact. No export; the bundled model
remains `pest-sound-m3`.
