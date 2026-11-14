# BiteCount Auto dispatch

The dispatch and ordering module: hotspots become robot tasks, tasks
become logged spray activities, and treatments become one-tap order
quotes from real suppliers. The last two links in the pipeline:

LISTEN (server/app, python/jar) then LOCATE (web/map3d) then
DISPATCH (this module) then SPRAY ONLY THE SPOT (pocketguard safety
interlock) then ORDER (this module).

## Run it

```bash
cd server/dispatch
python3 dispatch_server.py --demo --port 8001
```

Then open `http://<laptop-IP>:8001/dispatch.html` on the phone or laptop.
`--demo` preloads the DEMO hotspots. Without it, load hotspots from
the UI or POST to `/api/hotspots/load`. Same Wi-Fi as the main app;
no HTTPS needed here because this page uses no microphone.

The main BiteCount app runs on port 8000 (`server/app/server.py`).
Dispatch is a separate page on port 8001 so the two servers can run
side by side. Link between them from the stage script, not by
merging servers the night before finals.

## What it does

- Task queue: hotspots from `web/map3d/hotspots.json` become robot
  tasks ordered by pest pressure, highest first. Statuses: queued,
  en route, spraying, done, blocked. One robot, one active task.
  MONITOR zones (pressure below 0.30) get no task.
- Product matching: a species-identified hotspot gets the matched
  biocontrol (whitefly to Encarsia formosa). A hotspot with no
  species ID gets an inspect task: the robot goes and looks, and no
  product is sprayed blind. This is the forecaster decision card
  rule, kept here.
- Spray activities: each task is an activity with start and stop,
  area covered, and product used, logged to the activity ledger
  with timestamps. The activity pauses when pocketguard sends a
  spray inhibit and resumes when it clears. The ledger downloads
  as CSV from the Activity tab.
- Safety interlock: `POST /api/safety/inhibit` stops spraying AND
  robot motion while a person is in the zone. The UI has a demo
  button that calls the same endpoint pocketguard will call.
- Ordering: one order card per product needed, sized to the hotspot
  area from real supplier prices (retrieved 2026-11-13, in
  `products.json`). Each card shows product, supplier, price,
  quantity math, and a real supplier link. The order action opens
  the supplier checkout page or composes a prefilled order email.
  Every card is a QUOTE until the user confirms it, and this module
  never completes or claims a purchase.
- Savings: targeted vs blanket spray cost with the formula shown,
  reusing the forecaster economics. Encarsia cross-check: the
  forecaster computes 0.07 euro per m2 (about $0.076 per m2 at USD
  to EUR 0.92); this module computes $0.0734 per m2 from the same
  retail price at the 7.5 per m2 mid rate.

## Files

- `dispatch_server.py`: HTTP server, API, simulated robot driver.
- `dispatch_core.py`: pure logic (tasks, orders, savings, state
  machine). Unit tested.
- `test_dispatch.py`: 56 unit tests. Run `python3 test_dispatch.py`.
- `dispatch.html`, `dispatch.js`, `dispatch.css`: the web UI.
- `products.json`: the verified supplier catalog (7 products).
- `hotspots.example.json`: DEMO hotspots (3 zones, 500 m2 greenhouse).
- `DISPATCH-CONTRACT.md`: the task, arrival, and inhibit interfaces
  for map3d, pocketnav, and pocketguard.
- `outbox/`: robot task files, one per dispatched task.
- `state.json`, `ledger.jsonl`: runtime state and the ledger.
  Created on first run; delete both for a clean slate.

## Verified prices (PROVED, retrieved 2026-11-13)

- Encarsia formosa 5,000 pupae, Happy Hydro, $48.95. Same product
  and price as the forecaster economics module.
- Encarsia formosa 1,000 pupae, ARBICO via Grow It Depot, $32.50.
- Amblyseius swirskii 25,000 mites, Happy Hydro, $68.00. Warning:
  not recommended on tomato, so never auto-selected for the
  forecaster's tomato crop.
- Delphastus catalinae 100 beetles, Sound Horticulture, $40.00.
- BotaniGard ES 1 quart, Seed Barn, $89.95.
- PyGanic Specialty 5% pyrethrin 1 quart, Hydrobuilder, $211.95.
  Label rate verified from the specimen label (EPA Reg. No.
  1021-1772): 16 to 32 fl oz per 100 gallons, 3 gallons per
  1000 sq ft.
- Pherocon AM Yellow Sticky Traps 25-pack, Gemplers, $45.99.

Rates: Encarsia 5 to 10 per m2 (vendor guidance, mid 7.5 used);
swirskii 2 to 5 per sq ft (Hummert); Delphastus 1 to 5 per 10 sq ft
(TipTop). Spray volume 3 gallons per 1000 sq ft (0.122 L per m2) is
PROVED on the PyGanic label and ASSUMED for BotaniGard, stated in
`products.json`.

## Honesty rules enforced here

- No em dashes in any file.
- PROVED vs COMPUTED vs ASSUMED vs DESIGN labels on every number.
- No number is displayed that the model did not produce. The
  savings overhead defaults to 0 with a note that no robot
  operating cost has been measured.
- No species is ever guessed from a feeding sound. No-species
  hotspots get inspect tasks and trap cards, not a product.
- The SIMULATED robot driver is labeled on every screen. Demo
  hotspots carry the DEMO DATA badge everywhere they appear.
- Orders are quotes, never purchases.

## Demo script (Sunday, 3 minutes)

1. Queue tab: demo hotspots loaded, 3 tasks, priority order shown.
   "The ear heard whitefly in zone B at 96 chews a minute. That is
   priority 1."
2. Dispatch task 1 at 10x sim speed. The robot drives to (8, 3.5).
   Arrival logs with pose uncertainty. Activity starts.
3. Mid-spray, hit "Simulate person in zone". Red banner, spray
   pauses, clock stops. "The robot never sprays a person."
4. Clear the inhibit. Activity resumes, finishes, logs area covered
   and pupae used.
5. Orders tab: the Encarsia card, $48.95, sized to 32 m2 of
   whitefly hotspots, 240 pupae needed, 1 pack. Open the supplier
   page live. The zone D card is traps plus a flagged BotaniGard
   option, because no species was identified there.
6. Savings tab: blanket $36.71 vs targeted $2.35 on Encarsia for
   the demo greenhouse. $34.36 saved, 93.6 percent, by skipping
   clean zones.

## What is still owed

- map3d: `web/map3d/hotspots.json` does not exist yet. Dispatch
  runs on the DEMO example until it does.
- pocketnav: no live task consumer yet. It must read the outbox,
  drive, and POST arrivals and failures per DISPATCH-CONTRACT.md.
- pocketguard: no live inhibit sender yet. It must POST inhibit on
  and off when a tracked person enters or leaves the stop zone.
- A real robot: the SIMULATED driver uses DESIGN speeds (0.5 m/s
  drive, 5 m2 per min coverage). Real rates come from the physical
  platform.
- The UI was verified by serving it and exercising every endpoint
  with curl, plus the 56 unit tests. No headless browser exists in
  this environment, so run the demo script above on the real phone
  before finals.
