# OpenRover design spec (iPhone)

Status: DESIGN. This is the build document for the OpenRover phone UI. Three SwiftUI engineers and
one OpenPencil designer build from it in parallel. It supersedes the visual and layout parts of
`OPENROVER-UX.md`; the controller ownership and verification limits in that file still stand.

Foundation: OpenCane's design system (`docs/design.md` and `ios/CaneKit/UI/Theme.swift` in the
OpenCane repo), ported with its token names. Where this file is silent, OpenCane's `design.md`
rules apply (§1 typography rules, §3 spacing, §4 motion, §7 do-not list).

Reading key: `CK` = ported from OpenCane unchanged in name. `OR` = new in OpenRover. "Data" names
the existing property; **GAP** marks data that does not exist yet and must be added by the
controller owner (listed together in §9).

---

## 1. Principles

Three people look at this screen:

| Viewer | Where | What it forces |
|---|---|---|
| Operator pushing the cart | Outdoors, phone on the cart handle, glancing down at 50 to 70 cm, in sun or dusk, one hand busy | One hero number per tab, worded state on every fill, the capture control always in the same place, 72 pt actions |
| Judge | Arm's length, dim demo room, phone held out to them | Dark ground, ivory not white, readable at 1 m: hero 64 pt, tile numbers 28 pt, no thin type |
| Teammate debugging | Close up, walking behind, Tools tab | Diagnostics exist but are folded away; every raw value is reachable, never in the operator's way |

The rules (OpenCane's five, restated for a cart):
1. Words first. Every state is a word; colour and symbols are companions.
2. Fill plus word plus number on every gauge (lanes, sources, guidance).
3. Big and few: one hero per page, at most two buttons per row, the capture control never moves.
4. Ivory on near-black. The accent is ink or ivory, never a hue; hue only ever means the ladder.
5. Nothing that carries meaning animates.
6. Honest, brief: the main surface carries only SIMULATED, "Advisory only" on Sense, and no claim of
   validation, accuracy or safety; engineering labels are spoken by VoiceOver and written once in
   Tools > About. The minimal pass (`MINIMAL-PASS.md`) is binding where this file is older.

---

## 2. Tokens

### 2.1 Ported unchanged (OpenCane `Theme.swift`)

Colour (sRGB hex; light / dark / light HC / dark HC):

| Token | Light | Dark | Light HC | Dark HC | Use |
|---|---|---|---|---|---|
| `CKColor.background` | `#F4F1EA` | `#0E0D0B` | `#FFFFFF` | `#000000` | Screen ground |
| `CKColor.surface` | `#FFFFFF` | `#1A1816` | `#FFFFFF` | `#0A0A0A` | Cards, tab bar, capture bar |
| `CKColor.surfaceRaised` | `#EAE6DD` | `#26231F` | `#E3DED3` | `#141210` | Secondary buttons, NO DATA tiles, neutral pills, meter track |
| `CKColor.border` | `#C9C3B6` | `#3A362F` | `#000000` | `#FFFFFF` | Hairline 1 pt (3 pt HC) |
| `CKColor.textPrimary` | `#17140F` | `#F4F1EA` | `#000000` | `#FFFFFF` | Body |
| `CKColor.textSecondary` | `#5C574D` | `#B5AFA3` | `#3A362F` | `#D9D4C9` | Card captions, qualifier lines, stat labels |
| `CKColor.accent` | `#17140F` | `#F4F1EA` | `#000000` | `#FFFFFF` | Primary button fill, selected tab capsule, selected role |
| `CKColor.onAccent` | `#F4F1EA` | `#0E0D0B` | `#FFFFFF` | `#000000` | Text on accent |
| `CKColor.ink` | `#17140F` | `#17140F` | `#000000` | `#000000` | Text on every coloured fill |
| `CKColor.laneClear` | `#4ADE80` | same | `#22D36B` | same | CLEAR, also `trusted` |
| `CKColor.laneFar` | `#FDE047` | same | `#FFD500` | same | FAR |
| `CKColor.laneNear` | `#FB923C` | same | `#FF7A00` | same | NEAR |
| `CKColor.laneUrgent` | `#F87171` | same | `#FF6B6B` | same | STOP, also `danger` |
| `CKColor.laneNoData` | = `surfaceRaised` | | | | NO DATA |
| `CKColor.trusted` | = `laneClear` | | | | |
| `CKColor.warning` | `#FBBF24` | same | `#FFB000` | same | |
| `CKColor.danger` | = `laneUrgent` | | | | Stop capture fill |
| `CKColor.neutral` | = `surfaceRaised` | | | | Neutral pill (text `textPrimary`) |

Type (`CKFont`): `hero(_:)` 64 pt rounded heavy tabular via `@ScaledMetric(relativeTo: .largeTitle)`,
clamped to 80; `tile` `.title` rounded bold tabular; `instruction` `.title2` semibold; `button`
`.title3` rounded semibold; `label` `.headline`; `body` `.body`; `pill` `.subheadline` rounded bold,
uppercased, kerning 0.9; `secondary` `.subheadline`; `mono` `.footnote` monospaced (developer views only).

Spacing (`CKSpacing`): xs 4, sm 8, md 12, lg 16, xl 24, xxl 32, gutter 20.
Radius (`CKRadius`, all `.continuous`): tile 14, button 18, card 20, pill capsule.
Metrics (`CKMetrics`): touchTarget 60, bigButton 72, tile 108, border 1 (3 under Increase Contrast).

### 2.2 Changed values

None. Every ported hex stays. Reason: OpenCane's contrast ratios were computed and audited against
these values; changing a hex reopens that audit for no visible gain. OpenRover's evolution is in
added aliases and components, not in a new palette.

### 2.3 Added tokens

Status aliases (no new hues; each maps onto the existing ladder; text on every one is `ink`):

| Token | Maps to | Normal | HC | Word drawn with it | Why |
|---|---|---|---|---|---|
| `CKColor.healthOK` | `trusted` | `#4ADE80` | `#22D36B` | OK | `HealthState.ok` |
| `CKColor.healthDegraded` | `warning` | `#FBBF24` | `#FFB000` | DEGRADED | `HealthState.degraded` |
| `CKColor.healthQuarantined` | `danger` | `#F87171` | `#FF6B6B` | QUARANTINED | `HealthState.quarantined` |
| `CKColor.guideGo` | `trusted` | `#4ADE80` | `#22D36B` | GO | `recommendation == "go"` |
| `CKColor.guideSlow` | `warning` | `#FBBF24` | `#FFB000` | SLOW | `"slow"` |
| `CKColor.guideStop` | `danger` | `#F87171` | `#FF6B6B` | STOP | `"stop"` |

Ink contrast on these fills is the OpenCane figure: clear 10.5:1, warning 11.0:1, urgent 6.6:1
(HC 10.6 / 11.5 / 7.6). Warning, not `laneNear`, carries DEGRADED and SLOW so the lane ladder keeps
its four distances to itself.

Other added tokens:

| Token | Value | Why |
|---|---|---|
| `CKColor.previewGround` | `#0E0D0B` in all four variants | Letterbox behind the camera preview before the first frame. Camera content is always dark-framed; a white frame around a live camera reads as an error |
| `CKColor.meterTrack` | = `surfaceRaised` | Track of the class confidence meter |
| `CKColor.meterFill` | = `textPrimary` | Fill of the class confidence meter. Ink or ivory, never a hue: a confidence is not a hazard |
| `CKFont.heroUnit` | `.title3` rounded semibold, `textSecondary` | The "m" beside a hero number (OpenCane did this inline with `button`; named so Run and Sense match) |
| `CKFont.stat` | `.body` rounded semibold, tabular | Right-hand values in `ORStatRow` |
| `CKFont.qualifier` | = `secondary` (15 pt) | The honesty line under a number. Named so a reviewer can grep every qualifier |
| `CKMetrics.captureBar` | 72 pt button + `md` vertical padding | Height of `ORCaptureBar` content |
| `CKMetrics.preview` | 4:3 aspect, full card width (about 210 pt tall on a 16 Pro) | Camera preview on Sense |
| `CKMetrics.meter` | 8 pt tall, radius 4 | Confidence meter |
| `CKMetrics.border(for:)` for the outline tag | 2 pt, 3 pt HC | `ORSimTag` outline |

### 2.4 Lane thresholds (DESIGN values for a cart)

Owned by a pure function `ORLaneLevel.level(distanceM:hasData:)`, not the view. A pushed cart moves
about 1 m/s, so the bands are wider than OpenCane's cane bands. All DESIGN, not measured.

| Level | Distance | Fill | Number on tile |
|---|---|---|---|
| CLEAR | 3.0 m or more, or no return | `laneClear` | `"%.1f m"` up to 4.9 m, otherwise the word `clear` |
| FAR | 1.5 to 3.0 m | `laneFar` | `"%.1f m"` |
| NEAR | 0.8 to 1.5 m | `laneNear` | `"%.1f m"` |
| STOP | under 0.8 m | `laneUrgent` | `"%.1f m"` |
| NO DATA | no valid depth for that lane | `laneNoData`, text `textSecondary` | `--` (two hyphens; never 0.0, never clear) |
| STOP, held | blind right after a reading under `NearHoldConfig.armBelowM` (0.6 m, DESIGN): too close to measure | `laneUrgent` | `<0.6 m` (`LaneReading.heldBoundM`); never the 0.1 m `pointBlankM` sentinel, which is a decision value only |

---

## 3. Components

Every component: dynamic tokens only, no `Color` literals, no shadows, `.continuous` corners,
tabular digits on changing numbers, wraps instead of truncating (except pills and tile numbers,
which scale down to 0.8 and 0.5).

### 3.1 Ported CK components (unchanged behaviour)

| Component | OpenRover use | Notes |
|---|---|---|
| `CKBigButton` | Start capture, Stop capture, Record ambient, Capture chirp, Explain with assistant, Share log, Run diagnostics | Label = `title` exactly (test contract). Roles: primary, secondary, destructive |
| `CKBigButtonStyle` | Haptic test buttons, role choice tiles | Scale 0.97 on press, opacity 0.85 under Reduce Motion, light impact on press-down |
| `CKStatusPill` | All state pills | Add one tone, `.outline`, see `ORSimTag`. Otherwise unchanged |
| `CKCard` | Every card | Title `label` font, `.isHeader`, optional caption |
| `CKIconBadge`, `CKToggleRow`, `CKRowDivider`, `CKSectionHeader` | Tools rows, haptics toggle | Unchanged |
| `CKTabBar` | Root tabs | Retargeted to `ORTab` (four cases), see §4.1 |
| `LaneTile` | Sense lanes | Ported as `ORLaneTile` because thresholds and the no-data number differ; anatomy identical |

### 3.2 New OR components

**`ORCaptureBar`** (the persistent capture control)
- Anatomy: a full-width strip pinned with `.safeAreaInset(edge: .bottom)` above `CKTabBar`, `surface`
  fill, top hairline `border`. Inside, `gutter` horizontal padding, `md` vertical.
- States:
  - Idle, Run tab only: one `CKBigButton` primary, title `Start capture`, symbol `record.circle`,
    identifier `startCapture`. Not shown on Sense, Listen or Tools when idle.
  - Recording, every tab: left column (`ORRecLabel`: `CKStatusPill` "RECORDING" tone `.danger`,
    no symbol (it squeezed the word in the 45 percent column), and under it the elapsed time
    `mm:ss` in `CKFont.stat` on the pill's left edge; the record count is spoken, not drawn); right, `CKBigButton` destructive, title `Stop capture`, symbol
    `stop.fill`, identifier `stopCapture`, width 55 percent of the bar.
  - Start failed: the Start button stays; above it one line in `secondary`, `laneUrgent` text
    colour is not used for sentences, so it is `textPrimary` with an `exclamationmark.triangle`
    companion: the controller's event message.
- There is exactly one `startCapture` and one `stopCapture` in the hierarchy at any time. The Run
  page does not draw its own copy.
- Largest text: the two columns stack; Stop capture becomes full width under the label.
- VoiceOver: bar is a `.contain` group labelled "Capture". Label element reads "Recording, 2 minutes
  14 seconds, 1204 records" (`.updatesFrequently`). Button label `Stop capture`, hint "Ends the
  capture and closes the log".
- Data: `controller.isRecording`, `controller.recordsWritten`, elapsed from **GAP**
  `controller.runStartedAt: Date?` (redrawn by a 1 s `TimelineView`). Until the GAP lands, omit the
  time and show records only.

**`ORHeroReadout`** (one big number)
- Anatomy: caption word (`label`, `textSecondary`) / number (`CKFont.hero`, `textPrimary`, pulled left
  6 percent of its size so the digit stem sits on the caption's edge) with unit (`heroUnit`)
  baseline-aligned / optional qualifier line, problem states only / optional trailing badge.
- Number formats: Run sigma `"%.1f"`, `<0.1` under 0.05 m. Sense nearest `"%.1f"`.
- States: live; no data (number `--`; the page's problem line or the qualifier says why).
- Largest text: badge moves under the number; hero clamps at 80 pt.
- VoiceOver: one element. Label "Position uncertainty", value "0.12 meters, one sigma, computed heuristic".

**`ORGuidanceBadge`** (GO / SLOW / STOP for source guidance)
- Anatomy: a slab, not a capsule: radius `tile` 14, min 72 x 72 pt, fill `guideGo` / `guideSlow` /
  `guideStop`, the word alone in `CKFont.tile` `ink`.
- VoiceOver: "Source guidance: go". Not interactive.

**`ORSourceTile`** (GPS, VIO, LiDAR health; OpenCane lane tile grammar)
- Anatomy, top to bottom: source name (`.caption` semibold, ink 85 percent, 5.35:1 on the red fill (COMPUTED)) / state word
  (`CKFont.button` bold, ink): OK, WEAK (degraded), UNUSED (quarantined), NO DATA. The number is
  spoken, not drawn; Tools > Diagnostics has the raw values. Fill per `HealthState`. Radius `tile`, `md` vertical
  padding, three equal widths, `sm` gap.
- Optional `ORSimTag` in the top-right corner when the source is in `health.simulatedDead`.
- Spoken numbers per source: GPS `±N.N m` from `locationManager.lastFix.horizontalAccuracy` (`--` without a
  fix); VIO score `"%.2f"` from `health.vio.score`; LiDAR `NN%` from
  `arManager.depthHealth.fractionMedHigh` (`--` when `!valid`).
- No data yet (`detail == "no data yet"`): fill `laneNoData`, word NO DATA, text `textSecondary`.
- Largest text (accessibility sizes): the three tiles stack into full-width rows (name left, number
  and word right). Sources have no spatial order, unlike lanes, so restacking loses nothing.
- VoiceOver: the row of three is one element, label "Sources", value "GPS ok, plus or minus 3.2
  meters. VIO ok, score 0.95. LiDAR degraded, 41 percent confident depth." Add "simulated" after a
  simulated source. `.updatesFrequently`.

**`ORLaneTile`** and **`ORLaneGrid`** (Sense)
- `ORLaneTile`: identical anatomy to OpenCane `LaneTile`: position word (Left, Center, Right) /
  number / level word, fill from §2.4. Never tappable, never animated, colour never cross-fades.
- `ORLaneGrid`: one bare row of three tiles, drawn inside the Sense card (4.4.1), which holds the
  readiness pill, `ORSimTag` and "Advisory only".
- Largest text: stays three across (left, center, right is spatial); numbers scale to 0.5.
- VoiceOver: the row is one element, label "Obstacle lanes", value "left 2.4 meters far, center 1.1
  meters near, right clear" or "no depth data". `.updatesFrequently`.

**`ORStatRow`** (label and value)
- Anatomy: HStack, label `body` `textSecondary` leading, value `CKFont.stat` `textPrimary` trailing,
  min height 44 (not tappable). Rows separated by `CKRowDivider`.
- Largest text: value drops under the label, leading aligned.
- VoiceOver: combined, "Tracking: normal".

**`ORClassRow`** (one ranked audio class)
- Anatomy: class name (`body` semibold) over `ORMeter` at full width. Rank and raw score are spoken,
  not drawn: order is the rank, and a printed raw score reads as a probability. Top row of a
  confident result is set in `CKFont.button` instead of `body`.
- `ORMeter`: track `meterTrack`, fill `meterFill`, height `CKMetrics.meter`, width proportional to
  the score.
- VoiceOver: "Rank 1, insect activity, raw score 0.82".

**`ORCapabilityRow`** (Tools, This phone)
- Anatomy: `CKIconBadge` / capability name (`body`) / trailing `CKStatusPill`: `YES` trusted or `NO`
  neutral (never danger: missing hardware is not a fault).
- VoiceOver: "LiDAR depth: yes".

**`ORRoleChoice`** (Brain or Anchor)
- Anatomy: two `CKBigButton`s in `.tile` layout side by side, `lg` gap, equal height. Selected one
  is role primary (accent fill) with symbol `checkmark.circle.fill`; the other secondary. Brain
  symbol `cart.fill`, Anchor symbol `mappin.and.ellipse`, kept on the selected tile too (selection
  is the accent fill plus the selected trait). No subtitle, except:
- When `ARSessionManager.preflight().sceneDepth` matches the role (LiDAR present for Brain, absent
  for Anchor), the matching tile's subtitle reads "Suggested". Selection stays manual.
- Locked while recording: Run replaces the card with a neutral pill, the role word with `lock.fill`
  (`CKStatusPill.lockedRole`), spoken "Role Brain, locked during capture".
- VoiceOver: label `Brain` or `Anchor` (exactly), value "selected" on the chosen one, hint "Sets
  this phone as the cart phone" / "Sets this phone as the fixed phone". Locked hint "Locked during
  capture".
- Data: `controller.role` (`UWBRole.brain`, `.anchor`), write via `controller.role = ...`.

**`ORSimTag`** (the SIMULATED mark)
- `CKStatusPill` with new tone `.outline`: no fill, 2 pt `textPrimary` border (3 pt HC), text
  `textPrimary`, word `SIMULATED`, symbol `theatermasks`. Used only for simulated data: rehearsal
  faults, simulator lanes, simulator audio fixtures. It is the only outlined pill, so simulated
  never looks like a live state.
- VoiceOver: "Simulated".

**`ORNotice`** (one plain sentence in a card, no tint)
- Anatomy: `CKIconBadge` + `body` text, `textPrimary`. Used for the no LiDAR explanation and empty
  states. No coloured side stripes, no tint.

---

## 4. Screens

### 4.1 Chrome (all tabs)

- Root: `ContentView` = `NavigationStack` > selected page `ScrollView` (cards in a `VStack`,
  `xl` spacing, `gutter` padding, `background` ground) + `ORCaptureBar` inset + `CKTabBar`.
- Title: inline, centred principal `Text` in `.title2` bold, hidden from VoiceOver. Run =
  "OpenRover", Sense = "Sense", Listen = "Listen", Tools = "Tools".
- `ORTab` cases, in order, with symbol and hint:

| Tab | Symbol | VoiceOver label | Hint |
|---|---|---|---|
| Run | `cart.fill` | Run | Choose the role and record a capture |
| Sense | `rectangle.split.3x1.fill` | Sense | Obstacle lanes ahead of the cart |
| Listen | `waveform` | Listen | Record sound and see the classifier result |
| Tools | `wrench.and.screwdriver.fill` | Tools | Laptop, log, assistant and diagnostics |

- Tab bar label "OpenRover tabs". The visible caption under each icon is the word (as OpenCane).
- Launch argument `--initial-tab <run|sense|listen|tools>` sets the first selection. Default Run.
- Largest text: tab captions scale to 0.8 then hide (icons stay; VoiceOver words stay). Cards
  reflow; nothing truncates.

### 4.2 Run, idle

1. Pill row (`ORFlowLayout`): GPS `GPS ±N M` trusted (≤ 5 m) or warning (> 5 m), `GPS SEARCHING`
   neutral without a fix, `GPS OFF` neutral when location is denied; laptop pill `LOCAL LOG`
   (no host) or `LAPTOP SET`, neutral, symbol `laptopcomputer`. The laptop pill is a button that
   selects Tools (hint "Opens Tools to set the laptop"); it replaces the old Laptop card. No LiDAR
   pill: the Suggested tile follows the same check.
2. `CKCard` "Role", symbol `iphone`, containing `ORRoleChoice`.
3. `ORCaptureBar` idle: `Start capture`.

### 4.3 Run, recording

1. Pill row: `CKStatusPill.lockedRole` (`BRAIN` / `ANCHOR`, lock symbol); the laptop pill
   (`LOCAL LOG` with no host, else `LAPTOP CONNECTED` trusted / `LAPTOP CONNECTING` warning /
   `LAPTOP OFF` neutral, same button); the UWB pill only when it says something (`UWB RANGING`,
   `UWB WAITING`, `UWB PAUSED`, `UWB NO RELAY`; idle and unsupported are hidden).
2. One `CKCard` (no title): `ORHeroReadout` caption "Uncertainty", number `health.sigmaM` + "m", no
   qualifier (VoiceOver "one sigma, computed heuristic"), trailing `ORGuidanceBadge`. Before GPS or
   VIO reports: `--` with qualifier "Waiting for sensors". When tracking is not normal, one line
   with `exclamationmark.triangle`: "Moving too fast. Slow down." / "Low texture. Aim at detail." /
   "Starting. Hold steady." / "Relocalizing. Hold steady." / "Tracking lost. Hold steady." /
   "Tracking limited.". Then `ORSourceRow` (GPS, VIO, LiDAR).
3. `ORCaptureBar` recording.

Cut by the minimal pass: the Sources title, "Not used: ..." (the tile says UNUSED), `LOG SAVING`,
the This run card (Path length and Checkpoints live in Tools > Diagnostics), the locked role card.

Largest text: hero badge drops below the number; source tiles stack; pills wrap.

### 4.4 Sense

Shared top: the page adapts to capability, not role (`DepthLanes.readiness == .unsupported`, from
`ARWorldTrackingConfiguration.supportsFrameSemantics(.sceneDepth)`).

Shipped data: `controller.arManager.depthLanes` (`DepthLanes`, Depth/DepthLanes.swift) publishes
`report: LaneReport?`, `readiness: DepthReadinessState`, `advisory: ObstacleAdvisory`, `stats`
(confident fraction, map size, smoothed) and `cameraHeightCm`; `depthLanes.haptics` is `ORHaptics`.
Lanes are computed at 10 Hz (DESIGN): distances from `smoothedSceneDepth` (falling back to
`sceneDepth`), and each lane's blind share is the larger of the smoothed and the raw map's
(`LaneGrid.mergingBlindShare`, as OpenCane did), so the point-blank hold arms while smoothing still
shows a stale distance. A `lane_level` event is logged when the nearest lane's level changes and
holds for 0.5 s (DESIGN), from trusted, tracking-normal frames only.

**Depth readiness** (RoverLogic `DepthReadiness`, DESIGN timings: 3 qualifying frames within 0.5 s,
5 s warm-up, stale after 1.0 s; polled at 10 Hz). Pills appear only when depth is not ready; the
problem line says what to do:

| State | Rule | Pill | Lane tiles | Problem line |
|---|---|---|---|---|
| `off` | capture not running | `DEPTH OFF` neutral | hidden; `Go to Run` button instead | none |
| `unsupported` | no scene depth on this phone | (no lanes, see 4.4.3) | | |
| `warmingUp` | capture started, no qualifying run yet | `WARMING UP` warning | NO DATA | "Move the cart slowly." |
| `ready` | qualifying run earned, last qualifying frame under 1.0 s old | none | live | per advisory (below) |
| `stale` | ready, then no qualifying frame for 1.0 s | `STALE` warning | NO DATA | "Hold steady." |
| `interrupted` | `sessionWasInterrupted` until it ends | `INTERRUPTED` warning | NO DATA | "Resumes on its own." |
| `timedOut` | no qualifying run within 5 s of start; a later qualifying run still recovers | `NO DEPTH` warning | NO DATA | "Move the cart slowly." |

While `ready`, a frame that is untrusted (turning faster than 0.6 rad/s, DESIGN) or has limited
tracking shows NO DATA tiles and the line "Turn slower." or "Tracking limited. Hold steady."
(RoverLogic refuses a verdict from such a frame).

Problem line while ready (from `ObstacleAdvisory`): NEAR "Slow down." / STOP "Stop the cart." /
blocked "Path blocked. Stop the cart." (or "Path blocked. Slow down." when the nearest is NEAR).
Nothing for clear (the hero reads "None", never "clear": the band ignores anything under 25 cm and
LiDAR fades with range and sun), for FAR (number and tile say it) or for an unseen lane (the tile
says NO DATA). Every state except `off` ends the card with "Advisory only" in `qualifier`, whose
VoiceOver label is `ObstacleAdvisory.disclaimer` ("Operator advisory only. Not a validated safety
function.").

#### 4.4.1 Sense live (LiDAR phone, ready)

1. One `CKCard` (no title): a pill row only when there is a readiness pill or `ORSimTag`;
   `ORHeroReadout` caption "Nearest", number + "m" (or "None" without a unit), no qualifier
   (VoiceOver keeps the lane: "1.1 meters, center lane"); the problem line in `CKFont.instruction`;
   `ORLaneGrid`; "Advisory only". Each tile is its own VoiceOver element inside an "Obstacle lanes"
   container; at accessibility sizes the tiles become full-width rows in left, center, right order.
2. `CKCard` (no title, only while the session runs and not simulated): live
   `ARPreviewView(session:)`, 4:3, radius `tile`, `previewGround`, VoiceOver label "Camera preview".
3. `CKCard` "Setup", symbol `slider.horizontal.3`:
   - `CKToggleRow` "Obstacle haptics", no subtitle, hint "Taps on NEAR and STOP in the center lane.
     Not a safety system." Default on, persisted (`ORHaptics.obstacleHapticsOn`). Under it, only in a
     problem state, a pill: `NO HAPTICS` neutral, `HAPTICS FAULT` warning (with
     `ORHaptics.lastError` as an `exclamationmark.triangle` line), or `PAUSED` neutral with the line
     "Paused while Listen records." (the shared `AudioBench` is capturing).
   - Stepper "Camera height" 40 to 160 cm in 5 cm steps (DESIGN), value "95 cm"; while it is the
     untouched default, the line "Assumed. Measure and set." (VoiceOver "assumed, not measured").
     Stays visible: a wrong value makes the ground read as an obstacle.
   - Disclosure "Details" (closed): the three test buttons `Near`, `Stop`, `Clear` (60 pt, disabled
     without haptics hardware and while a live cue plays, with the line "Tests are off while a live
     obstacle cue plays."), then rows "Confident depth" `NN%`, "Depth map" `W x H`, "Scene depth"
     On / On, smoothed / Off. Behaviour in section 6.
4. `ORCaptureBar` (recording only).

#### 4.4.2 Sense warming up, off, stale, interrupted, timed out

Same card. Hero number `--`, the readiness pill and problem line from the table, tiles NO DATA (hidden
in `off`). Haptics are silent unless `ready`. In `off`, the card shows a secondary `CKBigButton`
"Go to Run", symbol `cart`, which selects Run.

Simulator fixture (`#if targetEnvironment(simulator)` only): `--simulated-lanes` publishes left
2.4 m (FAR), center 1.1 m (NEAR), right no data, readiness `ready`, with one `ORSimTag` in the card.
It never drives haptics.

#### 4.4.3 Sense on a phone without LiDAR (Anchor)

One `CKCard` "No LiDAR", symbol `sensor.fill`: the line "Expected on the Anchor." (role Brain:
"Choose Anchor on Run."; VoiceOver reads the full sentence, "This phone has no LiDAR, so it does
not see obstacles..."), a divider, `ORStatRow` "UWB" with the section 4.7 state in sentence case
(plus `uwb.latest?.distanceM` "%.1f m" while ranging), and only when UWB has no relay the line
"Start the relay on the laptop.". No pill is danger, no error text, no empty grid. (The Role row
and `Open Listen` were cut: Run shows the role, the tab bar opens Listen.)

### 4.5 and 4.6: minimal pass

Listen, Tools, the assistant and the pairing sheets follow `MINIMAL-PASS.md` sections 3.6 to 3.9
where they differ from the text below.

### 4.5 Listen (a page, replacing the `AudioBenchView` sheet)

Data: one `AudioBench` instance owned by `ContentView` (`@StateObject`), passed to Listen and to the
Anchor's Sense card. GAP `bench.result: ORAudioResult?` (see §9).

#### 4.5.1 Listen idle

1. `CKCard` "Record", caption "Use low volume. Built-in microphone and speaker only."
   - `CKBigButton` primary `Record ambient`, subtitle "10 s", symbol `mic.fill`.
   - `CKBigButton` secondary `Capture chirp`, subtitle "2 s probe, may be audible", symbol
     `speaker.wave.2`.
   (Two full-width rows, not side by side: the subtitles need the width.)
2. `CKCard` "Last result": before any capture, `ORNotice` "No capture yet." Otherwise the last
   result as in 4.5.3 or 4.5.4.
3. Files row when `bench.files` is non-empty: `ShareLink` styled `CKBigButtonStyle` secondary,
   `Share audio`, symbol `square.and.arrow.up`.
4. `bench.needsSave`: secondary `CKBigButton` `Retry save`, with line `bench.status`.

#### 4.5.2 Listen recording

1. `CKCard` (no title): pill `LISTENING` warning (or `CHIRPING` warning in chirp mode), `ORHeroReadout`
   caption "Recording", number elapsed seconds (GAP `bench.startedAt`), unit "s", qualifier "of 10 s"
   or "of 2 s".
2. `CKBigButton` destructive `Stop recording`, symbol `stop.fill`.
3. Record buttons hidden. Then while `bench.analyzing`: pill `ANALYZING` neutral and line "Running
   the on-device model."
Note: `Stop recording` is a different title from `Stop capture` on purpose; they stop different
things.

#### 4.5.3 Listen result, confident

`CKCard` "Result", pill row: `ORSimTag` if fixture, plus `EXPERIMENTAL` neutral.
1. Top class as `ORClassRow` rank 1 in `CKFont.button`: name and meter, no printed score.
2. Ranks 2 and 3 as `ORClassRow`, the same.
3. No qualifier on screen: the pill `EXPERIMENTAL` is the honesty mark; its VoiceOver label and
   Tools > About carry "raw scores, not calibrated, not field validated"
4. `CKBigButton` primary `Explain with assistant`, symbol `text.bubble`, pushes the assistant page
   with `the formatter output for the result on screen` prefilled. Disabled while `controller.isRecording` with the
   qualifier "Stop capture to load the assistant."
Confident = `abstained == false`. Today's model always returns `decision = "uncertain"`, so this state
appears only with the simulator fixture until the model exposes classes.

#### 4.5.4 Listen result, abstained

`CKCard` "Result", pill `NO CALL` neutral (not warning: abstaining is the correct behaviour).
1. `CKFont.instruction` line: "The model did not make a call."
2. Reason in plain words (`body`), mapped from the reason code: `echo_probe_outside_activity_scope`
   "Chirp probes are not classified."; `model_load_failed...` "The on-device model did not load.";
   `bundled_model_missing` "The model is not in this build."; anything else "Not confident enough."
   The raw code follows in `qualifier`.
3. If `rawInsectScore` exists: `ORClassRow` rank 1 "Insect activity" with the raw score, meter
   drawn at 50 percent opacity, label "raw, not a call".
4. `CKBigButton` secondary `Explain with assistant` (same action as 4.5.3).

### 4.6 Tools

Cards, top to bottom:
1. **This phone** (`iphone`): `ORCapabilityRow` "LiDAR depth" (preflight `sceneDepth`), "Scene mesh"
   (preflight `mesh`), "UWB" (GAP `NISession.deviceCapabilities.supportsPreciseDistanceMeasurement`),
   "Haptics" (GAP `ORHaptics.isAvailable`); then `ORStatRow` "Suggested role" "Brain" or "Anchor"
   (LiDAR yes = Brain). Qualifier: "DESIGN pairing: iPhone 16 Pro as Brain, iPhone 17 as Anchor."
2. **Laptop** (`laptopcomputer`): text fields "Address" (`serverHost`, placeholder "192.168.1.20",
   accessibility label "Laptop address, optional") and "Port" (`serverPort`, label "Receiver port"),
   each 60 pt, `surfaceRaised` fill, radius `button`; keyboard toolbar `Done`. Pill
   `LAPTOP CONNECTED` / `CONNECTING` / `OFF`; `ORStatRow` "Messages sent" `stream.messagesSent`;
   `stream.lastError` as a `body` line when present. Caption: "Optional. Start receiver.py on the
   laptop first." Fields disabled while recording with pill `LOCKED`.
3. **Capture log** (`doc.text`): `ORStatRow` "File" `logFileName`, "Records" `recordsWritten`;
   `ShareLink` `Share log`, `CKBigButtonStyle` secondary, only when `logFileURL != nil`; else
   `ORNotice` "No capture yet."
4. **Local assistant** (`text.bubble`): caption "Explains observations on this phone. Text only.";
   `CKBigButton` primary `Open assistant` (push). Disabled while recording, qualifier "Stop capture
   to load the assistant."
5. **Diagnostics** (`stethoscope`): `CKBigButton` secondary `Run diagnostics` reveals rows in place
   (`ORStatRow`): Tracking, Depth health, Mesh anchors, Scene depth, Mesh recon, IMU samples, UWB
   (`uwb.deviceId`), Checkpoints, AR status (`statusMessage`). GAP if "Run diagnostics" should do more
   than reveal: today it is a disclosure.
6. **Rehearsal faults** (`theatermasks`), title pill `ORSimTag`: caption "Rehearsal only. On stage use
   the physical kills: hand over the lens, cloth canopy, blank wall." Three `CKToggleRow`s "Fail GPS",
   "Fail VIO", "Fail LiDAR" bound to `health.simulatedDead`.
7. **About these estimates** (`info.circle`): the long-form honesty card, copy in §5.3.

The assistant page (pushed): restyled `LocalAssistantView` with CK cards. "Observation": read-only,
selectable text (identifier `assistantObservation`); free text never reaches the model. From Tools it
is the built-in SYNTHETIC sample with `ORSimTag` in the title slot; from Listen it is the formatted
observation Listen passed; empty shows "No observation." and disables Explain. Model card: `Load
model` until loaded, then `Explain`; `Stop` and `Unload` secondary in one row; the status line.
Response card (once there is output): the text, then "Last sentence generated. Check it.". The app
composes the result, caveat and guidance sentences from the observation; only the final next-check
sentence comes from the model. When the state's `withheld` is true (the policy replaced that
sentence with a fixed one), a `FIXED NEXT CHECK` neutral pill leads the card instead of the
generated line. Folded "Model details". `--assistant-smoke` still
auto-loads: on launch with that argument, select Tools and push the assistant so its `.task` runs.

### 4.7 Shared mappings

UWB state (`uwb.state` string) to pill:

| `uwb.state` | Pill | Tone |
|---|---|---|
| `ranging` | `UWB RANGING` | trusted |
| `posting token`, `waiting for peer token`, `session running, waiting for distance`, `resumed, waiting for distance` | `UWB WAITING` | warning |
| `suspended` | `UWB PAUSED` | warning |
| `no relay host`, `relay unreachable` | `UWB NO RELAY` | warning |
| `unsupported: no UWB ranging` | `NO UWB` | neutral |
| `idle`, `stopped`, anything else | `UWB IDLE` | neutral |

Tracking reason words: `initializing` "starting", `excessive_motion` "moving too fast",
`insufficient_features` "low texture", `relocalizing` "relocalizing".

---

## 5. Copy deck

Button titles are VoiceOver labels and test contracts. Change them only with the tests.

### 5.1 Actions

| String | Where | Identifier / note |
|---|---|---|
| Start capture | Capture bar, Run idle | `startCapture` (keep) |
| Stop capture | Capture bar, all tabs while recording | `stopCapture` (keep) |
| Brain | Role choice | subtitle "Suggested" when the hardware matches |
| Anchor | Role choice | subtitle "Suggested" when the hardware matches |
| (laptop pill) | Run | Button with the pill's label; selects Tools. Replaced `Edit in Tools` |
| Go to Run | Sense off state | |
| Near / Stop / Clear | Haptic test buttons | VO labels "Test near haptic", "Test stop haptic", "Test clear haptic" |
| Obstacle haptics | Toggle | |
| Capture chirp | Listen, Anchor Sense | |
| Record ambient | Listen | |
| Stop recording | Listen recording | |
| Explain with assistant | Listen result | |
| Share audio | Listen | |
| Retry save | Listen | |
| Share log | Tools | |
| Open assistant | Tools | |
| Run diagnostics | Tools | |
| Fail GPS / Fail VIO / Fail LiDAR | Tools faults | |
| Load model / Explain / Stop / Unload | Assistant | `Restore sample` removed: the observation is read-only |
| Done | Keyboard toolbar | |

### 5.2 Titles, pills, lines

| String | Where |
|---|---|
| OpenRover, Sense, Listen, Tools | Navigation titles |
| Run, Sense, Listen, Tools | Tab labels |
| Role, Setup, No LiDAR (Run, Sense); Tools, Listen and the assistant per `MINIMAL-PASS.md` 3.6 to 3.8 | Card titles |
| Uncertainty / Nearest / Recording | Hero captions |
| Waiting for sensors | Run hero qualifier, no data only |
| GO, SLOW, STOP | Guidance words |
| OK, WEAK, UNUSED, NO DATA | Source words |
| CLEAR, FAR, NEAR, STOP, NO DATA | Lane words |
| Left, Center, Right | Lane positions |
| Advisory only | Sense card, every state but off |
| Slow down. / Stop the cart. / Path blocked. Slow down. / Path blocked. Stop the cart. / Turn slower. / Tracking limited. Hold steady. | Sense problem line, ready |
| Move the cart slowly. / Hold steady. / Resumes on its own. | Sense problem line, readiness |
| Assumed. Measure and set. | Camera height default |
| Paused while Listen records. / Tests are off while a live obstacle cue plays. | Setup card problem lines |
| Moving too fast. Slow down. / Low texture. Aim at detail. / Starting. Hold steady. / Relocalizing. Hold steady. / Tracking lost. Hold steady. / Tracking limited. | Run tracking line |
| RECORDING, LOCKED, BRAIN, ANCHOR, GPS ±{n} M, GPS SEARCHING, GPS OFF, LAPTOP SET, LOCAL LOG, LAPTOP CONNECTED, LAPTOP CONNECTING, LAPTOP OFF, WARMING UP, STALE, INTERRUPTED, NO DEPTH, DEPTH OFF, NO HAPTICS, HAPTICS FAULT, PAUSED, LISTENING, CHIRPING, ANALYZING, EXPERIMENTAL, NO CALL, SIMULATED, YES, NO, UWB RANGING, UWB WAITING, UWB PAUSED, UWB NO RELAY, NO UWB, UWB IDLE | Pills |
| {n} records | Capture bar |
| Optional. Without it the log stays on this phone. | Run laptop caption |
| Optional. Start receiver.py on the laptop first. | Tools laptop caption |
| Use low volume. Built-in microphone and speaker only. | Listen record caption |
| 10 s / 2 s probe, may be audible / of 10 s / of 2 s | Listen |
| Running the on-device model. | Listen analyzing |
| The model did not make a call. | Abstained |
| Chirp probes are not classified. / The on-device model did not load. / The model is not in this build. / Not confident enough. | Abstain reasons |
| raw, not a call | Abstained score row |
| No capture yet. | Empty states |
| Stop capture to load the assistant. | Assistant guard |
| Expected on the Anchor. / Choose Anchor on Run. | Sense, no LiDAR |
| Start the relay on the laptop. | Sense, no LiDAR, no relay |
| UWB needs the laptop token relay. | Tools |
| DESIGN pairing: iPhone 16 Pro as Brain, iPhone 17 as Anchor. | Tools This phone |
| Rehearsal only. On stage use the physical kills: hand over the lens, cloth canopy, blank wall. | Tools faults |
| Explains observations on this phone. Text only. | Tools assistant |
| The last sentence is generated by the on-device model. Check before relying on it. | Assistant response |

### 5.3 About these estimates (the one long-form card)

Four short paragraphs, `body`, in this order:
1. "Position uncertainty is a COMPUTED one-sigma heuristic from source health. It is not a validated
   error bound and does not prove cart accuracy."
2. "GO, SLOW and STOP are source guidance from that heuristic. Nothing in this app authorizes
   treatment."
3. "Obstacle lanes use DESIGN thresholds for a cart. Haptics acknowledge what the lanes show; they are
   not a safety system."
4. "Audio results are experimental, trained on public data, and not field validated. Raw scores are
   not probabilities. Anything marked SIMULATED is not real sensor data."

---

## 6. Haptics and motion

Feedback that exists (nothing else vibrates):

| Event | Feedback | Source |
|---|---|---|
| Any `CKBigButton` / `CKBigButtonStyle` press-down | `.impact(weight: .light)` | ported |
| Tab change | `.selection` | ported `CKTabBar` |
| Capture starts / stops | `.sensoryFeedback(.start)` / `.stop` on `isRecording` change | new |
| Role changes | `.selection` | new |
| Obstacle cue (center lane, toggle on, depth `ready`, trusted frame) | OpenCane Geiger loop: one transient (sharpness 0.6), repeated at clamp(4 / d, 2, 8) Hz, so 2.7 Hz at 1.5 m rising to 8 Hz at 0.5 m; intensity rises from 0.73 at 1.5 m to 1.0 at 0.5 m. Starts when the center goes under 1.5 m (the NEAR tile boundary, so NEAR and STOP both loop); stops once the center reads beyond 1.65 m (0.15 m hysteresis) or has valid data and no obstacle | `ORHaptics.render` of RoverLogic `CueDecider` output (`CueThresholds.cart`) |
| Center back to CLEAR or FAR | the loop stops; no separate clear tap | same |
| Test `Near` | the center cue at 1.2 m for 1.0 s, regardless of the toggle; off while a live cue plays | `ORHaptics.test(.near)` |
| Test `Stop` | the center cue at 0.5 m for 1.0 s, regardless of the toggle | `ORHaptics.test(.stop)` |
| Test `Clear` | the clear pattern: stops any cue; clear is silent | `ORHaptics.test(.clear)` |

Cue values are DESIGN (`CueThresholds.cart`; OpenCane's 2.0 m center loop is kept as
`CueThresholds.openCane`); physical feel is UNTESTED. Cues stop and the decider resets the moment
depth leaves `ready`, when capture stops, and when the toggle goes off. Haptics stay off while the
app records audio (the app never enables haptics during recording), so cues cannot contaminate an
acoustic capture; the Haptics pill reads `PAUSED, RECORDING` then. If the engine or a player fails,
the loop stops, the error shows on the card, and no restart is tried for 2 s (DESIGN).

Owned animations (both honour `accessibilityReduceMotion`):
- Button press: scale 0.97, 0.12 s spring; Reduce Motion: opacity 0.85.
- Tab switch: incoming page fades in 0.16 s, accent capsule slides (`matchedGeometryEffect`);
  Reduce Motion: instant swap.
Everything else is instant: lane tiles, source tiles, hero numbers, pills, the capture bar
appearing. No pulsing record dot, no numeric text transitions, no colour fades.

---

## 7. What makes this better than OpenCane

1. **The capture control never moves.** One `ORCaptureBar` slot above the tab bar: Start on Run when
   idle, Stop on every tab while recording, with the running time beside it. One
   identifier each, so tests and thumbs find it in the same place.
2. **One gauge grammar across the app.** Source health on Run uses the exact lane-tile anatomy (fill,
   number, word), so a judge who learns the Sense lanes can read the Run sources without being told.
3. **Honest without noise.** The main surface keeps only SIMULATED and "Advisory only"; the engineering
   qualifiers are spoken by VoiceOver and written once in Tools > About. The Run screen has no grey
   disclaimer at all.
4. **Abstain is a designed result.** "No call" has its own card, a neutral pill and a reason in plain
   words; it never looks like an error or a failure.
5. **Capability-aware pages.** Sense explains a phone without LiDAR and shows what the Anchor does
   instead (UWB, chirp), and Tools suggests the role from the hardware without assigning it.
6. **SIMULATED is visually unmistakable.** The only outlined pill in the system, reserved for
   simulated data, so a rehearsal fault or a simulator fixture can never pass for a live reading.

---

## 8. Acceptance checklist (simulator screenshots)

Run each in Dark and Light, and once at the largest accessibility text size (AX5), with
`--initial-tab` per tab and the fixtures in §9.

- [ ] Four tabs, custom bar, captions Run, Sense, Listen, Tools; selected tab has the accent capsule.
- [ ] No system grouped-list look anywhere: ivory/near-black grounds, flat cards with hairlines, no shadows.
- [ ] Run idle shows Start capture in the bottom bar; no other screen shows it.
- [ ] While recording, every tab shows the bar with RECORDING, records count and Stop capture.
- [ ] Exactly one element each with identifiers `startCapture` / `stopCapture`.
- [ ] While recording, Run shows the locked role pill instead of the role tiles; laptop fields in Tools are locked.
- [ ] Run hero shows "Uncertainty", a one-decimal number with "m", and a GO/SLOW/STOP slab; VoiceOver reads "one sigma, computed heuristic".
- [ ] Every coloured fill (tiles, badges, pills) has ink text and a word; no meaning is colour only.
- [ ] Sense SIMULATED fixture shows Left FAR, Center NEAR, Right NO DATA, numbers with "m", one SIMULATED outline pill, "Slow down." and "Advisory only".
- [ ] Sense on a no-LiDAR device shows the "No LiDAR on this phone" card and no grid, no red.
- [ ] Listen is a page (no sheet). Abstained fixture shows NO CALL and a plain reason; confident fixture shows three ranked rows as name and meter, no printed score (decided: the raw score is spoken only, a printed one reads as a probability), plus EXPERIMENTAL.
- [ ] Tools ends with "About these estimates"; no other screen carries a paragraph-length disclaimer.
- [ ] At AX5: nothing truncated with "...", hero clamps at 80 pt, source tiles stacked, lane tiles still three across, capture bar stacked.
- [ ] Increase Contrast: borders 3 pt, HC fills visibly brighter.
- [ ] VoiceOver (Accessibility Inspector): lane row and source row each read as one sentence; every button has a word label.
- [ ] No em dash or en dash character in any visible string (grep the source).
- [ ] `--assistant-smoke` still opens the assistant and starts loading.

---

## 9. Data gaps and engineering notes

Things this spec needs that do not exist today (owner: controllers, not the UI author):

| GAP | Proposed shape | Used by |
|---|---|---|
| `DemoController.runStartedAt: Date?` | set in `startRun()`, nil in `stopRun()` | Capture bar time |
| `ARSessionManager.lanes: ORLanes?` | `left`, `center`, `right` metres (Float, nil = no data) from the scene depth map, three vertical bands of the middle third | Sense lanes, hero, haptics |
| `ARSessionManager.depthReadiness: ORDepthReadiness` | `.off, .unsupported, .warmingUp, .ready, .stale, .interrupted` from `isRunning`, preflight, last valid depth timestamp, interruption delegate calls | Sense |
| `ORHaptics` | `isAvailable`, `obstacleHapticsOn` (UserDefaults), `play(.near/.stop/.clear)` | Sense haptics |
| `AudioBench` lifted to `ContentView` | one `@StateObject`, injected | Listen, Anchor Sense |
| `AudioBench.startedAt: Date?`, `chirpMode` published | | Listen recording |
| `AudioBench.result: ORAudioResult?` | `classes: [(label, score)]` ranked, `abstained: Bool`, `reason: String`, `rawInsectScore` | Listen results. Today only `rawInsectScore` and `decision = "uncertain"` exist, so every real result is the abstained state |
| UWB capability | `NISession.deviceCapabilities` | Tools This phone |
| Launch args | `--initial-tab <run|sense|listen|tools>`; simulator only (`#if targetEnvironment(simulator)`): `--simulated-lanes` (fixture left 2.4, center 1.1, right none, readiness `ready`, tagged SIMULATED), `--simulated-audio <confident|abstained>` (tagged SIMULATED) | Screenshots |

Notes:
- The AR session runs only during capture today, so Sense shows the `off` state when idle. If the team
  wants live lanes without recording, that is a controller change; this spec does not assume it.
- `ContentView` remains the only file the UI author owns for layout; new components go in a new
  `ORTheme.swift` next to a ported `Theme.swift` (CK names) and `TabBar.swift`.
- OpenPencil: one frame per state in §4 (ten frames plus Tools and the assistant), each in Dark and
  Light, plus one AX5 frame for Run recording and Sense live. Use the §2 hex values only.
