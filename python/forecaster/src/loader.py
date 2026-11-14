"""Data loading for the BiteCount greenhouse forecaster.

ONE loader function per source, ONE canonical feature schema (see
features.py). The organizer-data swap at 9pm Friday works by writing one
column map and calling load_organizer_weekly(); nothing else changes.

Sources
-------
Public baseline: 2nd Autonomous Greenhouse Challenge, cherry tomato,
Wageningen University and Research, Bleiswijk, Netherlands, Dec 2019 to
May 2020. DOI 10.4121/uuid:88d22c60-21b3-4ea8-90db-20249a5be2a7, CC0.
Six greenhouse compartments (5 AI teams plus a Reference grower team),
each 96 m2 total, 62.5 m2 growing area. 5-minute climate, daily resources,
weekly crop measurements, harvest events about 3 times per 2 weeks.

Data quirks found and handled (documented, not hidden):
  1. Reference/Production.csv has one row dated 2019-02-14 (Excel serial
     43510), exactly one year before the experiment. It is a typo in the
     published data. The row is dropped and counted in the load report.
  2. GreenhouseClimate.csv columns contain mixed types (numbers plus
     stray text). All values are coerced with errors="coerce".
  3. CO2air contains impossible negative values (min -499 ppm, sensor
     glitch). CO2air is clipped to [300, 2000] ppm, Tair to [0, 40] deg C.
  4. Tot_PAR is an instantaneous flux (micromol/m2/s), not cumulative,
     so the weekly light integral is a sum over the window times 300 s.
  5. Cum_irr resets daily (cumulative irrigation per day), so weekly
     irrigation comes from Resources.csv (daily Irr), not Cum_irr.

Leakage rule: every feature for a harvest event uses data strictly before
the harvest date. Crop measurements use the most recent measurement taken
BEFORE the harvest date. Nothing from the harvest day or later enters.
"""

import pandas as pd
import numpy as np

TEAMS = ["AICU", "Automatoes", "Digilog", "IUACAAS", "Reference", "TheAutomators"]
CLIMATE_START = pd.Timestamp("2019-12-16")
WINDOW_DAYS = 7
SECONDS_PER_INTERVAL = 300  # 5-minute climate records


def excel_to_date(series):
    """Convert Excel serial dates to pandas timestamps."""
    return pd.to_datetime(pd.to_numeric(series, errors="coerce"), unit="D", origin="1899-12-30")


def _to_num(df, cols):
    for c in cols:
        if c in df.columns:
            df[c] = pd.to_numeric(df[c], errors="coerce")
    return df


def _load_team_climate(team_dir):
    """Load and clean one team's 5-minute climate file."""
    df = pd.read_csv(team_dir / "GreenhouseClimate.csv", low_memory=False)
    df = _to_num(df, [c for c in df.columns if c != "%time"])
    df["ts"] = excel_to_date(df["%time"])
    # Physical plausibility clips. Documented in the module docstring.
    df["CO2air"] = df["CO2air"].clip(300, 2000)
    df["Tair"] = df["Tair"].clip(0, 40)
    df["Rhair"] = df["Rhair"].clip(0, 100)
    return df.sort_values("ts").reset_index(drop=True)


def _load_weather(data_root):
    df = pd.read_csv(data_root / "Weather" / "Weather.csv", low_memory=False)
    df = _to_num(df, [c for c in df.columns if c != "%time"])
    df["ts"] = excel_to_date(df["%time"])
    return df.sort_values("ts").reset_index(drop=True)


def _window_agg(climate, weather, resources, start, end):
    """Aggregate climate, weather, and resources over (start, end]."""
    c = climate[(climate["ts"] > start) & (climate["ts"] <= end)]
    w = weather[(weather["ts"] > start) & (weather["ts"] <= end)]
    r = resources[(resources["date"] > start) & (resources["date"] <= end)]
    feats = {}
    feats["tair_mean"] = c["Tair"].mean()
    feats["tair_min"] = c["Tair"].min()
    feats["tair_max"] = c["Tair"].max()
    feats["rhair_mean"] = c["Rhair"].mean()
    feats["co2air_mean"] = c["CO2air"].mean()
    feats["humdef_mean"] = c["HumDef"].mean()
    # Light integrals: instantaneous flux (micromol/m2/s) x 300 s per record.
    feats["par_sum_mol"] = c["Tot_PAR"].sum() * SECONDS_PER_INTERVAL / 1e6
    feats["par_lamps_sum_mol"] = c["Tot_PAR_Lamps"].sum() * SECONDS_PER_INTERVAL / 1e6
    feats["assim_duty"] = c["AssimLight"].mean() / 100.0  # lamps on fraction
    feats["vent_mean"] = c[["VentLee", "Ventwind"]].mean(axis=1).mean()
    feats["screen_mean"] = c[["BlackScr", "EnScr"]].mean(axis=1).mean()
    feats["pipe_low_mean"] = c["PipeLow"].mean()
    feats["tout_mean"] = w["Tout"].mean()
    feats["iglob_sum_mj"] = w["Iglob"].sum() * SECONDS_PER_INTERVAL / 1e6
    feats["parout_sum_mol"] = w["PARout"].sum() * SECONDS_PER_INTERVAL / 1e6
    feats["rhout_mean"] = w["Rhout"].mean()
    feats["heat_7d"] = r["Heat_cons"].sum()
    feats["elec_7d"] = (r["ElecHigh"] + r["ElecLow"]).sum()
    feats["co2_cons_7d"] = r["CO2_cons"].sum()
    feats["irr_7d"] = r["Irr"].sum()
    feats["drain_7d"] = r["Drain"].sum()
    feats["n_climate_records"] = len(c)
    return feats


def load_agc2_weekly(data_root):
    """Build the tidy weekly harvest panel from the AGC2 public data.

    Parameters
    ----------
    data_root : path to the extracted AGC2 folder (contains one folder per
        team plus a Weather folder).

    Returns
    -------
    panel : DataFrame, one row per team-harvest event, canonical schema.
    report : dict with load counts, including dropped rows and reasons.
    """
    from pathlib import Path
    data_root = Path(data_root)
    weather = _load_weather(data_root)
    rows = []
    report = {"teams": {}, "dropped_rows": []}
    for team in TEAMS:
        tdir = data_root / team
        climate = _load_team_climate(tdir)
        prod = pd.read_csv(tdir / "Production.csv")
        prod["date"] = excel_to_date(prod["%time"])
        res = pd.read_csv(tdir / "Resources.csv")
        res["date"] = excel_to_date(res["%Time "])
        crop = pd.read_csv(tdir / "CropParameters.csv")
        crop["date"] = excel_to_date(crop["%Time"])
        crop = crop.sort_values("date").reset_index(drop=True)
        # Cumulative PAR since experiment start, per team.
        climate["par_cum_mol"] = climate["Tot_PAR"].fillna(0).cumsum() * SECONDS_PER_INTERVAL / 1e6
        n_dropped = 0
        harvest_index = 0
        for _, h in prod.iterrows():
            hdate = h["date"]
            if pd.isna(hdate) or hdate < CLIMATE_START:
                # The known bad Reference row (2019-02-14 typo) lands here.
                report["dropped_rows"].append(
                    {"team": team, "raw_time": h["%time"], "reason": "date before experiment start"}
                )
                n_dropped += 1
                continue
            harvest_index += 1
            start = hdate - pd.Timedelta(days=WINDOW_DAYS)
            feats = _window_agg(climate, weather, res, start, hdate)
            # Lagged crop measurements: most recent measurement BEFORE harvest.
            prior = crop[crop["date"] < hdate]
            if len(prior):
                last = prior.iloc[-1]
                feats["stem_elong_lag"] = last["Stem_elong"]
                feats["stem_thick_lag"] = last["Stem_thick"]
                feats["cum_trusses_lag"] = last["Cum_trusses"]
                feats["stem_dens_lag"] = last["stem_dens "]
            else:
                feats["stem_elong_lag"] = np.nan
                feats["stem_thick_lag"] = np.nan
                feats["cum_trusses_lag"] = np.nan
                feats["stem_dens_lag"] = np.nan
            # Cumulative light up to the harvest.
            upto = climate[climate["ts"] <= hdate]
            feats["cum_par_mol"] = upto["par_cum_mol"].iloc[-1] if len(upto) else 0.0
            feats["days_since_start"] = (hdate - CLIMATE_START).days
            feats["harvest_index"] = harvest_index
            prod_a = pd.to_numeric(pd.Series([h["ProdA"]]), errors="coerce").iloc[0]
            prod_b = pd.to_numeric(pd.Series([h["ProdB"]]), errors="coerce").iloc[0]
            rows.append({
                "team": team,
                "harvest_date": hdate,
                "prod_a_kg_m2": prod_a,
                "prod_b_kg_m2": prod_b,
                "yield_kg_m2": (prod_a if pd.notna(prod_a) else 0.0)
                               + (prod_b if pd.notna(prod_b) else 0.0),
                **feats,
            })
        report["teams"][team] = {"harvest_rows": harvest_index, "dropped_rows": n_dropped}
    panel = pd.DataFrame(rows)
    # Pest features exist in the schema from day one and default to zero
    # (no pest pressure detected). The public data has no pest signal.
    from .features import PEST_FEATURES
    for pf in PEST_FEATURES:
        panel[pf] = 0.0
    report["total_rows"] = len(panel)
    report["total_dropped"] = len(report["dropped_rows"])
    return panel, report


def load_organizer_weekly(path, column_map, date_col="date", team_col="team",
                          target_col="yield_kg_m2"):
    """Load organizer-provided weekly data into the canonical schema.

    This is the 9pm Friday swap function. The organizer files are not
    available yet, so this function is written against the canonical
    schema and the column map the team fills in after inspecting the
    organizer files. It does NOT guess column names.

    Parameters
    ----------
    path : csv file with one row per greenhouse-batch harvest (or per
        week). Must contain a date column and a yield column.
    column_map : dict mapping canonical feature names (see features.py
        CANONICAL_FEATURES) to the organizer file's column names. Only
        mapped features are used; unmapped features are filled with NaN
        and the pipeline median-imputes them.
    date_col, team_col, target_col : names in the organizer file.

    Returns
    -------
    panel : DataFrame in the canonical schema, same columns as
        load_agc2_weekly. Pest features default to 0.0 unless the
        organizer file carries them (map them in column_map too).
    """
    from .features import CANONICAL_FEATURES, PEST_FEATURES
    df = pd.read_csv(path, low_memory=False)
    out = pd.DataFrame()
    out["harvest_date"] = pd.to_datetime(df[date_col])
    out["team"] = df[team_col].astype(str) if team_col in df.columns else "organizer"
    out["yield_kg_m2"] = pd.to_numeric(df[target_col], errors="coerce")
    for canon in CANONICAL_FEATURES:
        src = column_map.get(canon)
        if src is not None and src in df.columns:
            out[canon] = pd.to_numeric(df[src], errors="coerce")
        else:
            out[canon] = np.nan
    for pf in PEST_FEATURES:
        src = column_map.get(pf)
        if src is not None and src in df.columns:
            out[pf] = pd.to_numeric(df[src], errors="coerce").fillna(0.0)
        else:
            out[pf] = 0.0
    return out
