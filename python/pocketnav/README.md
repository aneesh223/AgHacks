# PocketNav: BiteCount Auto DISPATCH module (Automation Challenge 1)

The robot navigation core of the unified BiteCount Auto entry. Pipeline: LISTEN (phone hears pests, server/app and python/jar) then LOCATE (hotspots pinned on a 3D map, web/map3d) then DISPATCH (this module: the robot navigates to each hotspot) then SPRAY ONLY THE SPOT ~~then ORDER (treatment ordering, server/dispatch)~~ (struck Fri Nov 13: one-tap ordering is cut, AGENTS.md rule 9; not pitched).

The challenge: use multimodal navigation and perception data to estimate an agricultural robot's trajectory and maintain useful localization when one sensing source becomes degraded or unavailable.

The pitch in one line: listen for the pests, drive to the spot, spray only the spot.

## What this module is

A degradation-aware localization integrity layer plus a hotspot navigation core, running identically on organizer robot logs offline and on a live iPhone on stage (DESIGN intent; organizer logs are still absent, and the live phone path, hardware, and live utility are UNTESTED). The contribution is the fusion layer, the health monitor, the route ordering, and the evaluation harness. It is not a SLAM system: ARKit is Apple's VIO, and the robot's SLAM is the organizer's. Say that on slide one.

## Directory map

- research.md: VIO drift, integrity monitoring, degradation detection, honest phone sensor numbers, prior art to name first, full sources.
- demo-script.md: the 4.5-minute stage script on the organizer rubric, kill tests mid-route, ATE table template, pre-recorded backup plan, failure plan, slide outline, verbatim honesty lines.
- HOTSPOT-CONTRACT.md: the contract between map, navigation, and dispatch, including the reconciliation note (the map3d contract is the source of truth; this module's loader adapts its schema).
- spray_events.jsonl: spray handoff events written by the navigation replay, one JSON object per line, read by the dispatch module. Every event carries safety_clear false: navigation never asserts a zone is safe to spray.
- python/: the integrity layer and navigation core. See python/README.md.
- ios/: the native iOS demo app plus the laptop receiver. See ios/README.md and ios/BUILD.md.

## Quick start

Python integrity layer and navigation core. ~~`cd python` and
`python3`~~ (struck Fri Nov 13: build workspace layout; this module
root is `python/pocketnav` and the interpreter is the repo `.venv`).
Run from the module root:

```
cd python/pocketnav
../../.venv/bin/python -m unittest discover -s tests -v   # 140 tests, 0 skipped, PASS (COMPUTED, Fri Nov 13)
../../.venv/bin/python run.py        # 24 ATE runs, writes results/ate_table.md (back up results first)
../../.venv/bin/python run_nav.py    # navigation replay with a mid-route VIO blackout
```

Test count history: ~~57 tests, all passing~~ stale build
workspace count; ~~131 tests, OK, 1 skipped (Fri Nov 13 23:10 CT)~~
superseded by the independent rerun, 140 tests, 0 skipped, PASS
(`results/integrity_followup_summary.json`, `unit_verification`).
Four tests need the KITTI pose fixture (see AGENTS.md).

Challenge 1 scored-core eval (see CHALLENGE1-EVAL.md). Each command
names its input with `--organizer-dir`, its sequence with
`--sequence`, and a fresh `--output-dir` outside the repo, so the
original artifacts in `results/challenge1/` stay untouched (the
driver also refuses to overwrite without `--overwrite`). From the
module root:

```
# Sequence 01, exact legacy inputs (retrospective)
../../.venv/bin/python run_challenge1.py --organizer-dir ../../datasets/citrusfarm/organizer_csv_legacy_01 --sequence citrusfarm_01 --output-dir /private/tmp/c1-legacy01-$(date +%s)

# Sequence 01, corrected converter (retrospective diagnostic)
../../.venv/bin/python run_challenge1.py --organizer-dir ../../datasets/citrusfarm/organizer_csv --sequence citrusfarm_01 --output-dir /private/tmp/c1-corrected01-$(date +%s)

# Sequence 03 (independent)
../../.venv/bin/python run_challenge1.py --organizer-dir ../../datasets/citrusfarm/organizer_csv_03 --sequence citrusfarm_03 --output-dir /private/tmp/c1-seq03-$(date +%s)
```

The three CSV directories are local conversions (not in git) of the
public CitrusFarm downloads listed with checksums in
`results/integrity_followup_summary.json` (`downloads`). Organizer
data is primary when supplied: pass its directory to
`--organizer-dir` the same way.

Current Challenge 1 result in one line (COMPUTED, local replay, not
organizer, phone, or hardware data): every updated row treats 0 of
36 targets at the 5.0 m DESIGN tolerance, so the wrong-target rate
is n/a (0 treated), not 0. Sequence 01 baseline coverage 0.950497
was fitted; independent sequence 03 baseline coverage is 0.733917
(n = 15078 steps). This is conservative refusal, not targeting
success. Details and limitations: CHALLENGE1-EVAL.md, "Current
headline".

~~Old generic form: `python3 run_challenge1.py --organizer-dir <csv
dir> [--sequence <id>] --output-dir <new dir>`~~ (struck Fri Nov 13:
replaced by the concrete commands above).

iOS demo app and laptop receiver:

```
cd ios
python3 receiver.py --selftest          # PASS, 7 records round-tripped
python3 receiver.py                     # start the receiver, then run the app on the phone
```

Then open ios/PocketNav.xcodeproj in Xcode on the Mac and follow ios/BUILD.md. The Swift is uncompiled (no Xcode on the build VM); BUILD.md flags the 7 least-certain API names with fallbacks.

## Verified results (reproduced by the parent, not just reported)

Integrity layer, KITTI odometry sequences 00 (4,541 poses, 3,724 m) and 05 (2,761 poses, 2,206 m) as MEASURED ground truth, GPS/VIO/LiDAR/loop-closure streams SYNTHETIC with stated noise models. 24 ATE runs in 2.31 s.

| Scenario | Quarantine ATE RMSE | Naive ATE RMSE |
|---|---|---|
| VIO dropout, seq 00 | 2.58 m | 49.27 m |
| VIO dropout, seq 05 | 3.27 m | 57.98 m |
| GPS denial, seq 00 | 1.32 m | 1.41 m |
| GPS denial, seq 05 | 1.28 m | 1.36 m |
| Baseline, seq 00 | 1.24 m | 1.36 m |
| Baseline, seq 05 | 1.14 m | 1.27 m |

Quarantine wins ATE RMSE in all 12 sequence by scenario rows. Honest regressions are reported, not hidden: in the combined scenario (all sources dead for 40 s while the KITTI car moves about 8 m/s), absolute error is large for both modes (36 to 59 m RMSE) and quarantine ATE max and RPE are worse than naive on both sequences, because snapping back to truth after re-acquisition looks worse on max error than staying smoothly wrong. The full table is in python/results/ate_table.md.

Navigation replay, KITTI 00 with a VIO blackout mid-route, sample hotspots: quarantine confirms 5 of 5 hotspots, arrival errors 0.55 to 3.02 m; naive confirms 3 of 5, missing the last two. Five spray events written, all safety_clear false. Full report in python/results/nav_report.md.

## The 9pm organizer swap

Organizer robot logs arrive at 9pm Friday. The swap is: `python3 run.py --organizer-dir data/organizer` with CSVs in the documented schema (see python/README.md and the example files in python/examples/organizer_format, round-tripped on every run). If the organizer data has no ground truth, report behavior (quarantine timing, uncertainty growth, arrivals) rather than accuracy, and say so on the slide. If it has no calibration files, run on the streams as given and state the calibration gap as a limitation.

For the real robot run with real hotspots: `python3 run_nav.py --hotspot-source auto` reads web/map3d/hotspots.json. Check first that the robot frame origin matches the hotspots.json origin, or apply the transform. If the origins differ and nobody transforms, the robot drives to the wrong spot.

## Contract reconciliation (read this before integrating)

The map module's contract (web/map3d/HOTSPOT-CONTRACT.md) is the source of truth for hotspot data, and web/map3d/hotspots.json follows it. It differs from the first version of this module's contract: camelCase field names, activity levels (clear, monitor, treat, severe, unknown) instead of integer priorities, and radiusM meaning pin position uncertainty rather than a treatment radius. The navigation loader accepts the map3d schema and maps levels to priorities (severe 1, treat 2, monitor 3), skips clear and unknown with recorded reasons, and refuses to mix coordinate frames. The mapping is documented in HOTSPOT-CONTRACT.md section 0. The current hotspots.json is DEMO data (source demo, dataLabel DEMO on every hotspot); never present it as real measurements.

## Honesty rules (non-negotiable)

- Never claim ARKit is our SLAM system. Apple built the VIO. Our contribution is the fusion layer, the health monitor, the route ordering, and the evaluation harness.
- Never claim phone accuracy transfers to the robot. Phone rows and organizer rows are reported separately, never mixed or averaged.
- Phone LiDAR range is 5 m, phone GPS is 0.5 to 1.8 m in open sky and far worse than RTK. Say so on stage.
- No real spraying on stage: no chemical, no sprayer. The spray moment is a logged handoff event.
- Navigation never clears a zone to spray. Every spray event carries safety_clear false.
- Labels: PROVED (measured in a cited paper or our own run), COMPUTED (derived from stated assumptions), SYNTHETIC (generated data, never presented as measurement), SAMPLE (sample hotspots), DEMO (demo hotspot data).
- No em dashes anywhere in any file in this folder.

## Still owed Friday night (from the demo script checklist)

- Inspect organizer logs, lock the schema, run the integrity layer on them, fill the ATE table.
- Test the exact demo phone for drift; verify the phone streams to the laptop.
- Print ArUco markers, tape the course, place hotspot markers, measure ground truth with a tape measure.
- Test the GPS kill under the draped table; confirm the accuracy radius balloons.
- Charge both phones, cool the demo phone, keep the hot spare ready.
- Saturday: record the pre-recorded backup clips for every live moment.
