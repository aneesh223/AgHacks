# BiteCount honesty slide: exact text for the deck

Precision and Digital Agriculture Hackathon, UIUC, Nov 13 to 15, 2026. Plant Track, Challenge 2.

This file contains the exact text for the honesty slide, plus the PROVED vs COMPUTED table and the numbers table that go on the validation slide. Copy the text verbatim into the deck. Fill in the bracketed numbers from the validation run on Sunday morning. Do not present the slide with brackets still in it.

No em dashes are used anywhere in this file.

## The honesty slide (one slide, shown for 30 seconds, read aloud)

Title: What we know, what we do not know

Left column, heading: PROVED (this weekend, our data)

- The phone counts feeding impulses from live mealworms in grain, in the 1565 to 6000 Hz band, against a control jar that reads [N] impulses per minute.
- The wingbeat classifier names 6 mosquito species from Wingbeats recordings at [X] percent accuracy on our held-out test set, running on the phone with no server.
- The forecaster predicts greenhouse crop performance from organizer climate and plant data with a held-out MAPE of [Y] percent. Adding pest activity changes the error by [Z] percent. (If the change is zero or negative, say so. A zero is a result.)
- The phone microphone captures wingbeat tones through air from a played-back recording. This is a pipeline proof, not a field test.

Right column, heading: NOT PROVED (open questions, next experiments)

- We have not detected a greenhouse pest (whitefly, thrips, aphid, spider mite) with any mode. Our demo insect is a mealworm, a stored product pest. Sap feeders may be too quiet to detect. This is the biggest open question.
- Our wingbeat model measures 73.9 percent ensemble accuracy on HumBugDB (6-class, grouped splits, n=3,452 test windows). The published 89 to 97 percent range is laboratory data on the Wingbeats opto-acoustic dataset, not our model. We have not measured accuracy in a real greenhouse with fans running.
- We have not measured any dollar savings. The dollar figures on the decision card are projections from published IPM savings data, not measured results.
- We have not tested the stem clip in soil or on a live crop. If it is in the demo, it is a prototype. If it is cut, this line says "The stem clip was cut for time. The contact sensor is the next module."
- We do not know whether the mealworm impulse rate transfers to any other species. Mankin 2000 says activity varies widely between individuals and species.

Bottom line, in bold: "We built inside the physics. We count what is countable, we classify what is tonal, and we say what we have not measured."

## What we do not claim (the do-not-pitch list, for the team's reference)

Do not say any of these on stage, in the demo, or in the Q and A. If a judge asks, the answer is "We do not claim that."

1. We do not claim the phone identifies a pest species from its feeding sound. Mankin 2000.
2. We do not claim the phone hears through soil. Soil attenuation is about 600 dB per meter.
3. We do not claim the phone hears corn rootworm, or any underground pest, without a contact sensor.
4. We do not claim the mealworm result transfers to whitefly, thrips, aphids, or spider mites.
5. We do not claim the wingbeat classifier works on whitefly, or on any species outside the six in Wingbeats.
6. We do not claim a dollar saving measured in the field. Projections only, labeled as projections.
7. We do not claim to have invented phone-based pest detection. HumBug (2021), A-SPIDS (2024, 2026), and Bick (2023) did the components first.
8. We do not claim the stem clip works if it was cut. Do not show a photo of a piezo disc and imply it produced data.
9. We do not claim the greenhouse is quiet. Fans and HVAC are real noise sources.
10. We do not claim the forecaster is validated on an external greenhouse. It is validated on held-out organizer data only.
11. We do not claim the phone replaces sticky traps, scouting, or lab testing. It is a triage layer on top of them.
12. We do not claim the wingbeat demo used a live mosquito. It used a played-back recording, labeled as such.

## PROVED vs COMPUTED: definitions for the whole pitch

PROVED means: measured by this team, this weekend, on data the team collected or on a held-out split of a public dataset, with n stated and the method described. A PROVED number can be reproduced from the team's code and data.

COMPUTED means: calculated from published figures, from a model the team did not validate in the field, or from an assumption the team states explicitly. A COMPUTED number is a projection, an estimate, or a literature value, and it must be labeled as such on the slide where it appears.

Every number in the pitch carries one of these two labels. No number appears unlabeled.

PROVED numbers (fill in from the validation run):

- Wingbeat classifier accuracy on held-out Wingbeats test set: [X] percent, n = [N] clips, per-class F1 in the table below.
- Jar impulse rate, infested jar: [A] impulses per minute, mean over [M] minutes, range [low] to [high].
- Jar impulse rate, control jar: [B] impulses per minute, mean over [M] minutes, range [low] to [high].
- Jar detection: infested vs control, [P] percent correct classification across [Q] ten-minute windows.
- Forecaster held-out MAPE: [Y] percent on [R] held-out samples.
- Forecaster ablation: climate-only MAPE [Y1] percent, climate plus pest activity MAPE [Y2] percent, change [Z] percent.
- On-device inference time: wingbeat classification [T] ms per clip, impulse counting runs in real time.
- Phone battery: [H] hours of continuous recording and inference (measure it, do not estimate it).

COMPUTED numbers (label as projections on every slide where they appear):

- Projected spray savings per acre: [D] dollars, computed from published IPM savings rates (Florida vegetables 95 dollars per acre, lettuce 25 to 40 percent fewer sprays) applied to the greenhouse's spray costs. Labeled: "Illustrative projection from published IPM data, not a measured result."
- Projected yield loss avoided: [E] percent, computed from the published 15 to 30 percent greenhouse pest loss range and the assumed detection lead time. Labeled: "Illustrative projection, assumes early detection prevents [F] percent of loss."
- Corn rootworm cost: about 2 billion dollars per year in yield losses plus about 1 billion dollars per year in control costs. Source: Tabashnik and Carriere 2025, PNAS. Labeled: "Literature value, not our measurement."
- Greenhouse pest losses: 15 to 30 percent of potential yield. Source: Horticulturae 2026 review. Labeled: "Literature value."

## The numbers table (validation slide)

Copy this table into the deck. Fill in every bracket from the Sunday morning validation run. If a cell cannot be filled, write "Not measured" in that cell. Never leave a cell blank, and never invent a number.

| Measurement | Value | n | Method | Label |
|---|---|---|---|---|
| Wingbeat accuracy, held-out test | [X] percent | [N] clips | 6-class, grouped by recording session | PROVED |
| Wingbeat per-class F1, worst class | [F] | [N] clips | Same test set | PROVED |
| Wingbeat inference time, on-device | [T] ms per clip | [K] clips timed | iPhone 17 Pro Max | PROVED |
| Jar impulse rate, infested | [A] per min | [M] minutes | 1565 to 6000 Hz band, burst criterion | PROVED |
| Jar impulse rate, control | [B] per min | [M] minutes | Same method, no insects | PROVED |
| Jar detection accuracy | [P] percent | [Q] windows | Infested vs control, 10-min windows | PROVED |
| Forecaster MAPE, held-out | [Y] percent | [R] samples | Organizer data, grouped split | PROVED |
| Forecaster ablation delta | [Z] percent | [R] samples | Climate-only vs climate plus pest | PROVED |
| Projected spray savings | [D] dollars per acre | n/a | Published IPM rates applied | COMPUTED |
| Corn rootworm annual cost | 2B yield plus 1B control | n/a | Tabashnik and Carriere 2025 | COMPUTED |
| Greenhouse pest yield loss | 15 to 30 percent | n/a | Horticulturae 2026 review | COMPUTED |

## The one-line honesty statement for the pitch

Say this verbatim at the end of the demo, before Q and A:

"We counted what is countable, we classified what is tonal, and we told you what we have not measured. The physics decides the product, and we built inside it."
