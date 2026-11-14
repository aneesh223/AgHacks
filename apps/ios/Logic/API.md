# RoverLogic API

Pure Swift, Foundation only. No ARKit, CoreHaptics or UIKit: `swift test` runs on a Mac.
Every threshold is DESIGN (chosen, not validated on the cart) unless stated otherwise.
Obstacle output is an operator advisory, not a validated safety function, and it gates nothing.

Run the tests: `cd apps/ios/Logic && swift test`

## Usage sketch (glue code, per ARFrame)

```swift
var readiness = DepthReadiness(sceneDepthSupported: ARWorldTrackingConfiguration.supportsFrameSemantics(.sceneDepth))
var nearHold = NearHold(); var scratch = [Float](); let decider = CueDecider()
var config = LaneConfig(); config.cameraHeightCm = 100            // measured cart mount height
readiness.start(at: now)                                        // capture started (depth on)

func onFrame(_ f: ARFrame, rotationRate: Float) {
    let trusted = LaneReport.isTrusted(rotationRate: rotationRate)
    let tracking: Bool = { if case .normal = f.camera.trackingState { return true }; return false }()
    guard let depth = f.smoothedSceneDepth ?? f.sceneDepth else {
        readiness.frame(.noDepth(at: f.timestamp, isTrusted: trusted, trackingNormal: tracking)); return
    }
    let geometry: LaneGeometry? = /* build from intrinsics + transform, see LaneGeometry doc; nil while tracking .notAvailable */ nil
    // lock depth.depthMap and depth.confidenceMap, then:
    var grid = LaneMath.computeLanes(depth: dBase, depthBytesPerRow: dStride, confidence: cBase,
                                     confidenceBytesPerRow: cStride, width: w, height: h,
                                     config: config, scratch: &scratch, geometry: geometry)
    grid = nearHold.apply(grid, trusted: trusted)
    let report = LaneReport(grid: grid, timestamp: f.timestamp, depthAvailable: true,
                            isTrusted: trusted, trackingNormal: tracking)
    let state = readiness.frame(report)                          // also call readiness.poll(at:) on a timer
    let advisory = ObstacleAdvisory.evaluate(report: report, readiness: state)   // advisory.line for the UI
    if let out = decider.update(report, now: report.timestamp) { haptics.render(out) }
}
// Status cues: if let out = decider.notify(.sourceQuarantined, now: t) { haptics.render(out) }
```

Player contract for `CueOutput`: `.play(cue)` stops the obstacle channel (including a loop) and
plays `cue.pattern`, looping every `loopInterval` when it is non-nil. `.updateLoop(cue)` keeps the
loop running and uses the new pattern from the next repetition. `.stop` stops the obstacle
channel. `.overlay(cue)` plays a one-shot status pattern on top without touching the obstacle
channel. `HapticEvent` maps 1:1 onto `CHHapticEvent` (transient, or continuous with duration).

## Public API

### Lanes (LaneMath.swift)

```swift
enum Lane: Int, CaseIterable { case left, center, right; var name: String }
enum LaneBandMode: String { case rows, metric }
struct LaneGeometry {
    var fx, fy, cx, cy, upX, upY, upZ: Float
    init(fx:fy:cx:cy:upX:upY:upZ:)
    static func pitchOnly(downDeg: Float, portrait: Bool = true, fx:fy:cx:cy:) -> LaneGeometry
    func heightGain(u: Int, v: Int) -> Float
    func heightCm(u: Int, v: Int, depthM: Float, cameraHeightCm: Float) -> Float
    var pitchDownDeg: Float
    static func downDegrees(cameraZColumnY: Float) -> Float
}
struct LaneConfig {            // all DESIGN
    static let minValidDepthM: Float        // 0.05
    var rotateForPortrait = true, mirrorLeftRight = false
    var minConfidence: UInt8 = 1, groundSkipFraction: Float = 0.25, subsampleStep = 4
    var minSamplesPerLane = 8, percentile: Float = 0.10, minValidFraction: Float = 0.10
    var closeOverrideThresholdM: Float = 0.35
    var cameraHeightCm: Float = 95, floorMaxHeightCm: Float = 25
    var ceilingHeightCm: Float = 200, coverageRangeCm: Float = 150
}
struct LaneReading {
    var distance: Float            // m, .infinity = nothing in the band
    var validFraction, blindFraction: Float
    var covered, hasData, held: Bool
    init(distance:validFraction:blindFraction:covered:hasData:held:)
    static let noData: LaneReading
    var effectiveDistance: Float   // .infinity when !hasData
    var displayDistance: String    // "--" no data, "clear", or "1.3 m"
}
struct LaneGrid { var left, center, right: LaneReading; var bandMode; subscript(Lane); static let noDepth }
enum LaneMath {
    static func computeLanes(depth: UnsafeRawPointer, depthBytesPerRow: Int, confidence: UnsafeRawPointer?,
                             confidenceBytesPerRow: Int, width: Int, height: Int, config: LaneConfig = .init(),
                             scratch: inout [Float], geometry: LaneGeometry? = nil) -> LaneGrid
    static func computeLanes(depth: [Float], confidence: [UInt8]?, width: Int, height: Int,
                             config: LaneConfig = .init(), geometry: LaneGeometry? = nil) -> LaneGrid
}
```

Rules: a sample is valid if finite, above 0.05 m and confidence >= 1 (or closer than 0.35 m,
where saturation drops confidence). 0, NaN or <= 0.05 m is blind. Far low confidence is rejected.
Lane distance = 10th percentile of band samples, `.infinity` under 8 samples. Metric mode (with
`geometry`) keeps samples 25 cm to under 200 cm above the ground: the floor seen by a tilted
LiDAR and the canopy are dropped. A lane is uncovered when fewer than 8 rays reach that band at
1.5 m. `hasData` = covered and (a finite distance or validFraction >= 0.10). `blindFraction`
is taken over rays nominally in the band: blind rays out of blind plus every valid return on
them, floor and canopy returns included, so one blind ray over an empty floor is not a blind lane. Rows mode (no pose)
skips the bottom 25 percent of the image instead.

Lane orientation. Metric mode follows the phone's real orientation: the lane axis is the image
axis most perpendicular to gravity and its left to right direction comes from the world-up
vector in `LaneGeometry`, so upright portrait, upside-down portrait and both landscapes report
the operator's true left, center and right. When the in-image part of world-up is under
`LaneConfig.minLevelAxisUp` (0.26, DESIGN: camera within about 15 deg of straight down or up)
every lane is uncovered (NO DATA). `rotateForPortrait` is ignored in metric mode (redundant
there). `mirrorLeftRight` still swaps after mapping in both modes; the upside-down mount it used
to compensate is now automatic, so leave it false. Rows mode (no pose yet, the first frames of a
session) still assumes an upright portrait phone (`rotateForPortrait = true`); its left and
right are wrong for any other orientation until ARKit has a pose. A phone rolled near 45 deg
cuts lanes along one image axis, so the lane strips are diagonal in the world (DESIGN limit).
No glue change: build `LaneGeometry` from the ARKit intrinsics and transform as before.

### Point-blank hold (NearHold.swift)

```swift
struct NearHoldConfig { var blindFraction: Float = 0.5, armBelowM: Float = 0.6, pointBlankM: Float = 0.1 }
struct NearHold { init(config:); mutating func reset(); mutating func apply(_ grid: LaneGrid, trusted: Bool = true) -> LaneGrid }
```

### Report and tiles (LaneReport.swift)

```swift
struct LaneReport {
    static let maxTrustedRotationRate: Float            // 0.6 rad/s, DESIGN
    static func isTrusted(rotationRate: Float) -> Bool
    var grid: LaneGrid; var timestamp: TimeInterval
    var depthAvailable, isTrusted, trackingNormal: Bool
    init(grid:timestamp:depthAvailable:isTrusted: = true, trackingNormal: = true)
    static func noDepth(at:isTrusted:trackingNormal:) -> LaneReport
    var nearestLane: Lane?; var nearestDistance: Float; var lanesWithData: Int; var minValidFraction: Float
}
struct TileThresholds {
    var clearAtOrAbove, farAtOrAbove, nearAtOrAbove: Float
    init()                         // == .cart
    static let cart                // 3.0 / 1.5 / 0.8, DESIGN (OpenRover spec), the app default
    static let openCane            // 2.0 / 1.2 / 0.7, DESIGN (OpenCane), kept for provenance
}
enum TileLevel: CaseIterable {
    case clear, far, near, urgent, noData
    static func level(distance: Float, hasData: Bool, thresholds: TileThresholds = .cart) -> TileLevel
    static func level(for: LaneReading, thresholds: TileThresholds = .cart) -> TileLevel
    var word: String               // CLEAR, FAR, NEAR, STOP, NO DATA
}
struct PublishGate { static let toleranceSeconds = 0.004; var maxRate: Double; mutating func shouldPublish(at:) -> Bool }
```

Cart tile ladder (default): STOP under 0.8 m, NEAR 0.8 to 1.5 m, FAR 1.5 to 3.0 m, CLEAR at 3.0 m
and above; NO DATA shows "--" as its distance.

### Readiness (DepthReadiness.swift)

```swift
enum DepthReadinessState: CaseIterable { case unsupported, off, warmingUp, ready, stale, interrupted, timedOut; var word: String }
struct DepthReadiness {
    struct Configuration { var requiredFrames = 3, maxFrameGap = 0.5, warmupTimeout = 5.0, staleAfter = 1.0 }  // DESIGN
    enum TimeoutReason: String { case depthMissing, trackingLimitedDepthLive, depthUnsteady }
    init(sceneDepthSupported: Bool, configuration: Configuration = .init())
    var state; var consecutiveFrames: Int; var timeoutReason: TimeoutReason?
    mutating func start(at:) / stop() / interrupt() / resume(at:) / poll(at:)
    mutating func frame(at:trackingNormal:depthAvailable:trusted:) / frame(_ report: LaneReport, at: = nil)
}
```

`off` is the idle state: the AR session only runs during capture. `start` opens a 5 s warm-up
window; 3 qualifying frames (tracking normal, depth, trusted) within 0.5 s of each other give
`ready`; 1.0 s without a qualifying frame gives `stale`; a fresh run recovers from `stale` and
`timedOut`. `interrupt` ignores frames until `resume`, which opens a fresh window.

### Cues (CueDecider.swift, CuePatterns.swift)

```swift
enum CueKind: CaseIterable { case clear, obstacleCenter, obstacleLeft, obstacleRight, sourceQuarantined,
    sourceRecovered, guidanceGo, guidanceSlow, guidanceStop, captureStarted, captureStopped; var isObstacle: Bool }
struct HapticEvent { enum Kind { case transient, continuous }; var kind; var relativeTime: TimeInterval
    var intensity: Float; var sharpness: Float; var duration: TimeInterval }
struct HapticPattern { var events: [HapticEvent]; var loopInterval: TimeInterval?; var totalDuration: TimeInterval }
enum CuePatterns { static func pattern(for: CueKind, distance: Float? = nil) -> HapticPattern }
struct HapticCue { var kind: CueKind; var pattern: HapticPattern; var distance: Float?; init(_ kind:, distance: = nil) }
enum CueOutput { case play(HapticCue), updateLoop(HapticCue), stop, overlay(HapticCue) }
enum GuidanceLevel { case go, slow, stop }
enum CartEvent { case sourceQuarantined, sourceRecovered, guidanceChanged(GuidanceLevel), captureStarted, captureStopped }
struct CueThresholds {         // all DESIGN
    var center: Float = 1.5, centerNear: Float = 0.5, side: Float = 1.2, hysteresis: Float = 0.15
    var minChangeInterval = 0.4, repeatInterval = 1.0, nearDropoutHoldSeconds = 1.5
    var nearDropoutArmBelowM: Float = 0.7, cuedLanes: Set<Lane> = [.center], statusRepeatInterval = 1.0
    init()                         // == .cart
    static let cart                // center 1.5 (the cart NEAR boundary), centre lane only, the app default
    static let openCane            // center 2.0, all three lanes cued (OpenCane), kept for provenance
}
enum GeigerRate { static func hertz(distance: Float) -> Double }   // clamp(4 / d, 2, 8)
final class CueDecider {
    init(thresholds: CueThresholds = .init()); var thresholds; var active: CueKind; var lastGuidance: GuidanceLevel?
    func update(_ report: LaneReport, now: TimeInterval) -> CueOutput?
    func notify(_ event: CartEvent, now: TimeInterval) -> CueOutput?
    func reset()
}
```

Obstacle cues play for the center lane only by default (cart spec); `.openCane` restores
OpenCane's three-lane behavior and 2.0 m centre loop. Cart default: the centre loop starts under
1.5 m, the NEAR tile boundary (`cartCentreLoopStartsAtTheNearTileBoundary`), so it starts when the
centre tile turns NEAR or STOP and stops once the centre recedes past 1.65 m. Zones enter below the
threshold and clear 0.15 m beyond it; changes are at least 0.4 s apart; a side cue re-fires at
most once per second; a lane dropping out (no data) after a reading under 0.7 m stays active for
1.5 s. A lane that has data and no obstacle (distance infinite, `hasData` true) is a confirmed
clear and leaves its zone at once; the dropout hold applies only to unavailable readings.
Untrusted, tracking-limited (`trackingNormal == false`) and no-depth reports freeze the decider:
no start, no change, no clear. Status cues fire at most once per second per
kind; an unchanged guidance level is ignored.

### Device profile (DeviceProfile.swift)

```swift
struct DeviceCapabilities { var sceneDepthSupported, uwbSupported, hapticsSupported: Bool; var modelIdentifier: String? }
enum DeviceRole: CaseIterable { case brain, anchor; var title: String }
struct FeatureAvailability { var obstacleLanes, obstacleHaptics, statusHaptics, uwbRanging: Bool }
struct DeviceProfile {
    static let choiceNote: String      // "Suggestion only. The operator chooses the role."
    init(capabilities:); let features; let suggestedRole: DeviceRole; let roleReason: String
    let notes: [String]; let deviceName: String
}
enum DeviceModelNames { static func friendlyName(for: String?) -> String? }   // ASSUMED mapping, display only
```

### Advisory (ObstacleAdvisory.swift)

```swift
enum ObstacleAdvisory {
    enum NoDepthReason { case unsupported, off, warmingUp, stale, interrupted, notReady, noFrame,
                         untrusted, trackingLimited, laneNotSeen(Lane) }
    case noDepth(NoDepthReason), pathClear, obstacleAhead(lane: Lane, distance: Float, level: TileLevel), pathBlocked(distance: Float)
    static let disclaimer: String
    static func evaluate(report: LaneReport?, readiness: DepthReadinessState, thresholds: TileThresholds = .cart) -> ObstacleAdvisory
    var line: String   // "Path clear", "Obstacle ahead: left lane, 1.4 m", "Path blocked: 0.6 m ahead", "No depth: warming up"
}
```

Blocked = center lane at STOP, or all three lanes at NEAR or STOP. Clear needs all three lanes seen.

The advisory judges only a qualified frame. Readiness can stay `ready` for up to `staleAfter`
(1.0 s, DESIGN) across rejected frames, so `evaluate` also requires the current report to have
`isTrusted` and `trackingNormal`; otherwise it returns `.noDepth(.untrusted)` ("No depth: moving
too fast") or `.noDepth(.trackingLimited)` ("No depth: tracking limited"), never "Path clear".
Glue: pass the same report you just fed to `readiness.frame(_:)`, every frame. If that line
flickers during turns, the glue may keep showing the last qualified advisory, marked as held,
until readiness leaves `ready`; it must not show a verdict computed from a rejected frame.

## Cue pattern table (all DESIGN)

T = transient, C = continuous. Times and durations in seconds; I = intensity, S = sharpness.

| Kind | Events | Source |
|---|---|---|
| obstacleCenter | 1 T, S 0.6, I 0.6 at 2.0 m rising to 1.0 at 0.5 m; loops every 1 / clamp(4 / d, 2, 8) s | OpenCane Geiger loop |
| obstacleLeft | 2 T at 0, 0.12; I 0.9, S 0.5 | OpenCane left |
| obstacleRight | 3 T at 0, 0.10, 0.20; I 0.9, S 0.5 | OpenCane right |
| sourceQuarantined | 4 T at 0, 0.07, 0.14, 0.21; I 1.0, S 0.3 (heavy, dull) | OpenCane ground-hazard alarm |
| sourceRecovered | T at 0 (I 0.5, S 0.8), T at 0.15 (I 1.0, S 0.8): rising pair | new |
| guidanceGo | C 0 for 0.2; I 0.75, S 0.15 | new, OpenCane soft-buzz style |
| guidanceSlow | C 0 for 0.35, C 0.53 for 0.35; I 0.75, S 0.15 | OpenCane turn-right buzzes |
| guidanceStop | C 0 for 0.8; I 1.0, S 0.5 (long, strong) | new |
| captureStarted | C 0 for 0.12, C 0.30 for 0.4 (short, long); I 0.75, S 0.15 | new |
| captureStopped | C 0 for 0.4, C 0.58 for 0.12 (long, short); I 0.75, S 0.15 | new |

Obstacle cues are crisp transients; status cues are soft continuous buzzes except quarantine
(heavy taps) and recovery (rising taps). Every pattern is under 1 s and pairwise distinct (tested).
Distinct by construction; nobody has felt them on the cart yet.

## Provenance

Source: OpenCane (repo aritroBh/OpenCane, commit fe86e10, author Aritro Bhattacharjee; predates
this hackathon). Only the algorithms below were extracted; the 52-file dependency closure was not.

| OpenCane file | RoverLogic file | What was cut or changed |
|---|---|---|
| CaneKitLogic/LaneMath.swift | LaneMath.swift | Head and torso bands merged into one 25 to 200 cm band (ceiling new); centre window (mesh names) cut; valid fraction and `hasData` added |
| CaneKitLogic/LaneReport.swift | LaneReport.swift | ObstacleClass, MeshHit, GroundHazard, ambient lux, MountTilt, HeadCoverNotice, noCover cut; TileThresholds presets added; PublishGate kept |
| CaneKitLogic/NearHold.swift | NearHold.swift | Six cells to three lanes; cold-start rule cut (no-history blind lane is NO DATA instead) |
| CaneKitLogic/DepthReadiness.swift | DepthReadiness.swift | Route-start gate became a continuous state machine (unsupported, off, stale, interrupted added; recovery after timeout); DepthFrameContinuity cut |
| CaneKitLogic/CueDecider.swift | CueDecider.swift | Head band, HeadGate, head episodes, watch wire format cut; patterns as data; `cuedLanes` (center only default); `notify` status cues new |
| CaneKit/Haptics/HapticPlayer.swift (patterns only) | CuePatterns.swift | Pattern values moved out of the CoreHaptics player into data; status patterns new |
| CaneKitLogic/CueProfile.swift | (none) | Cut: verbosity levels, indoor/outdoor, sign phrases and names are cane speech features |
| CaneKitLogic/DepthSnapshot.swift | (none) | Cut: Vision bounding-box distances |
| Tests: LaneMathTests, LaneGeometryTests, NearHoldTests, DepthReadinessTests, CueDeciderTests | same names | Trimmed to what was extracted; new tests for everything new |
| (new) | DeviceProfile.swift, ObstacleAdvisory.swift, CuePatternTests, DeviceProfileTests, ObstacleAdvisoryTests, LaneReportTests | New for OpenRover |

Not ported, possibly useful later: GroundHazardDetector (drop-offs and holes from LiDAR),
ARKit mesh classification names, the head (overhang) band, the cold-start caution rule, and a
maximum depth range clamp (OpenCane's GroundSampler used 4.5 m; LaneMath never had one).

## Spec update (coordinator addendum, same commit)

Added after the first draft and before commit: `TileThresholds.cart` (0.8 / 1.5 / 3.0, the
default) next to `TileThresholds.openCane` (0.7 / 1.2 / 2.0); the `off` readiness state (replaces
the earlier `idle`); "--" as the no-data distance text (`LaneReading.displayDistance`);
`CueThresholds.cuedLanes` defaulting to center only, pinned by `cartDefaultCuesTheCentreLaneOnly`.

## Review fixes (follow-up commit after caa1b1d)

Three P2 findings from an outside review (Codex CLI), each reproduced first by a failing test
in `ReviewFindingsTests.swift` (SYNTHETIC scenes): the advisory now rejects untrusted and
tracking-limited frames; metric `blindFraction` counts floor and canopy returns as readable;
`CueDecider` no longer applies the dropout hold to a lane with data and no obstacle.

## Orientation and tracking fixes (follow-up commit)

Two gaps from reviews of the on-device path, each reproduced first by a failing SYNTHETIC test
in `OrientationTests.swift`: metric lanes now follow the phone's orientation (four rolls tested);
`CueDecider.update` now freezes on tracking-limited reports like untrusted ones.
