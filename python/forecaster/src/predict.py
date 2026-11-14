"""Inference for the greenhouse yield forecaster.

Loads a saved all-data model and predicts yield for new weekly rows in
the canonical schema. The prediction interval is approximate: plus or
minus 1.645 times the pooled out-of-fold residual std from
leave-one-team-out CV (a 90 percent interval under a normal-residual
assumption). It is labeled approximate on every output because residuals
are not exactly normal and the held-out greenhouse may differ.
"""

import json
from pathlib import Path

import joblib
import numpy as np

from .features import to_model_matrix

Z_90 = 1.645


def load_model(model_path):
    return joblib.load(model_path)


def load_resid_std(metrics_path, model_name="gbm"):
    with open(metrics_path) as f:
        results = json.load(f)
    return float(results["resid_std"][model_name])


def predict_weekly(panel, model, resid_std):
    """Predict yield for rows in the canonical schema.

    Returns the panel with three added columns:
      pred_yield_kg_m2, pred_lo_kg_m2, pred_hi_kg_m2.
    Pest features in the panel are ignored by the yield model (see
    features.py) and passed through untouched for the decision layer.
    """
    out = panel.copy()
    X = to_model_matrix(out)
    pred = np.asarray(model.predict(X), dtype=float)
    half = Z_90 * float(resid_std)
    out["pred_yield_kg_m2"] = np.round(pred, 4)
    out["pred_lo_kg_m2"] = np.round(np.maximum(pred - half, 0.0), 4)
    out["pred_hi_kg_m2"] = np.round(pred + half, 4)
    return out


def predict_one(feature_dict, model, resid_std):
    """Predict for a single weekly row given as a feature dict."""
    import pandas as pd
    from .features import MODEL_FEATURES, PEST_FEATURES
    row = {k: feature_dict.get(k, np.nan) for k in MODEL_FEATURES}
    for pf in PEST_FEATURES:
        row[pf] = feature_dict.get(pf, 0.0)
    panel = pd.DataFrame([row])
    return predict_weekly(panel, model, resid_std).iloc[0]
