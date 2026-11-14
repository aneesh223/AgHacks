// New for OpenRover. Extracted from OpenCane ios/CaneKit/Depth/DepthFrameProcessor.swift
// (commit fe86e10, author Aritro Bhattacharjee, repo aritroBh/OpenCane, predates this hackathon),
// which did this inline: distances come from the temporally smoothed depth map, but smoothing holds
// stale values for a few frames while a surface arrives at the lens, which delays or hides the
// blind share. So the blind share per lane is the larger of the smoothed and the raw map's.

import Foundation

extension LaneGrid {
    /// This grid with each lane's `blindFraction` raised to `raw`'s when `raw`'s is larger.
    /// Distances, valid fractions, coverage and the band mode stay this grid's. Apply before
    /// `NearHold.apply`.
    public func mergingBlindShare(from raw: LaneGrid) -> LaneGrid {
        var out = self
        for lane in Lane.allCases {
            out[lane].blindFraction = Swift.max(self[lane].blindFraction, raw[lane].blindFraction)
        }
        return out
    }
}
