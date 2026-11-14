# Local setup and verification status

Work is on `setup/bitecount-environment`. Nothing has been merged into
`main`. Remote CI and physical-device checks are separate from this Mac's
checks. The live execution checklist is [WORKING_TODO.md](../../WORKING_TODO.md).

## Reproducible local environment

The root `.venv` is installed, dependency imports work, and
`.venv/bin/python -m pip check` passes. Use the root environment for
module checks. Exact commands are in [AGENTS.md](../../AGENTS.md).
The protected pre-reveal scaffold is byte-identical to its pre-import
hash manifest.

The legacy `scripts/check_stack.py` reaches the installed scientific
stack but stops at missing hydraulic data. It is a pre-reveal classifier
and camera demo, not the Challenge localization acceptance test. Its
missing datasets are not silently replaced and its code is preserved.

## Current observed checks

- PocketNav unit checks and both frozen CitrusFarm sequence evaluations
  have run. See [the evaluation report](../../python/pocketnav/CHALLENGE1-EVAL.md)
  and [the sanitized evidence packet](../../python/pocketnav/results/integrity_followup_summary.json).
- Arduino and ESP32-CAM compilation, native Serial1 mirroring checks,
  unsigned iOS compilation with UWB linked, native UWB checks, receiver
  self-test, and receiver trust-boundary checks have passed on this Mac.
- App launcher, audio temporary-file cleanup, map ingest, dispatch,
  codeindex, and push module checks have passed at module milestones.
  Final app provenance/arrival boundary fixes are still under review.
- Native Chrome computer QA found incorrect challenge text, misleading
  backend availability, treatment-imperative activity advice, and
  synthetic-session provenance/duration bugs. These were sent to local
  author tools with regression requirements. Final browser rechecks remain
  on the working checklist.
- Real-model sidecar startup is verified using the supplied checkpoints.
  This is runtime evidence, not a remeasurement of species accuracy.
- Actual editable OpenPencil mobile-flow artifacts are in
  [docs/design](../design/). The new UIUC simulation design and scene are
  under independent visual and technical review.

Numerical results and their evidence labels belong in
[TRUTH.md](../../TRUTH.md). Imported reports are historical results unless
explicitly reproduced here. Raw audit logs and frozen before/after traces
are preserved locally under `/private/tmp/bitecount-setup-5m0sop7x/`.

## Critical performance limits

The GPS-quarantine treatment rule is fixed, but the updated gate refuses
all targets in the measured replay evaluations. Wrong-target rate is
undefined when no targets are treated. That is conservative refusal, not
successful targeting. Independent-sequence uncertainty coverage remains
below the intended level. Silent slip/drift detection is not established.

The replay has no independent IMU stream. Drift perturbations affect
propagation increments. The web app's Decide view creates activity-based
mission recommendations; it is not a live localization authorization.
The integration replay checks queue/navigation/inhibit/ledger plumbing
with SYNTHETIC motion and does not prove physical treatment safety.

## Phone staging

The receiver and UWB token relay are staged on the laptop LAN interface.
Current connection details and owned-process logs are recorded in
`/private/tmp/bitecount-setup-5m0sop7x/mobile-staging-ready.json` and
`mobile-staging-pids.json`. They were communicated to Aritro when ready.
See [the phone setup steps](../../apps/ios/BUILD.md).

Signed install, phone reachability, actual UWB/ARKit compatibility,
speaker/microphone calibration, sonar accuracy, UART wiring, and FTDI
availability remain UNTESTED until physically observed.

## Active additions and missing inputs

- UIUC simulation: attributed historical aerial imagery, mapped geometry,
  ASSUMED building heights, and a SYNTHETIC course/replay. It is separate
  from scored data and physical evidence. Check [its data README](../../web/sim/README.md).
- Audio: noise robustness and calibrated echo analysis are being tested.
  A new local activity/noise training lane uses verified source-recording
  groups. No broad Illinois pest species model is claimed.
- Existing wingbeat held-out feature/manifests and demonstration clips
  are absent, so its historical species accuracy is not rerun locally.
- Forecaster raw inputs are absent; that research module remains cut from
  the demo. Organizer robot logs have not been supplied, so CitrusFarm is
  explicitly the stand-in.
- GitHub branch push access is verified. Repository administration is
  unavailable to the current actor, so branch-protection enforcement
  requires the owner. No enforcement or remote green CI is claimed yet.
