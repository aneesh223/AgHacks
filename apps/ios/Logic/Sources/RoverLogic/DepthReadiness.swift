// Ported from OpenCane ios/Logic/Sources/CaneKitLogic/DepthReadiness.swift (commit fe86e10),
// author Aritro Bhattacharjee (repo aritroBh/OpenCane, predates this hackathon).
// Changed: a route-start gate became a continuous depth-health state machine with unsupported,
// off, stale and interrupted states; a timed-out or stale gate recovers on a fresh run; resume
// opens a fresh warm-up window; DepthFrameContinuity (AsyncStream gap check) dropped.
//
// A frame qualifies only when all three facts hold for that same ARKit frame: camera tracking is
// `.normal`, a scene depth map was produced, and the motion gate marked it trusted. Readiness
// needs `requiredFrames` qualifying frames in a row, each within `maxFrameGap` of the previous.
//
// States:
//   unsupported  the device has no scene depth; every call returns it.
//   off          depth is not running (the AR session runs only during capture).
//   warmingUp    started or resumed; earning the first run; bounded by `warmupTimeout`.
//   timedOut     the warm-up window expired; `timeoutReason` says why; a full run still recovers.
//   ready        a run was earned and the last qualifying frame is younger than `staleAfter`.
//   stale        ready, but no qualifying frame for `staleAfter`; a fresh run recovers.
//   interrupted  the AR session was interrupted; frames are ignored until `resume`.
//
// Clock: every `now` is one caller-supplied monotonic clock (ARKit frame timestamps or
// `ProcessInfo.systemUptime`, not both). The owner must call `poll(at:)` when no frame arrives
// (for example from a 10 Hz UI timer), or a dead session never reports stale or timed out.

import Foundation

public enum DepthReadinessState: String, Sendable, Equatable, CaseIterable {
    case unsupported, off, warmingUp, ready, stale, interrupted, timedOut

    /// Upper-case display word.
    public var word: String {
        switch self {
        case .unsupported: return "NO LIDAR"
        case .off: return "OFF"
        case .warmingUp: return "WARMING UP"
        case .ready: return "READY"
        case .stale: return "STALE"
        case .interrupted: return "INTERRUPTED"
        case .timedOut: return "NOT READY"
        }
    }
}

/// Depth health state machine. Single-owner value type.
public struct DepthReadiness: Sendable, Equatable {

    /// Timing constants, all DESIGN (OpenCane device telemetry put ARKit warm-up at about 1 to 3 s;
    /// none of these is validated on the cart). Invalid values are clamped to safe minima.
    public struct Configuration: Sendable, Equatable {
        /// DESIGN. Consecutive qualifying frames needed for ready (>= 1). Default 3.
        public var requiredFrames: Int
        /// DESIGN. Largest gap (s) between qualifying frames that keeps a run going (>= 0). Default 0.5.
        public var maxFrameGap: TimeInterval
        /// DESIGN. Warm-up window (s) from start or resume before timed out (>= 0). Default 5.0.
        public var warmupTimeout: TimeInterval
        /// DESIGN, new for OpenRover. Age (s) of the last qualifying frame at which ready becomes
        /// stale (>= 0). Default 1.0 (two max frame gaps).
        public var staleAfter: TimeInterval

        public init(requiredFrames: Int = 3, maxFrameGap: TimeInterval = 0.5,
                    warmupTimeout: TimeInterval = 5.0, staleAfter: TimeInterval = 1.0) {
            self.requiredFrames = max(1, requiredFrames)
            self.maxFrameGap = max(0, maxFrameGap)
            self.warmupTimeout = max(0, warmupTimeout)
            self.staleAfter = max(0, staleAfter)
        }
    }

    /// Why a warm-up window timed out. Raw values are stable log strings.
    public enum TimeoutReason: String, Sendable, Equatable {
        /// No frame with scene depth arrived at all.
        case depthMissing = "depth_missing"
        /// Depth arrived but tracking was never `.normal` (low light, a blank surface).
        case trackingLimitedDepthLive = "tracking_limited_depth_live"
        /// Depth and normal tracking were both seen, but never a full run (fast motion, stutter).
        case depthUnsteady = "depth_unsteady"
    }

    public let configuration: Configuration
    public private(set) var state: DepthReadinessState
    /// Qualifying frames in the current run.
    public private(set) var consecutiveFrames = 0
    /// Set when the state becomes `timedOut`; cleared by a recovery, `start`, `resume` or `stop`.
    public private(set) var timeoutReason: TimeoutReason?

    private let supported: Bool
    private var windowStartedAt: TimeInterval?
    private var lastQualifyingAt: TimeInterval?
    private var depthFramesSeen = 0
    private var normalTrackingSeen = 0

    /// - Parameter sceneDepthSupported: `ARWorldTrackingConfiguration.supportsFrameSemantics(.sceneDepth)`.
    public init(sceneDepthSupported: Bool, configuration: Configuration = Configuration()) {
        self.supported = sceneDepthSupported
        self.configuration = configuration
        self.state = sceneDepthSupported ? .off : .unsupported
    }

    /// Depth started (capture began): open a warm-up window.
    @discardableResult
    public mutating func start(at now: TimeInterval) -> DepthReadinessState {
        guard supported else { return state }
        openWindow(at: now)
        return state
    }

    /// Feed one report's same-frame facts. Ignored when unsupported, off or interrupted.
    @discardableResult
    public mutating func frame(at now: TimeInterval, trackingNormal: Bool,
                               depthAvailable: Bool, trusted: Bool) -> DepthReadinessState {
        switch state {
        case .unsupported, .off, .interrupted: return state
        default: break
        }
        if depthAvailable { depthFramesSeen += 1 }
        if trackingNormal { normalTrackingSeen += 1 }
        checkClock(at: now)

        let qualifies = trackingNormal && depthAvailable && trusted
        guard qualifies else {
            consecutiveFrames = 0
            return state
        }
        if state == .ready {
            lastQualifyingAt = now
            return state
        }
        if let previous = lastQualifyingAt, now - previous > configuration.maxFrameGap, consecutiveFrames > 0 {
            consecutiveFrames = 1
        } else {
            consecutiveFrames += 1
        }
        lastQualifyingAt = now
        if consecutiveFrames >= configuration.requiredFrames {
            state = .ready
            timeoutReason = nil
            windowStartedAt = nil
        }
        return state
    }

    /// Convenience: feed a whole `LaneReport` (uses its own timestamp unless `now` is given).
    @discardableResult
    public mutating func frame(_ report: LaneReport, at now: TimeInterval? = nil) -> DepthReadinessState {
        frame(at: now ?? report.timestamp, trackingNormal: report.trackingNormal,
              depthAvailable: report.depthAvailable, trusted: report.isTrusted)
    }

    /// Advance the clocks when no frame arrived: warm-up timeout and staleness.
    @discardableResult
    public mutating func poll(at now: TimeInterval) -> DepthReadinessState {
        checkClock(at: now)
        return state
    }

    /// The AR session was interrupted. No-op when unsupported or off.
    @discardableResult
    public mutating func interrupt() -> DepthReadinessState {
        switch state {
        case .unsupported, .off: return state
        default:
            state = .interrupted
            consecutiveFrames = 0
            lastQualifyingAt = nil
            return state
        }
    }

    /// The interruption ended: a fresh warm-up window opens. No-op unless interrupted.
    @discardableResult
    public mutating func resume(at now: TimeInterval) -> DepthReadinessState {
        guard state == .interrupted else { return state }
        openWindow(at: now)
        return state
    }

    /// Depth stopped (capture ended). Back to off; clears everything.
    @discardableResult
    public mutating func stop() -> DepthReadinessState {
        guard supported else { return state }
        state = .off
        consecutiveFrames = 0
        windowStartedAt = nil
        lastQualifyingAt = nil
        timeoutReason = nil
        depthFramesSeen = 0
        normalTrackingSeen = 0
        return state
    }

    private mutating func openWindow(at now: TimeInterval) {
        state = .warmingUp
        consecutiveFrames = 0
        windowStartedAt = now
        lastQualifyingAt = nil
        timeoutReason = nil
        depthFramesSeen = 0
        normalTrackingSeen = 0
    }

    private mutating func checkClock(at now: TimeInterval) {
        switch state {
        case .warmingUp:
            if let start = windowStartedAt, now - start >= configuration.warmupTimeout {
                state = .timedOut
                windowStartedAt = nil
                consecutiveFrames = 0
                if depthFramesSeen == 0 {
                    timeoutReason = .depthMissing
                } else if normalTrackingSeen == 0 {
                    timeoutReason = .trackingLimitedDepthLive
                } else {
                    timeoutReason = .depthUnsteady
                }
            }
        case .ready:
            if let last = lastQualifyingAt, now - last >= configuration.staleAfter {
                state = .stale
                consecutiveFrames = 0
            }
        default:
            break
        }
    }
}
