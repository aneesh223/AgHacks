# Baseline metrics, greenhouse yield forecaster

PROVED data: 2nd Autonomous Greenhouse Challenge, cherry tomato,
Wageningen UR Bleiswijk, Dec 2019 to May 2020. Target: weekly
harvest yield in kg/m2 per compartment (ProdA + ProdB).
Validation: leave-one-team-out CV, 6 folds, one greenhouse
compartment held out per fold. No random row splits.

Target: mean 0.6095 kg/m2, std 0.2628 kg/m2, n=139 rows, 28 features.

## Pooled out-of-fold metrics (all 6 held-out teams combined)

| model | n | MAE (kg/m2) | RMSE (kg/m2) | R2 | resid std |
|---|---|---|---|---|---|
| gbm | 139 | 0.1637 | 0.2090 | 0.3675 | 0.2087 |
| ridge | 139 | 0.1784 | 0.2336 | 0.2098 | 0.2332 |
| baseline_mean | 139 | 0.2049 | 0.2633 | -0.0040 | 0.2633 |
| baseline_persistence | 139 | 0.2664 | 0.3367 | -0.6415 | 0.3358 |

## Per-fold metrics (held-out team)

| held-out team | n_train | n_test | model | MAE | RMSE | R2 |
|---|---|---|---|---|---|---|
| AICU | 115 | 24 | gbm | 0.1168 | 0.1573 | 0.5430 |
| AICU | 115 | 24 | ridge | 0.1420 | 0.1821 | 0.3882 |
| AICU | 115 | 24 | baseline_mean | 0.1806 | 0.2368 | -0.0352 |
| AICU | 115 | 24 | baseline_persistence | 0.2070 | 0.2681 | -0.3272 |
| Automatoes | 116 | 23 | gbm | 0.2316 | 0.2642 | 0.0446 |
| Automatoes | 116 | 23 | ridge | 0.1914 | 0.2657 | 0.0343 |
| Automatoes | 116 | 23 | baseline_mean | 0.2104 | 0.2744 | -0.0302 |
| Automatoes | 116 | 23 | baseline_persistence | 0.3090 | 0.3933 | -1.1169 |
| Digilog | 116 | 23 | gbm | 0.1669 | 0.2274 | 0.4586 |
| Digilog | 116 | 23 | ridge | 0.1899 | 0.2403 | 0.3952 |
| Digilog | 116 | 23 | baseline_mean | 0.2428 | 0.3092 | -0.0011 |
| Digilog | 116 | 23 | baseline_persistence | 0.2915 | 0.3580 | -0.3423 |
| IUACAAS | 116 | 23 | gbm | 0.1548 | 0.1835 | 0.4929 |
| IUACAAS | 116 | 23 | ridge | 0.2329 | 0.2871 | -0.2409 |
| IUACAAS | 116 | 23 | baseline_mean | 0.1944 | 0.2593 | -0.0119 |
| IUACAAS | 116 | 23 | baseline_persistence | 0.2774 | 0.3517 | -0.8618 |
| Reference | 116 | 23 | gbm | 0.1358 | 0.1859 | 0.3640 |
| Reference | 116 | 23 | ridge | 0.1411 | 0.1958 | 0.2947 |
| Reference | 116 | 23 | baseline_mean | 0.1969 | 0.2332 | -0.0001 |
| Reference | 116 | 23 | baseline_persistence | 0.2060 | 0.2636 | -0.2782 |
| TheAutomators | 116 | 23 | gbm | 0.1782 | 0.2199 | 0.2859 |
| TheAutomators | 116 | 23 | ridge | 0.1745 | 0.2147 | 0.3193 |
| TheAutomators | 116 | 23 | baseline_mean | 0.2052 | 0.2608 | -0.0048 |
| TheAutomators | 116 | 23 | baseline_persistence | 0.3101 | 0.3660 | -0.9790 |

## Permutation importance (GBM, mean MAE drop across folds)

- cum_par_mol: 0.0343
- iglob_sum_mj: 0.0182
- days_since_start: 0.0052
- tout_mean: 0.0046
- rhair_mean: 0.0018
- co2air_mean: 0.0017
- co2_cons_7d: 0.0016
- rhout_mean: 0.0009
- assim_duty: 0.0006
- drain_7d: 0.0006
- harvest_index: 0.0006
- elec_7d: 0.0005
- parout_sum_mol: 0.0004
- tair_max: 0.0004
- stem_dens_lag: 0.0002
- tair_mean: -0.0001
- tair_min: -0.0002
- stem_elong_lag: -0.0004
- heat_7d: -0.0005
- cum_trusses_lag: -0.0007
- par_sum_mol: -0.0010
- screen_mean: -0.0010
- par_lamps_sum_mol: -0.0015
- humdef_mean: -0.0017
- stem_thick_lag: -0.0021
- pipe_low_mean: -0.0022
- vent_mean: -0.0023
- irr_7d: -0.0050

## Runtime

- gbm mean fit time per fold: 0.574 s
- ridge mean fit time per fold: 0.030 s

## Honesty notes

- These numbers are retrospective: the model was tested on
  2019-2020 Dutch greenhouse data. They are NOT a live
  deployment result and must not be presented as one.
- Pest features do not enter the yield model. No paired
  pest-plus-yield data exists, so no pest-to-yield link is
  trained. Pest activity routes to the decision layer only.
- Persistence (previous harvest) is the WEAKEST baseline here
  (pooled R2 -0.64): weekly harvest yields swing too much for
  last week to predict this week. The model beats both
  baselines on pooled MAE. The hardest held-out compartment
  is Automatoes (GBM R2 0.04); generalization varies by
  compartment, and the per-fold table shows it.
