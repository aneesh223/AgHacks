# OpenRover native workflow

Owner: native UI author. Scope: `ContentView.swift`, editable OpenPencil design, and the existing app icon asset. Controllers continue to own capture, role locks, streaming, persistence, audio and model policy.

## Intent and reference

The previous screen placed setup, live instruments, protocol statistics and experimental tools in one long column. The new native navigation separates the operator's tasks:

| Tab | Main task | Existing action |
|---|---|---|
| Run | Choose the phone role, optionally configure a laptop, then capture | `startRun()` and `stopRun()` |
| Listen | Open raw audio capture and chirp diagnostics | `AudioBenchView` |
| Tools | Share the log, open the local text assistant, inspect diagnostics or simulated faults | Existing share link, assistant sheet and controller bindings |

[OpenCane's design document](https://github.com/aritroBh/OpenCane/blob/main/docs/design.md) and [root UI source](https://github.com/aritroBh/OpenCane/blob/main/ios/CaneKit/UI/ContentView.swift) were reviewed as DESIGN inspiration only. The relevant patterns are a small set of large worded actions, task navigation, legible system text, and advanced instruments separated from the main activity. No OpenCane code, assets, theme constants, models, navigation implementation or capabilities were imported. This is original event work using existing OpenRover controllers and native SwiftUI.

## Screen behavior

Run starts with the explicit Brain/cart or Anchor/fixed role. The optional laptop disclosure says whether the address is blank or configured. Blank means a local log, not a failed required connection. The same saved host and receiver port bindings remain in use. A keyboard Done action dismisses the address and port keyboards.

Start capture is the primary action. While recording, Stop capture stays visible on every tab. The active Run screen leads with the COMPUTED one-sigma heuristic and its unvalidated status. Source guidance is labeled as a heuristic, not treatment permission. Camera preview and source health follow. Capture setup remains inspectable; role and connection fields are locked until capture stops.

Listen opens the existing audio sheet. It does not claim echo ranging, calibrated distance or pest identification. Tools keeps the existing assistant disabled during capture, preserves share access whenever a log URL exists, and collapses protocol diagnostics and explicitly SIMULATED rehearsal faults. The existing `--assistant-smoke` opt-in still presents the assistant sheet.

## Native presentation and accessibility

System foreground and grouped background colors follow light and dark appearance. Text uses semantic Dynamic Type fonts; changing live numbers use tabular digits. Meaning is written in words rather than color alone. Source-state badges use primary text on a subtle state tint. The native role menu accommodates long labels without a fixed segmented-control width. Scene-depth capability is queried from ARKit and displayed as capability only. The suggested phone pairing does not assign roles automatically; UWB explicitly requires the laptop token relay. Native selection and capture start/stop sensory feedback use the existing iOS floor. Physical haptic behavior remains UNTESTED.

DESIGN minimum tap target: 44 pt. Primary actions have a larger minimum height and grow with their content. Scroll views preserve content at larger text sizes; the capture action occupies a safe-area inset rather than a position in the scrolling diagnostics. Native tabs, disclosures, sheets, text fields and share UI retain their accessibility behavior. The new connection fields have explicit accessibility labels. No motion carries state.

The icon is an original editable OpenPencil vector of a push cart, phone and illustrative field rows. Its export is opaque and uses the already configured app icon asset catalog. It does not depict measured hardware geometry.

## Design artifacts

- `openrover.fig`: editable native workflow states and original app-mark page. All frames are DESIGN mockups, not device screenshots.
- `openrover-preview.svg`: exported workflow board.
- `apps/ios/Assets.xcassets/AppIcon.appiconset/OpenRover.png`: exported original app mark.

The mockup's example state is illustrative. Runtime values, permissions, model status and stream failures come from the existing implementation.

## Verification and limits

The settled isolated simulator build passed with the updated source and original app icon. The app was installed and launched on the dedicated simulator, and the normal light Run screen was visually inspected. Interaction, larger-text and dark-mode review are recorded separately by root. OpenPencil export was rendered and visually inspected, including dark appearance and a larger-text design state; design lint reports no contrast errors.

Planned actual simulator review on the dedicated iPhone Pro simulator:

- [x] Native Run, Listen and Tools navigation and idle primary-action visibility.
- [x] Native Brain/Anchor selection and optional laptop address/port entry/focus. Active recording locks were reviewed in source; runtime capture remains separate.
- [ ] Start/Stop plumbing and log sharing. Simulated capture is not physical sensor proof.
- [x] Native idle audio/assistant sheets and Done dismissal. The never-loaded assistant regression passes after nil-model cleanup guard; active-capture guard was reviewed in source.
- [x] Actual normal/light/dark/largest-text Run screenshots inspected, plus native connection keyboard dismissal. This is not a complete accessibility audit.
- [ ] Explicit smoke argument still opens the assistant.

Root owns signing, physical handset operation, independent review, shared evidence and Git integration. A simulator build or screenshot does not prove physical microphone capture, ranging, local model generation, thermal stability or field readiness. Do not add such claims to this design document.

COMPUTED final standalone native XCTest run from the checked-in runner passed
both tests without failures. It never started capture, emitted sound or loaded
a model. Actual device model generation is recorded separately in
[the benchmark](../verification/phone-local-model.json). Signed physical app
build, installation and normal launch also passed after the idle-close fix.
