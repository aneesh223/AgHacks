# Challenge 1 scored core: TREAT / HOLD / STOP gate evaluation

CitrusFarm stand-in. Organizer data replaces this stand-in through
the same driver (`run_challenge1.py --organizer-dir`) when it
arrives, and is primary when supplied. Organizer data is still
absent: nothing in this file is a result on organizer data.

## Current headline (local replay, Fri Nov 13, 2026)

Source for every number in this section, unless stated otherwise:
`results/integrity_followup_summary.json` (label COMPUTED, local
replay evidence). These are local replay checks on public
CitrusFarm data, not phone, hardware, or organizer results.

Data labels (same summary, `data_labels`): ground truth MEASURED
(CitrusFarm RTK-derived positions); wheel odometry MEASURED; GPS
noise, LiDAR confidence, and fault injection SYNTHETIC. There is no
independent IMU stream: `imu_drift` is SYNTHETIC corruption of the
odometry propagation increments, not a measured IMU fault.

Fixed for every row below: tolerance 5.0 m (DESIGN), interval
multiplier 5.15 (DESIGN), n = 36 targets per run. Coverage is the
fraction of held-out steps whose true error lies inside err95
(target 0.95); n steps is its sample size.

### Main finding: conservative refusal, not targeting success

Every updated main row (all 24 scenario by mode rows in each of the
three updated matrices, and all 24 rows of the strict gate-only
diagnostic) treats 0 of 36 targets and STOPs 36 of 36. The
wrong-target rate is therefore n/a (0 treated), NOT 0. No target
was treated, so no claim about treating the right target is
possible. This is the gate refusing, which is safe but not useful
targeting; live utility is UNMEASURED.

There is no calibration guarantee. The 5.15 multiplier was fitted
on CitrusFarm sequence 01 scored time, so the sequence 01 baseline
coverage 0.950497 is a fit, not a validation. On independent
sequence 03 the same multiplier gives baseline quarantine coverage
0.733917 (n = 15078 steps), below the 0.95 target.

### Headline table (quarantine mode, baseline scenario)

| row | segment type | input dir (`datasets/citrusfarm/`) | treat | wrong-target | coverage (n steps) |
|---|---|---|---|---|---|
| 1. Reproduced original seq01 baseline (pre-patch code) | retrospective | `organizer_csv_legacy_01` | 36/36 (1.000) | 1/36 (0.028) | 0.102 (10868) |
| 2. Strict fixed-gate-only, exact legacy traces, targets, seeds | retrospective attribution | legacy traces from row 1 | 0/36 (0.000) | 0/0, n/a (0 treated) | 0.950 (10868) |
| 3. Full updated evaluator, legacy-input seq01 | retrospective | `organizer_csv_legacy_01` | 0/36 (0.000) | 0/0, n/a (0 treated) | 0.950 (10868) |
| 4. Corrected-converter seq01 diagnostic | retrospective diagnostic | `organizer_csv` | 0/36 (0.000) | 0/0, n/a (0 treated) | 0.953 (10868) |
| 5. Independent seq03 | independent | `organizer_csv_03` | 0/36 (0.000) | 0/0, n/a (0 treated) | 0.734 (15078) |

Labels: all counts and coverages COMPUTED; tolerance 5.0 m DESIGN.
Sources: row 1 `historical_reproduced_before`; row 2
`strict_gate_only_diagnostic.rows`; rows 3, 4, 5
`updated_matrices` keys `post-legacy01`, `post-corrected01`,
`heldout03`. Exact baseline quarantine coverages: 0.102411,
0.950497, 0.950497, 0.952613, 0.733917. Row 1 matches the
historical pre-patch table further down (1/36, coverage 0.102).

Retrospective means sequence 01: the 5.15 multiplier was fitted
there, so rows 1 to 4 cannot validate calibration. Row 5 is the
only independent evaluation segment. Its code, numerical rules, and
inputs were hash-frozen at 2026-11-14T05:17:53Z (Fri Nov 13, 23:17
CT, `source_freeze` in the summary) before the first sequence 03
eval, and the source hashes were unchanged across all three full
matrices. No tuning after the sequence 03 eval: the 5.15 factor and
the consistency threshold rule are unchanged. Per-sequence
calibration (propagation sigma, consistency threshold) is fitted on
the [0, 200 s) prefix only, per the frozen protocol.

Range across all scenarios, quarantine mode, COMPUTED (treat 0/36
in every row): coverage 0.900 to 0.951 (row 3), 0.902 to 0.954
(row 4), 0.733 to 0.755 (row 5). Sequence 03 naive mode coverage is
0.352 to 0.391 and odometry mode 0.072 to 0.248, n = 15078 each.
Sequence 03 baseline quarantine mean err95 8.50 m against mean true
error 3.68 m; unscaled coverage there 0.323.

Baseline scenario, other modes (COMPUTED, treat and coverage):

| row | naive treat | naive wrong | naive coverage | odometry treat | odometry coverage |
|---|---|---|---|---|---|
| 1 | 36/36 | 17/36 (0.472) | 0.094 | 0/36 | 0.000 |
| 2 | 0/36 | n/a (0 treated) | 0.809 | 0/36 | 0.163 |
| 3 | 0/36 | n/a (0 treated) | 0.809 | 0/36 | 0.163 |
| 4 | 0/36 | n/a (0 treated) | 0.814 | 0/36 | 0.163 |
| 5 | 0/36 | n/a (0 treated) | 0.352 | 0/36 | 0.216 |

### Before / after attribution (what changed between rows)

- Row 1 to row 2 isolates the gate changes (the frozen `gate.py`,
  including rule 2b, with the 5.15 multiplier). Row 2 re-applies
  the frozen gate to the exact old
  filter and fault traces, the exact original targets, and the old
  per-mode seeds (2000, 2001, 2002 for baseline). No consistency
  monitor is applied. 0 treats happened while GPS was quarantined
  in every row (`new_gps_quarantined_treats`). Limitation: the
  original first target is at 199.982661 s, before the 200 s
  calibration cutoff, so row 2 is retrospective attribution only,
  not the corrected evaluator headline.
- Row 2 to row 3 adds the corrected evaluator. It keeps the
  scheduled times and split boundaries but picks the first sample
  at or after each scheduled time: COMPUTED 22 of 36 target
  samples differ, maximum time shift 0.129908 s, maximum target
  coordinate shift 0.158891 m (first target now 200.096338 s). It
  also uses one shared seed per scenario across modes (fixing the
  old unfair per-mode seeds) and adds the GPS / odometry
  consistency monitor. Actual target coordinates and injected noisy
  traces are therefore NOT claimed unchanged across the full old
  and new evaluators.
- Rows 1 to 3 all use the exact legacy inputs, so no preprocessing
  improvement is credited to the gate fixes.
- Row 4 is a separate converter diagnostic. The corrected converter
  uses a same-clock window for the frame-rotation fit: sequence 01
  yaw 1.3388126454 deg (original) vs 1.6111197108 deg (corrected),
  COMPUTED (`preprocessing_delta`). Maximum odometry increment
  change 0.00133 m; row count unchanged; ground truth, GPS, LiDAR,
  and loop closure CSVs byte-identical.

### Fault outcomes (quarantine mode, detection latency)

Latency counts only an eligible NEW quarantine onset inside the
fault window (window starts 500 s, SYNTHETIC faults). COMPUTED.

| fault | seq01 legacy (row 3) | seq01 corrected (row 4) | seq03 (row 5) |
|---|---|---|---|
| GPS denial (10, 30, 60 s) | 2.072 s, stale | 2.072 s, stale | 1.968 s, stale |
| GPS multipath 60 s | 0.966 s, self report | 0.966 s, self report | 0.968 s, self report |
| Odometry blackout 60 s | 0.073 s, self report | 0.073 s, self report | no eligible new onset |
| Wheel slip 60 s | not detected | not detected | eligible new onset 36.968 s, GPS / odometry disagreement |
| IMU drift 60 s (SYNTHETIC increments) | not detected | not detected | eligible new onset 36.968 s, GPS / odometry disagreement |
| Onsets with no injected fault, per run | 0 in every run | 0 in every run | 19 baseline; 17 to 19 in fault runs |

Read the sequence 03 slip and drift rows as an eligible new onset,
not an identified fault. The no-fault sequence 03 baseline already
raises 19 recurrent odometry disagreement / quarantine onsets, and
its corresponding onset is at 539.965 s, against 536.968 s in the
slip and drift runs (onset times from the local audit copy of the
sequence 03 `challenge1.json`, not committed). A 3 s earlier
onset on top of a recurring flag is not clean fault-specific
detection. The baseline counts are onsets relative to no injected
fault, not certified physical false positives: the MEASURED
CitrusFarm odometry has real drift, so some disagreement may be
genuine. The prefix-fitted consistency thresholds are large
(COMPUTED 79.0 m on seq01 legacy, 79.2 m corrected, 64.9 m on
seq03), so only gross disagreement can flag. On sequence 01 wheel
slip and drift remain undetected.

### Current limitations

- Every updated main row refuses every target, so the gate has
  shown no useful TREAT behavior on CitrusFarm; the wrong-target
  rate is n/a, not measured as good.
- Calibration does not transfer: 0.950497 on the fitted sequence,
  0.733917 on independent sequence 03.
- Two public CitrusFarm sequences only; organizer data, phone,
  physical ranging, hardware, and treatment are UNTESTED.
- Slip and drift detection is not established (see above).
- No new algorithm is proposed here; open items stay in the
  historical recommendations below.

Verification (COMPUTED): unit suite 140 tests run, 0 skipped, PASS,
independently rerun (`unit_verification` in the summary).
Public input URLs and SHA256 checksums are in the summary
(`downloads`). Commands to reproduce: `README.md`, "Challenge 1
scored-core eval".

## Pre-registration: held-out sequences 02, 04, 05, 06, 07 (Sat Nov 14, 2026)

Written before any conversion or eval of these sequences. Purpose:
more held-out evidence for the frozen evaluator, not a new method.
Sequence 01 is tuning only and excluded; sequence 03 stays reported
separately (row 5 above) and is not pooled here.

Inputs (`data/citrusfarm/`, raw gt.csv plus odom bag; base bags
ignored). Duration is gt.csv last minus first timestamp (COMPUTED):

| seq | raw files | duration |
|---|---|---|
| 02 | `02_13B_Jackal/gt.csv`, `odom_2023-07-18-14-51-21.bag` | 444.6 s |
| 04 | `04_13D_Jackal/gt.csv`, `odom_2023-07-18-14-25-34.bag` | 769.3 s |
| 05 | `05_13D_Jackal/gt.csv`, `odom_2023-07-16-17-05-13.bag` | 759.2 s |
| 06 | `06_14B_Jackal/gt.csv`, `odom_2023-07-18-14-29-35.bag` | 302.3 s |
| 07 | `07_14B_Jackal/gt.csv`, `odom_2023-07-16-18-31-20.bag` | 1013.7 s |

Frozen settings, unchanged from sequence 03: tolerance 5.0 m
(DESIGN), interval multiplier 5.15 (DESIGN), calibration [0, 200 s)
(DESIGN), 36 targets every 30 s from 200 s to 1250 s (DESIGN),
fault windows 500 to 510, 530 or 560 s (DESIGN), scenario seed
2000 + 10 x index (DESIGN), converter seed 7 (DESIGN). Source hashes
are `source_freeze` (frozen_utc 2026-11-14T05:17:53Z) and are
rechecked before the first run. Sequence 03 was reconverted to
`/private/tmp/c1-prereg-conv03/` and all six output hashes,
including conversion_summary.json, match `organizer_csv_03`.

Feasibility (read from code, no eval run): `validate_schedule`
needs the run to reach 1250 + 2 x 10 = 1270 s (DESIGN) and every
fault window to end inside it, else it raises ValueError before any
scenario runs and writes no result files. Every duration above is
under 1270 s, so all five are expected to fail; 02 and 06 also end
before 510 s. They are still run once each and recorded as found.
The driver labels these inputs "lineage unknown" (no alias for 02
to 07); stream labels still come from conversion_summary.json.

Commands per sequence NN with tag T (13B, 13D, 14B) and odom bag B:

```
cd datasets/citrusfarm && ../../.venv/bin/python convert_citrusfarm.py --gt ../../data/citrusfarm/NN_T_Jackal/gt.csv --odom ../../data/citrusfarm/NN_T_Jackal/B --out organizer_csv_NN --sequence citrusfarm_NN_T_Jackal
cd python/pocketnav && OUT=/private/tmp/c1-seqNN-$(date +%s) && mkdir -p $OUT && ../../.venv/bin/python run_challenge1.py --organizer-dir ../../datasets/citrusfarm/organizer_csv_NN --sequence citrusfarm_NN --output-dir $OUT > $OUT/run.log 2>&1; echo $? > $OUT/exit_code
```

Correction, Sat Nov 14 22:55 Central (review finding on pull request 20;
the block above is left as it was pre-registered): pasted into one shell as
written, the first line leaves the shell in `datasets/citrusfarm`, so the
second line's `cd python/pocketnav` fails. From the repo root, the same two
commands with each in its own subshell, as the convention in `AGENTS.md`
does it:

```
(cd datasets/citrusfarm && ../../.venv/bin/python convert_citrusfarm.py --gt ../../data/citrusfarm/NN_T_Jackal/gt.csv --odom ../../data/citrusfarm/NN_T_Jackal/B --out organizer_csv_NN --sequence citrusfarm_NN_T_Jackal)
(cd python/pocketnav && OUT=/private/tmp/c1-seqNN-$(date +%s) && mkdir -p $OUT && ../../.venv/bin/python run_challenge1.py --organizer-dir ../../datasets/citrusfarm/organizer_csv_NN --sequence citrusfarm_NN --output-dir $OUT > $OUT/run.log 2>&1; echo $? > $OUT/exit_code)
```

The commands, their arguments and the recorded results are unchanged.

Rules: one read per sequence; no reruns with different settings;
a sequence that cannot be converted or run with frozen code is
recorded as a failure (with its error text) and nothing is patched.
Committed copies go to `results/citrusfarm_heldout_02_07/seqNN/`:
run.log, exit_code, conversion_summary.json, and, if the run
succeeds, challenge1.json and challenge1.md (decisions.jsonl is
skipped: its rows are already in challenge1.json).

Metrics per sequence, main runs only (no loops, no sigma
diagnostic): treat count and wrong-target rate for quarantine,
naive and odometry modes (n/a when nothing treated, never 0); 95
percent coverage with n steps; ATE RMSE per mode for baseline and
each fault; detection latency per fault, listing undetected faults;
quarantine onsets with no injected fault. Pooled over sequences that
ran: treat and wrong counts summed, wrong-target rate = sum wrong /
sum treated; coverage = sum covered steps / sum steps (per sequence
also listed); ATE = sqrt(sum n_i x rmse_i^2 / sum n_i); latency per
sequence plus the count of sequences detecting each fault; unexplained
onsets summed. Failed sequences are counted and excluded from pools.

## Results: held-out sequences 02, 04, 05, 06, 07 (Sat Nov 14, 2026)

Run once each, exactly as pre-registered above (commit 88f57ba,
before any run). Source hashes (24 files plus the converter) matched
`source_freeze` before the first run and after the last (0
mismatches, COMPUTED). Outputs: `results/citrusfarm_heldout_02_07/`.

All five converted (exit 0) and all five evals failed in
`validate_schedule` (exit 1) before any scenario ran, so no metric
exists for any of them. Nothing was patched and nothing was rerun.

| seq | conversion | eval | error (verbatim) |
|---|---|---|---|
| 02 | exit 0, 4447 rows | exit 1 | scenario gps_outage_10s fault window ends at 510.0 s but the sequence ends at 444.6 s |
| 04 | exit 0, 7694 rows | exit 1 | sequence ends at 769.3 s; the target schedule plus HOLD budget needs 1270.0 s |
| 05 | exit 0, 7593 rows | exit 1 | sequence ends at 759.2 s; the target schedule plus HOLD budget needs 1270.0 s |
| 06 | exit 0, 3024 rows | exit 1 | scenario gps_outage_10s fault window ends at 510.0 s but the sequence ends at 302.3 s |
| 07 | exit 0, 10139 rows | exit 1 | sequence ends at 1013.7 s; the target schedule plus HOLD budget needs 1270.0 s |

Per sequence and pooled over the five, every pre-registered metric
(treat count, wrong-target rate, coverage, ATE RMSE, detection
latency, onsets with no injected fault) is UNMEASURED: 5 of 5 failed,
0 entered the pool. The frozen schedule (targets to 1250 s plus a
20 s HOLD budget, faults at 500 to 560 s, DESIGN) only fits
sequences of at least 1270 s; of the seven public sequences only 01
(1286.7 s, tuning) and 03 (1707.7 s) are that long (COMPUTED from
gt.csv). Sequence 03 therefore remains the only independent
held-out evaluation. Evidence from 02 to 07 would need a new,
separately pre-registered schedule, which is a protocol change for
the module owner and is not made here.

Deviations from the plan, files only: `run.log` and the conversion
log are committed as `run_log.txt` and `conversion_log.txt` because
`.gitignore` excludes `*.log` (contents unchanged), and
`conversion_exit_code` and `conversion_log.txt` are extra provenance
files not listed in the plan. "Unseen run" in the captions means a
different recording of the same CitrusFarm site, not an unseen farm.
The GPS denial latency is a staleness detection (fixes stopped
arriving). Raw and converted input hashes:
`results/citrusfarm_heldout_02_07/inputs_sha256.json`.

Candidate captions for a 15 second shot. None of them rests on
02 to 07; each cites a sequence 03 number (COMPUTED, quarantine
mode, SYNTHETIC faults, `integrity_followup_summary.json`,
`heldout03`), and none claims a right-tree treatment, because 0 of
36 targets were treated:

1. "On an unseen run the gate treated 0 of 36 targets at a 5 m
   tolerance: it refuses rather than guesses."
2. "When a simulated GPS cut stopped the fixes, the robot flagged GPS
   as stale in 2.0 seconds on an unseen run."
3. "Its 95 percent position bound held for 73 percent of 15,078
   steps on an unseen run, short of the 95 percent target, and we
   say so."

# HISTORICAL record (pre-patch results and patch notes)

Everything below this heading is retained history. Stale claims
are struck through with a reason, not deleted.

## Status after the integrity patches (Fri Nov 13, 2026, 23:10 CT)

Every number below this section is HISTORICAL: produced by the
pre-patch code, preserved in `results/challenge1/` (unchanged,
byte-identical to the imported copy), ~~and not reproduced in this
checkout. The patched eval has NOT been run on CitrusFarm: the
organizer-format CSVs (`datasets/citrusfarm/organizer_csv`,
`organizer_csv_03`) are not present here. Every post-patch metric
(treat rate, wrong-target rate, coverage, latency, false
quarantines) is UNMEASURED until it is.~~ Struck Fri Nov 13: the
inputs were fetched, the original baseline was reproduced locally,
and the frozen updated matrices were run; see "Current headline".

Code changes, all covered by unit tests (`tests/test_gate_integrity.py`,
`tests/test_consistency.py`, `tests/test_eval_integrity.py`):

- Gate rule 2b (recommendation 1): GPS quarantined means HOLD,
  then STOP once the HOLD budget is spent, regardless of err95.
  GPS identity is passed explicitly from the quarantine set, never
  inferred from the count. Unavailable uncertainty and two or more
  quarantines still STOP first. A negative err95 STOPs as invalid.
  If GPS recovers at a retry, the normal rules apply.
- Interval multiplier 5.15 (recommendation 2), DESIGN. Applied
  exactly once when a trace's err95 is built; the gate and the
  coverage report read that one array. Raw sigma is kept, and the
  unscaled coverage is reported alongside. 5.15 was fitted on
  sequence 01 scored time (Finding 1), so any sequence 01 result
  with it is a RETROSPECTIVE DIAGNOSTIC, not independent held-out
  calibration. Sequence 03 or organizer data is the first honest
  test of it. `run.py` and `run_nav.py` are unchanged (in-memory
  check: the 24 KITTI ATE rows in `results/ate_table.csv` reproduce
  with 0 mismatches over 96 fields).
- GPS / odometry consistency check (recommendation 4),
  `pocketnav/consistency.py`. Causal: compares raw odometry
  displacement against the displacement between two healthy
  (accuracy at most 2 m), fresh (at most 0.5 s old) GPS fixes over
  a 30 s window. Never reads ground truth or future samples. The
  threshold is COMPUTED on the calibration segment only (1.5 times
  the 0.99 quantile of the disagreement there, floor 1.0 m); 3
  consecutive disagreeing checks flag, 10 consecutive agreeing
  checks clear (DESIGN). A flag means the two sources disagree; it
  does not identify the faulty one. Policy (DESIGN): odometry is
  held quarantined while the flag is up, and self-reports cannot
  lift that hold; after the flag clears, normal 2 s sustained
  reintegration applies. The check uses raw increments whether
  fused or not, so recovery is not circular. ~~Whether wheel slip
  (1.15 scale) or IMU drift are detected on CitrusFarm is
  UNMEASURED;~~ Struck Fri Nov 13, now measured: not detected on
  sequence 01; on sequence 03 only an eligible new onset on top of
  recurrent baseline flags (see "Fault outcomes"). Weak faults may
  stay below the threshold.
- Eval integrity: sequence identity from `--sequence` or the input
  directory, used in console, markdown, provenance, and every
  decision row (with `run_id`, `seed`, `sigma_diagnostic`,
  `interval_multiplier`); `--output-dir` plus an overwrite guard
  (the default command now refuses because historical results
  exist); one injection seed per scenario shared by all modes and
  variants (the old driver used a different seed per mode, so the
  historical naive and quarantine rows did not see identical
  multipath noise); schedule validation before running; targets at
  the first timestamp at or after schedule, raising on short runs
  instead of clamping; detection latency counts only a NEW
  quarantine onset inside the window (a quarantine already in
  place is not credited) and reports its cause; false quarantines
  (onsets not explained by a fault window) reported per run.

~~Command for the next real run (writes only to a new directory):~~
Struck Fri Nov 13: that run is done (row 5 of "Current headline").
The command below is kept as history; current commands with the
repo `.venv` interpreter and explicit `--sequence` are in
`README.md`.

```
cd python/pocketnav
python3 run_challenge1.py --organizer-dir ../../datasets/citrusfarm/organizer_csv_03 \
    --output-dir results/challenge1_seq03
```

The schedule, split boundaries, fault windows, and 5.0 m
tolerance are unchanged and frozen.

## Historical headline numbers, pre-patch code (tolerance 5.0 m, n = 36 targets)

Superseded as the headline by "Current headline" above: the frozen
current code treats 0/36 on the same inputs. These rows were
reproduced locally (row 1 there).

| metric | quarantine (PocketNav) | naive fusion | odometry alone |
|---|---|---|---|
| Wrong-target rate, baseline | 0.028 (1/36) | 0.472 (17/36) | n/a (0 treated) |
| Wrong-target rate, worst fault | 0.056 (2/36) | 0.472 (17/36) | n/a (0 treated) |
| Treat rate | 1.000 (36/36) | 1.000 (36/36) | 0.000 (0/36) |
| 95% interval coverage (target 0.95) | 0.102 | 0.094 | 0.000 |
| Mean 95% interval width | 1.21 m | 1.39 m | 21.36 m |
| ATE RMSE, baseline | 4.17 m | 5.28 m | 135.11 m |
| Detection latency, GPS denial | 2.1 s | n/a | n/a |
| Detection latency, GPS multipath | 1.0 s | n/a | n/a |
| Detection latency, odometry blackout | 0.1 s | n/a | n/a |
| Detection latency, wheel slip | not detected | n/a | n/a |
| Detection latency, IMU drift | not detected | n/a | n/a |

Read the headline with the calibration finding below. The
wrong-target rate looks good (0.028) because the tolerance is
generous next to the typical error, not because the gate is
catching bad localizations: the gate almost never refuses, and
the 95 percent interval it decides on covers only 10 percent of
true errors. The one number to quote on stage is the wrong-target
rate with its n and its tolerance, plus the calibration coverage
right next to it. Quoting the wrong-target rate without the
coverage would be dishonest.

## What was built

Code under `python/pocketnav/pocketnav/`, extending the
repo's own filter (ComplementaryFilter plus HealthMonitor, written
this weekend in this repo; no pre-built filter imported):

- `gate.py`: the TREAT / HOLD / STOP gate. The 95 percent radial
  error is `2.4477 * sigma` (the 95 percent radial bound for a 2D
  isotropic Gaussian) from the filter's per-axis 1-sigma. Rules, in
  order: uncertainty unavailable means STOP; two or more sources
  quarantined means STOP; err95 within tolerance means TREAT; err95
  over tolerance means HOLD and re-decide after a 10 s re-localize
  wait, up to 2 HOLDs, then STOP if uncertainty grew across retries
  or the budget is spent. Every decision is logged with target,
  time, err95, true error (eval only), HOLD count, quarantined
  sources, and reason. The log is the treatment ledger.
- `faults.py`: the Challenge 1 scenarios. All fault windows start
  at 500 s so scenarios are directly comparable.
- `challenge1.py`: calibration, target sampling, trace running
  (quarantine / naive / odometry-only), detection latency,
  calibration coverage, scoring.
- `degradation.py` (extended, not rewritten): two new fault kinds,
  `wheel_slip` (odometry increments scaled by 1.15, DESIGN) and
  `imu_drift` (bias ramp 0.0005 m/s per horizontal axis, DESIGN).
- `run_challenge1.py`: the driver. 40 runs in 30.6 s.
- `tests/test_challenge1.py`: 26 tests (~~82 total in the suite,
  all passing~~ stale count from the build workspace; ~~on Fri Nov 13
  23:10 CT the suite here is 131 tests, OK, 1 skipped, after the
  integrity patches added 48~~ superseded by the independent rerun
  recorded in the summary: 140 tests, 0 skipped, PASS, COMPUTED).

Tolerance: 5.0 m (DESIGN), taken from the map3d pin radius
(radiusM, default 5.0 m in `web/map3d/HOTSPOT-CONTRACT.md` and in
every demo hotspot). The pin is a circle of radius 5 m, not a
point; the robot treats the circle. If the 95 percent error
exceeds the pin radius, the robot cannot be confident it is
treating the right spot.

Splits (grouped by time segment, never random rows): the
calibration segment [0, 200 s) sizes the propagation sigma from
MEASURED odometry error only; nothing is scored there. Targets are
sampled every 30 s from 200 s to 1250 s (n = 36). Faults are
injected at 500-560 s. Per-segment wrong-target counts are in the
results file.

Filter config: vio_step_sigma_m = 0.103 m (COMPUTED from the
calibration segment: per-step odometry error std 0.082 m on x,
0.103 m on y, n = 1938 moving steps; systematic mean bias
0.020 m on x, 0.004 m on y). The module default 0.01 m is sized
for visual odometry and is wrong for wheel odometry.

Loop closures are DROPPED in the main eval (DESIGN, stated): the
reworked design fuses GPS plus wheel odometry plus IMU only, and
the CitrusFarm loop closures are SYNTHETIC (GT every 20 s, sigma
0.15 m), which would mask the fault effects the eval exists to
measure. A secondary run keeps them and quantifies what ArUco
checkpoints would buy (see below).

## Historical main results, pre-patch code (loop closures dropped)

Full tables, tolerance sensitivity, per-segment counts, and the
sigma diagnostic are in
`python/pocketnav/results/challenge1/challenge1.md`.
Every gate decision is in
`python/pocketnav/results/challenge1/decisions.jsonl`.
Coverage n = 10868 held-out steps per run; ATE n = 12869 poses.

| scenario | mode | treat | wrong | n_treat | coverage | mean err95 (m) | ATE (m) | latency (s) |
|---|---|---|---|---|---|---|---|---|
| baseline | quarantine | 1.000 | 0.028 | 36 | 0.102 | 1.21 | 4.17 | - |
| baseline | naive | 1.000 | 0.472 | 36 | 0.094 | 1.39 | 5.28 | - |
| baseline | odometry | 0.000 | n/a | 0 | 0.000 | 21.36 | 135.11 | - |
| gps_outage_10s | quarantine | 1.000 | 0.028 | 36 | 0.102 | 1.22 | 4.36 | 2.1 |
| gps_outage_30s | quarantine | 1.000 | 0.056 | 36 | 0.102 | 1.28 | 6.95 | 2.1 |
| gps_outage_60s | quarantine | 1.000 | 0.056 | 36 | 0.103 | 1.39 | 10.74 | 2.1 |
| gps_multipath_60s | quarantine | 1.000 | 0.056 | 36 | 0.103 | 1.39 | 10.74 | 1.0 |
| gps_multipath_60s | naive | 1.000 | 0.444 | 36 | 0.096 | 1.39 | 5.62 | - |
| vio_dropout_60s | quarantine | 1.000 | 0.028 | 36 | 0.159 | 1.31 | 4.05 | 0.1 |
| vio_dropout_60s | naive | 1.000 | 0.417 | 36 | 0.094 | 1.39 | 5.16 | - |
| wheel_slip_60s | quarantine | 1.000 | 0.028 | 36 | 0.102 | 1.21 | 4.19 | not detected |
| imu_drift_60s | quarantine | 1.000 | 0.028 | 36 | 0.102 | 1.21 | 4.18 | not detected |

Naive wrong-target rates not shown above are 0.472 in every
scenario (17/36), and odometry treat rate is 0.000 in every
scenario. The naive wrong targets are the SAME 17 targets in
every scenario: naive is bad everywhere, not bad because of the
faults.

## Finding 1: the 95 percent interval is miscalibrated by 5x

Coverage is 0.102 against a 0.95 target. The mean interval width
is 1.21 m while the mean true error is 3.88 m. The median
true-error-to-interval ratio is 3.45x, and the interval needs a
5.15x inflation to cover 95 percent of true errors (COMPUTED from
the baseline quarantine trace, n = 10868 steps).

Cause: the odometry error is systematic, not white. The Jackal
odometry carries an 11 percent scale bias and yaw drift that
grows over the run (endpoint error 212 m over 1534 m). The
filter's covariance model assumes independent per-step errors, so
its uncertainty grows as sqrt(t) while the true error grows
roughly linearly. No fixed white-noise sigma fixes this: the
sigma diagnostic (vio_step_sigma_m = 0.15 m, the full-sequence
error std) only raises coverage to 0.178-0.235. Resizing the
sigma helps the wrong-target rate (0.000 in the diagnostic) but
the interval is still miscalibrated by 3x. The model FORM is the
problem, not just the value.

Second cause: the sigma is sized on the easy part of the run.
The calibration segment [0, 200 s) gives 0.103 m, while the
full-sequence std is about 0.15 m, because yaw drift makes
per-step errors grow over time. The noise is non-stationary, and
a fixed sigma sized early understates late uncertainty. That is
the honest price of the split discipline, and it motivates
online noise estimation (see recommendations).

## Finding 2: the gate TREATed a target 55 m off

During the 60 s GPS outage, target T11 (t = 530 s) was TREATed
with err95 = 4.50 m against the 5.0 m tolerance, while the true
error was 54.9 m. The gate missed it by 0.5 m of claimed
uncertainty. The true error during the outage grows to 70 m
(no GPS corrections, yaw-drifted odometry walks off), while the
claimed err95 only reaches 6.3 m by the end of the window. The
covariance lags the fault: it grows as sqrt(t) while the error
grows linearly.

The HOLD machinery works where the interval does catch up:
target T12 (t = 560 s) HELD once (err95 6.23 m), then TREATed
after GPS returned (err95 1.09 m, true error 3.83 m). And in the
sigma-0.15 diagnostic, the 60 s outage target STOPs with reason
"uncertainty growing across retries". But in the main eval the
gate TREATs 36/36 in every scenario: it almost never refuses,
because err95 (mean 1.21 m) is almost always below the tolerance.
The wrong-target rate is currently driven by the true error
distribution versus the tolerance, not by gate decisions.

## Finding 3: the naive gap is GPS weighting, not quarantine

In baseline, no quarantine event occurs (n_skipped_gps = 0,
n_coast_steps = 0, all 1286 GPS fixes fused). The quarantine
advantage in baseline (wrong-target rate 0.028 vs 0.472, ATE
4.17 m vs 5.28 m) comes entirely from health-aware GPS weighting:
quarantine mode trusts each fix at its reported accuracy
(0.75 m sigma), naive mode at the nominal 1.0 m. Trusting GPS
more keeps the estimate closer to truth against drifting
odometry. That IS part of the integrity layer (using the reported
accuracy radius is a health signal), but it is not quarantine,
and the report says so.

Where quarantine itself earns its keep: GPS multipath. Naive
fuses the 8 m-biased fixes and one target lands 15.1 m off;
quarantine skips every biased fix (accuracy 30 m scores 0) and
treats multipath exactly like an outage (ATE 10.737 m in both
scenarios, identical to 3 decimals, because the filter sees the
same inputs). And in the odometry blackout, quarantine coasts on
GPS alone and beats its own baseline (ATE 4.05 m vs 4.17 m),
because 1 Hz GPS is more accurate than drifting odometry.

## Finding 4: silent corruption is not detected

Wheel slip and IMU drift never trip the health monitor
(detection latency: not detected). The monitor scores each
source on its own self-reported quality (GPS accuracy radius,
VIO tracking state and feature count, LiDAR confidence). A
slipping wheel and a drifting IMU keep reporting normally, so
no health signal changes. The filter fuses the corrupted
increments at face value in both modes.

In this eval the damage is small, because 1 Hz GPS corrects the
corruption faster than it accumulates (slip ATE 4.19 m vs
baseline 4.17 m; drift ATE 4.18 m). But that is GPS saving the
filter, not the integrity layer detecting the fault. Under a
combined fault (slip plus GPS outage) the corruption would go
uncorrected and undetected. The missing piece is a cross-sensor
consistency check: compare odometry-implied motion against GPS
fixes and quarantine the odometry when they disagree
persistently (see recommendations).

## Finding 5: the tolerance does most of the work

Tolerance sensitivity on the same traces (gate re-applied):

| tolerance | quarantine wrong-target rate (baseline) | naive wrong-target rate (baseline) |
|---|---|---|
| 3 m | 0.639 (23/36) | 0.750 (27/36) |
| 5 m | 0.028 (1/36) | 0.472 (17/36) |
| 8 m | 0.000 (0/36) | 0.000 (0/36) |

The true error distribution sits between 3 m and 8 m, so the
headline metric is very sensitive to the tolerance. The 5 m
value is not arbitrary (it is the pin radius), but the team
should know the number moves a lot with it. Treat rate stays
1.000 at every tolerance because err95 (~1.2 m) is always below
even the 3 m tolerance: the gate is not the binding constraint,
the tolerance is.

## Finding 6: loop closures help during outage, not calibration

With SYNTHETIC loop closures kept (quarantine mode only):
baseline ATE 3.97 m (vs 4.17 m without), GPS-outage-60s ATE
6.28 m (vs 10.74 m), coverage 0.117 (vs 0.102), wrong-target
rates unchanged. The ArUco checkpoints are worth having as a
second absolute anchor when GPS dies, but they do not fix the
miscalibration, because they shrink the true error without
fixing the covariance model.

## Finding 7: odometry alone treats nothing, correctly

Odometry-only mode: treat rate 0.000 in every scenario, ATE
135.11 m, coverage 0.000. The gate refuses every target because
the unbounded uncertainty exceeds the tolerance from the first
evaluation target onward. That is the gate working as designed:
dead reckoning cannot certify a 5 m tolerance after the first
minute, and the honest output is to refuse, not to guess.

## What to quote on stage

Current lines (Fri Nov 13, local replay, COMPUTED):

- "On CitrusFarm replay the patched gate treats 0 of 36 targets in
  every scenario at a 5 metre tolerance. Wrong-target rate is not
  applicable because nothing was treated. That is a conservative
  refusal, not targeting success."
- "Our 5.15 interval inflation was fitted on sequence 01. On
  independent sequence 03 it covers 0.734 of true errors, not
  0.95, n = 15078 steps."
- "GPS denial flagged in about 2 seconds and multipath in about 1
  second on both sequences (SYNTHETIC faults). Wheel slip and
  drift are not detected on sequence 01."

Historical lines, pre-patch code:

- ~~"Wrong-target rate 0.028, 1 of 36 targets, at a 5 metre
  tolerance on held-out CitrusFarm segments" (quarantine mode,
  baseline). Always with the n and the tolerance.~~ Struck Fri
  Nov 13: pre-patch code; the frozen current code treats 0/36.
- ~~"Naive fusion trusting every sensor: 0.472, 17 of 36."~~ Struck
  Fri Nov 13: pre-patch code; current naive mode treats 0/36.
- "Odometry alone: treats nothing, because it cannot certify
  the tolerance. The gate refuses instead of guessing."
- ~~"GPS denial detected in 2.1 seconds, multipath in 1.0 second,
  odometry blackout in 0.1 seconds."~~ Struck Fri Nov 13: still
  true on sequence 01, but sequence 03 shows no eligible new onset
  for the odometry blackout; use the current line.
- ~~"The 95 percent interval covers 10 percent of true errors.
  We report that, because a gate is only as honest as its
  interval, and ours needs work."~~ Struck Fri Nov 13: describes
  the unscaled pre-patch interval; current coverage is in
  "Current headline".

## What NOT to quote

- Never quote the wrong-target rate without the coverage number
  next to it. The rate looks good partly because the tolerance
  is generous.
- Never quote the sigma-0.15 diagnostic numbers as results.
  That sizing uses data the eval scores on; it violates the
  split and is shown only to separate the sigma value from the
  model form.
- Never claim wheel slip or IMU drift are detected. They are
  not.
- Never present CitrusFarm numbers as organizer-data numbers
  or phone numbers. This is one citrus sequence with a real farm
  robot moving near 1.2 m/s.

## Recommendations (in order)

Items 1, 2, and 4 are implemented in code as of Fri Nov 13 23:10 CT
and unit-tested, ~~but not yet evaluated on real data (see Status at
the top)~~ (struck Fri Nov 13: now evaluated on CitrusFarm 01 and
03, see "Current headline"; the treat rate fell to 0/36, so the
wrong-target rate is n/a rather than meaningful). Items 3 and 5 are
open.

1. Hard rule, cheapest fix: no TREAT while GPS is quarantined,
   regardless of the covariance number. The quarantine state is
   a faster fault signal than the covariance, which lags. This
   one rule would have caught T11 (GPS was quarantined at 530 s
   while the gate TREATed on err95 4.50 m). Implement as gate
   rule 2b: GPS quarantined means HOLD (STOP if it persists
   past the retry budget).
2. Inflate the interval honestly: apply the measured 5.15x
   calibration factor as a DESIGN inflation multiplier on sigma
   until a better model exists, and re-run. The gate will HOLD
   more, the treat rate will fall, and the wrong-target rate
   will mean something. A gate that never refuses is not a gate.
3. Online noise estimation: estimate the propagation sigma from
   recent GPS innovations (the disagreement between odometry
   prediction and GPS fixes) instead of a fixed sigma sized on
   the easy first 200 s. The error is non-stationary; the noise
   model must be too.
4. GPS-innovation consistency check: quarantine the odometry
   when its implied motion disagrees with GPS fixes
   persistently. This is what makes wheel slip and IMU drift
   detectable. Without it, the two silent faults stay silent.
5. Re-run on organizer data the same way (`run_challenge1.py
   --organizer-dir <dir>`). The driver, gate, and fault set are
   data-agnostic; the calibration segment, targets, and fault
   windows are clock times that fit any sequence over 1300 s,
   and the driver fails loudly if a window exceeds the sequence.

## Limitations

- ~~One sequence (CitrusFarm 01_13B_Jackal, 1286.7 s). No second
  sequence was scored; the per-segment table is the grouped
  reporting, not a second sequence.~~ Struck Fri Nov 13: true of
  the pre-patch run only; sequence 03 (03_13B_Jackal) is now
  scored as the independent segment.
- GPS fixes, loop closures, and LiDAR confidence are SYNTHETIC
  (KITTI noise models, seed 7); only ground truth and odometry
  are MEASURED. The organizer logs replace all of this.
- No separate IMU stream exists in the downloaded subset (it
  lives in the 10.2 GB base bags). IMU drift is modeled as a
  bias ramp on the propagation increments, which is the
  mechanism by which IMU drift would corrupt dead reckoning,
  not a measured IMU fault.
- HOLD retries are scored in replay: the recorded robot keeps
  moving during a HOLD wait, while a real robot would wait at
  the target. The gate scores localization quality at the retry
  time, which is the quantity it decides on; mission-level delay
  from HOLD waits is not modeled.
- The gate's STOP rules were almost never exercised in the main
  eval (zero STOPs outside odometry mode), because err95 rarely
  exceeds the tolerance. The STOP paths are unit-tested, not
  eval-proven. After recommendation 2 (interval inflation), the
  eval should show real STOPs. (Fri Nov 13: it does; every current
  row STOPs 36/36, COMPUTED.)
- Targets are GT positions sampled every 30 s, not pest
  hotspots: the eval scores localization quality at decision
  time, not mission routing. The navigation module owns routing.

## Files

- `python/pocketnav/pocketnav/gate.py` (gate)
- `python/pocketnav/pocketnav/faults.py` (scenarios)
- `python/pocketnav/pocketnav/challenge1.py` (eval)
- `python/pocketnav/pocketnav/consistency.py` (GPS / odometry
  consistency check)
- `python/pocketnav/tests/test_gate_integrity.py`,
  `test_consistency.py`, `test_eval_integrity.py` (integrity
  patch regressions)
- `python/pocketnav/pocketnav/degradation.py` (extended:
  wheel_slip, imu_drift)
- `python/pocketnav/run_challenge1.py` (driver)
- `python/pocketnav/tests/test_challenge1.py` (26 tests)
- `python/pocketnav/results/challenge1/challenge1.json`
  (full results), `decisions.jsonl` (every gate decision),
  `challenge1.md` (tables); historical pre-patch output, untouched
- `python/pocketnav/results/integrity_followup_summary.json`
  (current local replay evidence, source of "Current headline")
- This file: `python/pocketnav/CHALLENGE1-EVAL.md`
