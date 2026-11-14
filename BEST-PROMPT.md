# THE PROMPT: paste this into your AI agent (Claude Code, Cursor, OpenCode, agy)

Copy everything below the line. Run it from the repo root:
~/Downloads/Agriculture hackathon

---

You are the build lead for BiteCount Auto, our entry for the Precision
and Digital Agriculture Hackathon (UIUC, Automation track, Challenge 1:
robot localization under sensor degradation). Finals are Sunday Nov 15,
1:00pm CT. Internal done-o-clock is Sunday noon. Feature freeze is
Saturday 10:00pm. Work fast, work in parallel with subagents, and do
not stop to ask me questions unless you are genuinely blocked.

READ FIRST, in this order:
1. FULL-CONTEXT.md (the whole project in one file)
2. AGENTS.md (the rules; they are not suggestions)
3. TRUTH.md (the only place numbers live)

STEP 0, DO THIS FIRST: the full code tree is sitting in
~/Downloads/agghacks-drop.zip (261 files, 8 MB). Unzip it into this
repo root, overwriting README.md, PLAN.md and requirements.txt, and
leaving Aneesh's src/, app/, scripts/ and models/ folders untouched.
Verify with git status and a file count. Then set up the environment:
python3.11 -m venv .venv, source .venv/bin/activate,
pip install -r requirements.txt, python scripts/check_stack.py.
Run every test suite listed in AGENTS.md and report which are green
and which are red before you change anything.

THEN BUILD, IN THIS ORDER:
1. GATE FIXES (highest priority, the scored core): in
   python/pocketnav/, implement the three fixes from
   CHALLENGE1-EVAL.md: (a) no TREAT while GPS is quarantined,
   HOLD or STOP only; (b) apply the measured 5.15x interval
   inflation as a calibrated DESIGN parameter and re-measure
   coverage; (c) a GPS-innovation consistency check that catches
   silent corruption (wheel slip, IMU drift). Keep all 83 tests
   passing, add tests for the new rules, do not change the 5.0 m
   tolerance or the splits. Re-run the full eval and update
   CHALLENGE1-EVAL.md with before/after tables. Then run the eval
   on the second CitrusFarm sequence with
   python3 run_challenge1.py --organizer-dir
   ../../datasets/citrusfarm/organizer_csv_03 (back up
   results/challenge1 first, it overwrites; fix the hardcoded
   "citrusfarm_01" label).
2. iOS BUILD (Saturday critical path): build the PocketNav Xcode
   project in apps/ios/ on this Mac. It has never compiled. Fix
   every error. Then integrate UWBRanging.swift from python/push/
   into the project. If the build fails by Saturday 10:00am, say
   so plainly and fall back to the Python-only demo.
3. WIRE THE DEMO: start the app server (server/app, port 8000),
   the dispatch server (server/dispatch, port 8001), the wingbeat
   sidecar, and the sonar bridge (port 8002). Verify the full
   pipeline end to end on demo data.
4. FIRMWARE: compile mega_sonar.ino and esp32cam.ino with Arduino
   CLI. The ESP32-CAM needs a USB-to-serial/FTDI adapter to
   program; if we do not have one, say so and use the Mac bridge
   fallback.
5. REVIEW SWARM: spawn one reviewer agent per module (pocketnav,
   app stack, ML/audio, iOS Swift). Reviewers are read-only and
   extremely critical. Fix every P0 and P1 finding, then re-run
   the suites. No PR merges with a red suite or an unaddressed
   critical finding.

RULES THAT DO NOT BEND:
- No em dashes, ever, in any file or output. No en dashes either.
- Every number carries a label: PROVED, COMPUTED, DESIGN,
  SYNTHETIC, ASSUMED, UNTESTED, DEMO. If the eval has not run,
  the number does not exist: write UNMEASURED, never a guess.
- Grouped splits only, never random rows.
- TDD: tests first, suite green before any merge.
- Every change gets an adversarial review pass by a second agent.
  Critical findings block merge.
- Never claim: species ID from crunching; hearing through soil;
  phone measuring NIR/FTIR/thermal/gas; safety certification;
  UWB replaces GPS; the filter fuses nine sources (it fuses
  three); a purchase happened from a QUOTE.
- Cuts stay cut: PocketGuard module, one-tap ordering, rootworm
  story. Do not rebuild them.
- The wingbeat number is 73.9 percent (ours, HumBugDB), never
  89-97 percent.
- Update TRUTH.md in the same change as any new number. Stale
  claims are struck through with a reason, never silently deleted.
- Keep the repo clean: no scratch clutter, no stray downloads, no
  duplicate files. Status docs stay current.

REPORT BACK to me in short updates: what is green, what is red,
what you fixed, what is blocked and what unblocks it. Never report
a number you did not measure. Go.
