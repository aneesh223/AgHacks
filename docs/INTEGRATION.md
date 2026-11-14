# BiteCount Auto integration

Precision and Digital Agriculture Hackathon, UIUC, Nov 13 to 15 2026.
Automation track. Finals Sun Nov 15, 1pm CT.

One line: the phone hears the pest, the map pins it in 3D, the robot
drives to that spot and treats only that spot, and a safety interlock
never lets it spray a person.

This file is the integration record: what the system is, how data
flows between the modules, the contract decisions, what was verified
by actually running it, and what is still open with an owner. No em
dashes in this file, by team rule.

Labels: PROVED means measured on cited public data, a cited paper, a
supplier page, a product label, or our own run on ground truth.
COMPUTED means derived from PROVED inputs by code in this repo.
DESIGN means the team's stated operating choice, not a measured value.
ASSUMED means a stated assumption with a value and a reason.
SYNTHETIC means generated data, never a measurement. DEMO means demo
hotspot data, never a real measurement.

## System diagram, in words

Five stages, six modules, two servers, one hotspot file.

LISTEN. The phone hears pests. `server/app` is the mobile web app
(Listen, Map, Decide tabs, live spectrogram, in-browser impulse
counter, demo mode with SYNTHETIC audio). `python/jar` is the offline
impulse counter that turns a jar recording into a feeding rate with a
95 percent interval. `python/wingbeat` is the mosquito species
classifier, still training as of Fri 9pm; its app endpoint is a stub
that never guesses a species.

LOCATE. `web/map3d` turns listening sessions plus photos into
hotspots on a 3D map. `ingest.py` reads media from `incoming/`,
runs the jar counter on audio, pairs each session to the nearest
photo by time (within 600 s), and writes `web/map3d/hotspots.json`.
The map (`map.html`, Three.js, vendored) renders pins with height
for feeding rate, color for activity level, and a ground ring for
the position error radius.

DISPATCH. `server/dispatch` turns hotspots into robot tasks ordered
by pest pressure, runs the task state machine, logs every event to
a ledger, and builds treatment order quotes from verified supplier
prices. It serves the dispatch UI and API on port 8001.

DRIVE. `python/pocketnav` is the robot navigation core: a
degradation-aware localization integrity layer (fusion plus health
monitor plus quarantine) and a navigation core (route ordering,
arrival confirmation with a dwell time, spray handoff events). It
runs offline in Python on organizer robot logs and live in a native
iOS app on a phone cart.

SPRAY SAFETY. `build/pocketguard` is the spray safety interlock:
people detection and 3D tracking, an ISO/TS 15066 speed and
separation monitoring governor, and a spray inhibit signal that
pauses spraying when a person is in the zone. It runs offline in
Python on organizer people data and live in a native iOS app.

ORDER. The dispatch module again: one order card per product needed,
sized to the hotspot area, always a QUOTE until the user confirms it,
with the supplier link. This module never completes a purchase and
never claims one happened.

The bridge in `server/integration-bridge/bridge.py` is the integration glue.
It adapts map3d hotspots to the dispatch schema, drives the
pocketnav Navigator replay from dispatch outbox tasks, and translates
pocketguard Governor messages to dispatch inhibit posts. It exists
because the four modules were built in parallel against contracts
written at different times; the bridge is where the mismatches are
resolved, documented, and tested. It does not replace any module.

## Data flow, with file paths and endpoints

1. Phone records audio plus photos on site. Media lands in
   `web/map3d/incoming/`.
2. `web/map3d/ingest.py` writes `web/map3d/hotspots.json`
   (map3d contract v1, ENU frame about the venue origin).
   The map reads it at `https://<laptop-IP>:8000/map3d/map.html`
   through the app server (`server/app/server.py`, port 8000;
   `server/app/map3d` is a symlink to `web/map3d`).
3. The bridge adapts the file:
   `python3 server/integration-bridge/bridge.py adapt`
   writes `server/integration-bridge/hotspots-dispatch.json`.
   Mapping table below.
4. Dispatch loads the adapted hotspots:
   `POST http://<laptop-IP>:8001/api/hotspots/load`
   with `{"hotspots": [...], "total_area_m2": ...}`.
   Dispatch builds tasks, highest pressure first.
   MONITOR hotspots produce no task.
5. The operator dispatches a task from the UI or
   `POST /api/tasks/<id>/dispatch`. Dispatch writes the robot task
   file to `server/dispatch/outbox/task_<task_id>.json` and the task
   becomes `en_route`. One robot, one active task.
6. PocketNav drives to the outbox goal. Live path (Saturday): the
   iOS cart app or a watcher reads the outbox file and drives.
   Verification path (this weekend): the bridge feeds the real
   `Navigator` class a SYNTHETIC straight line drive and collects
   the spray handoff event. The event is written to
   `server/integration-bridge/spray_events_e2e.jsonl` in verification, and
   to `python/pocketnav/spray_events.jsonl` in the offline replay.
   Every spray event carries `safety_clear: false`. Navigation never
   asserts a zone is safe to spray.
7. The arrival returns to dispatch:
   `POST /api/nav/arrival` with `task_id`, `position` (x_m, y_m),
   `pose_uncertainty_m`, `nav_source`. The task becomes `spraying`
   and the activity clock starts, unless the inhibit is on.
   A failure returns through `POST /api/nav/failure` and the task
   becomes `blocked` with a reason.
8. PocketGuard publishes the inhibit. Live path (Saturday): the iOS
   app posts to dispatch. Verification path: the bridge feeds the
   real Python `Governor` a SYNTHETIC person track and posts the
   translated message to `POST /api/safety/inhibit`.
   While inhibited, the activity clock stops and the robot stops
   moving. When the inhibit clears, the activity resumes from where
   it stopped. Nothing is lost and nothing is double counted.
9. The activity finishes or is stopped early. Dispatch finalizes
   area covered and product used (COMPUTED from elapsed time at the
   DESIGN coverage rate of 5 m2 per minute) and the task becomes
   `done`. A stopped-early task reports partial coverage honestly.
10. Orders: `GET /api/orders` returns one card per product needed.
    Savings: `GET /api/savings` compares targeted vs blanket cost.
    Ledger: `GET /api/ledger` returns every event, or
    `?format=csv` downloads it.

Servers on stage: app plus map on port 8000 (HTTPS, self-signed
cert, see `server/app/README.md` for the iPhone cert trust steps),
dispatch on port 8001 (plain HTTP, no microphone on that page).
Both run on the demo laptop; the phones join the same Wi-Fi.

## Contract decisions

### D1. The map3d hotspot contract is the single source of truth

`web/map3d/HOTSPOT-CONTRACT.md` governs hotspot data, and
`web/map3d/hotspots.json` is the one file every module reads.
PocketNav already defers to it: `load_map3d_hotspots` in
`python/pocketnav/pocketnav/navigation.py` accepts the map3d
schema and maps it to the navigation schema. The level to priority
mapping is verified consistent everywhere:

| map3d level | impulses/min | pocketnav priority | dispatch pressure | dispatch tier | task |
|---|---|---|---|---|---|
| severe | 30 and over | 1 | 0.75 to 1.0 | TREAT NOW | yes |
| treat | 15 to under 30 | 2 | 0.375 to under 0.75 | TREAT SOON | yes |
| monitor | 5 to under 15 | 3 | 0.125 to under 0.375 | MONITOR | no |
| clear | under 5 | skipped | under 0.125 | MONITOR | no |
| unknown | no count | skipped | 0.0 | MONITOR | no |

Verified by the bridge on the demo dataset: 6 of 6 rows agree
(`bridge.py adapt`, level to tier check). PocketNav skips clear and
unknown with a recorded reason, never silently. The demo file skips
HS-004 (clear) and navigates to the other five.

The dispatch pressure mapping is DESIGN: pressure is
min(1, impulsesPerMin / 40). The divisor 40 was chosen so the map3d
level thresholds land on the dispatch tier thresholds exactly:
5/min gives 0.125 (MONITOR), 15/min gives 0.375 (TREAT SOON),
30/min gives 0.75 (TREAT NOW). The thresholds themselves are DESIGN
values in both modules, not measured dose response curves. Say so on
stage if asked.

### D2. The caution ring is S_p at the operating speed, 1.70 m

The Python implementation and the contract govern. With the shared
defaults (human speed 1.6 m/s, latency 0.25 s ASSUMED, deceleration
2.0 m/s^2 ASSUMED, intrusion 0.15 m ASSUMED, Z_d floor 0.10 m,
Z_r 0.05 m, operating speed v_op 0.8 m/s, speed cap 1.0 m/s):

- Stop distance, S_p at zero robot speed: 0.70 m.
- Caution boundary, S_p at v_op 0.8 m/s: 1.70 m.
- Warning boundary, S_p at v_cap 1.0 m/s: 2.00 m.
- Safe: separation over 2.00 m.
- v_max at 1.4 m separation: 0.59 m/s (Z_d at the 0.10 m floor).
  With a real track sigma of 0.05 m, Z_d is 0.15 m and v_max at
  1.4 m is 0.55 m/s. The zone is caution in both cases.

All numbers recomputed from `build/pocketguard/python/ssm.py` during
integration and confirmed against the worked table in
`SHARED_PARAMS.md`. The zone function in code is: protective_stop at
or below the stop distance, caution above it up to S_p(v_cur),
warning up to S_p(v_cap), safe beyond. The Governor evaluates zones
at v_cur equal to v_op whenever the robot is in its working state,
so a stationary sprayer does not shrink its own safety zone.

The iOS governor sizes the caution ring at S_p at the speed cap
(2.00 m) instead of S_p at the operating speed (1.70 m). It inhibits
30 cm earlier than the contract specifies. That is the conservative
direction, but the two implementations must agree, because the
offline numbers must describe the live system. Saturday fix, in
`build/pocketguard/ios/PocketGuard/Safety/SafetyGovernor.swift`:

1. Add to `SafetyParameters`:
   `var operatingSpeed: Double = 0.8`, with a comment citing
   `SHARED_PARAMS.md` section 3 and this decision.
2. In `zone(for:humanUncertainty:)`, change the caution radius line
   from `robotSpeed: p.robotMaxSpeed` to
   `robotSpeed: p.operatingSpeed`.
3. Re-run the iOS zone check against a tape measure and confirm the
   Python spray scenario still passes.

Two related alignment items, same file, same Saturday session:
- The iOS stop radius is S_p at the robot current speed, while the
  contract stop distance is S_p at zero speed (0.70 m). With the
  iOS default current speed of 0.5 m/s the iOS stop radius is about
  0.98 m with iOS parameters. Decide on stage which stop boundary
  the demo uses and align the code to it; do not quote 0.70 m from
  a phone running different code.
- The iOS parameter defaults drift from `SHARED_PARAMS.md`:
  latency 0.15 s vs 0.25 s, intrusion C 0.10 m vs 0.15 m. Both are
  placeholders until Friday night measurement. After measuring,
  plug the SAME measured values into both implementations, then
  re-run `python3 tests.py` and the iOS zone check.

Note: `SHARED_PARAMS.md` section 5 flags a contract example
discrepancy (0.27 m/s at 1.4 m) that is now stale. The contract
example in `SPRAY-INHIBIT-CONTRACT.md` already reads 0.59 m/s at
1.4 m, matching the formula. Update section 5 when the file is next
edited; do not "fix" the contract example.

### D3. Dispatch is the task authority on the live path

PocketNav has two ways to get hotspots: direct load of
`hotspots.json` (used by the offline replay) and the dispatch
outbox (the live path). On the live path, dispatch decides what the
robot visits. Consequence: monitor hotspots (pocketnav priority 3)
get no dispatch task and the robot does not visit them. That is the
intended behavior: the honest output for a monitor zone is to keep
listening, not to send a robot. PocketNav's direct load still lists
monitor hotspots at priority 3 for the offline evaluation; that
ordering is not the live route. If a judge asks why the robot
skipped a yellow pin, the answer is that yellow means watch, not
treat, and the queue shows it.

### D4. One frame origin for the whole system

Dispatch goals are ENU metres about the map3d origin. The robot
depot is the map3d origin (0, 0). The map3d origin is the John Deere
Technology Innovation Center, lat 40.11038, lon -88.235456. The
bridge adapter copies `local.x` and `local.y` straight into the
dispatch `x_m` and `y_m`. The pocketnav loader derives the same
frame string from the file origin and refuses a list whose frame
does not match. Check first on Sunday morning that the robot frame
origin matches the `hotspots.json` origin. If the origins differ and
nobody transforms, the robot drives to the wrong spot. This is the
single most likely integration bug, and every module README says so.

Note the dispatch example file uses a greenhouse-local frame (x, y
from the southwest corner, depot at 0, 0). That is the same
convention with a different origin. The outdoor demo uses the map3d
origin; the greenhouse example is for the dispatch-only demo.

### D5. Treatment area is the pin uncertainty circle

`area_m2` in the dispatch schema is pi times radiusM squared.
DESIGN, not a measurement. radiusM is a position error radius, not
a spray radius; the contract says so in both modules. Treating the
whole uncertainty circle is the honest consequence of a 5 m GPS
pin: the pest is somewhere inside that circle, and the robot treats
the circle. With radiusM 5.0 m, each hotspot treats 78.54 m2. If
the team later places pins with better accuracy (RTK, ArUco
anchors), the area shrinks automatically because radiusM shrinks.
Never present 78.54 m2 as a measured infested area; it is the area
we treat because of where the pin could be.

### D6. Inhibit transport for the weekend is HTTP POST

The pocketguard contract specifies a WebSocket transport with a
function-call fallback. Dispatch has no WebSocket server, and the
pocketguard iOS WebSocket URL (`ws://localhost:8765/spray-inhibit`)
is a placeholder. For this weekend, the inhibit travels as an HTTP
POST to `POST /api/safety/inhibit`. Field mapping, verified by the
bridge end to end run:

| pocketguard message | dispatch POST | note |
|---|---|---|
| inhibit | inhibit | boolean, same meaning |
| reason | reason | vocabulary passed through; the bridge appends zone, track, distance, and v_max in the text |
| nearest_person_distance_m | separation_m | metres, same value |
| nearest_person_id | person_id | integer becomes "track-N" |
| zone | (in the reason text) | dispatch has no zone field; the reason carries it |
| max_safe_speed_mps | (in the reason text) | dispatch does not consume speed yet |
| timestamp_ms | (not sent) | dispatch does not check staleness today, see gap G3 |

The dispatch layer owns the staleness check per the contract (no
fresh message within 500 ms means stop spraying). Dispatch does not
implement that check today: it only reacts to posts it receives.
Gap G3 covers the Saturday fix. Until then, the demo keeps the
inhibit path short (same laptop, same Wi-Fi) and the operator holds
the kill switch.

## Field mappings the bridge owns

Map3d hotspot to dispatch hotspot (`bridge.py adapt_hotspot`):

- `local.x`, `local.y` to `x_m`, `y_m` (decision D4).
- `label` to `zone`, or "site" when there is no label.
- `pi * radiusM^2` to `area_m2` (decision D5).
- `min(1, impulsesPerMin / 40)` to `pressure_index` (decision D1).
- `activity.impulsesPerMin` to `impulses_per_min`, unchanged.
- `wingbeat_count_24h` is 0. The map3d schema carries no wingbeat
  count; zero means no count recorded, not no insects flew.
- `species.common`, slugified, to `identified_species`, or null.
  Only whitefly names match a product; anything else becomes an
  inspect task.
- `dataLabel` to `source`: REAL becomes "LIVE MEASUREMENT", DEMO
  becomes "DEMO DATA".
- `timestamp` to `measured_at`, unchanged.
- `radiusM` to `radius_m`, an extra field dispatch ignores today.
  The bridge nav replay reads it, and gap G2 is the Saturday fix
  that makes dispatch use it.
- `total_area_m2` is COMPUTED: bounding box of all hotspot and
  surveyed local coordinates plus a 10 m margin each side. Demo
  dataset: 22,936.78 m2.

Spray event to arrival POST (`bridge.py e2e_run`):

- `robot_pose.x`, `robot_pose.y` to `position.x_m`, `position.y_m`.
- `pose_uncertainty_m` copied unchanged.
- `nav_source` set to "pocketnav Navigator, SYNTHETIC drive replay"
  in verification, or the real source on the live path.
- `safety_clear` is always false in the event and is not sent to
  dispatch; dispatch never treats an arrival as permission to spray.

## Verified results

### Module test suites, all re-run during integration

| module | suite | result |
|---|---|---|
| app | `node test.mjs` | 28 passed, 0 failed |
| jar | `jar_counter.py validate` (synthetic) | 130 clips, 130 min, precision 1.000 in every cell, false alarm 0.00/min on all 10 control clips |
| map3d | `tests/test_ingest.py` | 32 checks, all passed |
| pocketnav | `python -m unittest discover -s tests` | 57 tests, OK |
| pocketguard | `python3 tests.py` | 27 test groups, all passed |
| dispatch | `python3 test_dispatch.py` | 56 passed, 0 failed |

### End to end run on demo data, 28 of 28 checks pass

Run with `bash server/integration-bridge/run_e2e.sh`. The dispatch server
runs from a scratch copy in /tmp so the real `state.json` and
`ledger.jsonl` are untouched. Full report in
`server/integration-bridge/e2e-report.json`. Artifacts:
`server/integration-bridge/hotspots-dispatch.json`,
`server/integration-bridge/spray_events_e2e.jsonl`,
`server/integration-bridge/inhibit_events_e2e.jsonl`.

Demo dataset: 6 hotspots in `web/map3d/hotspots.json`, all labeled
DEMO, origin John Deere Technology Innovation Center. Adapted to 6
dispatch hotspots, total area 22,936.78 m2 (COMPUTED bounding box
plus margin). Three tasks created, in pressure order:

- task-HS-001, severe, 34.2/min, pressure 0.855, TREAT NOW, inspect,
  goal (-25.51, 44.48), area 78.54 m2.
- task-HS-002, treat, 21.7/min, pressure 0.5425, TREAT SOON, inspect,
  goal (42.52, 11.12), area 78.54 m2.
- task-HS-005, treat, 18.9/min, pressure 0.4725, TREAT SOON, inspect,
  goal (8.50, 77.84), area 78.54 m2, species yellow fever mosquito
  (no matched product, so inspect).

HS-003 and HS-006 (monitor) and HS-004 (clear) produce no task.

What the run proved, step by step:

1. Dispatch loads the adapted map3d hotspots, HTTP 200, 3 tasks.
   Before this bridge existed, loading `hotspots.json` into dispatch
   failed: dispatch validates a different schema (`x_m`, `y_m`,
   `pressure_index`, `zone`, `area_m2`) and the map3d file has none
   of those fields. The adapter is the fix; it is tested, not
   assumed.
2. Outbox task file written with the goal matching the map3d ENU
   coordinates exactly (-25.51, 44.48).
3. The real pocketnav `Navigator` confirms arrival on a SYNTHETIC
   straight line drive: HS-001 in 948 steps, 94.7 s simulated at
   0.5 m/s, arrival pose (-23.56, 41.07), 3.93 m from the hotspot
   center, inside the 5.0 m pin radius. HS-002 in 1438 steps,
   143.7 s simulated. Arrival means inside the pin circle, not at
   the center; the spray event records the real arrival pose.
4. Both spray events carry `safety_clear: false` and
   `pose_uncertainty_m` 0.12.
5. Both arrival POSTs move their tasks to `spraying`.
6. The real pocketguard `Governor` inhibits at 1.4 m: zone caution,
   reason person_in_zone, v_max 0.55 m/s (Z_d 0.15 m from the track
   sigma). The translated inhibit POST pauses the activity; the
   activity clock reads 0.0 s before and after a 2 s wait while
   inhibited. At 4.2 m the Governor clears (zone safe); the clear
   POST resumes the activity; the clock advances 0.0 to 2.0 s over
   the next 2 s wait.
7. Task 1 completes at 100x sim speed: covered 78.54 of 78.54 m2,
   product used none (inspect task).
8. Task 2 stopped early on purpose: covered 1.72 of 78.54 m2,
   reported honestly as partial, never rounded up to full.
9. Order cards: sticky traps, 1 pack, $45.99, QUOTE; BotaniGard
   option, 1 pack, $89.95, QUOTE. No Encarsia card, because no
   whitefly was identified. Both cards carry their flags.
10. Ledger: 18 events, all 11 required event types present
    (tasks_rebuilt, task_dispatched, robot_arrived,
    activity_started, spray_inhibit_on, activity_paused,
    spray_inhibit_off, activity_resumed, activity_completed,
    task_done, activity_stopped).

### Module numbers the pitch may quote

PocketNav integrity layer, KITTI odometry sequences 00 and 05 as
MEASURED ground truth, sensor streams SYNTHETIC with stated noise
models, 24 ATE runs. Reproduced during integration with
`run_nav.py --mode quarantine`: ATE RMSE 2.584 m (n 4541), 5 of 5
hotspots confirmed, arrival errors 0.55 to 3.02 m. The naive
comparison run confirms 3 of 5 and misses the last two, ATE RMSE
49.27 m. Full table in
`python/pocketnav/results/ate_table.md`.

PocketGuard tracking, MOT17 train split, FRCNN public detections,
7 sequences, IoU 0.5, pedestrians only (COMPUTED, real public data,
2D): overall MOTA 0.425, IDF1 0.457, ID switches 1016, n_frames
5316, n_ids 546, n_gt 112297. Dominant error is false negatives
from the public detector. Synthetic 3D scene (SYNTHETIC, 300
frames, 5 people): MOTA 0.993, IDF1 0.997, ID switches 0. Spray
scenario (SYNTHETIC): inhibit latency 0 frames at 10 Hz, budget
500 ms, all 5 checks pass. Lost-track latch holds inhibit 5.1 s
after deletion, contract timeout 5 s, all 4 checks pass. Full
results in `build/pocketguard/python/results/results.md`.

Jar counter (PROVED on synthetic ground truth, 130 clips, 130 min,
5 seeds per cell): precision 1.000 in every cell; false alarm rate
0.00/min on all 10 control clips; recall at SNR 6 dB and above is
0.999 to 1.000 in uniform mode and 0.876 to 0.994 in burst mode.
Two measured limits for the slide: at 0 dB SNR recall falls to 0.47
to 0.75, and in burst mode at 300/min the counter undercounts by
about 39 to 42/min (about 13 percent) because dense feeding bouts
merge. Full table in `python/jar/validation.md`.

Forecaster (the Plant 2 anchor, not the Automation entry): AGC2
cherry tomato data, leave-one-team-out cross-validation, n 139,
target mean 0.61 kg/m2. GBM MAE 0.164, RMSE 0.209, R2 0.37; Ridge
MAE 0.178, R2 0.21; train-mean baseline MAE 0.205, R2 0.00. The
model beats both baselines on every pooled metric. GBM wins 4 of 6
folds; Automatoes is the weak fold (R2 0.04). Do not quote the
forecaster as part of the Automation entry; it is the research
context for the decision card economics.

## Open gaps, with owners

G1. No live pocketnav outbox consumer. PocketNav reads
`hotspots.json` directly and writes `spray_events.jsonl`; nothing
reads the dispatch outbox or posts arrivals on the live path. The
bridge replay is the verification stand-in, not the stage system.
Owner: pocketnav plus dispatch. Saturday: a watcher process (or the
iOS receiver) that reads `outbox/task_*.json`, drives the cart to
the goal, and POSTs arrivals and failures per
`DISPATCH-CONTRACT.md` sections 2 and 3. Until it exists, the stage
drive is the cart app reading the hotspot directly, and arrivals
are posted by hand from the bridge.

G2. Dispatch goal tolerance is 0.5 m; the map3d pin radius is 5.0 m.
`dispatch_core.build_tasks` hardcodes `GOAL_TOLERANCE_M = 0.5` and
the outbox goal carries it. The map3d contract says the robot has
arrived when it is within radiusM of the target. A 0.5 m tolerance
on a 5 m pin means the robot chases a precision the pin does not
have. Owner: dispatch. Saturday fix: in `build_tasks`, set the
goal tolerance from `hs.get("radius_m", GOAL_TOLERANCE_M)`; the
bridge adapter already writes `radius_m` into every adapted
hotspot. Until then, the bridge nav replay uses radiusM and the
outbox tolerance is ignored by the replay.

G3. No live pocketguard sender, and dispatch has no staleness check.
The iOS WebSocket URL is a placeholder and dispatch has no
WebSocket server. Owner: pocketguard plus dispatch. Saturday: the
iOS app POSTs to `/api/safety/inhibit` on every inhibit transition
(and at 10 Hz while inhibited, so a dropped clear is noticed), or
a small relay translates the WebSocket messages to HTTP posts.
Separately, dispatch should implement the contract staleness rule:
if no fresh inhibit message arrives within 500 ms while a task is
spraying, pause the activity on its own. Until then, the operator
holds the kill switch and the demo keeps the inhibit path on one
laptop.

G4. The savings tab is misleading with zero treat tasks. With the
demo dataset, all tasks are inspect, treated area is 0, and the
tab reports blanket $1,684.13 vs targeted $0.00, saved 100.0
percent. That 100 percent is an artifact, not a result. Owner:
dispatch. Saturday fix: when treated area is 0, show "no treat
tasks yet, savings not defined" instead of a percentage. Until
then, do not show the savings tab with the outdoor demo data. The
greenhouse example file (`hotspots.example.json`) has whitefly
treat tasks and gives a real comparison (blanket $36.71 vs
targeted $2.35, $34.36 saved, 93.6 percent, on the 500 m2 demo
greenhouse).

G5. The wingbeat classifier is still training. As of Fri 9pm the
training process is running (12 epochs, 3 seeds, subsampled to
1000 windows per class, train 5760 windows, val 3753, test 3452).
`POST /api/wingbeat` is a stub that never guesses a species, and
every hotspot species field stays null unless the model lands and
is verified with grouped splits and per-class metrics. Owner:
wingbeat. If the model does not land by Saturday night, the demo
runs on feeding activity only, which is the honest product anyway:
activity counting plus the safety interlock plus the robot.

G6. The 24 hour staleness rule will refuse the Friday file on
Sunday. `load_map3d_hotspots` refuses a list older than 24 hours
unless a human overrides it. The demo `hotspots.json` was generated
Fri 8:39pm CT; by finals Sun 1pm CT it is about 40 hours old.
Owner: map3d. Re-run `ingest.py` on the final media set Sunday
morning so `generatedAt` is fresh. If the real ingest fails, copy
`demo/hotspots-demo.json` over `hotspots.json` and regenerate it
with `demo/generate_demo.py` so the timestamp is fresh, honestly
labeled DEMO DATA.

G7. iOS caution ring fix, decision D2. Owner: pocketguard iOS.
Saturday, before the zone tape-measure check.

G8. Stationary-person policy is undecided. Under the v_h floor of
0.5 m/s, a stationary person near the boundary clears the inhibit:
with v_h 0.5 m/s the caution boundary shrinks to about 0.99 m, so a
person standing still at 1.4 m does not inhibit. That is the
formula's behavior under the team's stated policy, but the team
should decide whether it is acceptable for a spray interlock.
Owner: pocketguard plus the team. Decision owed Saturday. Do not
park a person exactly on the boundary in the demo; the demo person
walks in, which uses v_h 1.6 m/s and the full 1.70 m caution ring.

G9. The iOS apps are uncompiled. Neither Xcode project has been
built; there is no Xcode on the build VM. Owner: whoever has the
Mac. Friday night: first `xcodebuild` for both apps, then run on
the demo phones. `pocketnav/ios/BUILD.md` flags the 7 least-certain
API names with fallbacks; `pocketguard/ios/IMPLEMENTED-VS-STUBBED.md`
lists what is real and what is stubbed.

G10. Organizer data is not yet inspected. Robot logs and people data
arrive Fri 9pm. Owner: pocketnav (robot logs) and pocketguard
(people data). Run the documented swaps: pocketnav
`python3 run.py --organizer-dir data/organizer` and pocketguard
`python/loader.py inspect_organizer_dir()` plus
`check_calibration()`. If the organizer data has no ground truth,
report behavior (quarantine timing, uncertainty growth, arrivals)
rather than accuracy, and say so on the slide. If it has no
calibration files, run on the streams as given and state the
calibration gap as a limitation. Missing extrinsics is the known
killer for the people tracker; the loader warns loudly.

G11. No real robot, no real spray. The cart plus phone is the
stand-in, and the spray is a logged handoff event. There is no
chemical, no sprayer, and no spraying on stage. Owner: the team.
The demo says this out loud. The spray moment is the inhibit
signal plus the ledger, not a liquid.

G12. The app server endpoints for the jar and wingbeat models are
stubs. `POST /api/jar` returns a stub; the in-browser energy
detector is the live count on stage, and the offline
`jar_counter.py` is the validated count for the map. The jar model
handler in `server.py` is still owed if the team wants the server
count live in the app. Owner: app plus jar. Not blocking: the demo
uses the browser counter live and the offline counter for the map,
and says which is which.

## What changed during integration

- New: `server/integration-bridge/bridge.py`, the adapter plus end to end
  runner, 28 checks, all passing.
- New: `server/integration-bridge/run_e2e.sh`, the scratch-copy test runner.
- New: `server/integration-bridge/hotspots-dispatch.json`, the adapted demo
  hotspots, regenerated by every bridge run.
- New: `server/integration-bridge/e2e-report.json`,
  `spray_events_e2e.jsonl`, `inhibit_events_e2e.jsonl`, the run
  artifacts.
- New: this file, `docs/DEMO-SCRIPT.md`, `docs/PITCH.md`,
  `docs/FRIDAY-NIGHT-CHECKLIST.md`.
- Fixed during integration: the bridge reason string for the
  inhibit POST now uses the Governor's actual v_max instead of a
  hardcoded 0.59. The first run wrote 0.59 in the text while the
  Governor computed 0.55 (Z_d 0.15 m from the track sigma, not the
  0.10 m floor). The number on the ledger must be the number the
  model produced.
- No module code was rewritten. The gaps above are recorded with
  owners and exact fixes instead of being patched around.

## How to re-run the verification

```bash
bash server/integration-bridge/run_e2e.sh
```

Exit 0 means all checks pass. It takes about 20 seconds. Re-run it
after any contract change, after the organizer swap, and Sunday
morning after the final ingest. If a check fails, the report names
it; do not ship a failing check as a pass.
