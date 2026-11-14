// Ported from OpenCane ios/Logic/Tests/CaneKitLogicTests/NearHoldTests.swift (commit fe86e10),
// author Aritro Bhattacharjee (repo aritroBh/OpenCane, predates this hackathon).
// Changed: three lanes instead of six cells; cold-start tests dropped with the cold-start rule
// (an all-blind lane with no history is NO DATA in RoverLogic, see LaneMath).

import Testing
@testable import RoverLogic

/// Left and right at 4 m; the centre lane as given.
private func grid(center: Float, blind: Float = 0, covered: Bool = true) -> LaneGrid {
    LaneGrid(left: LaneReading(distance: 4),
             center: LaneReading(distance: center, validFraction: center.isFinite ? 1 : 0,
                                 blindFraction: blind, covered: covered, hasData: center.isFinite),
             right: LaneReading(distance: 4))
}

@Suite("Near hold")
struct NearHoldTests {

    @Test func blindAfterNearReadingIsPointBlank() {
        var hold = NearHold()
        _ = hold.apply(grid(center: 0.9))
        _ = hold.apply(grid(center: 0.4))
        let held = hold.apply(grid(center: .infinity, blind: 0.9))
        #expect(held.center.distance == 0.1)
        #expect(held.center.held && held.center.hasData)
        #expect(held.left.distance == 4 && !held.left.held)
        #expect(TileLevel.level(for: held.center) == .urgent)
    }

    @Test func blindWithoutNearHistoryIsNotHeld() {
        var hold = NearHold()
        let g = hold.apply(grid(center: .infinity, blind: 1.0))
        #expect(g.center.distance == .infinity && !g.center.held)
        #expect(TileLevel.level(for: g.center) == .noData)
    }

    @Test func farReadingDoesNotArm() {
        var hold = NearHold()
        _ = hold.apply(grid(center: 2.0))
        #expect(!hold.apply(grid(center: .infinity, blind: 1.0)).center.held)
    }

    /// The arm threshold is strict: 0.6 m does not arm, 0.59 m does.
    @Test func armThresholdIsStrict() {
        var a = NearHold()
        _ = a.apply(grid(center: 0.6))
        #expect(!a.apply(grid(center: .infinity, blind: 1.0)).center.held)
        var b = NearHold()
        _ = b.apply(grid(center: 0.59))
        #expect(b.apply(grid(center: .infinity, blind: 1.0)).center.held)
    }

    @Test func anyMeasurementReleasesTheHold() {
        var hold = NearHold()
        _ = hold.apply(grid(center: 0.3))
        #expect(hold.apply(grid(center: .infinity, blind: 0.8)).center.held)
        let back = hold.apply(grid(center: 1.5))
        #expect(back.center.distance == 1.5 && !back.center.held)
        #expect(!hold.apply(grid(center: .infinity, blind: 0.8)).center.held)
    }

    /// The blind threshold is inclusive at 0.5; a share under it is a real clear and disarms.
    @Test func blindShareUnderThresholdReleases() {
        var edge = NearHold()
        _ = edge.apply(grid(center: 0.3))
        #expect(edge.apply(grid(center: .infinity, blind: 0.5)).center.held)
        var hold = NearHold()
        _ = hold.apply(grid(center: 0.3))
        #expect(!hold.apply(grid(center: .infinity, blind: 0.2)).center.held)
        #expect(!hold.apply(grid(center: .infinity, blind: 1.0)).center.held)
    }

    @Test func uncoveredLanesAreNeverHeld() {
        var hold = NearHold()
        _ = hold.apply(grid(center: 0.3))
        #expect(!hold.apply(grid(center: .infinity, blind: 1.0, covered: false)).center.held)
    }

    @Test func untrustedFrameDisarmsEveryLane() {
        var hold = NearHold()
        _ = hold.apply(grid(center: 0.3))
        _ = hold.apply(grid(center: .infinity, blind: 1.0), trusted: false)
        #expect(!hold.apply(grid(center: .infinity, blind: 1.0)).center.held)
    }

    @Test func resetForgetsHistory() {
        var hold = NearHold()
        _ = hold.apply(grid(center: 0.3))
        hold.reset()
        #expect(!hold.apply(grid(center: .infinity, blind: 1.0)).center.held)
    }

    @Test func defaultsAreTheDesign() {
        let c = NearHoldConfig()
        #expect(c.blindFraction == 0.5)
        #expect(c.armBelowM == 0.6)
        #expect(c.pointBlankM == 0.1)
        #expect(c.pointBlankM < CueThresholds().centerNear)
        #expect(c.pointBlankM < TileThresholds.cart.nearAtOrAbove && c.pointBlankM < TileThresholds.openCane.nearAtOrAbove)
    }
}
