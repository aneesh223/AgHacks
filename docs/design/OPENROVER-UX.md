# OpenRover design file: index

`openrover.fig` is the visual twin of the merged minimal app (`MINIMAL-PASS.md` and
`OPENROVER-DESIGN-SPEC.md`). Each frame uses the same words, pills and card structure as the shipped
screen, checked against simulator screenshots taken during the port (not kept in the repository;
`tools/ios/screenshots.sh` retakes them). If the app and the file disagree, the app wins
and the file gets fixed. Every frame is a DESIGN mockup, not a device screenshot.

## What is in the file

| Page | Contents |
|---|---|
| Screens / Dark | 18 frames, Dark: the primary demo look |
| Screens / Light | The same 18 frames, Light |
| Components | Every component in its minimal form, Dark and Light side by side. Each specimen is an OpenPencil component |
| Tokens | Colour table (light, dark, light HC, dark HC), ink contrast on the ladder, type scale, spacing, radius, metrics |
| App icon | The 1024 pt mark plus 180, 120, 60 and 40 px previews |

Variables: collection `CKColor` (15 colours, modes Light, Dark, Light HC, Dark HC), plus `CKSpacing`,
`CKRadius` and `CKMetrics`. Screen fills are literal hex values that match the variables. OpenPencil
variable modes apply to the whole document, so binding them would force every frame into one theme.

Frames, 402 x 874 pt, in Dark and in Light. "Screenshot" names the file each frame was checked
against. Frames marked (spec) have no screenshot and follow `MINIMAL-PASS.md`.

| # | Frame | Screenshot |
|---|---|---|
| 01 | Run, idle | `run-idle-*` |
| 02 | Run, recording | `run-recording-*` |
| 03 | Run, recording, sensors live (spec) | none |
| 04 | Sense, live (SIMULATED lanes) | `sense-live-*` |
| 05 | Sense, warming up (spec) | none |
| 06 | Sense, no LiDAR, role Brain | `sense-off-*` |
| 07 | Listen, idle | `listen-idle-*` |
| 08 | Listen, recording (spec) | none |
| 09 | Listen, result confident | `listen-confident-*` |
| 10 | Listen, result abstained | `listen-abstained-*` |
| 11 | Listen, audio not saved | `shots-below/listen-unsaved-*` |
| 12 | Local assistant (pushed, no tab bar) | `shots-below/assistant-*` |
| 13 | Tools | `tools-*` |
| 14 | Tools, two rows open (This phone, Diagnostics) | `shots-below/tools-light` |
| 15 | AX5: Run, recording | `run-recording-ax5` |
| 16 | AX5: Sense, live | `sense-live-ax5` |
| 17 | AX5: Listen, result confident | `listen-confident-ax5` |
| 18 | AX5: Tools | `tools-ax5` |

Values follow the screenshots: a simulator with no sensors, so GPS SEARCHING, LOCAL LOG, an
uncertainty of `--` with STOP and NO DATA tiles, and a recording time of 00:01. The phone has no
LiDAR, so Anchor is the suggested tile. Frame 03 shows the same hero with device values instead:
0.1 m with GO, source words OK, OK and WEAK, LAPTOP CONNECTED and UWB RANGING, at a recording time of
02:14. AX5 frames show only the top of each screen, as the AX5 screenshots do.

## Exports

- `openrover-preview.png`: the dark board. This is the one to open first.
- `openrover-preview.svg`: the same board as an SVG that wraps the PNG render. OpenPencil 0.13's vector
  SVG export draws each text on a single line and drops frame corner clipping.
- Not in the repository: the light board, per-frame PNG exports, the contrast audit and the scripts
  that built the file. Re-export them from `openrover.fig` with OpenPencil when needed.

## Where the file follows the app over the cut list

- Listen confident still shows the `EXPERIMENTAL` pill. `MINIMAL-PASS.md` 3.6 cuts it, but the app shows it.
- At AX5, Sense lane tiles become full-width rows, as spec 4.4.1 says (spec 3.2 still says "stays three across"). Tab captions stay visible at AX5. The capture bar keeps near default type and stacks.
- The SIMULATED tag sits at the start of the pill row on Sense and on the confident result, and at the trailing end of the "No call" line on the abstained result.

## How it was verified

- Each frame was exported at 2x and laid side by side with its screenshot. Wording, pills, card order and spacing were compared by eye.
- Contrast audit: 650 text layers on the screens, with alpha and layer opacity composited. 646 reach at least 4.5:1. The other 4 are the Address field placeholder "192.168.1.20" (3.5:1 dark, 2.6:1 light), drawn dim as in the app. WCAG does not cover placeholder text, but it is the dimmest text on the screen.
- `openpencil lint --preset accessibility`: 0 contrast errors. There are 25 `min-text-size` hits, all the 11 pt lane tile level words (the spec's caption2 exception). There are 778 `touch-target-size` hits, all on non-interactive icons, badges and shapes.
- No em dash or en dash appears in any text layer or in this file. `--` appears only as the no-data value.

## Ownership and limits (unchanged)

Controllers own capture, role locks, streaming, persistence, audio and model policy. The UI author
owns layout. Root owns signing, physical handset operation, review and Git integration. These mockups
and any simulator screenshot prove nothing about physical microphone capture, ranging, local model
generation, haptic feel, thermal stability or field readiness. Do not add such claims here.
