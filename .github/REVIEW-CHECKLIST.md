# Review checklist

No merge without both gates: adversarial review by a second agent,
and the QA suite green. No exceptions during the hackathon weekend;
a broken merge costs more time than a review.

No em dashes or en dashes anywhere in this repo, by team rule.

## Gate 1: adversarial review by a second agent

The reviewer must not be the author. The reviewer reads the diff
looking for reasons to reject it, not reasons to approve it.

- [ ] Claims: every number the PR adds or changes is labeled PROVED,
      COMPUTED, DESIGN, ASSUMED, UNTESTED, SYNTHETIC, or DEMO, and
      the label is honest (a synthetic number is never presented as
      measured, a demo number is never presented as real).
- [ ] Scope: no cut feature reintroduced (PocketGuard module,
      one-tap ordering UI, rootworm story, sim as measurement).
- [ ] Edge cases: the reviewer tried at least one input the author
      did not test (empty input, missing file, stale timestamp,
      sensor already dead at startup) and the behavior is sane or
      the failure is recorded.
- [ ] Paths: no stale `build/` path references; new files live in
      the right repo directory per the README repo map.
- [ ] Secrets and size: no credentials, no raw data, no audio, no
      bags, no venvs, no single file over 50 MB.
- [ ] Reviewer sign-off recorded in the PR (name and date).

## Gate 2: QA suite green

Run the suite for every module the PR touches, plus the end to end
run if any contract changed. Paste the results in the PR.

| Module | Command | Expected |
|---|---|---|
| app | `node test.mjs` (in `server/app/`) | 28 passed, 0 failed |
| jar | `python3 jar_counter.py validate` (in `python/jar/`) | 130 clips, precision 1.000 in every cell |
| map3d | `python3 -m pytest tests/` (in `web/map3d/`) | 32 checks, all passed |
| pocketnav | `python -m unittest discover -s tests` (in `python/pocketnav/`) | 83 tests, OK |
| dispatch | `python3 test_dispatch.py` (in `server/dispatch/`) | 56 passed, 0 failed |
| push fusion | `python3 test_range_fusion.py` (in `python/push/fusion/`) | 18 tests, OK |
| push acoustic | `python3 test_acoustic.py` (in `python/push/acoustic/`) | 10 tests, OK |
| push vlm | `python3 test_vlm_place.py` (in `python/push/vlm/`) | 11 tests, OK |
| end to end | `bash server/integration-bridge/run_e2e.sh` | 28 checks, all passing |

Note: the end to end bridge currently needs a path rewire for the
new repo layout (see `server/README.md`). Until that lands, run it
from the old build workspace or mark it blocked in the PR; do not
report it as passing if it was not run.

## After merge

- [ ] `PORT-MANIFEST.md` updated if the PR ports or replaces files
      from the build workspace.
- [ ] Numbers on the slides match the numbers in the repo files
      exactly (checked before the Sunday 11:30am slide freeze).
