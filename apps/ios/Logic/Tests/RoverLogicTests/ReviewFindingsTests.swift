// New for OpenRover. Regression tests for three P2 findings from an outside review (Codex CLI)
// of commit caa1b1d. Each was first written to fail against caa1b1d. Scenes are SYNTHETIC.

import Foundation
import Testing
@testable import RoverLogic

private let focal: Float = 128 / tan(33.5 * .pi / 180)

/// A flat floor seen by a portrait phone pitched 45 deg down, camera 95 cm up: every ray that
/// meets the floor inside 6 m is a valid return at floor height (dropped by the band); the rest
/// is far, low-confidence sky. Returns depth, confidence and the matching geometry.
private func tiltedFloor() -> (depth: [Float], confidence: [UInt8], geometry: LaneGeometry) {
    let g = LaneGeometry.pitchOnly(downDeg: 45, fx: focal, fy: focal, cx: 128, cy: 96)
    var depth = [Float](repeating: 6, count: 256 * 192)
    var conf = [UInt8](repeating: 0, count: 256 * 192)
    for v in 0..<192 {
        for u in 0..<256 {
            let gain = g.heightGain(u: u, v: v)
            guard gain < 0 else { continue }
            let d = 0.95 / -gain
            if d < 6 { depth[v * 256 + u] = d; conf[v * 256 + u] = 2 }
        }
    }
    return (depth, conf, g)
}

@Suite("Review findings (caa1b1d)")
struct ReviewFindingsTests {

    // Finding 1: the advisory must not claim anything from a frame the readiness rules reject.

    @Test func advisoryRejectsAnUntrustedFrameEvenWhileReady() {
        let clear = LaneGrid(left: LaneReading(distance: .infinity), center: LaneReading(distance: .infinity),
                             right: LaneReading(distance: .infinity))
        let smeared = LaneReport(grid: clear, timestamp: 1, depthAvailable: true, isTrusted: false, trackingNormal: true)
        #expect(ObstacleAdvisory.evaluate(report: smeared, readiness: .ready) == .noDepth(.untrusted))
        #expect(ObstacleAdvisory.noDepth(.untrusted).line == "No depth: moving too fast")
    }

    @Test func advisoryRejectsATrackingLimitedFrameEvenWhileReady() {
        let clear = LaneGrid(left: LaneReading(distance: .infinity), center: LaneReading(distance: .infinity),
                             right: LaneReading(distance: .infinity))
        let limited = LaneReport(grid: clear, timestamp: 1, depthAvailable: true, isTrusted: true, trackingNormal: false)
        #expect(ObstacleAdvisory.evaluate(report: limited, readiness: .ready) == .noDepth(.trackingLimited))
        #expect(ObstacleAdvisory.noDepth(.trackingLimited).line == "No depth: tracking limited")
    }

    // Finding 2: floor and canopy returns are readable; one blind ray must not make a lane blind.

    @Test func oneBlindRayOverATiltedFloorIsNotABlindLane() {
        var scene = tiltedFloor()
        // Scene (x 96, y 0), a sampled ray in the centre lane whose nominal height at 1.5 m is in
        // the band: buffer u = 0, v = 191 - 96.
        scene.depth[(191 - 96) * 256 + 0] = 0
        let g = LaneMath.computeLanes(depth: scene.depth, confidence: scene.confidence, width: 256, height: 192,
                                      geometry: scene.geometry)
        #expect(g.center.distance.isInfinite && g.center.hasData)
        #expect(g.center.blindFraction < 0.1)
        // And the consequence: after a near reading, NearHold must not invent a point-blank obstacle.
        var hold = NearHold()
        _ = hold.apply(LaneGrid(left: LaneReading(distance: 4), center: LaneReading(distance: 0.4),
                                right: LaneReading(distance: 4), bandMode: .metric))
        #expect(!hold.apply(g).center.held)
    }

    // Finding 3: a lane with valid data and no obstacle is clear, not a dropout.

    @Test func confirmedClearLaneEndsTheCentreLoopAtOnce() {
        let d = CueDecider()
        let wall = LaneReport(grid: LaneGrid(left: LaneReading(distance: 4), center: LaneReading(distance: 0.5),
                                             right: LaneReading(distance: 4)),
                              timestamp: 0, depthAvailable: true)
        let emptyFloor = LaneReport(grid: LaneGrid(left: LaneReading(distance: 4), center: LaneReading(distance: .infinity),
                                                   right: LaneReading(distance: 4)),
                                    timestamp: 0.5, depthAvailable: true)
        #expect(d.update(wall, now: 0) == .play(HapticCue(.obstacleCenter, distance: 0.5)))
        #expect(d.update(emptyFloor, now: 0.5) == .stop)
        #expect(d.active == .clear)
    }
}
