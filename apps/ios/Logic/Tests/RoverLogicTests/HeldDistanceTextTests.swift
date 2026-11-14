// New for OpenRover: a lane held by `NearHold` must never present the DESIGN sentinel
// `pointBlankM` as a measured distance (Codex adversarial review finding). It reads as closer
// than the arming bound instead, while its level, and so STOP and the haptics, stay unchanged.

import Testing
@testable import RoverLogic

/// Left and right at 4 m; the centre lane blind after a near reading, so `NearHold` holds it.
private func heldCenterGrid() -> LaneGrid {
    var hold = NearHold()
    _ = hold.apply(LaneGrid(left: LaneReading(distance: 4), center: LaneReading(distance: 0.4),
                            right: LaneReading(distance: 4)))
    return hold.apply(LaneGrid(left: LaneReading(distance: 4),
                               center: LaneReading(distance: .infinity, validFraction: 0,
                                                   blindFraction: 0.9, hasData: false),
                               right: LaneReading(distance: 4)))
}

@Suite("Held lane distance text")
struct HeldDistanceTextTests {

    @Test func heldLaneShowsABoundNotTheSentinel() {
        let held = heldCenterGrid().center
        #expect(held.held)
        #expect(held.displayDistance == "<0.6 m")
        #expect(held.displayNumber == "<0.6")
        #expect(held.spokenDistance == "closer than 0.6 meters, too close to measure")
        #expect(!held.displayDistance.contains("0.1"))
        // The decision is untouched: still STOP.
        #expect(TileLevel.level(for: held) == .urgent)
    }

    @Test func measuredLaneAtTheSentinelDistanceShowsItsNumber() {
        let measured = LaneReading(distance: 0.1)
        #expect(!measured.held)
        #expect(measured.displayDistance == "0.1 m")
        #expect(measured.displayNumber == "0.1")
        #expect(measured.spokenDistance == "0.1 meters")
        #expect(TileLevel.level(for: measured) == .urgent)
    }

    @Test func clearAndNoDataKeepTheirWords() {
        #expect(LaneReading(distance: .infinity).displayDistance == "clear")
        #expect(LaneReading(distance: .infinity).displayNumber == nil)
        #expect(LaneReading(distance: .infinity).spokenDistance == "clear")
        #expect(LaneReading.noData.displayDistance == "--")
        #expect(LaneReading.noData.displayNumber == nil)
        #expect(LaneReading.noData.spokenDistance == "no data")
    }

    @Test func nearestLaneStaysTheHeldLaneAndReadsAsABound() {
        // Left measured at 0.3 m, centre held: the held lane is still the nearest (the most
        // urgent, as the STOP decision assumes) and the report never prints its sentinel.
        var grid = heldCenterGrid()
        grid.left = LaneReading(distance: 0.3)
        let report = LaneReport(grid: grid, timestamp: 0, depthAvailable: true,
                                isTrusted: true, trackingNormal: true)
        #expect(report.nearestLane == .center)
        let lane = report.nearestLane!
        #expect(report.grid[lane].displayNumber == "<0.6")
        #expect(report.grid[.left].displayNumber == "0.3")
    }

    @Test func boundFollowsTheArmingThreshold() {
        #expect(LaneReading.heldBoundM == NearHoldConfig().armBelowM)
    }
}
