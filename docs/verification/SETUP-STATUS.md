# Local setup and verification status

This records local milestone execution. Prior consolidation and remote CI passed;
the new mobile/model/showcase update requires its own remote checkpoint.
Current measured claims and device status are in TRUTH.md. Physical-device checks are separate from this Mac's checks. The live execution checklist is [WORKING_TODO.md](../../WORKING_TODO.md).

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
does not prove two-phone operation. The implemented optional raw audio bench
and separate always-uncertain CoreML diagnostic passed software/build review.

The original signed app installed and launched. The newer model update installed
initially met an iOS signing/trust rejection. Fresh installation/model restore
succeeded after user deletion and a later launch retry passed. The renamed
OpenRover build installed and launched. Its first actual model smoke refused
available-memory preflight; inference remains UNMEASURED pending the hash-buffer fix.
Phone reachability, actual UWB/ARKit compatibility,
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
  requires the owner. No branch-protection enforcement is claimed. Prior main CI passed; remote
  CI for the new checkpoint remains pending.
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

## Current mobile/model/showcase verification

The signed model update compiles with the pinned native MLX runtime and passes
strict packaging/signature checks. Installation and launch are separate: the
current iOS security rejection must be resolved before recording device model
performance. See [local model handoff](LOCAL-MODEL.md) and
[phone pairing and manual QA](PHONE-PAIRING.md). Never infer microphone, UWB,
memory or thermal behavior from build success. Root owns the physical phone.

New static-server boundary and showcase checks pass and are added to Linux CI.
CoreML conversion/native checks remain macOS-only. The static server denies
private paths and listings while canonical map/sim/showcase symlinks remain
servable. Both actual HTTP and HTTPS checks passed after owned-server restart.

The judge site is served at `/showcase/`, and detailed UIUC rehearsal at `/sim/`.
Independent and root desktop/mobile browser QA passed scenarios, controls, retry
paths and WebGL fallback. The renderer still was refreshed from the actual new
scene. Neither this geographic rehearsal nor generated fault traces establish
field accuracy; the frozen CitrusFarm evidence is unchanged.

## Observed OpenRover model run

The pooled-checksum repair passed independent regression review and was signed,
installed and launched on the actual handset after it was unlocked. The local
Qwen model loaded and generated text from the explicit SYNTHETIC sample.
[The durable benchmark](phone-local-model.json) retains the exact output,
length stop, measured generation metrics and memory categories. This proves
one text-generation runtime path, not acoustic quality, complete responses,
sustained speed, total app RAM or physical field performance. Earlier memory
refusal is historical and remains in the ledger with its repair evidence.

A new native Run/Listen/Tools layout and editable OpenPencil screens are active
user-authorized work; their review/build/device gates remain on the checklist.

## Final native UI gate

The standalone SDK-only runner under `apps/ios/ui-checks/` passed from its
checked-in path. It verifies tab navigation, role selection, separate host/port
editing, keyboard dismissal, idle audio controls and never-loaded assistant
dismissal. The last case reproduced a simulator abort before the nil-model
MLX-cache guard, then passed. These tests deliberately do not start sensors,
record/emit audio or load a model. Actual device model runtime has its own
artifact. Final signed OpenRover build, physical installation and normal launch
passed. Source review found no remaining critical finding.

## Reviewed remote OpenRover checkpoint

Main code checkpoint `c7950ef1bc5d9e34419da65ec070d1708054d7de` includes
reviewed OpenRover changes plus the pulled teammate ownership update.
[Its GitHub Actions run](https://github.com/aneesh223/AgHacks/actions/runs/43572548020)
completed SUCCESS for repository, suites and CPU ML jobs. The remote branch
inventory contained only main. This records an actual code-checkpoint result;
it does not claim remote proof for this subsequent documentation edit.

Final signed OpenRover installation and normal launch passed on the connected
physical test phone. Primary-target and paired-phone calibration remain on
the physical checklist. Local judge routes `/showcase/` and `/sim/` answer on
the staged app server; they are local previews, not a public deployment.
