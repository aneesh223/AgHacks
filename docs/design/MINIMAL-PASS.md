# OpenRover minimal pass: the cut list

Status: DESIGN. The owner asked for a clean, minimal app: remove every word and element that is not
really needed, keep the layout (four tabs, cards, hero numbers, the OpenCane design system). This
file is the contract for the pass. Two engineers implement it in parallel:

| Owner | Files |
|---|---|
| Design lead (engineer 1) | `UI/RunPage.swift`, `UI/SensePage.swift`, `ContentView.swift`, `UI/Components/*`, `UI/Theme.swift`, the design spec, this file |
| Engineer 2 | `UI/Listen*.swift`, `UI/Tools*.swift`, `LocalAssistant.swift` (view part), `Pairing/*.swift` |

The user is one operator pushing a cart outdoors, glancing down at the phone. Every rule below
serves that glance.

## 1. Rules

1. **One job per screen, one thing to look at first.**
   Run: am I recording, and how good is my position. Sense: what is in front of the cart.
   Listen: record, and what it heard. Tools: setup you touch once.
2. **Nothing restates what is already on screen.** No sentence repeats a title, label, icon,
   pill or number. A card caption survives only if, without it, the operator would make a
   specific mistake. An untitled card is fine when its content names itself.
3. **Engineering labels live once, in Tools > About.** DESIGN, COMPUTED, ASSUMED as a tag,
   heuristic, thresholds, sigma, calibration and data-provenance notes leave the main surface.
   These honesty marks stay on the main surface, because removing them would mislead:
   - the SIMULATED outline tag wherever simulated data or a synthetic sample is shown;
   - the two-word line "Advisory only" on the Sense card, because a lane readout can be mistaken
     for a safety system;
   - the `EXPERIMENTAL` pill on a confident Listen result (added after review), because a ranked
     class list can be mistaken for a diagnosis;
   - and nothing, anywhere, may claim validation, accuracy or a safety function. Where a cut
     would make a number read as a claim (a raw score as a probability), the number is cut, not
     the caveat moved.
4. **Status is a pill of at most two words** (a number and its unit count as one word:
   `GPS ±5 m`). A pill that only confirms the normal state is dropped when the screen already
   shows that state another way. Explanations appear only in problem states, and say what to do
   in five words or fewer.
5. **No duplicates.** One control or readout per fact per screen; a fact that has a home on
   another tab is linked by a pill, not repeated in a card.
6. **Tools collapses.** Diagnostics, rehearsal faults, phone capability detail and About sit
   behind disclosure rows, closed by default. The Laptop card and the assistant entry stay open.
7. **Button subtitles only when they change what the operator does** (time to stay quiet; a
   chirp that makes sound). Two words at most.
8. **Fewer numbers, larger.** Units small. No decimal that carries no decision. Raw engineering
   numbers (VIO score, confident depth percent, map size) move to Tools > Diagnostics or a
   collapsed Details row.
9. **Every action survives; these identifiers survive unchanged:** `startCapture`,
   `stopCapture`, `scanLaptopCode`, `usePairedLaptop`, `laptopAddress`, `laptopPort`,
   `retrySave`, `discardRecording`, `confirmDiscardRecording`. A button that goes away is
   replaced by an existing path to the same action, listed in section 4.
10. **Accessibility does not regress.** A cut word moves into the VoiceOver label, value or
    hint when it carried meaning (the sigma qualifier, the lane name, raw scores, reason codes).
    Every screen still works at AX5, light, dark and Increase Contrast.
11. **Presentation only.** No controller, logic, depth, haptics or audio change. Showing or
    hiding a view based on existing published state is presentation.
12. **SIMULATED has one position.** On an untitled card it is the first element, top left, above
    the content (Sense, Listen results, unsaved audio). On a titled card or disclosure row it sits
    in the title's trailing pill slot, like LOCKED (assistant Observation, Rehearsal faults).
13. **Polish what stays.** One left edge (the card's inner `lg` padding) for every caption,
    number, pill and row; `xl` between cards; `md` inside a card; pills share one baseline;
    no orphan word on its own line; no card whose whole content is one short line.

## 2. How words were counted (COMPUTED)

A word is a whitespace-separated token of visible text, so `--`, `1.1` and `m` each count. The
tab bar captions (always the same four) are excluded; the navigation title and the capture bar
are included. Each screen is counted scrolled top to bottom in a representative state: a
LiDAR phone with haptics, GPS accuracy 5 m, no laptop set, camera height untouched, capture
running 4 s with 6 records, Listen fixtures from `--simulated-audio`. A script tallied the
before and after word lists built from the elements in section 3.

| Screen and state | Before | After | Cut |
|---|---|---|---|
| Run idle | 36 | 12 | 67% |
| Run recording | 58 | 18 | 69% |
| Sense live (SIMULATED fixture) | 125 | 37 | 70% |
| Sense warming up | 127 | 39 | 69% |
| Sense off | 118 | 20 | 83% |
| Sense no LiDAR (Anchor) | 39 | 9 | 77% |
| Sense stale | 127 | 36 | 72% |
| Sense interrupted | 125 | 38 | 70% |
| Sense timed out | 136 | 39 | 71% |
| Listen idle | 27 | 9 | 67% |
| Listen recording | 10 | 7 | 30% |
| Listen analyzing | 6 | 2 | 67% |
| Listen confident (SIMULATED) | 48 | 17 | 65% |
| Listen abstained (SIMULATED) | 60 | 18 | 70% |
| Listen unsaved | 31 | 8 | 74% |
| Tools, whole page, nothing expanded | 208 | 21 | 90% |
| Local assistant (pushed) | 46 | 8 | 83% |
| Pairing confirmation | 24 | 14 | 42% |
| Pairing invalid link | 10 | 5 | 50% |
| Scanner sheet | 11 | 3 | 73% |
| Scanner sheet, scanner unavailable | 26 | 14 | 46% |

Totals per screen (sum of its states, COMPUTED):

| Screen | Before | After | Cut |
|---|---|---|---|
| Run | 94 | 30 | 68% |
| Sense | 797 | 218 | 73% |
| Listen | 182 | 61 | 66% |
| Tools | 208 | 21 | 90% |
| Assistant | 46 | 8 | 83% |
| Pairing sheets | 71 | 36 | 49% |

## 3. Per screen

Verdicts: **keep**, **cut**, **shorten** (exact new words given), **merge**, **move**,
**collapse** (behind a closed disclosure), **hide** (shown only in the state named).

### 3.1 Chrome (all tabs)

| Element | Verdict | Notes |
|---|---|---|
| Nav titles OpenRover, Sense, Listen, Tools | keep | Brand on Run, place name elsewhere |
| Tab bar, captions Run, Sense, Listen, Tools | keep | |
| Capture bar idle `Start capture` | keep | `startCapture` |
| Capture bar RECORDING pill | keep | |
| Capture bar elapsed `00:04` | keep | |
| Capture bar `6 records` | cut | VoiceOver label keeps "6 records"; the count stays visible in Tools > Log |
| Capture bar `Stop capture` | keep | `stopCapture` |

### 3.2 Run, idle

Order: pill row, then Role card. The Laptop card goes.

| Element | Verdict | New words / notes |
|---|---|---|
| Pill `LiDAR ready` / `No LiDAR` | cut | Duplicate: the `Suggested` tile follows the same LiDAR check (cut during implementation: three pills wrapped and orphaned `LOCAL LOG`) |
| Pill `GPS ±N m` / `GPS searching` / `GPS off` | keep, move to top | First row of the page | |
| Pill `Local log` / `Laptop set` | keep, becomes a button | Tapping opens Tools. Leading `laptopcomputer` symbol as the affordance. VoiceOver: label unchanged, trait button, hint "Opens Tools to set the laptop" |
| Card title `This phone` | shorten | `Role` |
| Tile `Brain`, subtitle `On the cart` | cut subtitle | Hint keeps "Sets this phone as the cart phone". Cart symbol stays on the tile even when selected (selection is the accent fill plus `isSelected`) |
| Tile `Anchor`, subtitle `Fixed point` | cut subtitle | Hint keeps "Sets this phone as the fixed phone" |
| Subtitle `, suggested` | shorten | The suggested tile alone shows `Suggested`; prevents choosing the wrong role on the LiDAR phone |
| Laptop card (title, caption "Optional. Without it the log stays on this phone.", Address row, `Edit in Tools`) | cut | Duplicate of Tools. The laptop pill links there |

### 3.3 Run, recording

Order: pill row, hero card (number, badge, three source tiles), nothing else.

| Element | Verdict | New words / notes |
|---|---|---|
| Role card while locked (title, LOCKED, two tiles) | merge into pill | One neutral pill in the pill row: `Brain` or `Anchor` with `lock.fill`. VoiceOver "Role Brain, locked during capture" |
| Pill `Laptop connected` / `Laptop connecting` / `Laptop off` | keep, button | Same tap-to-Tools as idle. With no host set it reads `Local log`, the same word as idle |
| Pill `Log saving` | cut | Always true while recording; the capture bar already says RECORDING |
| Pill `UWB idle`, `No UWB` | hide | UWB pill shows only when it means something: `UWB ranging`, `UWB waiting`, `UWB paused`, `UWB no relay` |
| Hero caption `Position` | shorten | `Uncertainty` (says what the number is without a qualifier) |
| Hero number `0.12` | shorten | One decimal always: `0.1`; below 0.1 m it reads `<0.1` so it never shows 0.0 |
| Hero qualifier `1 sigma, COMPUTED heuristic` | cut, move | To About. VoiceOver value keeps "one sigma, heuristic" |
| Hero qualifier `Waiting for sensor data` (no data) | shorten | `Waiting for sensors` |
| Badge caption `Guidance` | cut | VoiceOver keeps "Source guidance: go" |
| Badge word GO / SLOW / STOP | keep | |
| Sources card title `Sources` | merge | Tiles move into the hero card, under the number |
| Tile numbers `±5.0 m`, `0.95`, `41%` | cut | Raw values live in Tools > Diagnostics. Tiles become name over word |
| Tile word `OK` | keep | |
| Tile word `DEGRADED` | shorten | `WEAK` |
| Tile word `QUARANTINED` | shorten | `UNUSED` |
| Tile word `NO DATA` | keep | |
| Line `Not used: VIO` | cut | The tile now says UNUSED |
| This run card (Path length, Tracking, Checkpoints, GPS) | cut, move | Path length and Checkpoints to Tools > Diagnostics (Checkpoints already there; engineer 2 adds Path length). GPS is the tile. Tracking appears only as a problem line, below |
| Problem line, tracking not normal | new, hide | One line in the hero card: `Moving too fast. Slow down.` / `Low texture. Aim at detail.` / `Starting. Hold steady.` / `Relocalizing. Hold steady.` / other: `Tracking limited.` |

### 3.4 Sense, LiDAR phone (all readiness states)

One main card replaces the hero card and the Obstacles card:

```
Nearest                         [pill if not ready] [SIMULATED]
1.1 m
Slow down.                      (only when there is something to do)
[ Left 2.4 m FAR ][ Center 1.1 m NEAR ][ Right -- NO DATA ]
Advisory only
```

Then an untitled camera card (live device only), then one `Setup` card.

| Element | Verdict | New words / notes |
|---|---|---|
| Hero caption `Nearest` | keep | Accessory row of the main card holds the pills |
| Hero number and unit | keep | A lane held by `NearHold` (blind after a reading under 0.6 m, DESIGN) shows `<0.6 m`, never its 0.1 m sentinel; VoiceOver "closer than 0.6 meters, too close to measure". Formatting is `LaneReading.displayNumber` / `displayDistance` / `spokenDistance` in RoverLogic |
| Hero qualifier `center lane` | cut | The coloured tile shows the lane; VoiceOver value keeps "center lane" |
| Hero `None`, qualifier `no obstacle seen in the lanes` | shorten | `None` only |
| Hero qualifiers `waiting for depth`, `not capturing`, `depth did not start`, `turning too fast`, `tracking limited`, `no lane reading` | cut | The pill and problem line carry it; VoiceOver keeps the reason |
| SIMULATED tag on hero card and again on grid | merge | One tag, in the main card's accessory row |
| Advisory clear `No obstacle seen in the lanes.` | cut | Hero says `None` |
| Advisory FAR `Obstacle 2.4 m, center.` | cut | Number and tile say it |
| Advisory NEAR `Slow down. Obstacle 1.1 m, left.` | shorten | `Slow down.` |
| Advisory STOP `Stop the cart. Obstacle 0.6 m, center.` | shorten | `Stop the cart.` |
| Advisory blocked `... Path blocked, 0.6 m ahead.` | shorten | `Path blocked. Stop the cart.` / `Path blocked. Slow down.` |
| Advisory `No depth in the right lane.` | cut | The tile says NO DATA |
| Advisory `Turning too fast for depth. Hold steady.` | shorten | `Turn slower.` |
| Advisory `Tracking is limited. Lanes resume when it settles.` | shorten | `Tracking limited. Hold steady.` |
| Advisory `Waiting for a depth frame.` | cut | `--` says it |
| Disclaimer `Operator advisory only. Not a validated safety function.` | shorten | `Advisory only` (rule 3 exception). VoiceOver reads the full RoverLogic disclaimer |
| Card title `Obstacles` | cut | The tiles name their lanes |
| Readiness pill `Ready` | hide | Numbers on the tiles say ready. Problem pills stay: `Warming up`, `Stale`, `Interrupted`, `No depth`, `Depth off` |
| Lane tiles (word, number, level) | keep | Hidden only in `off`, where all three would read NO DATA |
| Grid qualifier `DESIGN thresholds for a cart. Looks 25 to 200 cm above the ground.` | cut, move | To About |
| Camera card title `Camera` | cut | Untitled card; VoiceOver label "Camera preview" stays |
| Haptics card title, caption `Taps confirm what the lanes show. Not a safety system.` | cut, move | Caption meaning to About and to the toggle hint |
| Haptics pill `Haptics ready` / `Haptics off` | cut | The switch shows it |
| Haptics pill `No haptics` / `Haptics fault` | keep | Problem states, beside the toggle |
| Haptics pill `Paused, recording` | shorten | `Paused`, with line `Paused while Listen records.` |
| Toggle `Obstacle haptics` | keep, move | First row of the `Setup` card |
| Toggle subtitle `Tap on NEAR and STOP in the center lane` | cut | Into the hint: "Taps on NEAR and STOP in the center lane. Not a safety system." |
| `Try a cue` label and `Near` / `Stop` / `Clear` | collapse | Inside Setup > Details, unlabeled row of three |
| `Tests are off while a live obstacle cue plays.` | keep | Problem state, inside Details |
| Haptics error line | keep | Problem state, under the toggle |
| Depth card title, caption `Confident depth is COMPUTED ...` | cut | Caption to About |
| Rows Confident depth, Depth map, Scene depth | collapse | Setup > Details |
| Stepper `Camera height`, value `95 cm ASSUMED` | keep, shorten | Value `95 cm`. Row stays visible: a wrong height makes the ground read as an obstacle |
| `Default, not measured. Set the measured height ...` | shorten, hide | Default only: `Assumed. Measure and set.` After an operator entry: nothing |
| `Operator entry. Set the measured height ...` | cut | VoiceOver value keeps "operator entry" |
| Card `Setup` (new title for the merged card) | new | Toggle, camera height, `Details` disclosure |

Readiness rows (pill / line / hero), replacing spec 4.4's table:

| State | Pill | Problem line | Tiles |
|---|---|---|---|
| off | `Depth off` | none; button `Go to Run` (kept) | hidden |
| warmingUp | `Warming up` | `Move the cart slowly.` | NO DATA |
| ready | none | per advisory above | live |
| stale | `Stale` | `Hold steady.` | NO DATA |
| interrupted | `Interrupted` | `Resumes on its own.` | NO DATA |
| timedOut | `No depth` | `Move the cart slowly.` | NO DATA |

`Advisory only` shows in every state except `off` (no readout to qualify).

### 3.5 Sense, no LiDAR

| Element | Verdict | New words / notes |
|---|---|---|
| Card title `No LiDAR on this phone` | shorten | `No LiDAR` |
| Notice `This iPhone has no LiDAR, so it does not see obstacles. That is expected for the Anchor.` | shorten | `Expected on the Anchor.` (role Anchor) |
| Card `What this phone does` | merge | Its UWB row joins the No LiDAR card |
| Row `UWB` value | keep | |
| Row `Role` | cut | Run shows the role |
| Button `Open Listen` | cut | The tab bar is one tap away |
| Qualifier `UWB needs the laptop token relay.` | shorten, hide | Only when UWB reads No relay: `Start the relay on the laptop.` |
| Notice `Brain is usually the LiDAR phone. Check the role on Run.` | shorten | Role Brain: replaces the notice text with `Choose Anchor on Run.` |

### 3.6 Listen (engineer 2)

| Screen / element | Verdict | New words / notes |
|---|---|---|
| Record card title `Record` | cut | Untitled card holding the two buttons |
| Caption `Use low volume. Built-in microphone and speaker only.` | cut | About gets "Built-in microphone and speaker only" |
| `Record ambient`, subtitle `10 s` | keep | The 10 s tells the operator how long to stay quiet |
| `Capture chirp`, subtitle `2 s probe, may be audible` | shorten | Subtitle `Plays sound` |
| Status line under the buttons (`bench.status` when not Idle) | hide | Only for problem text (needs save, failures) |
| Last result card when empty, `No capture yet.` | cut | No card until there is a result |
| Card title `Last result` | cut | Result card is untitled; its first line names the result |
| Recording: pill `Listening` / `Chirping` | cut | Hero caption carries it |
| Recording: hero caption `Recording` | shorten | `Listening` / `Chirping` |
| Recording: number `4`, unit `s`, qualifier `of 10 s` | shorten | Number `4`, unit `/10 s` |
| `Stop recording` | keep | |
| Analyzing: pill `Analyzing`, line `Running the on-device model.` | shorten | One line `Analyzing` in `instruction` beside a `ProgressView`; no pill |
| Confident: pill `Experimental` | keep | Decided after review: it is the honesty marker for classifier results (rule 3 exception), spoken "Experimental. Calibrated on public recordings, not field validated, not a pest diagnosis" (the classifier percents are calibrated; only the old binary raw score is not a probability) |
| Confident: rank numbers `1 2 3` | cut | Order is the rank. `ORClassRow` change, engineer 1 does it |
| Confident: scores `0.82` etc. | cut | Meters stay; the printed raw score read as a probability. VoiceOver keeps "raw score 0.82". `ORClassRow` change, engineer 1 |
| Confident: qualifier `Raw scores, not calibrated. Public data, not field validated.` | cut, move | To About |
| Abstained: pill `No call` and line `The model did not make a call.` | merge | One `instruction` line: `No call` |
| Abstained: reason words | shorten | `Chirps are not classified.` / `Model did not load.` / `Classifier not installed.` / `Model not in this build.` / `Capture not clean. Try again.` / `Not confident enough.` |
| Abstained: raw code `model_not_bundled` | cut | Into the VoiceOver value of the reason line |
| Abstained: row `Insect activity 0.37 raw, not a call` | cut | VoiceOver of the No call line keeps "raw insect score 0.37" |
| Abstained: `Experimental. Not a pest diagnosis or treatment decision.` | cut, move | To About |
| `Explain with assistant` | keep | |
| `Stop capture to load the assistant.` | shorten | `Stop capture first.` |
| `Share audio` | keep | |
| Unsaved: `Retry save`, `Discard recording` | keep | `retrySave`, `discardRecording`. Put in one untitled card under the line `Audio not saved.`, with `bench.status` as the qualifier if it carries an error |
| Unsaved: record buttons (disabled) | hide | Back once saved or discarded |
| Unsaved: SIMULATED tag when `simulatedUnsaved` | keep | |
| Dialog title `Discard unsaved audio samples?` | shorten | `Discard this audio?` |
| Dialog button `Discard unsaved samples` | shorten | `Discard` (`confirmDiscardRecording` kept) |

### 3.7 Tools (engineer 2)

Order: Laptop card, `Open assistant`, Log card (only with a log), one untitled card of four
closed disclosure rows: This phone, Diagnostics, Rehearsal faults, About.

| Card / element | Verdict | New words / notes |
|---|---|---|
| Laptop title | keep | |
| Laptop caption `Optional. Start receiver.py on the laptop first.` | shorten | `Start receiver.py first.` |
| `Scan laptop code` | keep | `scanLaptopCode` |
| `The laptop shows the code when receiver.py starts.` | cut | Repeats the caption |
| Connection pill `Laptop connected` / `Connecting` / `Off` | shorten, move | Card accessory: `Connected` / `Connecting` / `Off` (the card is titled Laptop) |
| `LOCKED` pill while recording | keep | Accessory, beside the connection pill |
| Fields Address, Port (labels, placeholders) | keep | `laptopAddress`, `laptopPort`; VoiceOver labels unchanged |
| `Messages sent` row | move | To Diagnostics |
| `stream.lastError` line | keep | Problem state |
| Local assistant card (title, caption `Explains observations on this phone. Text only.`) | cut | Replaced by a bare `Open assistant` button on the page, no card |
| `Open assistant` | keep | |
| `Stop capture to load the assistant.` | shorten | `Stop capture first.` |
| Capture log card, empty `No capture yet.` | hide | Card appears only when a log exists |
| Capture log title | shorten | `Log` |
| Rows File, Records; `Share log` | keep | |
| This phone card | collapse | Disclosure row `This phone` |
| Capability rows LiDAR depth, Scene mesh, UWB, Haptics | keep, inside | |
| `Suggested role` row | keep, inside | |
| roleReason sentence and `Suggestion only. The operator chooses the role.` | cut | The Run tile says Suggested; the operator taps the role |
| `DESIGN pairing: iPhone 16 Pro as Brain, iPhone 17 as Anchor.` | move | To About |
| Diagnostics card and `Run diagnostics` button | collapse | Disclosure row `Diagnostics` replaces the button (title change, section 4). Add rows Path length and Messages sent |
| Diagnostics UWB pill and `UWB needs the laptop token relay.` | keep, inside | Shorten the line to `Needs the laptop token relay.` |
| Rehearsal faults card | collapse | Disclosure row `Rehearsal faults`; the row shows the SIMULATED tag whenever any fault is on, so a forced failure is never hidden behind a closed row |
| Faults caption | shorten, inside | `Rehearsal only. On stage, use the physical kills.` |
| `Fail GPS`, `Fail VIO`, `Fail LiDAR` | keep, inside | |
| About these estimates | collapse, shorten title | Disclosure row `About`. Content: the four paragraphs plus every label this pass removed (section 5) |

### 3.8 Local assistant, pushed (engineer 2)

| Element | Verdict | New words / notes |
|---|---|---|
| Nav title `Local assistant` | keep | "Local" says no network; a test also keys on it |
| Observation card title | keep | |
| Observation editor | replace | Read-only text, selectable for copying, identifier `assistantObservation` (red-team decision: free text never reaches the model). From Tools: the SYNTHETIC sample with the SIMULATED tag. From Listen: what Listen passed. Empty: `No observation.` and Explain disabled |
| Caption `The SYNTHETIC sample is editable. Add only observations you can support.` | cut | Replaced by the SIMULATED tag in the card accessory while the text equals the demo sample (rule 3) |
| `Restore sample` | cut | Nothing to restore: the observation cannot be edited |
| Model card title `Model`, caption `Runs on this iPhone. No network inference.` | cut | Untitled card; caption to Model details |
| `Load model` | hide | Only while not loaded |
| `Explain`, `Stop`, `Unload` | hide | Only once loaded (Stop while busy) |
| `Stop capture to load the assistant.` | shorten | `Stop capture first.` |
| Status line | hide | Not while it reads the initial "Local model not loaded." |
| Response card when empty, `No generated response yet.` | hide | Card appears with the first output |
| Response caption `Generated. Check before relying on it.` | shorten | `Last sentence generated. Check it.` (only the next check is model text); not shown when the fixed next check is used |
| Withheld answer | new | Pill `FIXED NEXT CHECK` (neutral, `checkmark.shield`) leading the response card when `withheld` is true; VoiceOver "Model answer withheld. It broke a safety rule, so fixed text is shown instead." |
| Model details disclosure | keep | Gains the removed Model caption |

### 3.9 Pairing (engineer 2)

| Sheet / element | Verdict | New words / notes |
|---|---|---|
| Confirm: title `Laptop code` | keep | |
| Confirm: address `host, port N` | keep | The hero of the sheet |
| Confirm: `This phone will send its sensor stream to this laptop. Use only your team's code.` | shorten | `Use only your team's code.` (prevents sending data to a stranger) |
| Confirm: `Use this laptop` | keep | `usePairedLaptop` |
| Confirm, recording: `Stop capture to change the laptop.` | shorten | `Stop capture first.` |
| Confirm: `Cancel` | keep | |
| Invalid: title `Laptop code` and `That is not an OpenRover laptop code.` | merge | Title `Not an OpenRover code`, no body |
| Invalid: `Close` | keep | |
| Scanner: title `Laptop code` | keep | |
| Scanner: caption `Point the camera at the code receiver.py shows.` | cut | The live camera says it |
| Scanner, bad code: `That is not an OpenRover laptop code.` | shorten | `Not an OpenRover code.` |
| Scanner unavailable: `Scanning is not available here. The iPhone Camera app or typing the address also work.` | shorten | `No scanner here. Use the Camera app or type the address.` |
| Scanner: `Cancel` | keep | |

## 4. Titles and pills that change (for the test engineer)

Button titles (VoiceOver labels):

| Old | New | Path to the same action |
|---|---|---|
| `Edit in Tools` (Run) | removed | Tap the laptop pill on Run (button, label unchanged: `Local log` spoken "Local log only, no laptop set", or the laptop state) |
| `Open Listen` (Sense, no LiDAR) | removed | Listen tab |
| `Run diagnostics` (Tools) | `Diagnostics` (disclosure row) | Same reveal |
| `Discard unsaved samples` (dialog) | `Discard` | identifier `confirmDiscardRecording` unchanged |
| `Brain`, `Anchor` | unchanged | subtitles `On the cart` / `Fixed point` removed; `Suggested` on one |
| `Try a cue` | removed label | Near / Stop / Clear inside Sense > Setup > Details, VoiceOver labels unchanged |

Card titles: Run `This phone` > `Role`; Run `Laptop`, `Sources`, `This run` removed; Sense
`Obstacles`, `Camera`, `Haptics`, `Depth` removed, `Setup` added; Sense `No LiDAR on this phone`
> `No LiDAR`, `What this phone does` removed; Listen `Record`, `Last result` removed; Tools
`Local assistant` card removed, `Capture log` > `Log`, `About these estimates` > `About`,
`This phone`, `Diagnostics`, `Rehearsal faults` become disclosure rows; assistant `Model` and
`Response` titles removed (Response appears with output).

Pills and fixed words:

| Old | New |
|---|---|
| `LOCKED` on Run role card | `BRAIN` / `ANCHOR` pill with lock symbol |
| `LIDAR READY`, `NO LIDAR` on Run | removed |
| `LOG SAVING` | removed |
| `UWB IDLE`, `NO UWB` on Run | hidden |
| `READY` (Sense) | hidden when ready |
| `HAPTICS READY`, `HAPTICS OFF` | removed |
| `PAUSED, RECORDING` | `PAUSED` |
| `LAPTOP OFF` on Run with no host | `LOCAL LOG` |
| `LAPTOP CONNECTED`, `CONNECTING` on Tools | `CONNECTED`, `CONNECTING` |
| `LISTENING`, `CHIRPING`, `ANALYZING`, `NO CALL` pills (Listen) | removed (words move to hero caption or line); `EXPERIMENTAL` stays on a confident result |
| Source word `DEGRADED` | `WEAK` |
| Source word `QUARANTINED` | `UNUSED` |
| Badge caption `Guidance` | removed (VoiceOver unchanged) |
| Hero caption `Position` | `Uncertainty` |
| Capture bar `N records` | removed (VoiceOver unchanged) |

Identifiers added for tests (QA pass; nothing renamed): `roleBrain`, `roleAnchor`, `failGPS`,
`failVIO`, `failLiDAR`, `obstacleHaptics`, `cameraHeight` (the value element; the buttons keep the
labels Decrement and Increment), `rowThisPhone`, `rowDiagnostics`, `rowFaults`, `rowAbout`,
`laptopPill`, `openAssistant`, `explainWithAssistant`, `assistantObservation`.

## 5. What About must contain

Tools > About keeps the spec 5.3 paragraphs and gains, in plain sentences, every label removed
from the main surface: position uncertainty is a COMPUTED one-sigma heuristic, not a validated
error bound; GO, SLOW and STOP are source guidance and authorize nothing; obstacle lanes use
DESIGN thresholds for a cart and look 25 to 200 cm above the ground; confident depth is COMPUTED
from the LiDAR confidence map; the camera height default (95 cm) is ASSUMED until measured;
haptics acknowledge the lanes and are not a safety system; audio results are experimental, raw
scores are not probabilities or calibrated, trained on public data and not field validated, and
not a pest diagnosis or treatment decision; Listen uses only the built-in microphone and
speaker, at low volume; DESIGN pairing is iPhone 16 Pro as Brain and iPhone 17 as Anchor;
anything marked SIMULATED is not real sensor data.

## 6. Clarity pass (Sat Nov 14 evening)

Status: DESIGN. The owner asked that Run, Sense, Listen and Tools be easy to see and that one
quantity read the same way on every tab. The phone rides in portrait on a small rover and is read
from about 1 m (DESIGN, the shoot plan; not measured). Each row changes one earlier decision in
this file; where a row and an earlier section or `OPENROVER-DESIGN-SPEC.md` disagree, the row
wins. Sizes are DESIGN values at the default text size. Nothing here changes what a number means,
a threshold, or any honesty mark. Legibility outdoors is UNTESTED.

| Item | Earlier decision | Now |
|---|---|---|
| C1 | 3.3 shortened the Run hero caption to `Uncertainty`; 3.4 kept `Nearest` | The two big numbers are named in full: `Position uncertainty` on Run and `Nearest obstacle` on Sense (`QuantityName` in RoverLogic). The name shown is the name VoiceOver speaks. It is 20 pt semibold rounded (DESIGN) in primary text, on one line above the number. Number, unit, rounding and badge are unchanged. |
| C2 | 3.3 showed the UWB pill for `UWB ranging`, `UWB waiting`, `UWB paused` and `UWB no relay` | The Run pill row shows UWB only once a peer phone has answered: `UWB waiting` (for a first distance), `UWB ranging`, `UWB paused`, `UWB lost` (`UWBStatus.showsOnRun` in RoverLogic). With a laptop address set and no relay or no second phone, no amber UWB pill sits on Run for the whole capture, and the pill row stays on one line. Tools > Diagnostics and the Sense No LiDAR card still say `No relay` and what to do. Which states a real pair of phones passes through is UNTESTED. |
| C3 | 3.4 drew the line under the Sense number only when there was something to do, and shortened NEAR to `Slow down.` and STOP to `Stop the cart.` | The line has one fixed slot whenever the lanes are shown (an empty line keeps its row), so the lane tiles, `Advisory only` and the camera card do not move when the nearest lane crosses a threshold. Every line names its reason, then the action: `Obstacle near. Slow down.` and `Too close. Stop the cart.` (`SenseInstruction` in RoverLogic); the other seven lines are unchanged. Thresholds, publish rate, advisory logic, haptics and lane words are unchanged. The empty slot cannot be produced in the simulator: UNTESTED on screen. |
| C4 | No earlier row: the source tiles (Run) and the lane tiles (Sense) each set their own text sizes | One token per role on both tabs, in the three across tile form: the tile name (GPS, VIO, LiDAR, Left, Center, Right) is `CKFont.tileName`, 15 pt semibold (DESIGN, was 12 pt); the state word (OK, WEAK, UNUSED, NO DATA, CLEAR, FAR, NEAR, STOP) is `CKFont.tileWord`, 17 pt bold rounded (DESIGN, was 11 pt on Sense and already 17 pt on Run). Colours, the 28 pt (DESIGN) lane distance, the SIMULATED tag in a tile and the full width rows at accessibility text sizes are unchanged. |
| C5 | 3.6 set `No call` in the `instruction` size; the top class name was in the button size, the same as the button labels around it | The result is the largest text on Listen: the top class name, or `No call`, is `CKFont.tile`, 28 pt bold rounded (DESIGN), the size of GO, SLOW, STOP on Run and of the lane distance on Sense. Rows 2 and 3, the bars, the absence of any printed number, the SIMULATED, FILE and EXPERIMENTAL pills and every spoken label are unchanged. |
| C6 | No earlier row: the laptop note was added after this pass, at the bottom of the result card | The laptop note (`listenLaptopNote`: `Sending to laptop`, `Sent to laptop`, `Not sent: laptop not connected`) sits directly under the result and above `Explain with assistant`. With three class rows during a capture it sat behind the capture bar; now it is visible without scrolling. Same identifier, same three strings, same style; only the position changed. `Sending` and `Sent` on screen need a real receiver. |
| C7 | 3.6 and 3.7 shortened `Stop capture to load the assistant.` to `Stop capture first.` | Under a disabled `Explain with assistant` (Listen) and `Open assistant` (Tools) the note reads `Available after the capture stops.` (`AssistantWords` in RoverLogic), shown and spoken as one string. It says when and gives no order: on Listen the old line was the only imperative on the screen, just above the red `Stop capture`, and stopping before `Sent to laptop` loses the result for the laptop. The pairing sheet keeps `Stop capture first.`, where it is a true instruction beside a lock. |
| C8 | 3.6 kept `Stop recording`, a destructive (red) button, while a sound sample records | The page's own stop button reads `Stop listening`, or `Stop chirp` in chirp mode (`ListenWords` in RoverLogic, the words of the hero caption), on a neutral slab with a border, the style `Capture chirp` has. Symbol, hint and action are unchanged, and the two stop titles stay different. After this the word recording and a red button belong to the capture bar only. This card has not been seen rendered, before or after: starting a Listen recording needs a microphone. UNTESTED on screen. |
| C9 | 3.7 set the Laptop caption to `Start receiver.py first.` and the Tools pill to `Connected` / `Connecting` / `Off` from the link alone | The Tools pill reads the table the Run pill reads (`LaptopLinkStatus` in RoverLogic): `Local log` with no address, `Set` with an address and no capture, then `Connecting`, `Connected` or `Off` during a capture; Run shows the same with the word Laptop. Same spoken labels and colours on both tabs (connected green, connecting amber, the rest neutral). Right after pairing Tools reads SET where it read OFF. The caption is `Start receiver.py, then Start capture.` and shows only while no capture runs. CONNECTING and CONNECTED on Tools were not seen on screen in this pass. |
| C10 | 3.2 kept the idle pill as `GPS ±N m` / `GPS searching` / `GPS off` | The idle pill reads `GPS idle`, or `GPS off` when location permission is denied: neutral, no number, no colour. Location updates run only during a capture, so `GPS searching` on the first screen never resolved, and after a capture the pill showed the last fix with no age, in whole metres, against a 5 m limit (DESIGN) the recording tile does not use. The live accuracy is the GPS tile while recording, whose spoken value keeps one decimal. `GPS off` was not captured: UNTESTED on screen. |
