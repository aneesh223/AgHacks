# Local setup and verification status

This records local milestone execution. Root is consolidating reviewed
work into main; remote commit and CI status need actual observation in
TRUTH.md. Physical-device checks are separate from this Mac's checks. The live execution checklist is [WORKING_TODO.md](../../WORKING_TODO.md).

## Reproducible local environment

The root `.venv` is installed, dependency imports work, and
`.venv/bin/python -m pip check` passes. Use the root environment for
module checks. Exact commands are in [AGENTS.md](../../AGENTS.md).
The archive/scaffold was hashed before import. The teammate subsequently
removed pre-event scaffold files, including `check_stack.py`, intentionally;
do not restore them. The current download entrypoint is
`scripts/download_citrusfarm_nav.sh`. The current requirements preserve the
teammate setup with only the needed module dependencies.

## Current observed checks

- PocketNav unit checks and both frozen CitrusFarm sequence evaluations
  have run. See [the evaluation report](../../python/pocketnav/CHALLENGE1-EVAL.md)
  and [the sanitized evidence packet](../../python/pocketnav/results/integrity_followup_summary.json).
- Arduino and ESP32-CAM compilation, native Serial1 mirroring checks,
  unsigned iOS compilation with UWB linked, native UWB checks, receiver
  self-test, and receiver trust-boundary checks have passed on this Mac.
- App launcher, audio temporary-file cleanup, map ingest, dispatch,
  codeindex, and push module checks have passed at module milestones.
  App provenance, arrival bounds, keyboard access, frame labels, and input
  escaping passed independent module review. Final consolidation/browser
  rechecks remain separate gates.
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

Explicit Brain/cart and Anchor/fixed selection with runtime capability
checks passed independent native checks, unsigned build, and review. This
does not prove signed install or two-phone operation. Optional phone audio
bench work is paused at wireframe stage.

Signed install, phone reachability, actual UWB/ARKit compatibility,
speaker/microphone calibration, sonar accuracy, UART wiring, and FTDI
availability remain UNTESTED until physically observed.

## Active additions and missing inputs

- UIUC simulation: attributed historical aerial imagery, mapped geometry,
  ASSUMED building heights, and a SYNTHETIC course/replay. It is separate
  from scored data and physical evidence. Check [its data README](../../web/sim/README.md).
- Audio: noise, echo, cleanup, validation-only seed selection, and activity
  policy checks pass on SYNTHETIC fixtures and installed-model controls.
  The reviewed local activity model uses verified grouped inputs but its
  frozen operating policy abstains throughout. Forced diagnostics are not
  usable field detection. Physical acoustic performance is UNMEASURED.
- Existing wingbeat held-out feature/manifests and demonstration clips
  are absent, so its historical species accuracy is not rerun locally.
- Forecaster raw inputs are absent; that research module remains cut from
  the demo. CitrusFarm is REQUIRED PRIMARY, not a stand-in. Frozen sequence
  runs already exist; sequence 01 is tuning only and held-out results stay
  separate. The prospective cited tree-spacing tolerance remains pending;
  existing diagnostic settings are not retuned after seeing results.
- GitHub branch push access is verified. Repository administration is
  unavailable to the current actor, so branch-protection enforcement
  requires the owner. No enforcement or remote green CI is claimed yet.
  The pre-consolidation GitHub API inspection returned no registered
  workflows or runs; the Actions permissions endpoint was unavailable to
  this actor. This does not establish that Actions are disabled. The
  workflow now includes main pushes, PRs, repository checks, existing
  plumbing regressions, and separate CPU ML unit checks. YAML and embedded
  shell syntax passed, its repository checker passed locally, and the
  added commands passed locally. CPU ML includes tiny SYNTHETIC training
  smoke in temporary directories, with no real-data fitting/evaluation.
  Final remote CI proof is root-owned after the consolidation push.

## Observed remote handoff

PR #1 is merged. Main is the sole remote branch after verified retirement
of the temporary handoffs. GitHub Actions run 43567024304 completed SUCCESS
on code merge 002447973cd22637da069ae0b580845d090404b9; repo, suites and
cpu-ml jobs passed. Physical-device evidence remains separate. The exact
run link and limitations are in TRUTH.md.
