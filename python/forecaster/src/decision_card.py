"""The decision card: spray this, skip that, save this much.

The card is the decision layer of the BiteCount entry. It takes a yield
forecast (from the forecaster) plus acoustic pest features (from the
listening modules) and produces one action per greenhouse zone.

Recommendation logic (DESIGN thresholds, printed on the card):
  pest_pressure_index < 0.30 : MONITOR. Keep listening, no treatment.
  0.30 to 0.70               : TREAT SOON. Schedule a biocontrol release.
  >= 0.70                    : TREAT NOW. Release today.

Product logic (honest about what the ear can and cannot prove):
  If the wingbeat classifier identified a species, the card names the
  matching biocontrol agent (whitefly -> Encarsia formosa).
  If only feeding activity was detected (no species ID), the card does
  NOT name a species-specific agent. It recommends inspection plus
  sticky traps to identify the pest first, because prescribing a
  species-specific agent for an unknown pest is exactly the kind of
  overclaim this project refuses to make.

Dollar math (all values labeled PROVED / COMPUTED / ASSUMED):
  Expected yield value = forecast yield x area x tomato price.
  At-risk value = expected value x ASSUMED loss rate (band 5/10/20%).
  Treatment cost = area x 0.07 euro/m2 (COMPUTED from retail prices).
  Net benefit (mid scenario) = at-risk value at 10% - treatment cost.
  Skip-zone saving = treatment cost avoided on zones below threshold.
"""

from .economics import (
    ASSUMED_LOSS_RATES,
    DEFAULT_TREATMENT_COST_EUR_M2,
    TREAT_NOW_THRESHOLD,
    TREAT_SOON_THRESHOLD,
    tomato_price_eur_kg,
    treatment_cost_eur,
)

# Species-specific biocontrol agents. Only used when the wingbeat
# classifier actually identified the species.
BIOCONTROL = {
    "whitefly": "Encarsia formosa (parasitic wasp), 5-10 per m2",
    "greenhouse_whitefly": "Encarsia formosa (parasitic wasp), 5-10 per m2",
    "thrips": "Amblyseius cucumeris (predatory mite), per supplier rate",
    "spider_mite": "Phytoseiulus persimilis (predatory mite), per supplier rate",
    "aphid": "Aphidius colemani (parasitic wasp), per supplier rate",
}


def recommend_action(pressure_index):
    """Map pest pressure to an action tier. DESIGN thresholds."""
    p = float(pressure_index)
    if p >= TREAT_NOW_THRESHOLD:
        return "TREAT NOW"
    if p >= TREAT_SOON_THRESHOLD:
        return "TREAT SOON"
    return "MONITOR"


def build_decision_card(zone, forecast_yield_kg_m2, area_m2, harvest_date,
                        pest_pressure_index=0.0, pest_impulses_per_min=0.0,
                        pest_wingbeat_count_24h=0, identified_species=None,
                        brix=7.0, weeks_at_risk=4):
    """Build one decision card for one greenhouse zone.

    forecast_yield_kg_m2 is the predicted yield for ONE harvest event.
    weeks_at_risk scales it to the exposure window (default 4 weeks,
    about 6 harvest events at the challenge's 3-per-2-weeks cadence).
    """
    price = tomato_price_eur_kg(harvest_date, brix=brix)
    action = recommend_action(pest_pressure_index)
    # Exposure: expected yield value over the at-risk window.
    harvests_in_window = weeks_at_risk * 1.5  # 3 harvests per 2 weeks
    expected_yield = float(forecast_yield_kg_m2) * harvests_in_window
    expected_value = expected_yield * float(area_m2) * price
    treat_cost = treatment_cost_eur(area_m2)
    loss_band = {}
    for rate in ASSUMED_LOSS_RATES:
        loss_band["%.0f%%" % (rate * 100)] = round(expected_value * rate, 2)
    mid_loss = expected_value * ASSUMED_LOSS_RATES[1]
    net_benefit_mid = round(mid_loss - treat_cost, 2)
    if identified_species and identified_species in BIOCONTROL:
        product = BIOCONTROL[identified_species]
        product_note = ("Species identified by wingbeat classifier "
                        "(PROVED method); agent matched to species.")
    elif identified_species:
        product = "No species-specific agent: unknown species."
        product_note = ("Wingbeat classifier named a species with no "
                        "matched agent in the table. Inspect first.")
    else:
        product = "No species-specific agent: identify pest first."
        product_note = ("Feeding activity detected but no species ID. "
                        "Inspect plants and set sticky traps before "
                        "choosing an agent. Do not spray blind.")
    card = {
        "zone": zone,
        "action": action,
        "pest_pressure_index": round(float(pest_pressure_index), 3),
        "pest_impulses_per_min": float(pest_impulses_per_min),
        "pest_wingbeat_count_24h": int(pest_wingbeat_count_24h),
        "identified_species": identified_species,
        "recommended_product": product,
        "product_note": product_note,
        "forecast_yield_kg_m2_per_harvest": round(float(forecast_yield_kg_m2), 4),
        "area_m2": float(area_m2),
        "tomato_price_eur_kg": round(price, 2),
        "tomato_price_source": "PROVED: AGC2 Economics.pdf Table 1",
        "expected_value_eur_window": round(expected_value, 2),
        "weeks_at_risk": weeks_at_risk,
        "assumed_loss_band_eur": loss_band,
        "assumed_loss_note": ("ASSUMED scenario band (5/10/20% of "
                              "expected value). Published B. tabaci tomato "
                              "losses span 10-90% (Farina et al. 2022); "
                              "no paired acoustic-plus-yield data exists "
                              "to fit a real coefficient."),
        "treatment_cost_eur": round(treat_cost, 2),
        "treatment_cost_source": ("COMPUTED: Encarsia retail $48.95/5000 "
                                  "pupae at 5-10 per m2, USD to EUR 0.92"),
        "net_benefit_mid_scenario_eur": net_benefit_mid,
        "skip_saving_eur": round(treat_cost, 2) if action == "MONITOR" else 0.0,
        "thresholds_note": ("DESIGN thresholds: MONITOR below 0.30, "
                            "TREAT SOON 0.30-0.70, TREAT NOW at or above "
                            "0.70. Not validated cutoffs."),
    }
    return card


def render_card_text(card):
    """Render a card as plain text for the demo screen and the pitch."""
    lines = []
    lines.append("=" * 56)
    lines.append("DECISION CARD: %s" % card["zone"])
    lines.append("ACTION: %s" % card["action"])
    lines.append("=" * 56)
    lines.append("Pest pressure index: %.2f (0 = none, 1 = severe)"
                 % card["pest_pressure_index"])
    lines.append("Feeding impulses: %.1f per min | Wingbeats (24h): %d"
                 % (card["pest_impulses_per_min"],
                    card["pest_wingbeat_count_24h"]))
    lines.append("Species identified: %s"
                 % (card["identified_species"] or "none"))
    lines.append("Product: %s" % card["recommended_product"])
    lines.append("Note: %s" % card["product_note"])
    lines.append("-" * 56)
    lines.append("Forecast yield: %.3f kg/m2 per harvest"
                 % card["forecast_yield_kg_m2_per_harvest"])
    lines.append("Area: %.0f m2 | Tomato price: %.2f euro/kg (%s)"
                 % (card["area_m2"], card["tomato_price_eur_kg"],
                    card["tomato_price_source"]))
    lines.append("Expected value over %d weeks at risk: %.2f euro"
                 % (card["weeks_at_risk"], card["expected_value_eur_window"]))
    band = card["assumed_loss_band_eur"]
    lines.append("Value at risk if untreated (ASSUMED band): 5%% = %.2f, "
                 "10%% = %.2f, 20%% = %.2f euro"
                 % (band["5%"], band["10%"], band["20%"]))
    lines.append("Treatment cost: %.2f euro (%s)"
                 % (card["treatment_cost_eur"], card["treatment_cost_source"]))
    lines.append("Net benefit, mid scenario: %.2f euro"
                 % card["net_benefit_mid_scenario_eur"])
    if card["action"] == "MONITOR":
        lines.append("Saving by NOT treating this clean zone: %.2f euro"
                     % card["skip_saving_eur"])
    lines.append("-" * 56)
    lines.append(card["thresholds_note"])
    lines.append(card["assumed_loss_note"])
    return "\n".join(lines)
