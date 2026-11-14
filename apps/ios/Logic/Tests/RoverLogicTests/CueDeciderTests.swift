// Ported from OpenCane ios/Logic/Tests/CaneKitLogicTests/CueDeciderTests.swift (commit fe86e10),
// author Aritro Bhattacharjee (repo aritroBh/OpenCane, predates this hackathon).
// Changed: head-band, HeadGate and head-episode tests dropped with the head band; outputs are
// pattern-carrying `HapticCue`s; new tests for the cart status cues (`notify`).
//
// Fixture: `report(l, c, r)` builds a depth-available, trusted report; 4 m means clear for every
// lane here; `.infinity` with hasData false is a lane with no data. Distances metres, times seconds.

import Testing
@testable import RoverLogic

private func reading(_ d: Float) -> LaneReading {
    d.isFinite ? LaneReading(distance: d) : LaneReading(distance: .infinity, validFraction: 0, blindFraction: 1, hasData: false)
}

private func report(_ l: Float = 4, _ c: Float = 4, _ r: Float = 4, trusted: Bool = true) -> LaneReport {
    LaneReport(grid: LaneGrid(left: reading(l), center: reading(c), right: reading(r)),
               timestamp: 0, depthAvailable: true, isTrusted: trusted)
}

private func center(_ d: Float) -> HapticCue { HapticCue(.obstacleCenter, distance: d) }
private let left = HapticCue(.obstacleLeft)
private let right = HapticCue(.obstacleRight)

/// OpenCane's preset: three-lane cueing and the 2.0 m centre loop. The cart default (centre only,
/// loop from the NEAR boundary) is pinned below.
private let allLanes = CueThresholds.openCane

@Suite("Cue decider: obstacle cues")
struct CueDeciderTests {

    @Test func thresholdDefaultsAreTheDesign() {
        let t = CueThresholds()
        #expect(t == .cart)
        #expect(t.center == 1.5 && t.side == 1.2 && t.centerNear == 0.5 && t.hysteresis == 0.15)
        #expect(t.minChangeInterval == 0.4 && t.repeatInterval == 1.0)
        #expect(t.nearDropoutHoldSeconds == 1.5 && t.nearDropoutArmBelowM == 0.7)
        #expect(t.statusRepeatInterval == 1.0)
        #expect(t.cuedLanes == [.center])                                  // cart default
    }

    /// Cart default: only the centre lane plays obstacle cues; side obstacles are silent.
    @Test func cartDefaultCuesTheCentreLaneOnly() {
        let d = CueDecider()
        #expect(d.update(report(1.0, 4, 1.0), now: 0) == nil)
        #expect(d.active == .clear)
        #expect(d.update(report(1.0, 1.4, 1.0), now: 0.1) == .play(center(1.4)))
        #expect(d.update(report(1.0, 4, 1.0), now: 0.6) == .stop)
    }

    /// Lead decision: the cart centre loop starts at the tile ladder's NEAR boundary, so the loop
    /// starts exactly when the centre tile turns NEAR (or STOP), never on a FAR tile.
    @Test func cartCentreLoopStartsAtTheNearTileBoundary() {
        #expect(CueThresholds.cart.center == TileThresholds.cart.farAtOrAbove)
        #expect(TileLevel.level(distance: 1.5, hasData: true) == .far)
        #expect(CueDecider().update(report(4, 1.5, 4), now: 0) == nil)          // FAR tile: silent
        #expect(CueDecider().update(report(4, 1.8, 4), now: 0) == nil)
        #expect(TileLevel.level(distance: 1.49, hasData: true) == .near)
        #expect(CueDecider().update(report(4, 1.49, 4), now: 0) == .play(center(1.49)))
        #expect(CueDecider().update(report(4, 0.6, 4), now: 0) == .play(center(0.6)))   // STOP tile
    }

    /// The OpenCane values stay available as a named preset, like `TileThresholds.openCane`.
    @Test func openCanePresetKeepsTheCaneValues() {
        let t = CueThresholds.openCane
        #expect(t.center == 2.0 && t.side == 1.2 && t.centerNear == 0.5 && t.hysteresis == 0.15)
        #expect(t.cuedLanes == Set(Lane.allCases))
        #expect(CueDecider(thresholds: t).update(report(4, 1.8, 4), now: 0) == .play(center(1.8)))
    }

    @Test func centerApproachPlaysThenUpdatesTheLoop() {
        let d = CueDecider(thresholds: allLanes)
        #expect(d.update(report(4, 1.5, 4), now: 0) == .play(center(1.5)))
        #expect(d.update(report(4, 1.4, 4), now: 0.1) == .updateLoop(center(1.4)))
        #expect(d.active == .obstacleCenter)
    }

    @Test func centerDistanceIsClampedToTheNearFloor() {
        let d = CueDecider(thresholds: allLanes)
        #expect(d.update(report(4, 0.3, 4), now: 0) == .play(center(0.5)))
    }

    @Test func hysteresisHoldsUntilPlusFifteenCentimetres() {
        let d = CueDecider(thresholds: allLanes)
        #expect(d.update(report(4, 1.95, 4), now: 0) == .play(center(1.95)))
        #expect(d.update(report(4, 2.05, 4), now: 0.1) == .updateLoop(center(2.05)))
        #expect(d.update(report(4, 2.14, 4), now: 0.2) == .updateLoop(center(2.14)))
        #expect(d.update(report(4, 2.2, 4), now: 0.3) == .stop)
        #expect(d.active == .clear)
        #expect(d.update(report(4, 2.2, 4), now: 0.4) == nil)
        // Entry is strict: exactly 2.0 m does not enter.
        #expect(CueDecider(thresholds: allLanes).update(report(4, 2.0, 4), now: 0) == nil)
    }

    @Test func cueChangeNeeds400ms() {
        let d = CueDecider(thresholds: allLanes)
        #expect(d.update(report(1.0, 4, 4), now: 0) == .play(left))
        #expect(d.update(report(1.0, 1.5, 4), now: 0.2) == nil)       // centre wins, but gated
        #expect(d.active == .obstacleLeft)
        #expect(d.update(report(1.0, 1.5, 4), now: 0.4) == .play(center(1.5)))
    }

    @Test func sameSideCueRepeatsAtMostOncePerSecond() {
        let d = CueDecider(thresholds: allLanes)
        let r = report(4, 4, 1.0)
        #expect(d.update(r, now: 0) == .play(right))
        #expect(d.update(r, now: 0.5) == nil)
        #expect(d.update(r, now: 0.99) == nil)
        #expect(d.update(r, now: 1.0) == .play(right))
        #expect(d.update(r, now: 1.5) == nil)
        #expect(d.update(r, now: 2.0) == .play(right))
    }

    @Test func sideCueDoesNotRefireWithinOneSecondAcrossAClear() {
        let d = CueDecider(thresholds: allLanes)
        #expect(d.update(report(1.0, 4, 4), now: 0) == .play(left))
        #expect(d.update(report(4, 4, 4), now: 0.5) == .stop)
        #expect(d.update(report(1.0, 4, 4), now: 0.8) == nil)
        #expect(d.update(report(1.0, 4, 4), now: 1.0) == .play(left))
    }

    @Test func sideCueDoesNotRefireWithinOneSecondAcrossAChange() {
        let d = CueDecider(thresholds: allLanes)
        #expect(d.update(report(1.0, 4, 4), now: 0) == .play(left))
        #expect(d.update(report(4, 4, 1.0), now: 0.4) == .play(right))
        #expect(d.update(report(1.0, 4, 4), now: 0.8) == .stop)
        #expect(d.active == .clear)
        #expect(d.update(report(1.0, 4, 4), now: 1.0) == nil)
        #expect(d.update(report(1.0, 4, 4), now: 1.25) == .play(left))
    }

    @Test func centerLoopIsExemptFromTheRepeatFloor() {
        let d = CueDecider(thresholds: allLanes)
        #expect(d.update(report(4, 1.5, 4), now: 0) == .play(center(1.5)))
        #expect(d.update(report(4, 4, 4), now: 0.5) == .stop)
        #expect(d.update(report(4, 1.5, 4), now: 0.9) == .play(center(1.5)))
    }

    @Test func centerBeatsLeftBeatsRight() {
        #expect(CueDecider(thresholds: allLanes).update(report(1.0, 1.0, 1.0), now: 0) == .play(center(1.0)))
        #expect(CueDecider(thresholds: allLanes).update(report(1.0, 4, 1.0), now: 0) == .play(left))
        #expect(CueDecider(thresholds: allLanes).update(report(4, 4, 1.0), now: 0) == .play(right))
        // Side lanes use the 1.2 m threshold, not 2.0 m.
        #expect(CueDecider(thresholds: allLanes).update(report(1.5, 4, 1.5), now: 0) == nil)
    }

    @Test func untrustedFramesFreezeState() {
        let d = CueDecider(thresholds: allLanes)
        #expect(d.update(report(1.0, 4, 4), now: 0) == .play(left))
        #expect(d.update(report(4, 4, 4, trusted: false), now: 1.5) == nil)
        #expect(d.active == .obstacleLeft)
        #expect(d.update(report(4, 4, 4), now: 1.6) == .stop)
    }

    @Test func nearDropoutHoldsTheCueAcrossTheBlindZone() {
        let d = CueDecider(thresholds: allLanes)
        #expect(d.update(report(4, 0.5, 4), now: 0) == .play(center(0.5)))
        #expect(d.update(report(4, .infinity, 4), now: 0.5) == .updateLoop(center(0.5)))
        #expect(d.update(report(4, .infinity, 4), now: 1.5) == .updateLoop(center(0.5)))
        #expect(d.update(report(4, .infinity, 4), now: 1.6) == .stop)
        #expect(d.active == .clear)
    }

    /// The latch arms only under 0.7 m: a lane that drops out from 0.8 m clears at once.
    @Test func dropoutFromFartherAwayClearsAtOnce() {
        let d = CueDecider(thresholds: allLanes)
        #expect(d.update(report(4, 0.8, 4), now: 0) == .play(center(0.8)))
        #expect(d.update(report(4, .infinity, 4), now: 0.5) == .stop)
    }

    @Test func noDepthMeansNothing() {
        let d = CueDecider(thresholds: allLanes)
        var r = report(1.0, 4, 4)
        r.depthAvailable = false
        #expect(d.update(r, now: 0) == nil)
    }

    @Test func resetForgetsEverything() {
        let d = CueDecider(thresholds: allLanes)
        #expect(d.update(report(1.0, 4, 4), now: 0) == .play(left))
        d.reset()
        #expect(d.active == .clear)
        #expect(d.update(report(1.0, 4, 4), now: 0.1) == .play(left))  // no floor, no change gate
    }

    @Test func geigerRateScalesWithInverseDistance() {
        #expect(GeigerRate.hertz(distance: 2.0) == 2)
        #expect(GeigerRate.hertz(distance: 1.0) == 4)
        #expect(GeigerRate.hertz(distance: 0.5) == 8)
        #expect(GeigerRate.hertz(distance: 0.1) == 8)
        #expect(GeigerRate.hertz(distance: 10) == 2)
        #expect(GeigerRate.hertz(distance: .infinity) == 2)
        #expect(GeigerRate.hertz(distance: 0) == 2)
    }
}

@Suite("Cue decider: cart status cues")
struct CartStatusCueTests {

    @Test func eventsMapToTheirKinds() {
        let d = CueDecider(thresholds: allLanes)
        #expect(d.notify(.sourceQuarantined, now: 0) == .overlay(HapticCue(.sourceQuarantined)))
        #expect(d.notify(.sourceRecovered, now: 0) == .overlay(HapticCue(.sourceRecovered)))
        #expect(d.notify(.guidanceChanged(.slow), now: 0) == .overlay(HapticCue(.guidanceSlow)))
        #expect(d.notify(.captureStarted, now: 0) == .overlay(HapticCue(.captureStarted)))
        #expect(d.notify(.captureStopped, now: 0) == .overlay(HapticCue(.captureStopped)))
    }

    @Test func sameStatusKindIsRateLimitedToOncePerSecond() {
        let d = CueDecider(thresholds: allLanes)
        #expect(d.notify(.sourceQuarantined, now: 0) != nil)
        #expect(d.notify(.sourceQuarantined, now: 0.99) == nil)
        #expect(d.notify(.sourceRecovered, now: 0.5) != nil)          // other kinds are independent
        #expect(d.notify(.sourceQuarantined, now: 1.0) != nil)
    }

    @Test func guidanceFiresOnlyOnAChange() {
        let d = CueDecider(thresholds: allLanes)
        #expect(d.notify(.guidanceChanged(.go), now: 0) == .overlay(HapticCue(.guidanceGo)))
        #expect(d.notify(.guidanceChanged(.go), now: 5) == nil)
        #expect(d.notify(.guidanceChanged(.stop), now: 5.1) == .overlay(HapticCue(.guidanceStop)))
        #expect(d.notify(.guidanceChanged(.go), now: 5.2) == .overlay(HapticCue(.guidanceGo)))
    }

    /// A guidance change held by the floor is not recorded, so the next report of it still fires.
    @Test func heldGuidanceIsNotSwallowed() {
        let d = CueDecider(thresholds: allLanes)
        #expect(d.notify(.guidanceChanged(.go), now: 0) != nil)
        #expect(d.notify(.guidanceChanged(.stop), now: 0.1) != nil)
        #expect(d.notify(.guidanceChanged(.go), now: 0.5) == nil)      // go fired 0.5 s ago
        #expect(d.lastGuidance == .stop)
        #expect(d.notify(.guidanceChanged(.go), now: 1.0) == .overlay(HapticCue(.guidanceGo)))
        #expect(d.lastGuidance == .go)
    }

    /// Status cues never touch the obstacle channel.
    @Test func statusCuesDoNotChangeTheObstacleState() {
        let d = CueDecider(thresholds: allLanes)
        #expect(d.update(report(4, 1.5, 4), now: 0) == .play(center(1.5)))
        _ = d.notify(.captureStarted, now: 0.1)
        #expect(d.active == .obstacleCenter)
        #expect(d.update(report(4, 1.4, 4), now: 0.2) == .updateLoop(center(1.4)))
    }

    @Test func resetClearsStatusMemory() {
        let d = CueDecider(thresholds: allLanes)
        _ = d.notify(.guidanceChanged(.go), now: 0)
        d.reset()
        #expect(d.lastGuidance == nil)
        #expect(d.notify(.guidanceChanged(.go), now: 0.1) != nil)
    }
}
