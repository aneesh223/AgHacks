# UI wireframes: BiteCount Auto

Text descriptions plus simple ASCII layout sketches for every
screen. No em dashes in this file, by team rule.

## Design-before-code rule

No screen gets built without a wireframe in this file first.
Add the wireframe, get it reviewed in the PR, then build the
screen to match it. If the built screen drifts from the
wireframe, update the wireframe in the same PR. A screen with
no wireframe here is not a screen, it is a surprise.

## Design tool note

The design tool is OpenPencil, an editor for Figma `.fig` files.
Its CLI is installed on the team Mac (`openpencil --help` answers,
v0.13.2, checked Fri Nov 13). ~~The planned editable design is
`docs/design/bitecount.fig`; it does not exist yet.~~ Struck Fri
Nov 13: `docs/design/bitecount.fig` and its exports
`docs/design/bitecount.png` and `docs/design/bitecount.svg` now
exist; root QAs them. It is an editable design, not an implemented
gate frontend. `docs/design/simulation.fig` (the SYNTHETIC UIUC
simulation in `web/sim/`) is being built.

~~The user mentioned an open design tool, "open pencil", likely
Pencil or Penpot. That interpretation is UNCONFIRMED.~~ Struck
Fri Nov 13: the tool is OpenPencil, verified by its installed CLI.

The text below stays the source of truth for the screen contract
(Listen, Map, Decide, Dispatch). The `.fig` is a rendering of it;
if they disagree, fix the drawing or update this file in the same
PR. No other app or UI framework is introduced. Every number in
these sketches is a DEMO placeholder, never a measurement.

## BiteCount app: Listen tab

Job: hear the pests and turn listening sessions into targets.
The phone sits next to a grain jar (or in the field) and counts
feeding impulses live. Activity only: no species claim from a
crunch.

```
+------------------------------------------+
| BiteCount            [REC 00:42]  [mic on]|
+------------------------------------------+
|  JAR A: INFESTED                         |
|  Impulses/min:  34      [live waveform]  |
|  Count so far:  24      [sparkline]      |
|                                          |
|  JAR B: CONTROL                          |
|  Impulses/min:  0                        |
|  Count so far:  0                        |
+------------------------------------------+
|  [Start session]  [Stop]  [Tag location] |
+------------------------------------------+
| Listen | Map | Decide                    |
+------------------------------------------+
```

Elements: live impulse rate per jar, running count, session
timer, mic status, start/stop, tag-location button (pins the
session to the map). The control jar reading zero next to the
infested jar counting is the demo moment. Wide Spectrum audio,
never Voice Isolation. Phones on airplane mode during the demo.

## BiteCount app: Map tab

Job: show every listening session pinned on the 3D map of the
real field, colored by activity level, with a ground ring for
the position error radius (5.0 m, phone GPS). The pin is a
circle, not a point, and the robot treats the circle.

```
+------------------------------------------+
| Map                          [REAL DATA] |
+------------------------------------------+
|                                          |
|   (3D field view, orbit on)              |
|                                          |
|     (o) red pin, ring 5 m   worst pin    |
|   (o) amber pin, ring 5 m                |
|  (o) green pin, ring 5 m                 |
|                                          |
|  Tap a pin for its detail panel.         |
+------------------------------------------+
| Listen | Map | Decide                    |
+------------------------------------------+
```

Tapping a pin opens the detail panel (see 3D map view below):
feeding rate with interval, impulse count, session length,
photo, pairing gap, error radius 5.0 m. The badge reads REAL
DATA for fresh ingest or DEMO DATA for the demo file, honestly
labeled either way. Auto rotate on during the demo orbit.

## BiteCount app: Decide tab

Job: show the gate decision per target: TREAT, HOLD, or STOP,
with the numbers behind each decision. This is the tab the
presenter reads out loud at each target.

Scope: the web app Decide tab is an activity and mission
recommendation only. It never authorizes treatment. Only the
localization gate in `python/pocketnav` (TREAT/HOLD/STOP on the 95
percent error vs the 5.0 m DESIGN tolerance) may authorize a
TREAT; this tab displays that gate's output.

~~Earlier sketch: T11 showed [TREAT] while the detail line read
"Quarantined: GPS".~~ Struck Fri Nov 13: that contradicted the
no-TREAT-while-GPS-quarantined rule. The sketch below shows the
quarantined state.

```
+------------------------------------------+
| Decide          Tolerance: 5.0 m         |
| GPS QUARANTINED: no TREAT                |
+------------------------------------------+
| Target T11  95% err 4.50 m  [HOLD]       |
|   GPS quarantined                        |
| Target T12  95% err 6.23 m  [HOLD]       |
|   GPS quarantined, over tolerance        |
| Target T13  95% err 21.4 m  [STOP]       |
|   GPS quarantined, fell back             |
|                                          |
| Selected: T11                            |
|  err95 4.50 m, tolerance 5.0 m           |
|  Reason: GPS quarantined, TREAT refused  |
|  even under tolerance; 10 s wait,        |
|  retry 1 of 2                            |
|  Quarantined: GPS (denial, 2.1 s ago)    |
+------------------------------------------+
| Listen | Map | Decide                    |
+------------------------------------------+
```

With no source quarantined, the same rows can read T11 [TREAT]
when the gate says so.

Elements: target list with err95 and decision badge, tolerance
shown at the top (the team can tighten or loosen it on stage
and show how the decision changes), selected-target detail with
reason, HOLD retry count, and quarantined sources. The numbers
shown are the gate's own numbers; the true error never appears
here (it exists only in the eval, never live).

GPS-quarantine state: while GPS is quarantined, no target may show
TREAT, however small its err95. The badge shows HOLD with the
reason "GPS quarantined" and the retry count, and turns STOP (fell
back) when retries run out. The quarantine line stays visible on
every affected row and in the selected-target detail, so the
presenter never reads a TREAT that the gate would refuse.

## Dispatch: Queue tab

Job: the mission queue. Tasks in pressure order, highest first.
Monitor zones get no task at all: the honest output for a
yellow pin is to keep listening, not to send a robot.

```
+------------------------------------------+
| Dispatch: Queue        [3 tasks]         |
+------------------------------------------+
| 1. Worst pin (red)    pressure HIGH      |
|    TREAT circle 5 m   [Dispatch]         |
| 2. Amber pin          pressure MED       |
|    TREAT circle 5 m   [Dispatch]         |
| 3. Amber pin          pressure MED       |
|    TREAT circle 5 m   [Dispatch]         |
|                                          |
| Monitor zones (2): no task. Keep         |
| listening, do not send a robot.          |
+------------------------------------------+
| Queue | Activity | Ledger                |
+------------------------------------------+
```

Elements: ordered task list with pressure, dispatch button per
task, monitor-zone line stating plainly that no task was
created. Dispatching a task sends the robot to that target
circle.

## Dispatch: Activity tab

Job: the live run view. Robot position moving, fused pose
uncertainty, sonar range, and health events as they arrive.

```
+------------------------------------------+
| Dispatch: Activity    Task 1: worst pin  |
+------------------------------------------+
|  Robot: moving, 1.2 m/s                  |
|  Pose uncertainty (95%): 1.3 m           |
|  Sonar range: 2.4 m (front)              |
|                                          |
|  Health events:                          |
|  12:03:11 GPS quarantined (denial)       |
|  12:03:14 GPS reintegrated               |
|  12:03:20 VIO healthy, LiDAR healthy     |
+------------------------------------------+
| Queue | Activity | Ledger                |
+------------------------------------------+
```

Elements: live pose and uncertainty, sonar range from the Mega
node (if in), and a scrolling health-event log with timestamps.
There is no separate laptop health dashboard: this tab plus the
receiver console plus the brain phone screen are the display.

## Dispatch: Ledger tab (the output)

Job: the treatment ledger. Every decision with a timestamp, a
position, an uncertainty, and a tolerance: TREAT, HOLD, or
STOP, per target, auditable. The ledger is the output of the
entry.

```
+------------------------------------------+
| Dispatch: Ledger     [auditable]         |
+------------------------------------------+
| 12:04:02 T11 TREAT  err95 1.1 m tol 5.0 m|
|          pos 40.11038, -88.23545         |
| 12:05:31 T12 HOLD   err95 6.2 m tol 5.0 m|
|          pos 40.11051, -88.23510         |
| 12:07:44 T13 STOP   err95 21.4 m         |
|          pos 40.11090, -88.23480         |
|          reason: lost, fell back         |
+------------------------------------------+
| Queue | Activity | Ledger                |
+------------------------------------------+
```

Elements: one row per decision, newest first, with time,
target, decision, err95, tolerance, position, and reason for
HOLD and STOP. The positions are DEMO placeholders near the old
arbitrary map frame (`40.11038,-88.235456`), which is not the
venue. Exportable as JSONL (the gate decision log is
the ledger).

## Simulation (web/sim)

The UIUC simulation was requested by the user on Fri Nov 13. Its
design is `docs/design/simulation.fig` (being built); that file,
reviewed in the PR, is its wireframe. Contract: every view carries
a visible SYNTHETIC label, no simulated number appears next to or
inside a measured score, and quarantined-GPS rows never show TREAT.
The sim uses the verified OSM address centroid
(`40.0889119,-88.2393319`, Nominatim way 138383881) for geography.

## The Orders tab is CUT

There is no Orders tab, no order cards, and no savings tab.
One-tap ordering was cut in the redirect: the ledger is the
output, not order cards. The savings tab is also cut because
with zero treat tasks it reports 100 percent saved, which is
an artifact, not a result. Note: the dispatch code was ported
as-is and still serves the Orders and Savings endpoints and UI,
because the queue and the ledger share the server, but the demo
never shows them. Do not build new ordering UI, do not show the
Savings tab, and do not wire order cards into any demo flow.
If a stakeholder asks where ordering went, the answer is the
ledger: the farmer audits decisions there, and ordering is a
follow-up product, not this entry.

## 3D map view (pins, error rings, detail panel)

Job: the full-screen map used on the laptop during the demo.
Same data as the app Map tab, bigger, with the detail panel
docked on the side.

```
+------------------------------------------+------------------+
| 3D MAP (orbit on)           [REAL DATA]  | DETAIL PANEL     |
|                                          |                  |
|    (o) red pin, ring 5 m   <- worst pin  | Worst pin        |
|  (o) amber pin, ring 5 m                 | Feeding rate:    |
| (o) green pin, ring 5 m                  |  34/min (28-41)  |
|    [robot marker, moving]                | Impulses: 24     |
|    [error ring around robot, 95%]        | Session: 42 s    |
|                                          | Photo: [thumb]   |
|  Pins colored by activity level.         | Pairing gap: 3 s |
|  Rings are the 5 m GPS error radius.     | Error radius:    |
|                                          |  5.0 m           |
+------------------------------------------+------------------+
```

Elements: 3D field view with orbit, pins colored by activity
(red worst, amber medium, green low), a ground ring on every
pin for the 5.0 m error radius, a robot marker with its own
95 percent error ring while it drives, and a docked detail
panel for the selected pin: feeding rate with interval,
impulse count, session length, photo thumbnail, pairing gap,
and error radius. The REAL DATA / DEMO DATA badge is always
visible. Tapping a pin (or clicking it on the laptop) opens
its detail panel; tapping empty ground closes it.

## PocketNav iOS: Audio bench sheet (experimental)

Job: an optional local collection bench on the phone. It records
raw built-in microphone audio to files the operator shares by
hand. It does no training, no inference, no correlation, no range
or direction display, no fusion input, and no treatment
authorization. Existing PocketNav and UWB behavior is unchanged.

Entry point: one new button near the bottom of the existing
ContentView, labeled `Audio bench (experimental)`. It opens a
separate system sheet. Opening or closing the sheet touches
neither the microphone nor the speaker. Closing the sheet stops
only the bench's own engine, tap, and audio session use; the UWB
receiver, token relay, and localization controller keep running.

```
+--------------------------------------------+
| Audio bench (experimental)        [Done]   |
|--------------------------------------------|
| Range UNMEASURED                           |
| Raw collection only. No range, no training,|
| no fusion, no treatment decision.          |
|                                            |
| Use LOW device volume. The high frequency  |
| probe may be audible.                      |
|                                            |
| [ Record ambient ]   (bounded, about 10 s) |
| [ Capture chirp  ]   (bounded, about 2 s)  |
| [ Stop ]             (always while active) |
|                                            |
| Status: Idle | Requesting mic | Recording  |
|         ambient | Recording chirp | Saving |
|         | Saved | Saved, INVALID | Error   |
| Route:  in MicrophoneBuiltIn / out Speaker |
| Rate:   48000 Hz, 1 ch (actual, read back) |
| Samples: n, duration s (COMPUTED)          |
| Integrity: valid | INVALID (reason)        |
| Label: unknown (unverified)                |
|                                            |
| [ Share WAV + JSON ]  (only after a save)  |
+--------------------------------------------+
```

Elements: system SwiftUI buttons with text labels and at least
44 pt touch targets; Stop is enabled only while a capture is
active; the share action is the system share sheet and appears
only when a non-empty capture has been written and closed. A
partial capture with samples is still shareable but its status
and JSON say INVALID integrity. An empty capture is never
offered for sharing. Every capture starts only on an explicit
tap. The probe amplitude, durations, and band are DESIGN values.
Physical behavior on a phone is UNTESTED.

Audio bench save and interruption behavior: start controls stay disabled
while a permission request, capture, or unsaved capture is pending. Stop
also cancels a pending permission request. Interrupted or manually stopped
captures retain their partial raw samples with INVALID integrity. If a
save fails, `Retry save` keeps the bounded samples in memory until the
operator retries; dismissing shows a confirmation before discarding unsaved
samples. Successful captures remain in the app's Documents/AudioBench
folder under unique capture identifiers. Prior captures are never replaced.
Only built-in microphone and speaker routes are accepted. Route or sample
rate changes stop and invalidate the capture; reported hardware latencies
are metadata only. No calibration is asserted or carried across captures.
DESIGN defaults: ambient duration 10 s, chirp capture 2 s, one 5 ms
cosine/Hann probe at 18 to 22 kHz, amplitude 0.05 full scale, preferred
48 kHz with actual-rate validation against the Python 0.95 Nyquist limit.
The label stays unknown and the exported data label stays UNVALIDATED
until a separate operator review verifies provenance.
