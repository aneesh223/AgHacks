// New for OpenRover. The raw-map blind share merge OpenCane's DepthFrameProcessor did inline
// (aritroBh/OpenCane fe86e10, same author, predates this hackathon).

import Testing
@testable import RoverLogic

@Suite("Blind share from the raw map")
struct BlindShareTests {

    /// Smoothing holds stale distances as a surface arrives; the raw map goes blind first.
    @Test func takesTheLargerBlindSharePerLaneAndKeepsEverythingElse() {
        let smoothed = LaneGrid(left: LaneReading(distance: 2.0, validFraction: 0.9, blindFraction: 0.1),
                                center: LaneReading(distance: .infinity, validFraction: 0.4, blindFraction: 0.2),
                                right: LaneReading(distance: 1.0, validFraction: 0.8, blindFraction: 0.6),
                                bandMode: .metric)
        let raw = LaneGrid(left: LaneReading(distance: 9.0, blindFraction: 0.05),
                           center: LaneReading(distance: 9.0, blindFraction: 0.8),
                           right: LaneReading(distance: 9.0, blindFraction: 0.3))
        let merged = smoothed.mergingBlindShare(from: raw)
        #expect(merged.left.blindFraction == 0.1)
        #expect(merged.center.blindFraction == 0.8)
        #expect(merged.right.blindFraction == 0.6)
        #expect(merged.center.distance == .infinity && merged.left.distance == 2.0)
        #expect(merged.center.validFraction == 0.4 && merged.bandMode == .metric)
    }

    /// The point of the merge: a lane the smoothed map calls empty is held at point blank.
    @Test func rawBlindnessArmsTheNearHold() {
        var hold = NearHold()
        let near = LaneGrid(left: LaneReading(distance: 3), center: LaneReading(distance: 0.4), right: LaneReading(distance: 3))
        _ = hold.apply(near)
        let smoothed = LaneGrid(left: LaneReading(distance: 3), center: LaneReading(distance: .infinity, blindFraction: 0.1),
                                right: LaneReading(distance: 3))
        let raw = LaneGrid(left: LaneReading(distance: 3), center: LaneReading(distance: .infinity, blindFraction: 0.9),
                           right: LaneReading(distance: 3))
        var withoutMerge = hold
        #expect(withoutMerge.apply(smoothed).center.held == false)
        #expect(hold.apply(smoothed.mergingBlindShare(from: raw)).center.held == true)
    }
}
