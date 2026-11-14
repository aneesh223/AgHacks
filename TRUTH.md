# TRUTH.md — AgHack 2026 team source of truth

Shared memory for the whole team (people and every AI tool). If it's not here, it's not decided.
Edit rules: keep it short, date every decision, put the newest decisions at the top of the Decisions log, and never paste secrets.

_Last updated: Fri Nov 13, 2026, 11:50 PM CT_

## The project
- **Track 3, Challenge 1:** localization under sensor degradation.
- **One-liner:** our robot treats only the trees that need it, and when a sensor dies it knows whether it can still find them.
- **What we build:** a localization filter (GPS, wheel odometry, IMU) that detects a bad sensor, quarantines it, and reports a 95% position error bound.
- **The decision:** TREAT, HOLD, or STOP and fall back, at each target.
- **The number:** the 95% position error bound in metres, compared against a fixed treatment tolerance τ.
- **Headline metric:** wrong-target rate = TREAT decisions where the true error > τ, divided by all TREAT decisions, on held-out CitrusFarm sequences with faults injected.
- **Also reported:** treat rate, detection latency (from fault onset to quarantine), and calibration coverage.

## Team
| Person | Role |
| --- | --- |
| Aneesh Jonnala | Technical Lead. Hardware-to-software link: Mega, sensors, camera board, serial bridge |
| Aritro Bhattacharjee | Domain Lead. Software: filter, gate, evaluation |
| Aarush Laddha | Not assigned yet |
| Ansh Codavalli | Not assigned yet |

## Data
- **Primary (required):** [CitrusFarm](https://registry.opendata.aws/citrus-farm/), see its [download and format page](https://ucr-robotics.github.io/Citrus-Farm-Dataset/download.html). The reference is the GPS-RTK trajectory.
- **Split by sequence, never randomly.** Sequence 01 is for tuning only. Report results only on held-out sequences.
- **Faults injected:** GPS out for 10, 30, and 60 seconds; wheel slip; IMU drift.
- **Baselines:** wheel odometry alone, and naive fusion that trusts every sensor.
- **Tolerance τ:** fixed from real citrus tree spacing, with a cited source, before any run. Never adjusted afterwards.
- Datasets live in `data/`, which is gitignored. Never commit data. Get them with `scripts/download_citrusfarm_nav.sh` (see README).

## Hardware (live proof, supplementary and not scored)
1. Decision lights on the Mega: the laptop sends TREAT, HOLD, or STOP over USB serial.
2. Fail-safe: the Mega boots in HOLD and returns to HOLD if the laptop goes quiet.
3. Sonar as a live sensor, sent as one JSON line per reading.
4. ESP32-CAM last; cut it at 2 PM Saturday if it isn't working.
- We have access to everything in the Innovation LLC garage.

## Rules (from organizers and the rules PDF)
- CitrusFarm must be the primary dataset.
- All code must be written during the hackathon (after Fri 9 PM). Anything older gets rewritten, dropped, or cleared with an organizer.
- Pretrained models, open-source libraries, APIs, and complementary public datasets are allowed.
- Live hardware is allowed at the showcase.
- Never call it a certified safety system.
- NCSA compute is available with an Illinois account (ask Amalendu). We shouldn't need it.

## Judging (100 pts)
Ag Impact 25 · Technical Implementation 25 · Innovation 20 · Feasibility 15 · Usability 10 · Presentation 5

## Deadlines
- Building hours: Sat 8 AM to 10 PM, Sun 8 AM to 5 PM.
- **Sun 11:00 AM:** our internal submit target.
- **Sun 12:00 PM:** iKompete deadline. Needs the title, both leads, problem statement, approach, and a 2-minute video (YouTube or MediaSpace, unlisted).
- **Sun 1:00 PM:** showcase, with a 5-minute talk, the 2-minute video, and 3 minutes of Q&A.
- **Sun 4:00 PM:** awards.

## Saturday milestones
| By | Milestone |
| --- | --- |
| 9:30 AM | Decision lights and fail-safe working from a fake gate script |
| 11:00 AM | Held-out sequences converted; gate checked against a hand-worked answer key |
| 1:00 PM | Results table filled: five faults, gate against both baselines |
| 2:00 PM | Cut decisions on sonar and ESP32-CAM |
| Afternoon | Cart clip filmed; calibration report done |
| Evening | 2-minute video recorded and uploaded unlisted |
| 10:00 PM | Feature freeze |

## Interfaces (fill in once agreed)
- Laptop to Mega serial format: _TBD_
- Gate output format: _TBD_

## Results (held-out sequences only)
| Fault | Wrong-target rate | Treat rate | Detection latency | Coverage |
| --- | --- | --- | --- | --- |
| _empty until the eval runs_ | | | | |

## Decisions log (newest first)
- 2026-11-13: Cleared the pre-challenge scaffolding (directions A–E stubs, `check_stack.py`, `PLAN.md`) because it was written before Fri 9 PM and is not needed for Challenge 1. CitrusFarm download script added at `scripts/download_citrusfarm_nav.sh`.
- 2026-11-13: TRUTH.md is the team's shared memory.
- 2026-11-13: Picked Track 3, Challenge 1, with CitrusFarm as the primary data.

## Open risks
- Results so far come from sequence 01 only.
- Any figures computed before this weekend must be recomputed before they go on a slide.
- The gate code needs a named owner and a second person checking it.
