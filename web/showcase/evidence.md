# BiteCount Auto source excerpts

Snapshot from TRUTH.md for the judge showcase. These are local software and replay observations, not field validation. Current repository TRUTH.md supersedes this snapshot after any new evidence.

- COMPUTED corrected-converter sequence 01 baseline coverage: 0.952613, TREAT 0/36. This is a separate preprocessing diagnostic, not solely a gate improvement.

- COMPUTED frozen independent sequence 03 baseline: TREAT 0/36, wrong-target rate n/a, nominal 95 percent interval coverage 0.733917, baseline odometry-disagreement/quarantine onsets 19. Both sequences use MEASURED RTK/odometry plus the documented SYNTHETIC phone-grade GPS/fault components. No independent IMU stream exists. Source: the sanitized evidence packet and `python/pocketnav/CHALLENGE1-EVAL.md`.

- Practical targeting utility and independent calibration remain unresolved. Conservative refusal is not successful targeting. Slip/drift rows do not establish clean fault-specific detection because similar disagreement onsets occur without the injected fault. No lower tolerance or split change was used to improve a headline result.

- COMPUTED independent mobile milestone: unsigned iOS build passes with UWB linked; native SYNTHETIC UWB checks 50 pass; receiver trust 15 tests pass; receiver self-test 8 records pass. Root independently reran receiver trust/self-test. Source: `mobile-final-verification.md` and `mobile-independent-*.json` in the local evidence directory. New explicit roles and optional audio bench are pending followups, not included in that build proof.

- COMPUTED firmware compilation: Mega program 5,694 bytes and globals 513 bytes; ESP32-CAM program 1,012,701 bytes and globals 62,632 bytes. Native SYNTHETIC Serial1 check: 4 cases pass. Both compile targets passed independently. No upload, physical UART link, FTDI availability, or sonar accuracy is proved; those remain UNTESTED.

- COMPUTED forced held-out clip diagnostics: selected CNN accuracy 0.8750, macro F1 0.8046875, insect precision/recall/F1 0.6875; logistic accuracy 0.8375, macro F1 0.7622857. These are binary insect-acoustic-activity versus background diagnostics, not agricultural pest species identification or operational performance. Source: `python/pest_audio/models/esc50_local/results.json`.

- Critical operating result: no validation threshold met the predeclared DESIGN 90 percent precision plus support policy. Frozen threshold is null. All 80 operational test outputs abstain, with 7 also quality-rejected. The policy was not relaxed after seeing held-out results. This is not a deployable pest detector; Illinois crop-pest species accuracy is UNMEASURED.

- PROVED/SOURCE UIUC geographic reference (simulation site, updated 2026-11-14): origin 40.1047599, -88.2319514 is the OSM Nominatim centroid of the University of Illinois Armory, way 138183432 (505 East Armory Avenue), beside the lawns where the team plans to test. The course lawn, OSM grass way 1442948307 (the Armory west lawn), is ASSUMED until the team confirms it. Historical USGS/USDA aerial imagery and OSM geometry are bundled with source attribution in `web/sim/assets/provenance.json`. Building heights, the Armory roof shape and road widths are ASSUMED unless source-tagged. The venue centroid 40.0889119, -88.2393319 (OSM way 138383881) is unchanged, and the old 40.11038, -88.235456 map frame is DEMO geometry, not the venue coordinate.
