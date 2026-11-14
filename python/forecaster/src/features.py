"""Canonical feature schema for the BiteCount greenhouse forecaster.

ONE schema, used by the loader, the trainer, the predictor, and the
organizer-data swap. If a feature is added, it is added here first.

Label legend (used across the whole module):
  PROVED   : measured in the cited public data or a cited publication.
  COMPUTED : derived from PROVED inputs by code in this repo.
  ASSUMED  : a stated assumption with a value and a reason, not measured.
  SYNTHETIC: invented data for a pipeline demonstration, never a result.

Model features (enter the yield model):
  Climate, trailing 7 days before harvest, from 5-minute records.
  Weather, trailing 7 days, from the outdoor station.
  Resources, trailing 7 days, daily totals.
  Crop, most recent measurement BEFORE the harvest date (lagged, no leak).
  Time, growth-stage and cumulative counters.

Pest features (do NOT enter the yield model yet):
  The public data has no pest signal, so no pest-to-yield link can be
  trained. Pest features route to the decision layer (decision_card.py),
  where they drive treat / monitor recommendations and the dollar math.
  The path to a trained link is one season of paired acoustic listening
  plus yield records; then these columns join MODEL_FEATURES and the
  model is retrained. Until then, any pest effect on yield is shown as
  an ASSUMED scenario band, never as a model output.
"""

# Features that enter the yield model, in a fixed order.
MODEL_FEATURES = [
    # Climate, trailing 7 days (PROVED source, COMPUTED aggregation)
    "tair_mean",          # deg C, mean greenhouse air temperature
    "tair_min",           # deg C, min greenhouse air temperature
    "tair_max",           # deg C, max greenhouse air temperature
    "rhair_mean",         # percent, mean relative humidity
    "co2air_mean",        # ppm, mean CO2, clipped to [300, 2000]
    "humdef_mean",        # g/m3, mean humidity deficit
    "par_sum_mol",        # mol/m2, total PAR light integral over 7 days
    "par_lamps_sum_mol",  # mol/m2, lamp PAR light integral over 7 days
    "assim_duty",         # 0-1, fraction of time assimilation lamps were on
    "vent_mean",          # percent, mean vent opening (lee plus wind side)
    "screen_mean",        # percent, mean screen closure (black plus energy)
    "pipe_low_mean",      # deg C, mean low heating pipe temperature
    # Weather, trailing 7 days
    "tout_mean",          # deg C, mean outside temperature
    "iglob_sum_mj",       # MJ/m2, global radiation integral over 7 days
    "parout_sum_mol",     # mol/m2, outside PAR integral over 7 days
    "rhout_mean",         # percent, mean outside relative humidity
    # Resources, trailing 7 days (management)
    "heat_7d",            # MJ/m2, heating energy used
    "elec_7d",            # kWh/m2, electricity used (peak plus off-peak)
    "co2_cons_7d",        # kg/m2, CO2 dosed
    "irr_7d",             # L/m2, irrigation supplied
    "drain_7d",           # L/m2, drain collected
    # Crop, lagged one measurement (most recent BEFORE harvest)
    "stem_elong_lag",     # cm/week, stem elongation
    "stem_thick_lag",     # mm, stem thickness
    "cum_trusses_lag",    # count, cumulative trusses per plant
    "stem_dens_lag",      # stems/m2, stem density
    # Time and growth stage
    "days_since_start",   # days since experiment start (2019-12-16)
    "cum_par_mol",        # mol/m2, cumulative PAR since experiment start
    "harvest_index",      # 1-based harvest number within the team
]

# Acoustic pest features. Schema-stable from day one, default 0.0.
# Produced by the acoustic modules (jar impulse counter, wingbeat
# classifier, stem contact mic). Units and producers:
PEST_FEATURES = [
    "pest_impulses_per_min",   # feeding impulses/min, jar or stem contact mic
    "pest_wingbeat_count_24h", # flying-insect wingbeat detections, last 24 h
    "pest_pressure_index",     # 0-1 composite, 0 = none detected, 1 = severe
]

# Everything the loader must produce (model features plus pest features).
CANONICAL_FEATURES = MODEL_FEATURES + PEST_FEATURES

TARGET = "yield_kg_m2"


def to_model_matrix(panel):
    """Select the model feature matrix from a canonical panel.

    Pest features are deliberately excluded: no pest-to-yield link is
    trained until paired pest and yield data exists. See module docstring.
    """
    return panel[MODEL_FEATURES].copy()


def add_pest_features(panel, impulses_per_min=0.0, wingbeat_count_24h=0.0,
                      pressure_index=0.0):
    """Attach pest features to a panel (or overwrite the defaults).

    pressure_index is a 0-1 composite produced by the acoustic modules.
    It is clamped to [0, 1] here so a bad sensor value cannot silently
    drive a spray decision.
    """
    out = panel.copy()
    out["pest_impulses_per_min"] = float(impulses_per_min)
    out["pest_wingbeat_count_24h"] = float(wingbeat_count_24h)
    out["pest_pressure_index"] = min(1.0, max(0.0, float(pressure_index)))
    return out
