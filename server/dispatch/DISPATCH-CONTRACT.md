# DISPATCH-CONTRACT.md

The interfaces between the BiteCount Auto dispatch module and its
neighbors: map3d (hotspots in), pocketnav (robot tasks out, arrivals
back), pocketguard (spray inhibit in), and the farmer (orders out).
Version: dispatch-contract-1.

Status on Fri Nov 13, 2026, 8:45pm CT: map3d does not exist yet, and
pocketnav and pocketguard have no live task or inhibit endpoints yet.
This contract is the spec they build against. Until they connect, the
dispatch server runs a SIMULATED robot driver and a demo inhibit
button, and every screen labels them as such. Nothing in this module
pretends a simulation is a real robot run.

## 1. Hotspots in: map3d to dispatch

Source file: `web/map3d/hotspots.json`. If it does not exist, the
server falls back to `hotspots.example.json` (DEMO DATA, labeled on
every screen). Load it with `POST /api/hotspots/load` with no body, or
`{"path": "<path>"}`. A hotspot list can also be posted directly as
`{"hotspots": [...], "total_area_m2": 500}`.

Hotspot schema (all fields required; a malformed hotspot is rejected,
never silently fixed):

```json
{
  "id": "hs-01",
  "zone": "B",
  "x_m": 8.0,
  "y_m": 3.5,
  "area_m2": 12.0,
  "pressure_index": 0.82,
  "impulses_per_min": 96.0,
  "wingbeat_count_24h": 14,
  "identified_species": "whitefly",
  "source": "LIVE MEASUREMENT",
  "measured_at": "2026-11-13T19:30:00-06:00"
}
```

- `x_m`, `y_m`: greenhouse-local meters from the southwest corner.
  The robot depot is at (0, 0). No lat/lon indoors.
- `pressure_index`: 0 to 1, from the forecaster decision layer.
  Below 0.30 is MONITOR and produces no task. 0.30 to 0.70 is
  TREAT SOON. At or above 0.70 is TREAT NOW. These are the same
  DESIGN thresholds as `forecaster/src/economics.py`.
- `identified_species`: the species the wingbeat classifier named,
  or null. Null means feeding activity only. The dispatch module
  never guesses a species from a feeding sound (Mankin 2000).
- `source`: "LIVE MEASUREMENT" or "DEMO DATA". The UI badges it.

## 2. Robot tasks out: dispatch to pocketnav

When a task is dispatched, dispatch writes one file per task to
`server/dispatch/outbox/task_<task_id>.json` and the task becomes
`en_route`. Pocketnav reads the goal from that file (or from
`GET /api/state`, which carries the same fields).

Task file schema:

```json
{
  "task_id": "task-hs-01",
  "hotspot_id": "hs-01",
  "zone": "B",
  "priority": 1,
  "tier": "TREAT NOW",
  "action": "treat",
  "goal": {"x_m": 8.0, "y_m": 3.5, "tolerance_m": 0.5},
  "area_m2": 12.0,
  "product_id": "encarsia_5000",
  "product_qty": {"units": 90.0, "unit": "pupae", "packs": 1},
  "dispatched_at": "2026-11-13T20:45:00-06:00",
  "source": "DEMO DATA",
  "contract_version": "dispatch-contract-1"
}
```

- `action` is "treat" when a species was identified and a product
  was matched, or "inspect" when no species was identified. An
  inspect task has `product_id` null: the robot goes and looks, and
  no product is sprayed blind. This is the forecaster decision card
  rule, kept here.
- `product_qty.units` is the COMPUTED amount for the hotspot area;
  `packs` is rounded UP to whole packs. The leftover stays in stock.
- Priority is pest pressure, highest first. One robot, one active
  task: dispatch refuses a second task while one is active.
- Pocketnav owes dispatch a task consumer: a process that watches
  the outbox (or polls `/api/state` for `status == "en_route"`) and
  drives to the goal. Until it exists, the SIMULATED driver does
  this at the DESIGN speed of 0.5 m/s.

## 3. Arrivals back: pocketnav to dispatch

`POST /api/nav/arrival`:

```json
{
  "task_id": "task-hs-01",
  "position": {"x_m": 8.0, "y_m": 3.5},
  "pose_uncertainty_m": 0.12,
  "nav_source": "pocketnav fusion"
}
```

- ~~`pose_uncertainty_m` is the fused pose uncertainty from the
  pocketnav integrity layer. It is recorded in the ledger and shown
  on the task.~~ Struck Fri Nov 13: incomplete and unsafe as a
  contract. The server accepted any value, including a missing one,
  and any position, and moved the task to `spraying` before any
  check. It is now a required, validated input to the arrival bound
  below.
- `pose_uncertainty_m` (required) is the fused pose uncertainty from
  the pocketnav integrity layer. It must be a finite JSON number
  `>= 0`. Missing, null, NaN, infinite, negative, boolean, or string
  values are rejected; an unknown uncertainty is never treated as 0.
  The SIMULATED driver reports 0.12 m (DESIGN) at the exact goal and
  labels its source "SIMULATED pocketnav".
- `position` (required) must be an object with finite numeric `x_m`
  and `y_m` (booleans and strings rejected).
- Arrival bound: the server accepts the arrival only if
  `hypot(position - goal) + pose_uncertainty_m <= goal.tolerance_m`,
  where `goal` is the one emitted in the task file (section 2). The
  emitted goal itself must have finite `x_m`, `y_m` and a positive
  finite `tolerance_m`. With the DESIGN 0.5 m tolerance, an arrival
  at the exact goal with 0.12 m passes; 0.4 m off with 0.12 m fails.
- Any rejection is a `ValueError`, returned as HTTP 400 with the
  reason, and happens before any mutation: the task stays `en_route`,
  the robot position, state file, and ledger are unchanged. Regression:
  `test_arrival_bounds.py` (test-owned temp state, never the real
  files).
- Three different quantities, never interchangeable:
  goal `tolerance_m` (0.5 m, DESIGN) is the dispatch arrival radius
  checked here; the map3d pin radius (`radiusM`, 5.0 m, DESIGN) is the
  geographic uncertainty of where the hotspot was recorded, carried
  as metadata only; the localization gate tolerance (5.0 m, DESIGN) is
  compared against the 95 percent position error in pocketnav and is
  not evaluated by dispatch at all.
- An accepted arrival is software arrival plumbing only. It is not a
  TREAT decision, not localization gate authorization, and not a
  safety certification. Dispatch trusts the reported uncertainty as
  sent; it cannot verify that the sender's uncertainty is calibrated
  (see TRUTH.md for the measured interval coverage).
- On arrival the task moves to `spraying` and the activity clock
  starts, unless the spray inhibit is on: then the activity starts
  paused and waits for the inhibit to clear.
- An arrival for a task that is not `en_route` is rejected with an
  error, never applied silently.

`POST /api/nav/failure`:

```json
{"task_id": "task-hs-01", "reason": "GPS denied, VIO drift over 1 m"}
```

The task becomes `blocked` with the reason recorded. A blocked task
can be retried (`POST /api/tasks/<id>/retry`) back to `queued`.
If the failure arrives mid-spray, the partial area covered and
product used are finalized and logged before the task blocks.

## 4. Spray inhibit: pocketguard to dispatch

`POST /api/safety/inhibit`:

```json
{
  "inhibit": true,
  "reason": "person entered the stop zone",
  "person_id": "track-7",
  "separation_m": 0.8,
  "source": "pocketguard"
}
```

- While inhibited: an active activity pauses (its clock stops, no
  product is counted as used), a robot en route stops moving, and
  no new activity starts. The pause and resume are ledger events.
- When the inhibit clears (`"inhibit": false`), the activity
  resumes from where it stopped. Nothing is lost and nothing is
  double counted.
- Pocketnav must also poll `GET /api/safety/state` before moving:
  the inhibit is a stop signal for motion as well as for spraying.
  The SIMULATED driver checks it every tick.
- Pocketguard owes dispatch a live sender: the people tracker calls
  this endpoint when a tracked person enters the stop zone, and
  clears it when the zone is clear. Until it exists, the dispatch
  UI has a demo button that calls the same endpoint with
  `source` set to "dispatch UI demo button", so the ledger shows
  exactly what happened.

## 5. Task state machine

```
queued -> en_route -> spraying -> done
   ^          |           |
   |          +-- blocked -+
   +------ retry ---------+
```

- `queued`: built from a hotspot, waiting for dispatch.
- `en_route`: dispatched, robot driving to the goal.
- `spraying`: robot at the goal, activity running. The word covers
  both spraying a liquid product and releasing biocontrol cards;
  the ledger records which kind it is.
- `done`: activity finished its planned time, or was stopped early
  by the operator. A stopped-early task reports partial coverage
  honestly; it never claims the full hotspot was treated.
- `blocked`: nav failure or operator block. Retry returns to queued.
- Illegal transitions are rejected with an error, never applied.

Activity accounting: area covered is COMPUTED from elapsed activity
time against the planned time, using the DESIGN coverage rate of
5 m2 per minute. Product used is COMPUTED from area covered times
the product rate from `products.json`. Both numbers carry their
formula in the ledger detail.

## 6. Orders out: dispatch to the farmer

`GET /api/orders` returns one card per product needed by the current
tasks. Treat tasks group by product and sum their area. Inspect
tasks add a sticky-trap monitoring card and a BotaniGard
broad-spectrum OPTION card, both flagged so the buyer knows no
species was identified.

Each card shows: product, supplier, PROVED price with the retrieval
date (2026-11-13), the quantity math with labels, packs rounded UP,
total, leftover units, the supplier URL, and shipping notes. Status
is always "QUOTE" until the user confirms it.

`POST /api/orders/<product_id>/confirm` marks a quote "CONFIRMED BY
USER" and logs it. The purchase itself happens on the supplier site
(the card's "Open supplier checkout" button) or by email (the "Email
this order" button composes a prefilled order email; the user adds
the supplier address). This module never completes a purchase and
never claims one happened.

## 7. Savings: targeted vs blanket

`GET /api/savings?product=encarsia_5000&overhead=0` returns the
comparison with every formula shown. Blanket cost treats the whole
greenhouse area; targeted cost treats only hotspot area plus a
user-entered robot run overhead (default 0, because no robot
operating cost has been measured; the card says so instead of
inventing one). Product cost per m2 is COMPUTED from the PROVED
price, pack size, and rate. For Encarsia the result is cross-checked
against the forecaster economics (0.07 euro per m2, USD to EUR 0.92,
about $0.076 per m2); this module computes $0.0734 per m2 at the
7.5 per m2 mid rate, within 5 percent.

## 8. Ledger

Every dispatch, arrival, pause, resume, stop, block, retry, quote
confirmation, and sim speed change is one JSON line in
`ledger.jsonl`, with a UTC timestamp. `GET /api/ledger` returns it
as JSON; `GET /api/ledger?format=csv` downloads it as a CSV. The
ledger is the audit record the farmer checks after a run.

## 9. What each neighbor still owes

- map3d: write `web/map3d/hotspots.json` in the section 1 schema
  from real listening sessions. Until then, dispatch runs on the
  DEMO example and says so.
- pocketnav: consume outbox task files, drive to the goal, and POST
  arrivals and failures per sections 2 and 3. Poll
  `/api/safety/state` before moving.
- pocketguard: POST inhibit on and off per section 4 when a tracked
  person enters or leaves the stop zone.
- The team: a real robot. The SIMULATED driver is a stand-in with
  DESIGN speeds, and the UI labels it on every screen.
