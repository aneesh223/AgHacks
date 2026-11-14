# Software handoff

Branch: `main`, the sole shared branch. Earlier handoff branches were retired
after their commits were verified in main. Root owns reviewed integration and
QA; remote commit and CI observations are in TRUTH.md.

Software: Aneesh Jonnala (Technical Lead) and Aritro Bhattacharjee (Domain Lead).
Embedded/hardware: Aarush Laddha and Ansh Codavalli. Coordinate shared serial
and phone/laptop contracts before editing. The newest team decisions are in TRUTH.md.

New deadlines (DESIGN): Sunday 11:00am internal submit, Sunday 12:00pm
iKompete (title, leads, problem, approach, plus 2-minute unlisted
video), Sunday 1:00pm showcase (5-minute talk, 2-minute video, 3-minute
QA). The original done-at-noon schedule is superseded.

```sh
git fetch origin
git switch main
git pull --ff-only
python3.11 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m pip check
```

Fetch the current reviewed checkpoint; check TRUTH.md for
the observed remote main and CI status. Preserve your own uncommitted work. Do not reset or
force-push. Read TRUTH.md, AGENTS.md, WORKING_TODO.md, and
docs/verification/SETUP-STATUS.md. Root AGENTS.md routes local coding
tools; CLAUDE.md and the Cursor rule point to it. Use temporary reviewed
PR branches when agreed with the team; main remains the shared source.
The user requested main-only consolidation for this checkpoint. Follow
current scoped exit checks in AGENTS.md and WORKING_TODO.md.

## Immediate division of work

- Software: `python/`, `server/`, `web/`, evaluations, tests, UI, and
  evidence and native `apps/ios/` code. Hardware owns `firmware/`,
  `hardware/`, connections and physical bench checks. Coordinate shared
  schemas, phone use and root docs.
- DESIGN primary phone target is iPhone 16 Pro. Current physical test
  device is iPhone 17 Pro Max; a second reported 17 Pro is available
  (verify identity on-device). Both Pro phones can have LiDAR, so
  explicit complementary roles (cart brain vs fixed anchor) are needed;
  do not infer roles from LiDAR. Select Brain on the cart and Anchor on
  the fixed phone. The explicit role fix passed independent native and
  unsigned-build review; two-phone physical operation remains UNTESTED.
  Training runs on the Mac; phones capture inputs and test the app.
- CitrusFarm is the REQUIRED PRIMARY Challenge dataset per
  docs/evidence/organizer-clarification.png; earlier stand-in wording
  is superseded.
- Live hardware is allowed. NCSA access is possible but unverified and
  unused. All code event provenance must be verified; no eligibility
  certification is claimed.
- Hardware immediate priority: Mega decision LEDs driven from laptop
  (TREAT / HOLD / STOP), boot HOLD and watchdog HOLD fail-safe. Serial
  contract and live verification are PENDING and not implemented.

## Current reality

The settled localization suite passes. GPS-quarantine treatment refusal,
shared uncertainty inflation, causal motion-consistency checks, safe
evaluation output paths, and converter provenance are implemented.
The frozen measured replay evaluations nevertheless treat no targets;
wrong-target rate is n/a, and independent calibration remains inadequate.
Read `python/pocketnav/results/integrity_followup_summary.json` and the
evaluation report before quoting anything.

The new insect-activity screen was trained locally on verified,
source-grouped ESC audio with environmental negatives. It is not a
crop-pest species model. Its frozen validation policy found no acceptable
operating threshold, so operational outputs abstain. Forced benchmark
scores must never be presented as usable field detection.

The existing mosquito model is an experimental hypothesis generator.
Noise and tones can receive named labels. The old held-out feature files
are absent, so historical species accuracy was not rerun on this Mac.

App/dispatch/plumbing and input-boundary tests are green at module
milestones. Final checkpoint review and CI are still required. The new
UIUC simulation is real geographic context plus SYNTHETIC scenarios;
its changed visual and scientific-claim paths passed independent/browser QA.
OpenRover has native Run/Listen/Tools workflows and editable OpenPencil design.
Its local text model generated on the actual test handset; see
`docs/verification/phone-local-model.json`. The DESIGN deployment pair is
iPhone 16 Pro Brain plus regular iPhone 17 Anchor; current measured model
runtime belongs to the connected iPhone 17 Pro Max. Read
`docs/verification/PHONE-PAIRING.md` and `LOCAL-MODEL.md` in that folder.
Audio echo analysis has synthetic checks; physical range remains UNMEASURED.

## Run and query

DESIGN ports: app 8000, dispatch 8001, sonar 8002, wingbeat 8003,
native receiver 8765, UWB relay 8766. Aritro's current phone-web staging
uses HTTPS port 8443 (https://10.195.87.213:8443/); user handles the
development certificate trust prompt. Native ws 8765 and relay http 8766
session-specific physical connections remain unverified.

```sh
.venv/bin/python python/wingbeat/sidecar.py --port 8003 --ensemble python/wingbeat/out
.venv/bin/python server/app/server.py --port 8000
.venv/bin/python server/dispatch/dispatch_server.py --demo --port 8001
bash tools/codeindex/build_index.sh .
graphify query "decide_gate" --budget 1500
```

Graphify is installed locally and has a structural graph. Refresh after
source changes. Firmware and document coverage has a codeindex fallback;
do not claim unsupported parser coverage. Raw dataset/audio/model caches
must remain ignored. Only the explicitly whitelisted small checkpoints
belong in Git.

Keep WORKING_TODO.md current. Every change gets independent review and
affected-suite QA before a PR becomes merge-ready. No forced positive
model result, no relabeling simulation as real, and no revival of cut
ordering or people-tracking modules.
