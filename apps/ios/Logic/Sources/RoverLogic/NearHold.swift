// Ported from OpenCane ios/Logic/Sources/CaneKitLogic/NearHold.swift (commit fe86e10),
// author Aritro Bhattacharjee (repo aritroBh/OpenCane, predates this hackathon).
// Changed: three lanes instead of six cells; the cold-start rule is dropped because an all-blind
// lane with no history is already NO DATA in RoverLogic (`LaneReading.hasData`), never CLEAR.
//
// Tells "nothing there" from "too close to read". Inside roughly 10 cm the iPhone LiDAR returns
// 0 or NaN, which `LaneMath` counts as blind. Rule: a lane that reads `.infinity` while at least
// `blindFraction` of its samples were blind, and whose last measured distance was under
// `armBelowM`, is point-blank: it reports `pointBlankM` (STOP range) and is flagged `held`. Any
// measurement releases the hold; a blind share under the threshold is a real clear and disarms.
// An untrusted frame (fast rotation) disarms every lane: history from another view is void.
//
// Owner: the depth glue, one instance per depth session, applied to every grid right after
// `LaneMath.computeLanes` and before the report is built. Reset at session boundaries only,
// never on a single frame without depth (that is exactly when a surface is pressed to the lens).

import Foundation

/// The numbers behind `NearHold`. All DESIGN (OpenCane values, not validated on the cart).
public struct NearHoldConfig: Sendable, Equatable {
    /// DESIGN. A lane at least this blind is "too close to read", not empty.
    public var blindFraction: Float = 0.5
    /// DESIGN. The last measured distance must be under this (m) for a blind lane to be held.
    public var armBelowM: Float = 0.6
    /// DESIGN. What a held lane reports (m): under every STOP threshold.
    public var pointBlankM: Float = 0.1

    public init() {}
}

/// Per-lane memory of the last measured distance, and the hold decision. Single owner.
public struct NearHold: Sendable, Equatable {
    public var config: NearHoldConfig
    private var lastMeasured: [Float?] = [nil, nil, nil]

    public init(config: NearHoldConfig = NearHoldConfig()) { self.config = config }

    /// Forget every lane (depth session reset). Keeps `config`.
    public mutating func reset() { lastMeasured = [nil, nil, nil] }

    /// Apply the rule to one frame's grid.
    /// - Parameter trusted: `LaneReport.isTrusted` for this frame; false disarms every lane.
    /// - Returns: the grid with point-blank lanes replaced by `pointBlankM`, `held` and `hasData` set.
    public mutating func apply(_ grid: LaneGrid, trusted: Bool = true) -> LaneGrid {
        var out = grid
        guard trusted else {
            reset()
            return out
        }
        for lane in Lane.allCases {
            let r = grid[lane]
            guard r.covered else { continue }
            let i = lane.rawValue
            if r.distance.isFinite {
                lastMeasured[i] = r.distance
                continue
            }
            let armed = (lastMeasured[i] ?? .infinity) < config.armBelowM
            if armed && r.blindFraction >= config.blindFraction {
                out[lane].distance = config.pointBlankM
                out[lane].held = true
                out[lane].hasData = true
            } else if r.blindFraction < config.blindFraction {
                lastMeasured[i] = nil
            }
        }
        return out
    }
}
