# Canonical feature schema

Single source of truth for feature names, units, and sources. The
loader, trainer, predictor, and organizer-data swap all use these
names. Add a feature here first, then everywhere else.

## Identifiers and target

| column | meaning |
|---|---|
| team | greenhouse compartment (AGC2 team name, or organizer batch id) |
| harvest_date | date of the harvest event |
| prod_a_kg_m2 | Class A yield for the event, kg/m2 (PROVED) |
| prod_b_kg_m2 | Class B yield for the event, kg/m2 (PROVED) |
| yield_kg_m2 | target: ProdA + ProdB, kg/m2 (COMPUTED) |

## Model features (enter the yield model)

Climate, trailing 7 days before the harvest, from 5-minute records.
Weather, trailing 7 days, from the outdoor station. Resources, trailing
7 days, daily totals. Crop, most recent measurement BEFORE the harvest
date. Time, growth-stage counters.

| feature | unit | source and notes |
|---|---|---|
| tair_mean | deg C | mean greenhouse air temp, clipped [0, 40] |
| tair_min | deg C | min greenhouse air temp |
| tair_max | deg C | max greenhouse air temp |
| rhair_mean | percent | mean relative humidity, clipped [0, 100] |
| co2air_mean | ppm | mean CO2, clipped [300, 2000] (glitch fix) |
| humdef_mean | g/m3 | mean humidity deficit |
| par_sum_mol | mol/m2 | total PAR light integral, 7 days |
| par_lamps_sum_mol | mol/m2 | lamp PAR light integral, 7 days |
| assim_duty | 0-1 | fraction of time lamps were on |
| vent_mean | percent | mean vent opening, lee plus wind side |
| screen_mean | percent | mean screen closure, black plus energy |
| pipe_low_mean | deg C | mean low heating pipe temperature |
| tout_mean | deg C | mean outside temperature |
| iglob_sum_mj | MJ/m2 | global radiation integral, 7 days |
| parout_sum_mol | mol/m2 | outside PAR integral, 7 days |
| rhout_mean | percent | mean outside relative humidity |
| heat_7d | MJ/m2 | heating energy used, 7 days |
| elec_7d | kWh/m2 | electricity used, peak plus off-peak |
| co2_cons_7d | kg/m2 | CO2 dosed, 7 days |
| irr_7d | L/m2 | irrigation supplied, 7 days |
| drain_7d | L/m2 | drain collected, 7 days |
| stem_elong_lag | cm/week | stem elongation, lagged one measurement |
| stem_thick_lag | mm | stem thickness, lagged one measurement |
| cum_trusses_lag | count | cumulative trusses per plant, lagged |
| stem_dens_lag | stems/m2 | stem density, lagged |
| days_since_start | days | days since 2019-12-16 |
| cum_par_mol | mol/m2 | cumulative PAR since experiment start |
| harvest_index | count | 1-based harvest number within the team |

Missing values: median-imputed inside each CV fold's pipeline
(SimpleImputer, fit on the training fold only). Never imputed from
the test fold.

## Pest features (do NOT enter the yield model)

Produced by the acoustic modules. Default 0.0 (no pest pressure
detected). Routed to the decision layer only, because no paired
pest-plus-yield data exists to train a link.

| feature | unit | producer |
|---|---|---|
| pest_impulses_per_min | impulses/min | jar or stem contact mic counter |
| pest_wingbeat_count_24h | count | wingbeat classifier, last 24 h |
| pest_pressure_index | 0-1 | composite from the acoustic modules |

`pest_pressure_index` is clamped to [0, 1] in `add_pest_features` so a
bad sensor value cannot silently drive a spray decision.

## Organizer-data column map (fill in at 9pm Friday)

Map each canonical name above to the organizer file's column name.
Example shape (names are placeholders, do not use blindly):

```python
column_map = {
    "tair_mean": "air_temp_mean",
    "par_sum_mol": "par_integral",
    "yield_kg_m2": "harvest_kg_m2",
}
```

Only mapped features are used; unmapped features become NaN and are
median-imputed. If the organizer data is 5-minute climate rather than
weekly aggregates, reuse `_window_agg` in `src/loader.py` instead of
this map.
