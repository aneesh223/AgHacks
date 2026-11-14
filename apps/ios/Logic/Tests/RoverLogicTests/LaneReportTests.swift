// Tile levels and lane report. Tile tests ported from OpenCane
// ios/Logic/Tests/CaneKitLogicTests/LaneMathTests.swift `tileLevels` (commit fe86e10), author
// Aritro Bhattacharjee (repo aritroBh/OpenCane, predates this hackathon).
// Changed: thresholds come from `TileThresholds`; every boundary pinned; display words added.
// Lane report and trust gate tests are new for OpenRover.

import Testing
@testable import RoverLogic

@Suite("Tile levels and lane report")
struct LaneReportTests {

    /// Cart preset (the default): STOP < 0.8, NEAR 0.8 to 1.5, FAR 1.5 to 3.0, CLEAR >= 3.0.
    @Test func cartTileLevelsAtEveryBoundary() {
        #expect(TileLevel.level(distance: 0.79, hasData: true) == .urgent)
        #expect(TileLevel.level(distance: 0.8, hasData: true) == .near)
        #expect(TileLevel.level(distance: 1.49, hasData: true) == .near)
        #expect(TileLevel.level(distance: 1.5, hasData: true) == .far)
        #expect(TileLevel.level(distance: 2.99, hasData: true) == .far)
        #expect(TileLevel.level(distance: 3.0, hasData: true) == .clear)
        #expect(TileLevel.level(distance: .infinity, hasData: true) == .clear)
        #expect(TileLevel.level(distance: 0.1, hasData: false) == .noData)
        #expect(TileLevel.level(distance: .nan, hasData: true) == .clear)
    }

    /// OpenCane preset, kept for provenance: urgent < 0.7, near < 1.2, far < 2.0.
    @Test func openCaneTileLevelsAtEveryBoundary() {
        let t = TileThresholds.openCane
        #expect(TileLevel.level(distance: 0.69, hasData: true, thresholds: t) == .urgent)
        #expect(TileLevel.level(distance: 0.7, hasData: true, thresholds: t) == .near)
        #expect(TileLevel.level(distance: 1.19, hasData: true, thresholds: t) == .near)
        #expect(TileLevel.level(distance: 1.2, hasData: true, thresholds: t) == .far)
        #expect(TileLevel.level(distance: 1.99, hasData: true, thresholds: t) == .far)
        #expect(TileLevel.level(distance: 2.0, hasData: true, thresholds: t) == .clear)
    }

    @Test func tileThresholdPresets() {
        #expect(TileThresholds.cart == TileThresholds(clearAtOrAbove: 3.0, farAtOrAbove: 1.5, nearAtOrAbove: 0.8))
        #expect(TileThresholds.openCane == TileThresholds(clearAtOrAbove: 2.0, farAtOrAbove: 1.2, nearAtOrAbove: 0.7))
        #expect(TileThresholds() == .cart)                                 // the app default
    }

    /// A no-data lane displays "--"; a seen-and-empty lane "clear"; a held lane the bound, never
    /// the sentinel (HeldDistanceTextTests); otherwise one decimal metres.
    @Test func displayDistance() {
        #expect(LaneReading.noData.displayDistance == "--")
        #expect(LaneReading(distance: .infinity).displayDistance == "clear")
        #expect(LaneReading(distance: 1.26).displayDistance == "1.3 m")
        #expect(LaneReading(distance: 0.1, validFraction: 0, blindFraction: 1, hasData: true, held: true).displayDistance == "<0.6 m")
    }

    @Test func displayWords() {
        #expect(TileLevel.clear.word == "CLEAR")
        #expect(TileLevel.far.word == "FAR")
        #expect(TileLevel.near.word == "NEAR")
        #expect(TileLevel.urgent.word == "STOP")
        #expect(TileLevel.noData.word == "NO DATA")
    }

    @Test func readingLevelUsesHasData() {
        #expect(TileLevel.level(for: LaneReading(distance: 0.5)) == .urgent)
        #expect(TileLevel.level(for: .noData) == .noData)
    }

    @Test func nearestLaneIgnoresNoDataAndPrefersCentreOnTies() {
        let r = LaneReport(grid: LaneGrid(left: LaneReading(distance: 1.0),
                                          center: LaneReading(distance: 1.0),
                                          right: LaneReading(distance: 0.3, validFraction: 0, hasData: false)),
                           timestamp: 5, depthAvailable: true)
        #expect(r.nearestLane == .center)
        #expect(r.nearestDistance == 1.0)
        let clear = LaneReport(grid: LaneGrid(left: LaneReading(distance: .infinity),
                                              center: LaneReading(distance: .infinity),
                                              right: LaneReading(distance: .infinity)),
                               timestamp: 5, depthAvailable: true)
        #expect(clear.nearestLane == nil && clear.nearestDistance == .infinity)
        let side = LaneReport(grid: LaneGrid(left: LaneReading(distance: 1.5),
                                             center: LaneReading(distance: 3),
                                             right: LaneReading(distance: 0.9)),
                              timestamp: 5, depthAvailable: true)
        #expect(side.nearestLane == .right && side.nearestDistance == 0.9)
    }

    @Test func qualityFields() {
        let r = LaneReport(grid: LaneGrid(left: LaneReading(distance: 1, validFraction: 0.4),
                                          center: LaneReading(distance: 1, validFraction: 0.9),
                                          right: .noData),
                           timestamp: 1, depthAvailable: true)
        #expect(r.lanesWithData == 2)
        #expect(r.minValidFraction == 0)
        #expect(LaneReport.noDepth(at: 3).depthAvailable == false)
        #expect(LaneReport.noDepth(at: 3).timestamp == 3)
        #expect(LaneReport.noDepth(at: 3).lanesWithData == 0)
    }

    /// Motion trust gate inherited from the cane sweep gate: strictly under 0.6 rad/s.
    @Test func trustGate() {
        #expect(LaneReport.maxTrustedRotationRate == 0.6)
        #expect(LaneReport.isTrusted(rotationRate: 0.59))
        #expect(!LaneReport.isTrusted(rotationRate: 0.6))
        #expect(!LaneReport.isTrusted(rotationRate: .nan))
    }
}
