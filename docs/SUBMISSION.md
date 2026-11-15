# Submission draft for iKompete (PROPOSED)

Draft written Sat Nov 14, 22:30 Central by Claude from Aneesh's session.
Nothing here is final until the team accepts it. Every number is quoted from
`TRUTH.md` with its label; if `TRUTH.md` changes, it wins. The form fields and
the required deliverables below come from the rules summary on the team's
Notion page, which was compiled from the Rules PDF and the Track 3 PDF and
has not been checked against the PDFs line by line.

Deadline: Sun Nov 15, 12:00 Central (DESIGN). Team target: 11:00 (DESIGN).

## 1. Form fields

| Field | Draft |
|---|---|
| Project title | Pick one (section 9): "OpenRover: localization that says when it cannot be trusted" |
| Technical Lead | Aneesh Jonnala |
| Domain Lead | Aritro Bhattacharjee |
| Team members | Aarush Laddha, Ansh Codavalli |
| Track and Challenge | Track 3, Challenge 1: maintain reliable agricultural-robot localization using multimodal sensing |
| Demo video | Link to add after upload. At most 2:00 (DESIGN), public or unlisted, checked in a private window |
| Datasets | Section 7 |

## 2. Problem statement

A small ground robot that scouts or treats citrus trees one at a time has to
know which tree it is at. Under the canopy its sensors degrade: GPS drops out
or bounces, wheels slip, and a robot that does not notice acts at the wrong
tree, which wastes the treatment and misses the tree that needed it. Citrus
greening, spread by the Asian citrus psyllid, cost Florida 4.4 billion dollars
in lost production from 2012 to 2016 and about 7,900 jobs (PROVED, USDA
Agricultural Research Service, `TRUTH.md`), and it has no cure, so finding and
treating the right trees is the whole fight.

Intended user: the grower or scout who walks with the machine on a scouting
pass. Operational moment: arrival at each tree. The machine shows one word
and one number, and the person decides. A treatment decision stays with a
licensed person.

## 3. Solution overview

The robot fuses its position sources, checks each one against the others,
sets aside a source that stops agreeing, and reports a 95 percent position
error bound in metres. At each target it compares that bound with a fixed
tolerance and answers TREAT, HOLD (wait and try again) or STOP and fall back
to the operator.

```mermaid
flowchart TD
    A["Sensor inputs: GPS, wheel odometry, inertial increments"] --> B["Consistency check: does each source agree with the others?"]
    B -->|agrees| C["Fusion filter"]
    B -->|disagrees| Q["Quarantine that source"]
    Q --> C
    C --> D["State estimate: position and a 95 percent error bound in metres"]
    D --> E{"Bound within the tolerance at this target?"}
    E -->|yes| T["TREAT"]
    E -->|not yet| H["HOLD: wait, then try again"]
    E -->|still no| S["STOP: hand back to the operator"]
    H --> D
    T --> O["Operator sees the word, the number and which sources are trusted"]
    S --> O
    O -->|"moves on, or re-fixes position at a known marker"| A
```

The live prototype shows the same idea on a phone on a cart: the phone tracks
itself, shows its position uncertainty, a go, slow or stop word and which
sources it trusts, and sends that to a laptop. It can also record 10 s (DESIGN) of
sound, name it with a confidence or say "No call", and store the result on
the laptop. The prototype is supplementary; the scored evidence is the
CitrusFarm evaluation.

## 4. Technical approach

- **Baselines:** wheel odometry alone, and naive fusion that trusts every
  source.
- **Our approach:** the same filter with a consistency monitor that
  quarantines a source, a bound scaled by a multiplier of 5.15 (DESIGN, fitted
  on sequence 01 only), and a gate with a 5.0 m tolerance (DESIGN), a 10 s
  wait and at most 2 holds (DESIGN).
- **Data and preprocessing:** CitrusFarm ground truth and wheel odometry bags
  are converted to CSV by `datasets/citrusfarm/convert_citrusfarm.py`. The
  first 200 s (DESIGN) of a sequence are a calibration segment that sizes the
  propagation noise from measured odometry error; nothing is scored there.
- **Split:** by sequence. Sequence 01 is tuning only. Sequence 03 is held
  out; the evaluator was frozen by hash before it was read.
- **Schedule (DESIGN):** 36 targets, one every 30 s from 200 s to 1250 s.
  Faults are injected from 500 s for 10, 30 or 60 s.
- **Timing and frame assumptions:** ground truth is the post-processed RTK
  trajectory. Wheel odometry is rotated into that frame using the calibration
  segment only. The GPS stream in the evaluation is SYNTHETIC phone-grade
  noise on the RTK positions, and there is no independent IMU stream, so IMU
  drift is injected into the propagation increments.
- **What counts as an improvement:** on a held-out sequence, (1) lower
  position error against RTK than both baselines in every fault scenario,
  (2) a 95 percent bound that contains the true position more often than
  either baseline's, with 0.95 as the target, and (3) no TREAT decision at the
  wrong target. Being useful as well as careful also needs a treat rate above
  zero.

## 5. Results

Held-out CitrusFarm sequence 03. All COMPUTED; GPS noise and faults are
SYNTHETIC, wheel odometry and ground truth are MEASURED; one sequence and one
seed per scenario. The position error rows are waiting for the pocketnav
owner's sign-off (`TRUTH.md`, Current localization evidence).

Position error, ATE RMSE in metres against RTK (n = 17079 steps):

| Scenario | Ours (quarantine) | Naive fusion | Wheel odometry alone |
|---|---|---|---|
| No fault | 4.361 | 6.918 | 127.454 |
| GPS denial 10 s | 4.415 | 7.028 | 127.454 |
| GPS denial 30 s | 4.742 | 7.710 | 127.454 |
| GPS denial 60 s | 6.826 | 12.149 | 127.454 |
| GPS multipath 60 s | 6.826 | 7.342 | 127.454 |
| Odometry blackout 60 s | 4.251 | 6.773 | 150.197 |
| Wheel slip 60 s | 4.343 | 6.948 | 124.580 |
| IMU drift 60 s (SYNTHETIC increments) | 4.337 | 6.937 | 124.412 |

Against the three tests in section 4:

1. **Position error: met on this sequence.** Lower than both baselines in all
   eight scenarios.
2. **Bound coverage: better than the baselines, short of the target.**
   0.733 to 0.755 for ours, 0.352 to 0.391 for naive fusion and 0.072 to 0.248
   for odometry alone (n = 15078), against a target of 0.95.
3. **Wrong targets: none, because nothing was treated.** The gate answered
   TREAT at 0 of 36 targets in every scenario, so the wrong-target rate is
   n/a, not zero. The mean bound was 8.503 m against a 5.0 m tolerance.

Detection (quarantine mode): GPS denial was flagged 1.968 s after onset and
GPS multipath after 0.968 s. Wheel slip and IMU drift were not cleanly
detected: the same kind of disagreement also appears 19 times with no fault
injected.

Sound classifier, the only sentence we use: "On held-out public recordings,
scored one 5 s window at a time, it named a class on 3687 of 4812 windows
(coverage 0.7662) and was right on 0.9588 of those it named (COMPUTED). The
app averages its windows, and outdoor capture is UNMEASURED."

## 6. Constraints and limitations

- **It refuses every target.** The bound is wider than the tolerance, so the
  gate is careful but not yet useful. Refusing is not the same as treating
  the right tree.
- **The bound is overconfident on new data.** Coverage is about 0.95 on the
  tuning sequence and 0.73 on the held-out one.
- **One held-out sequence, one seed.** Five more sequences were tried and
  are too short for the frozen schedule, so they are UNMEASURED (recorded in
  pull request 20, not merged yet).
- **Synthetic inputs.** GPS noise and every fault are generated by our code.
  There is no independent IMU stream.
- **Slip and drift are not separated from ordinary disagreement.**
- **The 5.0 m tolerance is a design value,** not yet tied to a cited tree
  spacing.
- **The prototype is a bench and lawn demo.** The cart is driven from a
  laptop keyboard or pushed by hand, direction finding is not built, and the
  sound model is not field validated.
- **Not ready for unsupervised field use, and not a certified safety
  system.**

What a production version would need: a real GNSS receiver and an
independent IMU on the machine; the bound recalibrated on more sequences and
on the grower's own site; a tolerance taken from the orchard's tree spacing;
a slip check that does not rely on GPS; field recordings for the sound model;
and motor firmware whose stop has been tested on the machine.

## 7. Datasets

| Dataset | Source and licence | Role |
|---|---|---|
| CitrusFarm (Teng, Wang, Song, Karydis) | AWS Open Data, https://registry.opendata.aws/citrus-farm/ . CC BY-SA 4.0 | Primary. Sequence 01 for tuning, sequence 03 held out. Not redistributed |
| InsectSet66 and InsectSet32 | Zenodo records 8252141 and 7072196. CC BY 4.0 on the records; the InsectSet66 README says CC BY-SA 4.0 and we treat it as that | Supplementary: insect classes of the prototype's sound classifier. Not in git |
| ESC-50 | github.com/karoldvl/ESC-50. CC BY-NC 3.0 overall, single clips CC0, CC BY or CC BY-NC | Supplementary: 13 (COMPUTED) classes and mixing noise for the sound classifier, and the small insect activity diagnostic bundled in the app (`python/pest_audio/models/esc50_local`). Non-commercial. Not in git |
| iNaturalist research grade sounds | iNaturalist API. Licence per recording, listed in `python/pest_audio/multiclass/sources.json`, most of them CC BY-NC. No recording under no-derivatives terms is used | Supplementary: animal and bird classes of the sound classifier. Non-commercial demo use only. Not in git |
| LibriSpeech dev-clean and test-clean | OpenSLR 12. CC BY 4.0 | Supplementary: the human speech class and speech noise for the sound classifier; one short excerpt is a check fixture (`apps/ios/pest-sound-checks/fixtures/NOTICE.md`) |
| Sound check fixtures | 16 (COMPUTED) short excerpt files in `apps/ios/pest-sound-checks/fixtures/`, each credited with its licence in the `NOTICE.md` beside them | App self-checks only |
| Synthetic background sounds | Generated by `python/pest_audio/multiclass/synth.py` (SYNTHETIC) | Background class of the sound classifier, training and validation only |
| Two demo clips | iNaturalist observation 310379520 (CC0 1.0) and observation 388337544 ((c) Mary, CC BY 4.0), `docs/demo/clips/NOTICE.md` | Played from a speaker in the video and in bench tests |
| EfficientAT pretrained weights | MIT repository, `docs/verification/OPENROVER-PORT.md` | Starting point for the sound classifier |
| Qwen3.5-2B | Apache-2.0, `docs/verification/LOCAL-MODEL.md` | On-device assistant, used as published |
| KITTI odometry poses | cvlibs.net/datasets/kitti. CC BY-NC-SA 3.0 (PROVED, read on the KITTI site Sun Nov 15, 2026) | Earlier development and a unit-test fixture. Not in the reported results |
| AGHRI | CC BY 4.0, `docs/DATASETS.md` | Looked at on Friday for Challenge 2, then cut. Not used in the submission |
| HumBugDB | Zenodo record 6478589. CC BY 4.0, `python/wingbeat/README.md` | An earlier mosquito sound direction, cut. Not used in the submission |
| Autonomous Greenhouse Challenge, second edition | DOI 10.4121/uuid:88d22c60-21b3-4ea8-90db-20249a5be2a7. CC0, `python/forecaster/README.md` | An earlier forecasting direction, cut. Not used in the submission |
| OpenStreetMap and USDA NAIP aerial imagery | OSM geometry under ODbL; NAIP frame is public domain. `web/sim/README.md` | Only the browser scene in `web/sim`. List it in the form only if that scene, or anything built on it, appears in the video |

## 8. Reused pre-event work

Use the statement in `README.md`, section "Reused pre-event work", word for
word.

## 9. Open choices for the team

- **Title.** Other options: "BiteCount Auto: a scouting cart that knows when
  it has lost its place"; "OpenRover: treat the right tree, or say you cannot".
- **Aritro signs off the position error table,** or it comes out of sections
  4 to 6.
- **Which numbers go in the 12 s (DESIGN) CitrusFarm shot.** The position error row for
  GPS denial 60 s (6.826 against 12.149 and 127.454) says more in one line
  than the refusal count does.
- ~~**The KITTI licence line.**~~ Closed Sun Nov 15: CC BY-NC-SA 3.0, see section 7.
- **The virtual model.** If the video shows a simulated cart, section 3, the
  workflow diagram and section 7 must say so: what is simulated, what data
  drives it, and that it is SYNTHETIC. It is not in the repository yet.
- **The video link,** once it is uploaded and checked.
