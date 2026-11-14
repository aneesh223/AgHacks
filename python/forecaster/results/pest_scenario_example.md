# SYNTHETIC pest scenario: worked decision cards

WARNING: every pest input in this file is SYNTHETIC,
invented to demonstrate the decision layer. The yield
forecasts are COMPUTED from real public data. Nothing
here is a field result. Do not present it as one.

Scenario: Reference compartment, last 4 harvests, pest
pressure ramping 0.10, 0.35, 0.62, 0.88. Area 62.5 m2
(the challenge compartment growing area).

```
========================================================
DECISION CARD: Reference compartment, week 1 (SYNTHETIC pest input)
ACTION: MONITOR
========================================================
Pest pressure index: 0.10 (0 = none, 1 = severe)
Feeding impulses: 2.0 per min | Wingbeats (24h): 4
Species identified: none
Product: No species-specific agent: identify pest first.
Note: Feeding activity detected but no species ID. Inspect plants and set sticky traps before choosing an agent. Do not spray blind.
--------------------------------------------------------
Forecast yield: 0.901 kg/m2 per harvest
Area: 62 m2 | Tomato price: 1.67 euro/kg (PROVED: AGC2 Economics.pdf Table 1)
Expected value over 4 weeks at risk: 565.75 euro
Value at risk if untreated (ASSUMED band): 5% = 28.29, 10% = 56.58, 20% = 113.15 euro
Treatment cost: 4.38 euro (COMPUTED: Encarsia retail $48.95/5000 pupae at 5-10 per m2, USD to EUR 0.92)
Net benefit, mid scenario: 52.20 euro
Saving by NOT treating this clean zone: 4.38 euro
--------------------------------------------------------
DESIGN thresholds: MONITOR below 0.30, TREAT SOON 0.30-0.70, TREAT NOW at or above 0.70. Not validated cutoffs.
ASSUMED scenario band (5/10/20% of expected value). Published B. tabaci tomato losses span 10-90% (Farina et al. 2022); no paired acoustic-plus-yield data exists to fit a real coefficient.
SYNTHETIC: pest pressure, impulse counts, wingbeat counts, and species ID in this card are invented for a pipeline demonstration. The yield forecast is COMPUTED from real public data. Do not present as a field result.
```

```
========================================================
DECISION CARD: Reference compartment, week 2 (SYNTHETIC pest input)
ACTION: TREAT SOON
========================================================
Pest pressure index: 0.35 (0 = none, 1 = severe)
Feeding impulses: 9.0 per min | Wingbeats (24h): 31
Species identified: whitefly
Product: Encarsia formosa (parasitic wasp), 5-10 per m2
Note: Species identified by wingbeat classifier (PROVED method); agent matched to species.
--------------------------------------------------------
Forecast yield: 0.784 kg/m2 per harvest
Area: 62 m2 | Tomato price: 1.55 euro/kg (PROVED: AGC2 Economics.pdf Table 1)
Expected value over 4 weeks at risk: 455.82 euro
Value at risk if untreated (ASSUMED band): 5% = 22.79, 10% = 45.58, 20% = 91.16 euro
Treatment cost: 4.38 euro (COMPUTED: Encarsia retail $48.95/5000 pupae at 5-10 per m2, USD to EUR 0.92)
Net benefit, mid scenario: 41.21 euro
--------------------------------------------------------
DESIGN thresholds: MONITOR below 0.30, TREAT SOON 0.30-0.70, TREAT NOW at or above 0.70. Not validated cutoffs.
ASSUMED scenario band (5/10/20% of expected value). Published B. tabaci tomato losses span 10-90% (Farina et al. 2022); no paired acoustic-plus-yield data exists to fit a real coefficient.
SYNTHETIC: pest pressure, impulse counts, wingbeat counts, and species ID in this card are invented for a pipeline demonstration. The yield forecast is COMPUTED from real public data. Do not present as a field result.
```

```
========================================================
DECISION CARD: Reference compartment, week 3 (SYNTHETIC pest input)
ACTION: TREAT SOON
========================================================
Pest pressure index: 0.62 (0 = none, 1 = severe)
Feeding impulses: 18.0 per min | Wingbeats (24h): 74
Species identified: whitefly
Product: Encarsia formosa (parasitic wasp), 5-10 per m2
Note: Species identified by wingbeat classifier (PROVED method); agent matched to species.
--------------------------------------------------------
Forecast yield: 0.990 kg/m2 per harvest
Area: 62 m2 | Tomato price: 1.55 euro/kg (PROVED: AGC2 Economics.pdf Table 1)
Expected value over 4 weeks at risk: 575.44 euro
Value at risk if untreated (ASSUMED band): 5% = 28.77, 10% = 57.54, 20% = 115.09 euro
Treatment cost: 4.38 euro (COMPUTED: Encarsia retail $48.95/5000 pupae at 5-10 per m2, USD to EUR 0.92)
Net benefit, mid scenario: 53.17 euro
--------------------------------------------------------
DESIGN thresholds: MONITOR below 0.30, TREAT SOON 0.30-0.70, TREAT NOW at or above 0.70. Not validated cutoffs.
ASSUMED scenario band (5/10/20% of expected value). Published B. tabaci tomato losses span 10-90% (Farina et al. 2022); no paired acoustic-plus-yield data exists to fit a real coefficient.
SYNTHETIC: pest pressure, impulse counts, wingbeat counts, and species ID in this card are invented for a pipeline demonstration. The yield forecast is COMPUTED from real public data. Do not present as a field result.
```

```
========================================================
DECISION CARD: Reference compartment, week 4 (SYNTHETIC pest input)
ACTION: TREAT NOW
========================================================
Pest pressure index: 0.88 (0 = none, 1 = severe)
Feeding impulses: 34.0 per min | Wingbeats (24h): 142
Species identified: whitefly
Product: Encarsia formosa (parasitic wasp), 5-10 per m2
Note: Species identified by wingbeat classifier (PROVED method); agent matched to species.
--------------------------------------------------------
Forecast yield: 1.076 kg/m2 per harvest
Area: 62 m2 | Tomato price: 1.55 euro/kg (PROVED: AGC2 Economics.pdf Table 1)
Expected value over 4 weeks at risk: 625.19 euro
Value at risk if untreated (ASSUMED band): 5% = 31.26, 10% = 62.52, 20% = 125.04 euro
Treatment cost: 4.38 euro (COMPUTED: Encarsia retail $48.95/5000 pupae at 5-10 per m2, USD to EUR 0.92)
Net benefit, mid scenario: 58.14 euro
--------------------------------------------------------
DESIGN thresholds: MONITOR below 0.30, TREAT SOON 0.30-0.70, TREAT NOW at or above 0.70. Not validated cutoffs.
ASSUMED scenario band (5/10/20% of expected value). Published B. tabaci tomato losses span 10-90% (Farina et al. 2022); no paired acoustic-plus-yield data exists to fit a real coefficient.
SYNTHETIC: pest pressure, impulse counts, wingbeat counts, and species ID in this card are invented for a pipeline demonstration. The yield forecast is COMPUTED from real public data. Do not present as a field result.
```
