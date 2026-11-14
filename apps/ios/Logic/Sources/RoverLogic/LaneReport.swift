// Ported from OpenCane ios/Logic/Sources/CaneKitLogic/LaneReport.swift (commit fe86e10),
// author Aritro Bhattacharjee (repo aritroBh/OpenCane, predates this hackathon).
// Changed: report carries three lane readings plus nearest lane and quality fields; mesh hits,
// ground hazards, ambient light, MountTilt, HeadCoverNotice and the noCover tile level removed;
// tile thresholds moved into `TileThresholds` with a cart preset (default) and the OpenCane preset.
//
// What the depth glue publishes per depth frame. Value type, safe to cross actors.

import Foundation

/// One depth frame's obstacle information.
public struct LaneReport: Sendable, Equatable {
    /// DESIGN. Rotation rate (rad/s) at or above which depth is treated as smeared and the frame
    /// untrusted. OpenCane's cane sweep gate; not validated on a turning cart.
    public static let maxTrustedRotationRate: Float = 0.6

    /// The trust bit for a gyro rotation-rate magnitude: strictly under the gate; NaN is untrusted.
    public static func isTrusted(rotationRate: Float) -> Bool {
        rotationRate < maxTrustedRotationRate
    }

    /// The three lanes.
    public var grid: LaneGrid
    /// Frame time, seconds, on the caller's monotonic clock (ARKit frame timestamp).
    public var timestamp: TimeInterval
    /// False when the frame had no usable scene depth map.
    public var depthAvailable: Bool
    /// False while the phone rotates too fast (`isTrusted(rotationRate:)`): cues freeze.
    public var isTrusted: Bool
    /// The ARFrame that produced this report had `.normal` camera tracking.
    public var trackingNormal: Bool

    public init(grid: LaneGrid, timestamp: TimeInterval, depthAvailable: Bool,
                isTrusted: Bool = true, trackingNormal: Bool = true) {
        self.grid = grid
        self.timestamp = timestamp
        self.depthAvailable = depthAvailable
        self.isTrusted = isTrusted
        self.trackingNormal = trackingNormal
    }

    /// A report for a frame without depth.
    public static func noDepth(at timestamp: TimeInterval, isTrusted: Bool = true, trackingNormal: Bool = false) -> LaneReport {
        LaneReport(grid: .noDepth, timestamp: timestamp, depthAvailable: false,
                   isTrusted: isTrusted, trackingNormal: trackingNormal)
    }

    /// The lane with the nearest finite distance among lanes with data; nil when none.
    /// Ties prefer center, then left, then right.
    public var nearestLane: Lane? {
        var best: (Lane, Float)?
        for lane in [Lane.center, .left, .right] {
            let d = grid[lane].effectiveDistance
            guard d.isFinite else { continue }
            if best == nil || d < best!.1 { best = (lane, d) }
        }
        return best?.0
    }

    /// Distance of `nearestLane` (m); `.infinity` when no lane has a finite distance.
    public var nearestDistance: Float {
        nearestLane.map { grid[$0].distance } ?? .infinity
    }

    /// How many lanes have data this frame (0 to 3).
    public var lanesWithData: Int { Lane.allCases.filter { grid[$0].hasData }.count }

    /// The worst lane valid fraction this frame (0 to 1), for a quality badge.
    public var minValidFraction: Float { Lane.allCases.map { grid[$0].validFraction }.min() ?? 0 }
}

/// Distance thresholds (m) for the tile ladder. Every value is DESIGN: chosen, not validated.
public struct TileThresholds: Sendable, Equatable {
    /// At or above this: CLEAR.
    public var clearAtOrAbove: Float
    /// At or above this (and under clear): FAR.
    public var farAtOrAbove: Float
    /// At or above this (and under far): NEAR. Under it: STOP.
    public var nearAtOrAbove: Float

    public init(clearAtOrAbove: Float, farAtOrAbove: Float, nearAtOrAbove: Float) {
        self.clearAtOrAbove = clearAtOrAbove
        self.farAtOrAbove = farAtOrAbove
        self.nearAtOrAbove = nearAtOrAbove
    }

    /// The cart preset (the app default). DESIGN, from the OpenRover design spec, not validated:
    /// STOP under 0.8 m, NEAR 0.8 to 1.5 m, FAR 1.5 to 3.0 m, CLEAR at 3.0 m and above.
    public init() { self = .cart }

    /// DESIGN, OpenRover design spec. The default used by the app glue.
    public static let cart = TileThresholds(clearAtOrAbove: 3.0, farAtOrAbove: 1.5, nearAtOrAbove: 0.8)

    /// DESIGN, OpenCane's cane values (LaneReport.swift TileLevel at fe86e10), kept for
    /// provenance: urgent under 0.7, near under 1.2, far under 2.0, clear at 2.0 and above.
    public static let openCane = TileThresholds(clearAtOrAbove: 2.0, farAtOrAbove: 1.2, nearAtOrAbove: 0.7)
}

/// Tile ladder level for one lane.
public enum TileLevel: String, Sendable, Equatable, CaseIterable {
    case clear, far, near, urgent, noData

    /// - Returns: `.noData` without data; `.clear` for non-finite or >= clear; `.far`; `.near`;
    ///   else `.urgent`.
    public static func level(distance: Float, hasData: Bool, thresholds t: TileThresholds = .cart) -> TileLevel {
        guard hasData else { return .noData }
        guard distance.isFinite else { return .clear }
        if distance < t.nearAtOrAbove { return .urgent }
        if distance < t.farAtOrAbove { return .near }
        if distance < t.clearAtOrAbove { return .far }
        return .clear
    }

    /// The level of a lane reading (uses `hasData`).
    public static func level(for reading: LaneReading, thresholds: TileThresholds = .cart) -> TileLevel {
        level(distance: reading.distance, hasData: reading.hasData, thresholds: thresholds)
    }

    /// Upper-case display word.
    public var word: String {
        switch self {
        case .clear: return "CLEAR"
        case .far: return "FAR"
        case .near: return "NEAR"
        case .urgent: return "STOP"
        case .noData: return "NO DATA"
        }
    }
}

/// Publish-rate cap for depth reports. A plain `now - last >= 1/rate` fails by a floating-point
/// hair on 30 Hz frames, so a 15 Hz cap ran at 10 Hz on the real iPhone (OpenCane device run).
/// A small tolerance (a quarter of a 60 Hz frame) fixes it. Single owner.
public struct PublishGate: Sendable, Equatable {
    /// DESIGN. Tolerance in seconds.
    public static let toleranceSeconds: TimeInterval = 0.004
    /// Cap in Hz.
    public var maxRate: Double
    private var last: TimeInterval = -.infinity

    public init(maxRate: Double) { self.maxRate = maxRate }

    /// True when a frame at `now` should be published; records it if so.
    public mutating func shouldPublish(at now: TimeInterval) -> Bool {
        guard now - last >= 1.0 / maxRate - Self.toleranceSeconds else { return false }
        last = now
        return true
    }
}
