# OpenCane reference audit

Scope: read-only source audit for the authorized OpenRover workflow and module
reuse discussion. This audit imports no OpenCane app code. Root chooses any
later module adoption; preserve the source provenance with that change.

## Pinned source and provenance

PROVED/SOURCE: inspected the user's public [OpenCane repository](https://github.com/aritroBh/OpenCane)
at commit [`fe86e10835d5c15e4cc69f3ab00c7734947b9502`](https://github.com/aritroBh/OpenCane/commit/fe86e10835d5c15e4cc69f3ab00c7734947b9502),
committed October 4, 2026. Its history therefore predates this agriculture
hackathon. The inspected tree contains no LICENSE file. Public visibility alone
is not a license statement; record author and file provenance for any reuse.
The user's reuse authorization does not turn older work into event-generated
work. The organizer's event-code guidance remains in [TRUTH.md](../../TRUTH.md);
this audit makes no eligibility certification.

The existing graph identified the candidate modules; the findings below were
checked against their actual source. Source comments about measured behavior
are OpenCane claims, not OpenRover validation.

## Small shortlist and actual implementation

| Pattern | Pinned OpenCane reference | OpenRover decision/status |
|---|---|---|
| Task-focused navigation with large readable controls, visible status and accessible names | [ContentView](https://github.com/aritroBh/OpenCane/blob/fe86e10835d5c15e4cc69f3ab00c7734947b9502/ios/CaneKit/UI/ContentView.swift), [Theme](https://github.com/aritroBh/OpenCane/blob/fe86e10835d5c15e4cc69f3ab00c7734947b9502/ios/CaneKit/UI/Theme.swift) | DESIGN current Run/Listen/Tools layout reuses this project's actions through native SwiftUI tabs. Keep text labels and system Dynamic Type/colors. A custom tab renderer or copied theme framework adds no required capability. |
| Distinct action feedback with capability and lifecycle handling | [HapticPlayer](https://github.com/aritroBh/OpenCane/blob/fe86e10835d5c15e4cc69f3ab00c7734947b9502/ios/CaneKit/Haptics/HapticPlayer.swift) | DESIGN current source uses SwiftUI sensory feedback for role selection and recording start/stop. These are interface acknowledgments, not obstacle warnings, gate decisions or proof of physical vibration. Physical haptics remain UNTESTED. |
| Separate unsupported depth, warm-up, stale reports and interrupted sensing | [DepthReadiness](https://github.com/aritroBh/OpenCane/blob/fe86e10835d5c15e4cc69f3ab00c7734947b9502/ios/Logic/Sources/CaneKitLogic/DepthReadiness.swift) | Useful bounded follow-up if observed lifecycle defects require it. Existing ARKit capability checks and health states stay in place. Do not transplant a walking-route interlock as the treatment gate. Keep fresh same-frame facts and explicit timeout reasons if adopted. |
| Isolate depth processing from UI and reject invalid depth evidence | [DepthFrameProcessor](https://github.com/aritroBh/OpenCane/blob/fe86e10835d5c15e4cc69f3ab00c7734947b9502/ios/CaneKit/Depth/DepthFrameProcessor.swift) | Reference only for a later demonstrated gap. This app already acquires ARKit depth/confidence and optional mesh. OpenCane adds obstacle lanes, camera/gravity transforms, smoothing checks and cane-specific cue assumptions; that is not a drop-in cart-localization module. |

If richer haptic patterns become necessary, retain OpenCane's separation between
cue decisions and rendering, explicit stop/reset handling, and haptics-only
operation that does not reconfigure the microphone session. The current basic
feedback needs no custom engine or repeating obstacle loop.

## Phone pairing and scope

DESIGN pairing is iPhone 16 Pro as cart Brain and regular iPhone 17 as fixed
Anchor. [Apple's Brain specifications](https://support.apple.com/en-us/121031)
list LiDAR and Ultra Wideband; [regular Anchor specifications](https://support.apple.com/en-us/125089)
list Ultra Wideband without LiDAR. Runtime capability checks and explicit roles
remain authoritative. A regular Anchor is not required to provide scene depth.
The inspected role copy says which phone moves and which stays fixed, locks the
role during recording, and identifies depth support as capability rather than
accuracy. Physical pairing, ranging and haptic behavior remain UNTESTED.

Existing [ARKit acquisition](../../apps/ios/PocketNav/ARSessionManager.swift),
[health monitoring](../../apps/ios/PocketNav/HealthMonitor.swift), GPS/IMU,
[UWB session/token handling](../../apps/ios/uwb/UWBRanging.swift), acoustic
abstention and local text assistant remain this project's implementation.
OpenCane watch, cloud/family alerts, walking navigation, hazard labels and
obstacle thresholds are outside this change. No OpenCane performance claim
transfers to the cart or to the frozen localization evaluation.

Exit check: pinned source, minimal shortlist, actual reuse status and physical
limits are recorded. Source/build review and target-phone UI/accessibility QA
remain separate checklist items in [WORKING_TODO.md](../../WORKING_TODO.md).
