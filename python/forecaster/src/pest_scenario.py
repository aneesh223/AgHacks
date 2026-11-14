"""SYNTHETIC pest scenario: a plumbing demonstration, not a result.

This module injects an invented pest pressure series into the decision
layer to prove the pipeline works end to end: forecast plus pest
features in, decision cards out. Everything it produces is labeled
SYNTHETIC in the output files, in the card text, and in this docstring.

What it does NOT do:
  - It does NOT train or change the yield model. The model has no pest
    input, because no paired pest-plus-yield data exists.
  - It does NOT measure any pest-to-yield link. The loss band on the
    cards is the ASSUMED 5/10/20 percent scenario band.
  - It must NEVER be presented as measured pest data or as a field
    result. It is a demo of the decision layer with invented inputs.

The scenario: the Reference compartment, last 4 harvest events of the
season, with pest pressure ramping 0.10, 0.35, 0.62, 0.88 across the
four weeks, wingbeat counts rising with it, and whitefly identified
from week 2 onward. Each week produces one decision card.
"""

import json
from pathlib import Path

from .decision_card import build_decision_card, render_card_text
from .predict import load_model, load_resid_std, predict_weekly

SCENARIO = [
    # (pressure_index, impulses_per_min, wingbeats_24h, species)
    (0.10, 2.0, 4, None),
    (0.35, 9.0, 31, "whitefly"),
    (0.62, 18.0, 74, "whitefly"),
    (0.88, 34.0, 142, "whitefly"),
]


def run_pest_scenario(panel, model_path, metrics_path, out_dir, area_m2=62.5):
    """Run the SYNTHETIC scenario and write the example outputs."""
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    model = load_model(model_path)
    resid_std = load_resid_std(metrics_path, "gbm")
    ref = panel[panel["team"] == "Reference"].sort_values("harvest_date")
    last4 = ref.tail(4).copy().reset_index(drop=True)
    pred = predict_weekly(last4, model, resid_std)
    cards = []
    for i, (pressure, impulses, wingbeats, species) in enumerate(SCENARIO):
        row = pred.iloc[i]
        card = build_decision_card(
            zone="Reference compartment, week %d (SYNTHETIC pest input)" % (i + 1),
            forecast_yield_kg_m2=float(row["pred_yield_kg_m2"]),
            area_m2=area_m2,
            harvest_date=row["harvest_date"],
            pest_pressure_index=pressure,
            pest_impulses_per_min=impulses,
            pest_wingbeat_count_24h=wingbeats,
            identified_species=species,
            brix=7.0,
            weeks_at_risk=4,
        )
        card["synthetic_warning"] = (
            "SYNTHETIC: pest pressure, impulse counts, wingbeat counts, "
            "and species ID in this card are invented for a pipeline "
            "demonstration. The yield forecast is COMPUTED from real "
            "public data. Do not present as a field result.")
        cards.append(card)
    with open(out_dir / "pest_scenario_cards.json", "w") as f:
        json.dump(cards, f, indent=2, default=str)
    lines = []
    lines.append("# SYNTHETIC pest scenario: worked decision cards")
    lines.append("")
    lines.append("WARNING: every pest input in this file is SYNTHETIC,")
    lines.append("invented to demonstrate the decision layer. The yield")
    lines.append("forecasts are COMPUTED from real public data. Nothing")
    lines.append("here is a field result. Do not present it as one.")
    lines.append("")
    lines.append("Scenario: Reference compartment, last 4 harvests, pest")
    lines.append("pressure ramping 0.10, 0.35, 0.62, 0.88. Area 62.5 m2")
    lines.append("(the challenge compartment growing area).")
    lines.append("")
    for card in cards:
        lines.append("```")
        lines.append(render_card_text(card))
        lines.append(card["synthetic_warning"])
        lines.append("```")
        lines.append("")
    (out_dir / "pest_scenario_example.md").write_text("\n".join(lines))
    return cards
