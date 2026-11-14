// Ported from OpenCane ios/Logic/Sources/CaneKitLogic/CueDecider.swift (commit fe86e10),
// author Aritro Bhattacharjee (repo aritroBh/OpenCane, predates this hackathon).
// Changed: head band, HeadGate and head episodes removed; outputs carry renderable patterns;
// switching from the centre loop to a side cue is a `.play` that replaces the loop (OpenCane
// relied on the player); lanes to cue are configurable with centre only as the cart default;
// cart status cues (`notify`) added on the same rate-limit mechanism.
//
// Obstacle rules: priority center > left > right among `cuedLanes`. A zone enters below its
// threshold and clears only `hysteresis` beyond it. Cue changes are at least
// `minChangeInterval` apart. A side cue re-fires at most once per `repeatInterval`, also when it
// returns after a change or a clear; the continuous centre loop is exempt. Untrusted, tracking-limited
// or no-depth reports freeze all state. A lane that drops out (no data) right after a reading under
// `nearDropoutArmBelowM` stays active for `nearDropoutHoldSeconds` (point-blank saturation).
//
// Times are caller-supplied seconds on one monotonic clock and must not go backwards.
// Not Sendable: exactly one owner (the main actor in the app) drives it.

import Foundation

/// Cue identity. `clear` = nothing playing on the obstacle channel.
public enum CueKind: String, Sendable, Equatable, Hashable, CaseIterable {
    case clear
    case obstacleCenter, obstacleLeft, obstacleRight
    case sourceQuarantined, sourceRecovered
    case guidanceGo, guidanceSlow, guidanceStop
    case captureStarted, captureStopped

    /// True for the three obstacle-channel kinds.
    public var isObstacle: Bool {
        self == .obstacleCenter || self == .obstacleLeft || self == .obstacleRight
    }

    static func obstacle(_ lane: Lane) -> CueKind {
        switch lane {
        case .left: return .obstacleLeft
        case .center: return .obstacleCenter
        case .right: return .obstacleRight
        }
    }
}

/// A cue ready to render: its kind, its pattern and (centre loop only) the distance it encodes.
public struct HapticCue: Sendable, Equatable {
    public var kind: CueKind
    public var pattern: HapticPattern
    /// Metres, for `.obstacleCenter`; nil otherwise.
    public var distance: Float?

    /// Builds the cue with its pattern from `CuePatterns`.
    public init(_ kind: CueKind, distance: Float? = nil) {
        self.kind = kind
        self.distance = distance
        self.pattern = CuePatterns.pattern(for: kind, distance: distance)
    }
}

/// What the player should do.
public enum CueOutput: Sendable, Equatable {
    /// Obstacle channel: stop whatever it plays (including a loop), then play this cue
    /// (looping when its pattern has a `loopInterval`).
    case play(HapticCue)
    /// Obstacle channel: the loop keeps running; use this pattern from its next repetition.
    case updateLoop(HapticCue)
    /// Obstacle channel: stop.
    case stop
    /// Status channel: play this one-shot on top; do not touch the obstacle channel.
    case overlay(HapticCue)
}

/// Source guidance level for the guidance cues.
public enum GuidanceLevel: String, Sendable, Equatable, CaseIterable {
    case go, slow, stop
}

/// Cart status events the decider turns into status cues.
public enum CartEvent: Sendable, Equatable {
    case sourceQuarantined
    case sourceRecovered
    case guidanceChanged(GuidanceLevel)
    case captureStarted
    case captureStopped

    var kind: CueKind {
        switch self {
        case .sourceQuarantined: return .sourceQuarantined
        case .sourceRecovered: return .sourceRecovered
        case .guidanceChanged(.go): return .guidanceGo
        case .guidanceChanged(.slow): return .guidanceSlow
        case .guidanceChanged(.stop): return .guidanceStop
        case .captureStarted: return .captureStarted
        case .captureStopped: return .captureStopped
        }
    }
}

/// Zone distances (m) and timing gates (s) for `CueDecider`. All DESIGN, not validated on a cart.
/// The default is the cart preset (`.cart`): OpenCane's cane values (docs/design.md 5.2) except
/// `center`, which starts the loop at the cart tile ladder's NEAR boundary. `.openCane` keeps the
/// cane values. `cuedLanes` and `statusRepeatInterval` are new.
public struct CueThresholds: Sendable, Equatable {
    /// DESIGN. Centre lane closer than this starts the approach loop. Cart: 1.5 m, the
    /// `TileThresholds.cart` NEAR boundary, so the loop starts when the centre tile turns NEAR or
    /// STOP (it stops `hysteresis` beyond it). OpenCane: 2.0 m.
    public var center: Float = 1.5
    /// DESIGN. Floor for the loop's distance, so the rate tops out at 8 Hz.
    public var centerNear: Float = 0.5
    /// DESIGN. Side lane closer than this starts a side cue.
    public var side: Float = 1.2
    /// DESIGN. Extra distance an obstacle must recede before its zone clears.
    public var hysteresis: Float = 0.15
    /// DESIGN. Minimum seconds between obstacle cue changes.
    public var minChangeInterval: TimeInterval = 0.4
    /// DESIGN. Minimum seconds before the same side cue fires again.
    public var repeatInterval: TimeInterval = 1.0
    /// DESIGN. Seconds an active zone survives a dropout after a near reading.
    public var nearDropoutHoldSeconds: TimeInterval = 1.5
    /// DESIGN. The dropout hold arms only after a reading under this (OpenCane: centerNear + 0.2).
    public var nearDropoutArmBelowM: Float = 0.7
    /// DESIGN, OpenRover design spec. Lanes that play obstacle cues. Cart default: centre only.
    /// OpenCane cued all three (`Set(Lane.allCases)`).
    public var cuedLanes: Set<Lane> = [.center]
    /// DESIGN, new for OpenRover. Minimum seconds before the same status cue kind fires again.
    public var statusRepeatInterval: TimeInterval = 1.0

    /// The cart preset (the app default).
    public init() {}

    /// DESIGN, lead decision for OpenRover: centre loop from 1.5 m (NEAR), centre lane only.
    public static let cart = CueThresholds()

    /// DESIGN, OpenCane's cane values (CueDecider.swift at fe86e10), kept for provenance:
    /// centre loop from 2.0 m and all three lanes cued.
    public static let openCane: CueThresholds = {
        var t = CueThresholds()
        t.center = 2.0
        t.cuedLanes = Set(Lane.allCases)
        return t
    }()
}

/// Geiger rate for the centre approach loop: clamp(4 / distance, 2, 8) Hz; 2 Hz for
/// non-finite or <= 0. DESIGN (OpenCane).
public enum GeigerRate {
    public static func hertz(distance: Float) -> Double {
        guard distance.isFinite, distance > 0 else { return 2 }
        return min(8, max(2, 4.0 / Double(distance)))
    }
}

/// Lane reports in, haptic cues out. Owned by one actor.
public final class CueDecider {

    public var thresholds: CueThresholds
    /// The obstacle cue currently playing (`.clear` = none).
    public private(set) var active: CueKind = .clear
    /// The last guidance level that actually fired; nil before the first.
    public private(set) var lastGuidance: GuidanceLevel?

    private var lastChange: TimeInterval = -.infinity
    private var lastFired: [CueKind: TimeInterval] = [:]
    private var zoneActive: [Lane: Bool] = [.left: false, .center: false, .right: false]
    private var lastNearDistance: [Lane: Float] = [:]
    private var lastNearTime: [Lane: TimeInterval] = [:]

    public init(thresholds: CueThresholds = CueThresholds()) {
        self.thresholds = thresholds
    }

    /// Forget everything except `thresholds`. Emits nothing: the caller must also stop the player.
    public func reset() {
        active = .clear
        lastGuidance = nil
        lastChange = -.infinity
        lastFired.removeAll()
        lastNearDistance.removeAll()
        lastNearTime.removeAll()
        for k in zoneActive.keys { zoneActive[k] = false }
    }

    /// Feed one report.
    /// - Returns: `.play`, `.updateLoop`, `.stop`, or nil (nothing new, or held by a gate).
    public func update(_ r: LaneReport, now: TimeInterval) -> CueOutput? {
        // Freeze (no start, no change, no clear) on any report the readiness and advisory rules
        // reject: no depth, failed motion gate, or tracking not normal.
        guard r.depthAvailable, r.isTrusted, r.trackingNormal else { return nil }

        for lane in Lane.allCases {
            let enter = lane == .center ? thresholds.center : thresholds.side
            if thresholds.cuedLanes.contains(lane) {
                updateZone(lane, distance: r.grid[lane].effectiveDistance, hasData: r.grid[lane].hasData,
                           enter: enter, now: now)
            } else {
                zoneActive[lane] = false
            }
        }

        let centerD = r.grid.center.effectiveDistance
        let effCenterD = centerD.isFinite ? centerD : (lastNearDistance[.center] ?? thresholds.centerNear)
        let desiredLane: Lane? = [Lane.center, .left, .right].first { zoneActive[$0] == true }

        guard let desiredLane else {
            if active != .clear {
                active = .clear
                lastChange = now
                return .stop
            }
            return nil
        }
        let kind = CueKind.obstacle(desiredLane)
        let cue = desiredLane == .center
            ? HapticCue(.obstacleCenter, distance: max(thresholds.centerNear, effCenterD))
            : HapticCue(kind)

        if kind != active {
            guard now - lastChange >= thresholds.minChangeInterval else { return nil }
            if kind != .obstacleCenter,
               now - (lastFired[kind] ?? -.infinity) < thresholds.repeatInterval {
                // Do not leave the previous cue running while the side cue waits out its floor.
                if active != .clear {
                    active = .clear
                    lastChange = now
                    return .stop
                }
                return nil
            }
            active = kind
            lastChange = now
            lastFired[kind] = now
            return .play(cue)
        }

        if kind == .obstacleCenter { return .updateLoop(cue) }
        guard now - (lastFired[kind] ?? -.infinity) >= thresholds.repeatInterval else { return nil }
        lastFired[kind] = now
        return .play(cue)
    }

    /// A cart status event. Each status kind fires at most once per `statusRepeatInterval`; a
    /// guidance change to the level that last fired is ignored. Never touches the obstacle channel.
    /// - Returns: `.overlay(cue)`, or nil when held or unchanged.
    public func notify(_ event: CartEvent, now: TimeInterval) -> CueOutput? {
        if case .guidanceChanged(let level) = event, level == lastGuidance { return nil }
        let kind = event.kind
        guard now - (lastFired[kind] ?? -.infinity) >= thresholds.statusRepeatInterval else { return nil }
        lastFired[kind] = now
        if case .guidanceChanged(let level) = event { lastGuidance = level }
        return .overlay(HapticCue(kind))
    }

    /// Hysteresis for one zone: enters when d < enter; clears when d > enter + hysteresis (a lane
    /// with data and no obstacle, d infinite, clears here). Only a dropout (no data) is held: it
    /// clears unless the last reading was under `nearDropoutArmBelowM` within
    /// `nearDropoutHoldSeconds`.
    private func updateZone(_ lane: Lane, distance d: Float, hasData: Bool, enter: Float, now: TimeInterval) {
        if zoneActive[lane] == true {
            if d.isFinite || hasData {
                if d > enter + thresholds.hysteresis {
                    zoneActive[lane] = false
                } else {
                    lastNearDistance[lane] = d
                    lastNearTime[lane] = now
                }
            } else {
                let lastT = lastNearTime[lane] ?? -.infinity
                let lastD = lastNearDistance[lane] ?? .infinity
                if !(lastD < thresholds.nearDropoutArmBelowM && now - lastT <= thresholds.nearDropoutHoldSeconds) {
                    zoneActive[lane] = false
                }
            }
        } else if d < enter {
            zoneActive[lane] = true
            lastNearDistance[lane] = d
            lastNearTime[lane] = now
        }
    }
}
