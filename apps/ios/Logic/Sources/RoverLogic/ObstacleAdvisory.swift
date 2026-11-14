// New for OpenRover. One-line obstacle advisory for the operator screen.
//
// This is an advisory for the operator only. It does not gate treatment, does not stop the cart,
// and is not a validated safety function. Thresholds are the DESIGN tile thresholds.
//
// Rules, in order:
//   1. Readiness not ready, no report, a report without depth, or a report that fails the
//      motion gate or lacks normal tracking: no depth (with the reason).
//   2. Centre lane at STOP range, or every lane at NEAR or STOP: path blocked.
//   3. Otherwise the nearest lane at FAR, NEAR or STOP (ties prefer center): obstacle ahead.
//   4. Otherwise any lane without data: no depth (that lane not seen). CLEAR needs all three seen.
//   5. Otherwise: path clear.

import Foundation

public enum ObstacleAdvisory: Sendable, Equatable {
    /// Why there is no depth verdict.
    public enum NoDepthReason: Sendable, Equatable {
        case unsupported, off, warmingUp, stale, interrupted, notReady, noFrame
        /// This frame failed the motion gate (`LaneReport.isTrusted` false).
        case untrusted
        /// This frame did not have normal camera tracking (`LaneReport.trackingNormal` false).
        case trackingLimited
        case laneNotSeen(Lane)

        var text: String {
            switch self {
            case .unsupported: return "this phone has no LiDAR"
            case .off: return "depth is off (not capturing)"
            case .warmingUp: return "warming up"
            case .stale: return "stale"
            case .interrupted: return "interrupted"
            case .notReady: return "not ready"
            case .noFrame: return "no depth frame"
            case .untrusted: return "moving too fast"
            case .trackingLimited: return "tracking limited"
            case .laneNotSeen(let lane): return "\(lane.name) lane not seen"
            }
        }
    }

    case noDepth(NoDepthReason)
    case pathClear
    case obstacleAhead(lane: Lane, distance: Float, level: TileLevel)
    case pathBlocked(distance: Float)

    /// Shown under the advisory line.
    public static let disclaimer = "Operator advisory only. Not a validated safety function."

    public static func evaluate(report: LaneReport?, readiness: DepthReadinessState,
                                thresholds: TileThresholds = .cart) -> ObstacleAdvisory {
        switch readiness {
        case .unsupported: return .noDepth(.unsupported)
        case .off: return .noDepth(.off)
        case .warmingUp: return .noDepth(.warmingUp)
        case .stale: return .noDepth(.stale)
        case .interrupted: return .noDepth(.interrupted)
        case .timedOut: return .noDepth(.notReady)
        case .ready: break
        }
        guard let report, report.depthAvailable else { return .noDepth(.noFrame) }
        // Readiness can stay `ready` for `staleAfter` across rejected frames; the advisory must
        // never claim anything (clear or obstacle) from a frame the readiness rules reject.
        guard report.isTrusted else { return .noDepth(.untrusted) }
        guard report.trackingNormal else { return .noDepth(.trackingLimited) }

        let level: [Lane: TileLevel] = Dictionary(uniqueKeysWithValues: Lane.allCases.map {
            ($0, TileLevel.level(for: report.grid[$0], thresholds: thresholds))
        })
        let nearOrWorse: (TileLevel?) -> Bool = { $0 == .near || $0 == .urgent }

        if level[.center] == .urgent {
            return .pathBlocked(distance: report.grid.center.distance)
        }
        if Lane.allCases.allSatisfy({ nearOrWorse(level[$0]) }) {
            return .pathBlocked(distance: report.nearestDistance)
        }
        var best: (Lane, Float)?
        for lane in [Lane.center, .left, .right] {
            guard let l = level[lane], l == .far || nearOrWorse(l) else { continue }
            let d = report.grid[lane].distance
            if best == nil || d < best!.1 { best = (lane, d) }
        }
        if let (lane, d) = best {
            return .obstacleAhead(lane: lane, distance: d, level: level[lane]!)
        }
        if let unseen = Lane.allCases.first(where: { level[$0] == .noData }) {
            return .noDepth(.laneNotSeen(unseen))
        }
        return .pathClear
    }

    /// One line for the UI.
    public var line: String {
        switch self {
        case .noDepth(let reason): return "No depth: \(reason.text)"
        case .pathClear: return "Path clear"
        case .obstacleAhead(let lane, let d, _): return "Obstacle ahead: \(lane.name) lane, \(String(format: "%.1f m", d))"
        case .pathBlocked(let d): return "Path blocked: \(String(format: "%.1f m", d)) ahead"
        }
    }
}
