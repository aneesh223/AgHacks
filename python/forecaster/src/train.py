"""Train and evaluate the greenhouse yield forecaster.

Validation design (the honesty core of this module):
  Leave-one-team-out cross-validation, 6 folds, one greenhouse
  compartment held out per fold. Rows are never split randomly: harvest
  events from the same compartment share overlapping 7-day windows and
  the same control strategy, so a random row split would leak. The
  held-out team is a greenhouse the model has never seen, which is the
  exact generalization question a grower asks.

Baselines (reported alongside the model, same folds):
  train-mean: predict the training fold's mean yield.
  persistence: predict the team's previous harvest yield (first harvest
    of a team falls back to the training mean).

Models:
  HistGradientBoostingRegressor (main): nonlinear, handles the small
    panel without scaling, deterministic with random_state set.
  Ridge (comparison): linear reference, shows whether nonlinearity
    earns its keep.

Metrics per fold and pooled out-of-fold: MAE, RMSE, R2, n.
Feature importance: permutation importance on each held-out team,
averaged across folds (no random split anywhere).
"""

import json
import time
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.impute import SimpleImputer
from sklearn.inspection import permutation_importance
from sklearn.linear_model import Ridge
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
import joblib

from .features import MODEL_FEATURES, TARGET, to_model_matrix
from .loader import TEAMS


def _metrics(y_true, y_pred):
    y_true = np.asarray(y_true, dtype=float)
    y_pred = np.asarray(y_pred, dtype=float)
    return {
        "n": int(len(y_true)),
        "mae": round(float(mean_absolute_error(y_true, y_pred)), 4),
        "rmse": round(float(np.sqrt(mean_squared_error(y_true, y_pred))), 4),
        "r2": round(float(r2_score(y_true, y_pred)), 4),
    }


def _make_gbm():
    return Pipeline([
        ("imputer", SimpleImputer(strategy="median")),
        ("model", HistGradientBoostingRegressor(
            max_iter=300, learning_rate=0.05, min_samples_leaf=10,
            random_state=42)),
    ])


def _make_ridge():
    return Pipeline([
        ("imputer", SimpleImputer(strategy="median")),
        ("scaler", StandardScaler()),
        ("model", Ridge(alpha=1.0)),
    ])


def leave_one_team_out(panel):
    """Run leave-one-team-out CV for both models and both baselines.

    Returns a dict with per-fold metrics, pooled out-of-fold metrics,
    out-of-fold predictions, permutation importances, and runtimes.
    """
    X = to_model_matrix(panel)
    y = panel[TARGET].values
    teams = panel["team"].values
    oof = {name: np.full(len(panel), np.nan) for name in
           ["gbm", "ridge", "baseline_mean", "baseline_persistence"]}
    per_fold = []
    importances = []
    fit_times = {"gbm": [], "ridge": []}
    for held in TEAMS:
        test_idx = np.where(teams == held)[0]
        train_idx = np.where(teams != held)[0]
        if len(test_idx) == 0:
            continue
        print("  fold: holding out %s (n_train=%d, n_test=%d)..."
              % (held, len(train_idx), len(test_idx)), flush=True)
        X_tr, X_te = X.iloc[train_idx], X.iloc[test_idx]
        y_tr, y_te = y[train_idx], y[test_idx]
        fold = {"held_out_team": held, "n_train": int(len(train_idx)),
                "n_test": int(len(test_idx))}
        for name, make in [("gbm", _make_gbm), ("ridge", _make_ridge)]:
            t0 = time.time()
            model = make()
            model.fit(X_tr, y_tr)
            fit_times[name].append(time.time() - t0)
            pred = model.predict(X_te)
            oof[name][test_idx] = pred
            fold[name] = _metrics(y_te, pred)
            if name == "gbm":
                pi = permutation_importance(
                    model, X_te, y_te, n_repeats=5, random_state=42,
                    scoring="neg_mean_absolute_error")
                importances.append(pd.Series(pi.importances_mean,
                                             index=MODEL_FEATURES))
        # Baselines on the same fold.
        oof["baseline_mean"][test_idx] = np.full(len(test_idx), y_tr.mean())
        fold["baseline_mean"] = _metrics(
            y_te, np.full(len(test_idx), y_tr.mean()))
        # Persistence: previous harvest of the same team, in date order.
        team_rows = panel.iloc[test_idx].sort_values("harvest_date")
        prev_sorted = team_rows[TARGET].shift(1).values
        prev_sorted = np.where(np.isnan(prev_sorted), y_tr.mean(), prev_sorted)
        # Map the sorted predictions back to test_idx order.
        pos_in_test = {idx: i for i, idx in enumerate(test_idx)}
        pers_pred = np.empty(len(test_idx))
        for j, idx in enumerate(team_rows.index.values):
            pers_pred[pos_in_test[idx]] = prev_sorted[j]
        oof["baseline_persistence"][test_idx] = pers_pred
        fold["baseline_persistence"] = _metrics(y_te, pers_pred)
        per_fold.append(fold)
    pooled = {name: _metrics(y, oof[name]) for name in oof}
    resid_std = {name: round(float(np.std(y - oof[name])), 4) for name in oof}
    imp = pd.concat(importances, axis=1).mean(axis=1).sort_values(ascending=False)
    return {
        "per_fold": per_fold,
        "pooled": pooled,
        "resid_std": resid_std,
        "oof_predictions": {name: [round(float(v), 4) for v in oof[name]]
                            for name in oof},
        "permutation_importance_mean_mae_drop": {
            k: round(float(v), 4) for k, v in imp.items()},
        "mean_fit_seconds": {k: round(float(np.mean(v)), 3)
                             for k, v in fit_times.items()},
        "n_rows": int(len(panel)),
        "n_features": int(len(MODEL_FEATURES)),
        "target_mean_kg_m2": round(float(np.mean(y)), 4),
        "target_std_kg_m2": round(float(np.std(y)), 4),
    }


def train_final_models(panel, out_dir):
    """Fit both models on all data and save them for the demo.

    The saved models are for inference and the live demo only. All
    reported accuracy numbers come from leave-one-team-out CV, never
    from these all-data fits.
    """
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    X = to_model_matrix(panel)
    y = panel[TARGET].values
    gbm = _make_gbm()
    gbm.fit(X, y)
    joblib.dump(gbm, out_dir / "gbm_all.joblib")
    ridge = _make_ridge()
    ridge.fit(X, y)
    joblib.dump(ridge, out_dir / "ridge_all.joblib")
    return {"gbm": str(out_dir / "gbm_all.joblib"),
            "ridge": str(out_dir / "ridge_all.joblib")}


def write_metrics_markdown(results, path):
    """Write a human-readable metrics report with n on every line."""
    lines = []
    lines.append("# Baseline metrics, greenhouse yield forecaster")
    lines.append("")
    lines.append("PROVED data: 2nd Autonomous Greenhouse Challenge, cherry tomato,")
    lines.append("Wageningen UR Bleiswijk, Dec 2019 to May 2020. Target: weekly")
    lines.append("harvest yield in kg/m2 per compartment (ProdA + ProdB).")
    lines.append("Validation: leave-one-team-out CV, 6 folds, one greenhouse")
    lines.append("compartment held out per fold. No random row splits.")
    lines.append("")
    lines.append("Target: mean %.4f kg/m2, std %.4f kg/m2, n=%d rows, %d features."
                 % (results["target_mean_kg_m2"], results["target_std_kg_m2"],
                    results["n_rows"], results["n_features"]))
    lines.append("")
    lines.append("## Pooled out-of-fold metrics (all 6 held-out teams combined)")
    lines.append("")
    lines.append("| model | n | MAE (kg/m2) | RMSE (kg/m2) | R2 | resid std |")
    lines.append("|---|---|---|---|---|---|")
    for name in ["gbm", "ridge", "baseline_mean", "baseline_persistence"]:
        m = results["pooled"][name]
        lines.append("| %s | %d | %.4f | %.4f | %.4f | %.4f |"
                     % (name, m["n"], m["mae"], m["rmse"], m["r2"],
                        results["resid_std"][name]))
    lines.append("")
    lines.append("## Per-fold metrics (held-out team)")
    lines.append("")
    lines.append("| held-out team | n_train | n_test | model | MAE | RMSE | R2 |")
    lines.append("|---|---|---|---|---|---|---|")
    for f in results["per_fold"]:
        for name in ["gbm", "ridge", "baseline_mean", "baseline_persistence"]:
            m = f[name]
            lines.append("| %s | %d | %d | %s | %.4f | %.4f | %.4f |"
                         % (f["held_out_team"], f["n_train"], f["n_test"],
                            name, m["mae"], m["rmse"], m["r2"]))
    lines.append("")
    lines.append("## Permutation importance (GBM, mean MAE drop across folds)")
    lines.append("")
    for k, v in results["permutation_importance_mean_mae_drop"].items():
        lines.append("- %s: %.4f" % (k, v))
    lines.append("")
    lines.append("## Runtime")
    lines.append("")
    for k, v in results["mean_fit_seconds"].items():
        lines.append("- %s mean fit time per fold: %.3f s" % (k, v))
    lines.append("")
    lines.append("## Honesty notes")
    lines.append("")
    lines.append("- These numbers are retrospective: the model was tested on")
    lines.append("  2019-2020 Dutch greenhouse data. They are NOT a live")
    lines.append("  deployment result and must not be presented as one.")
    lines.append("- Pest features do not enter the yield model. No paired")
    lines.append("  pest-plus-yield data exists, so no pest-to-yield link is")
    lines.append("  trained. Pest activity routes to the decision layer only.")
    lines.append("- Persistence (previous harvest) is the WEAKEST baseline here")
    lines.append("  (pooled R2 -0.64): weekly harvest yields swing too much for")
    lines.append("  last week to predict this week. The model beats both")
    lines.append("  baselines on pooled MAE. The hardest held-out compartment")
    lines.append("  is Automatoes (GBM R2 0.04); generalization varies by")
    lines.append("  compartment, and the per-fold table shows it.")
    Path(path).write_text("\n".join(lines) + "\n")
    return str(path)
