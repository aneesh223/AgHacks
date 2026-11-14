// New for OpenRover. Pins ObstacleAdvisory.swift: the one-line operator advisory.

import Testing
@testable import RoverLogic

private func reading(_ d: Float) -> LaneReading {
    d.isNaN ? .noData : LaneReading(distance: d)
}

/// `.nan` here means "this lane has no data".
private func report(_ l: Float, _ c: Float, _ r: Float, depth: Bool = true) -> LaneReport {
    LaneReport(grid: LaneGrid(left: reading(l), center: reading(c), right: reading(r)),
               timestamp: 0, depthAvailable: depth)
}

@Suite("Obstacle advisory")
struct ObstacleAdvisoryTests {

    @Test func notReadyMeansNoDepth() {
        let r = report(4, 4, 4)
        #expect(ObstacleAdvisory.evaluate(report: r, readiness: .warmingUp) == .noDepth(.warmingUp))
        #expect(ObstacleAdvisory.evaluate(report: r, readiness: .stale) == .noDepth(.stale))
        #expect(ObstacleAdvisory.evaluate(report: r, readiness: .unsupported) == .noDepth(.unsupported))
        #expect(ObstacleAdvisory.evaluate(report: r, readiness: .off) == .noDepth(.off))
        #expect(ObstacleAdvisory.evaluate(report: r, readiness: .interrupted) == .noDepth(.interrupted))
        #expect(ObstacleAdvisory.evaluate(report: r, readiness: .timedOut) == .noDepth(.notReady))
        #expect(ObstacleAdvisory.evaluate(report: nil, readiness: .ready) == .noDepth(.noFrame))
        #expect(ObstacleAdvisory.evaluate(report: report(4, 4, 4, depth: false), readiness: .ready) == .noDepth(.noFrame))
    }

    @Test func clearNeedsEveryLaneSeen() {
        #expect(ObstacleAdvisory.evaluate(report: report(4, .infinity, 3.0), readiness: .ready) == .pathClear)
        #expect(ObstacleAdvisory.evaluate(report: report(.nan, 4, 4), readiness: .ready) == .noDepth(.laneNotSeen(.left)))
    }

    /// Default thresholds are the cart preset (CLEAR at 3.0 m, FAR from 1.5, NEAR from 0.8).
    @Test func nearestObstacleIsNamed() {
        #expect(ObstacleAdvisory.evaluate(report: report(2.5, 4, 2.9), readiness: .ready)
                == .obstacleAhead(lane: .left, distance: 2.5, level: .far))
        #expect(ObstacleAdvisory.evaluate(report: report(4, 1.0, 4), readiness: .ready)
                == .obstacleAhead(lane: .center, distance: 1.0, level: .near))
        // A side lane at STOP range is still "ahead in that lane", not blocked.
        #expect(ObstacleAdvisory.evaluate(report: report(0.5, 4, 4), readiness: .ready)
                == .obstacleAhead(lane: .left, distance: 0.5, level: .urgent))
        // An obstacle seen beats a lane not seen.
        #expect(ObstacleAdvisory.evaluate(report: report(.nan, 1.5, 4), readiness: .ready)
                == .obstacleAhead(lane: .center, distance: 1.5, level: .far))
        // The OpenCane preset can be passed explicitly: 2.5 m is clear there.
        #expect(ObstacleAdvisory.evaluate(report: report(2.5, 4, 4), readiness: .ready, thresholds: .openCane) == .pathClear)
    }

    @Test func blockedWhenCentreIsAtStopRangeOrEveryLaneIsNear() {
        #expect(ObstacleAdvisory.evaluate(report: report(4, 0.79, 4), readiness: .ready) == .pathBlocked(distance: 0.79))
        #expect(ObstacleAdvisory.evaluate(report: report(1.4, 1.1, 0.9), readiness: .ready) == .pathBlocked(distance: 0.9))
        // One lane only far: not blocked.
        #expect(ObstacleAdvisory.evaluate(report: report(1.0, 1.1, 1.5), readiness: .ready)
                == .obstacleAhead(lane: .left, distance: 1.0, level: .near))
    }

    @Test func lines() {
        #expect(ObstacleAdvisory.pathClear.line == "Path clear")
        #expect(ObstacleAdvisory.obstacleAhead(lane: .right, distance: 1.46, level: .far).line == "Obstacle ahead: right lane, 1.5 m")
        #expect(ObstacleAdvisory.pathBlocked(distance: 0.55).line == "Path blocked: 0.6 m ahead")
        #expect(ObstacleAdvisory.noDepth(.warmingUp).line == "No depth: warming up")
        #expect(ObstacleAdvisory.noDepth(.off).line == "No depth: depth is off (not capturing)")
        #expect(ObstacleAdvisory.noDepth(.laneNotSeen(.center)).line == "No depth: center lane not seen")
        #expect(ObstacleAdvisory.noDepth(.unsupported).line == "No depth: this phone has no LiDAR")
        #expect(ObstacleAdvisory.disclaimer == "Operator advisory only. Not a validated safety function.")
    }
}
