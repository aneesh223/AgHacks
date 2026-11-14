# BiteCount greenhouse forecaster (Plant 2 anchor)

The performance forecast that answers the Plant 2 prompt: how greenhouse
climate, control, weather, plant measurements, and management data can
predict crop performance and provide decision-ready information. Acoustic
pest activity enters as an additional sensing layer in the decision
layer, not as a faked model input.

## What this module is

A yield forecaster for greenhouse tomato, trained on real public data,
plus a decision card that turns a forecast plus pest listening into a
spray / skip decision with dollar math. It is the Plant 2 anchor of the
BiteCount entry ("the greenhouse that listens").

## Label legend (non-negotiable, used in every file)

- PROVED: measured in the cited public data or a cited publication.
- COMPUTED: derived from PROVED inputs by code in this repo.
- ASSUMED: a stated assumption with a value and a reason, not measured.
- SYNTHETIC: invented data for a pipeline demonstration, never a result.

## Quick start

```
pip install -r requirements.txt
python3 run_baseline.py
```

This loads the public data, runs leave-one-team-out cross-validation,
fits the final models, runs the SYNTHETIC pest scenario, and writes
everything to `results/` and `models/`. Runtime about 40 seconds
(single-threaded; set OMP_NUM_THREADS=1 if your machine shares CPUs).

## Data (PROVED)

2nd Autonomous Greenhouse Challenge, cherry tomato, Wageningen
University and Research, Bleiswijk, Netherlands, Dec 2019 to May 2020.
DOI 10.4121/uuid:88d22c60-21b3-4ea8-90db-20249a5be2a7, CC0 license.
Six greenhouse compartments (5 AI teams plus a Reference grower team),
62.5 m2 growing area each. 5-minute climate, daily resources, weekly
crop measurements, harvest events about 3 times per 2 weeks.
Download verified by MD5: 2a0c7f3332881caef54ca8f4dc60c9a3.

Target: weekly harvest yield in kg/m2 per compartment (ProdA + ProdB).
Panel: 139 team-harvest rows after dropping 1 bad row (see below).

Data quirks found and handled, documented in `src/loader.py`:
1. Reference/Production.csv has one row dated 2019-02-14, exactly one
   year before the experiment. A typo in the published data. Dropped.
2. Climate CSVs contain mixed types. All values coerced to numeric.
3. CO2air has impossible negative values (min -499 ppm, sensor glitch).
   Clipped to [300, 2000] ppm; Tair clipped to [0, 40] deg C.
4. Tot_PAR is an instantaneous flux, not cumulative. Weekly light
   integral is a sum over the window times 300 seconds.
5. Cum_irr resets daily. Weekly irrigation comes from Resources.csv.

## Method

- Features: trailing 7-day climate, weather, and resource aggregates
  before each harvest, plus lagged crop measurements (most recent
  measurement BEFORE the harvest date), plus growth-stage counters.
  Full list in FEATURE_SCHEMA.md. Leakage rule: nothing from the
  harvest day or later enters any feature.
- Validation: leave-one-team-out cross-validation, 6 folds, one
  greenhouse compartment held out per fold. Rows are never split
  randomly: harvests from one compartment share overlapping windows
  and one control strategy, so a random split would leak.
- Baselines, same folds: train-mean and persistence (previous harvest
  of the same team). The model must beat persistence to earn its keep.
- Models: HistGradientBoostingRegressor (main) and Ridge (linear
  comparison). Median imputation inside each fold's pipeline.
- Results: see `results/baseline_metrics.md` for the real numbers.

## Pest features: where they enter and where they do not

The public data has no pest signal, so no pest-to-yield link can be
trained. Pest features (`pest_impulses_per_min`,
`pest_wingbeat_count_24h`, `pest_pressure_index`) exist in the schema
from day one, default to 0.0, and are deliberately EXCLUDED from the
yield model. They route to the decision layer (`src/decision_card.py`),
where they drive MONITOR / TREAT SOON / TREAT NOW recommendations and
the dollar math. Any pest effect on yield is shown as an ASSUMED
scenario band (5/10/20 percent), never as a model output.

The path to a trained link: one season of paired acoustic listening
plus yield records, then these columns join MODEL_FEATURES and the
model is retrained. Until then, the honest statement is: the ear
detects and locates the pest, the forecaster predicts the yield, and
the card combines them with a labeled assumption.

## Decision card

`src/decision_card.py` builds one card per zone: action tier,
recommended biocontrol product (only when a species was actually
identified), expected yield value, value at risk under the ASSUMED
loss band, treatment cost, net benefit, and the saving from skipping
clean zones. Tomato prices are PROVED from the challenge's own
Economics.pdf Table 1. Treatment cost is COMPUTED from retail
Encarsia prices (see `src/economics.py`). Design doc and a worked
example: `decision_card.md`. The worked example uses SYNTHETIC pest
inputs and is labeled as such on every line.

## Swapping in organizer data at 9pm Friday

The organizer files are not available yet. The swap is designed to
take one step: fill in a column map, call one function.

1. Inspect the organizer files. Note the date column, the team or
   batch column, the yield column, and which climate / crop columns
   exist.
2. Write a column map: a dict from canonical feature names (see
   FEATURE_SCHEMA.md) to the organizer file's column names. Only map
   columns that exist; unmapped features become NaN and the pipeline
   median-imputes them.
3. Call `load_organizer_weekly(path, column_map, ...)` from
   `src/loader.py`. It returns a panel in the canonical schema.
4. Retrain with the same code: `leave_one_team_out(panel)` in
   `src/train.py`. If the organizer data has no team or batch column,
   split by time period instead (first 70 percent of dates for
   training, last 30 percent for testing) and say so in the report.
   Never split random rows.
5. If the organizer data is 5-minute climate like the public data,
   reuse the aggregation code in `src/loader.py` (`_window_agg`) by
   pointing it at the organizer files; the function takes dataframes,
   not file paths, so only the file reading changes.

Caveats for the swap:
- If the organizer crop is not tomato, do NOT reuse the trained model
  weights. Retrain from scratch on the organizer data and report the
  new numbers. The pipeline is crop-agnostic; the weights are not.
- If the organizer data has RGB-D traits, add them to
  `MODEL_FEATURES` in `src/features.py` first, then retrain. The
  schema file is the single source of truth.
- If the organizer yield is cumulative rather than per-harvest,
  difference it to per-harvest yield before loading, and document it.

## Files

- `run_baseline.py`: one-command full run.
- `src/loader.py`: the loader functions (public data and organizer).
- `src/features.py`: the canonical feature schema (single source).
- `src/train.py`: CV training, baselines, metrics, final fits.
- `src/predict.py`: inference plus approximate prediction intervals.
- `src/economics.py`: PROVED prices and ASSUMED loss band.
- `src/decision_card.py`: the decision layer.
- `src/pest_scenario.py`: the SYNTHETIC pest demonstration.
- `results/`: metrics, the weekly panel, the scenario example.
- `models/`: saved all-data models for the demo.
- `data/agc2.7z` and `data/agc2/`: the public dataset (CC0).

## Honesty limits (read before the pitch)

- The baseline numbers are retrospective: tested on 2019-2020 Dutch
  greenhouse data. They are NOT a live deployment result.
- The model predicts one harvest event from the prior 7 days. It does
  not predict a whole season, and it has never seen the organizer
  greenhouse. Retrain on organizer data at 9pm and report those
  numbers instead.
- Pest features do not enter the yield model. The pest scenario
  example is SYNTHETIC. The loss band is ASSUMED.
- The decision thresholds (0.30 / 0.70) are DESIGN thresholds, not
  validated cutoffs. Say so on stage.
- The tomato prices are from 2020. They are the right prices for this
  dataset and the wrong prices for a 2026 commercial claim. The card
  is a decision template, not a market quote.
