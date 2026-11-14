# Software handoff

Branch: `software/bitecount`. Hardware and phone work starts from
`hardware/phone-arduino`. These begin from a common checkpoint so
interfaces and module paths agree. The snapshot is incomplete and
not a release. Main is not silently replaced.

```sh
git fetch origin
git switch --track origin/software/bitecount
python3.11 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m pip check
```

If the branch exists locally, switch and pull with `--ff-only` after
preserving your work. Read AGENTS.md, TRUTH.md, WORKING_TODO.md, and
docs/verification/SETUP-STATUS.md. Root AGENTS.md routes local coding
tools; CLAUDE.md and the Cursor rule point to it. Prefer module branches
and PRs. Never force-push a teammate's work.

## Immediate division of work

- Software: `python/`, `server/`, `web/`, evaluations, tests, UI, and
  evidence. Hardware owner: `apps/ios/`, `firmware/`, `hardware/` and
  physical checks. Coordinate shared schemas and root docs.
- DESIGN primary phone target is iPhone 16 Pro. Current physical test
  device is iPhone 17 Pro Max; a second reported 17 Pro is available.
  Explicit phone role selection is pending because both Pro phones
  can have LiDAR. Do not infer roles solely from that capability.
- CitrusFarm is the required primary Challenge dataset, not a stand-in.
  See the supplied organizer clarification in docs/evidence. Live
  hardware is allowed; GPU access is still unconfirmed.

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
its visual/scientific-claim fixes are still landing. Audio echo analysis
has synthetic checks; physical range remains UNMEASURED.

## Run and query

DESIGN ports: app 8000, dispatch 8001, sonar 8002, wingbeat 8003,
native receiver 8765, UWB relay 8766. Aritro's current phone-web staging
uses HTTPS port 8443 separately from local HTTP QA.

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
