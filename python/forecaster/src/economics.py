"""Economics for the BiteCount decision card.

PROVED prices come from the challenge's own Economics.pdf (Table 1,
tomato price by date and Brix) and from retail biocontrol listings.
ASSUMED values are labeled in code and on the card.

Tomato prices (PROVED, Economics.pdf Table 1, euro/kg, cv Axiany):
  Price depends on harvest date and on Brix (total soluble solids).
  Class A fruit sells at full price, Class B at half price.
  The table below is transcribed from the PDF. Brix 6 is the low end,
  Brix 10 the high end; prices between are linearly interpolated.

Treatment cost (COMPUTED from PROVED retail prices):
  Encarsia formosa, the standard greenhouse whitefly parasitoid:
    $48.95 per 5,000 pupae on cards (Happy Hydro, retrieved Nov 2026)
    $80.95 per 10,000 loose pupae (Happy Hydro, retrieved Nov 2026)
    Typical release rate 1-10 wasps per m2 (vendor guidance).
  At 5 wasps/m2: $48.95 covers 1,000 m2, about $0.05/m2 per release.
  At 10 wasps/m2: about $0.10/m2 per release.
  USD to EUR at 0.92 (ASSUMED rate, stated on the card).
  DEFAULT_TREATMENT_COST_EUR_M2 = 0.07 covers the 5-10 wasps/m2 range.
  Commercial bulk pricing is cheaper; retail is the conservative end.

Assumed pest loss band (ASSUMED, not measured):
  Published B. tabaci tomato yield losses span 10-90 percent (Farina et
  al. 2022, Insects 13, 351), mostly virus-mediated; direct feeding in
  the same study cut leaf area 61 percent and shoot dry weight 32
  percent under lab infestation. No paired acoustic-plus-yield data
  exists to fit a real coefficient, so the card shows a scenario band
  at 5, 10, and 20 percent of the at-risk yield, labeled ASSUMED, with
  10 percent as the mid scenario. The band is a decision aid, not a
  measurement. The recommendation (treat vs monitor) is driven by the
  pest pressure threshold, not by the assumed loss.
"""

import pandas as pd

# (date, price at Brix 10, price at Brix 6), euro/kg. From Economics.pdf.
TOMATO_PRICE_TABLE = [
    ("2020-01-01", 5.00, 3.00),
    ("2020-01-14", 5.00, 3.00),
    ("2020-01-15", 5.20, 3.50),
    ("2020-01-28", 5.20, 3.50),
    ("2020-01-29", 4.50, 3.50),
    ("2020-02-11", 4.50, 3.50),
    ("2020-02-12", 4.20, 2.80),
    ("2020-02-25", 4.20, 2.80),
    ("2020-02-26", 3.80, 2.50),
    ("2020-03-10", 3.80, 2.50),
    ("2020-03-11", 3.20, 2.20),
    ("2020-03-24", 3.20, 2.20),
    ("2020-03-25", 2.80, 2.00),
    ("2020-04-07", 2.80, 2.00),
    ("2020-04-08", 2.60, 1.80),
    ("2020-04-21", 2.60, 1.80),
    ("2020-04-22", 2.40, 1.60),
    ("2020-05-05", 2.40, 1.60),
    ("2020-05-06", 2.50, 1.40),
    ("2020-05-19", 2.50, 1.40),
    ("2020-05-20", 2.60, 1.20),
    ("2020-06-02", 2.60, 1.20),
    ("2020-06-03", 2.50, 1.10),
    ("2020-06-16", 2.50, 1.10),
    ("2020-06-17", 2.50, 1.10),
]

USD_TO_EUR = 0.92  # ASSUMED conversion rate, stated on the card.
DEFAULT_TREATMENT_COST_EUR_M2 = 0.07  # COMPUTED, see module docstring.
ASSUMED_LOSS_RATES = (0.05, 0.10, 0.20)  # ASSUMED scenario band.

# Decision thresholds on pest_pressure_index. DESIGN thresholds, not
# validated cutoffs: no paired data exists to fit them. They are the
# team's stated operating policy and are printed on the card.
TREAT_SOON_THRESHOLD = 0.30
TREAT_NOW_THRESHOLD = 0.70


def tomato_price_eur_kg(date, brix=7.0):
    """Tomato price in euro/kg for a harvest date and Brix value.

    Uses the price in force on that date (last table entry on or before
    the date) and linearly interpolates between the Brix 6 and Brix 10
    columns. Brix is clamped to [6, 10]. Default Brix 7.0 is near the
    measured TomQuality TSS values (about 7.9) and is the conservative
    side of the observed range.
    """
    date = pd.Timestamp(date)
    table = [(pd.Timestamp(d), hi, lo) for d, hi, lo in TOMATO_PRICE_TABLE]
    chosen = table[0]
    for entry in table:
        if entry[0] <= date:
            chosen = entry
        else:
            break
    _, price_hi, price_lo = chosen
    brix = min(10.0, max(6.0, float(brix)))
    frac = (brix - 6.0) / 4.0
    return price_lo + frac * (price_hi - price_lo)


def treatment_cost_eur(area_m2, cost_per_m2=DEFAULT_TREATMENT_COST_EUR_M2):
    """Cost of one Encarsia release over an area, in euro."""
    return float(area_m2) * float(cost_per_m2)
