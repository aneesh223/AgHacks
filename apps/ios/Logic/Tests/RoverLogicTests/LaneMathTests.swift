// Ported from OpenCane ios/Logic/Tests/CaneKitLogicTests/LaneMathTests.swift (commit fe86e10),
// author Aritro Bhattacharjee (repo aritroBh/OpenCane, predates this hackathon).
// Changed: one band per lane instead of head and torso; centre window, MountTilt and ground
// hazard tests dropped; new tests for valid fraction, the no-data rule and the defaults.
//
// Fixture: `portraitBuffer` builds a 256 x 192 landscape buffer from a scene-space function with
// the engine's remap (bufX = sceneY, bufY = bufH - 1 - sceneX). Scene = 192 wide x 256 tall;
// lanes 64 px; rows mode keeps the top 192 scene rows (bottom 25 percent is ground).

import Foundation
import Testing
@testable import RoverLogic

private func portraitBuffer(bufW: Int = 256, bufH: Int = 192,
                            _ f: (_ sceneX: Int, _ sceneY: Int) -> Float) -> [Float] {
    var d = [Float](repeating: 0, count: bufW * bufH)
    for by in 0..<bufH {
        for bx in 0..<bufW {
            d[by * bufW + bx] = f(bufH - 1 - by, bx)
        }
    }
    return d
}

/// Confidence map that is `low` on the left scene third and `rest` elsewhere.
private func leftThirdConfidence(low: UInt8, rest: UInt8 = 2) -> [UInt8] {
    var conf = [UInt8](repeating: rest, count: 256 * 192)
    for by in 0..<192 {
        for bx in 0..<256 where (192 - 1 - by) < 64 { conf[by * 256 + bx] = low }
    }
    return conf
}

private func distances(_ g: LaneGrid) -> [Float] { Lane.allCases.map { g[$0].distance } }

@Suite("Lane math (rows mode)")
struct LaneMathTests {

    @Test func uniformWallReadsSameEverywhere() {
        let g = LaneMath.computeLanes(depth: portraitBuffer { _, _ in 3.0 }, confidence: nil, width: 256, height: 192)
        #expect(distances(g) == [3, 3, 3])
        #expect(g.bandMode == .rows)
        #expect(Lane.allCases.allSatisfy { g[$0].hasData && g[$0].covered && !g[$0].held })
        #expect(Lane.allCases.allSatisfy { g[$0].validFraction == 1 && g[$0].blindFraction == 0 })
    }

    @Test func leftWallOnlyHitsLeftLane() {
        let g = LaneMath.computeLanes(depth: portraitBuffer { x, _ in x < 64 ? 1.0 : 4.0 }, confidence: nil, width: 256, height: 192)
        #expect(distances(g) == [1, 4, 4])
    }

    @Test func mirrorSwapsLeftAndRight() {
        var c = LaneConfig()
        c.mirrorLeftRight = true
        let g = LaneMath.computeLanes(depth: portraitBuffer { x, _ in x < 64 ? 1.0 : 4.0 }, confidence: nil,
                                      width: 256, height: 192, config: c)
        #expect(distances(g) == [4, 4, 1])
    }

    /// Rows mode (no pose yet): the bottom quarter of the view is ground and is never an obstacle.
    @Test func groundBandIsSkippedWithoutGeometry() {
        let g = LaneMath.computeLanes(depth: portraitBuffer { _, y in y >= 192 ? 0.3 : 4.0 }, confidence: nil, width: 256, height: 192)
        #expect(distances(g) == [4, 4, 4])
    }

    /// Low-confidence pixels are dropped. With nothing valid left the lane is NO DATA, not clear
    /// (OpenCane reported clear here; RoverLogic refuses to claim clear on no evidence).
    @Test func lowConfidencePixelsAreIgnoredAndTheLaneHasNoData() {
        let d = portraitBuffer { x, _ in x < 64 ? 1.0 : 4.0 }
        let g = LaneMath.computeLanes(depth: d, confidence: leftThirdConfidence(low: 0), width: 256, height: 192)
        #expect(g.left.distance == .infinity)
        #expect(g.left.validFraction == 0)
        #expect(!g.left.hasData)
        #expect(g.center.distance == 4 && g.center.hasData)
    }

    /// Medium confidence (1) must be accepted: the default `minConfidence` is 1.
    @Test func mediumConfidenceIsAccepted() {
        let d = portraitBuffer { x, _ in x < 64 ? 1.0 : 4.0 }
        let g = LaneMath.computeLanes(depth: d, confidence: leftThirdConfidence(low: 1), width: 256, height: 192)
        #expect(g.left.distance == 1)
    }

    /// Under 35 cm SPAD saturation marks returns confidence 0; proximity overrides confidence.
    @Test func pointBlankLowConfidenceObstacleIsDetected() {
        let d = portraitBuffer { x, _ in x < 64 ? 0.15 : 4.0 }
        let g = LaneMath.computeLanes(depth: d, confidence: leftThirdConfidence(low: 0), width: 256, height: 192)
        #expect(abs(g.left.distance - 0.15) < 0.01)
        #expect(g.center.distance == 4)
    }

    /// 0, NaN and <= 5 cm are blind: reported as a blind share, never as a 0 m hit.
    @Test func blindFractionIsReportedPerLane() {
        let g = LaneMath.computeLanes(depth: portraitBuffer { x, _ in x < 64 ? 0 : 4.0 }, confidence: nil, width: 256, height: 192)
        #expect(g.left.distance == .infinity && g.left.blindFraction > 0.95)
        #expect(!g.left.hasData)
        #expect(g.center.blindFraction == 0 && g.center.distance == 4)
        // NaN counts as blind; a half-blind lane reports about a half and still reads.
        let half = portraitBuffer { x, y in (x >= 64 && x < 128 && y < 96) ? Float.nan : 4.0 }
        let h = LaneMath.computeLanes(depth: half, confidence: nil, width: 256, height: 192)
        #expect(abs(h.center.blindFraction - 0.5) < 0.05)
        #expect(h.center.distance == 4)
        // 4 cm is under the 5 cm validity floor: blind.
        let close = LaneMath.computeLanes(depth: portraitBuffer { _, _ in 0.04 }, confidence: nil, width: 256, height: 192)
        #expect(close.center.blindFraction == 1 && close.center.distance == .infinity)
    }

    /// A pole covering about 20 percent of the lane registers; a 4 percent speck does not.
    @Test func tenthPercentileNeedsMoreThanTenPercentOfTheLane() {
        let twenty = portraitBuffer { x, y in (x >= 64 && x < 128 && y < 40) ? 1.0 : 4.0 }
        let speck = portraitBuffer { x, y in (x >= 64 && x < 128 && y < 8) ? 1.0 : 4.0 }
        #expect(LaneMath.computeLanes(depth: twenty, confidence: nil, width: 256, height: 192).center.distance == 1)
        #expect(LaneMath.computeLanes(depth: speck, confidence: nil, width: 256, height: 192).center.distance == 4)
    }

    /// Fewer than `minSamplesPerLane` (8) valid samples: no distance.
    @Test func tooFewSamplesGiveNoDistance() {
        var c = LaneConfig()
        c.minSamplesPerLane = 100_000
        let g = LaneMath.computeLanes(depth: portraitBuffer { _, _ in 1.0 }, confidence: nil, width: 256, height: 192, config: c)
        #expect(g.center.distance == .infinity)
        // Everything was valid, so the lane is seen and clear, not no-data.
        #expect(g.center.hasData)
    }

    @Test func validFractionCountsUsableSamples() {
        // Every other scene row has low confidence in the centre lane: half the samples are usable.
        var conf = [UInt8](repeating: 2, count: 256 * 192)
        for by in 0..<192 {
            for bx in 0..<256 {
                let sx = 192 - 1 - by, sy = bx
                if sx >= 64 && sx < 128 && (sy / 4) % 2 == 1 { conf[by * 256 + bx] = 0 }
            }
        }
        let g = LaneMath.computeLanes(depth: portraitBuffer { _, _ in 4.0 }, confidence: conf, width: 256, height: 192)
        #expect(abs(g.center.validFraction - 0.5) < 0.01)
        #expect(g.left.validFraction == 1)
    }

    /// Clear needs evidence: under `minValidFraction` (10 percent) usable samples and no distance,
    /// the lane is NO DATA; at 25 percent it is clear.
    @Test func clearNeedsTheMinimumValidFraction() {
        func scene(validEvery n: Int) -> LaneGrid {
            var conf = [UInt8](repeating: 0, count: 256 * 192)
            for by in 0..<192 {
                for bx in 0..<256 where (bx / 4) % n == 0 { conf[by * 256 + bx] = 2 }
            }
            var c = LaneConfig()
            c.minSamplesPerLane = 100_000                 // no distance either way
            return LaneMath.computeLanes(depth: portraitBuffer { _, _ in 4.0 }, confidence: conf,
                                         width: 256, height: 192, config: c)
        }
        let sparse = scene(validEvery: 16)                // 3 of 48 sampled rows = 6.25 percent
        #expect(sparse.center.validFraction < 0.10 && !sparse.center.hasData)
        let enough = scene(validEvery: 4)                 // 25 percent
        #expect(enough.center.validFraction >= 0.10 && enough.center.hasData)
    }

    @Test func landscapeModeUsesBufferAsScene() {
        var d = [Float](repeating: 4, count: 256 * 192)
        for by in 0..<192 { for bx in 0..<85 { d[by * 256 + bx] = 1 } }
        var c = LaneConfig()
        c.rotateForPortrait = false
        let g = LaneMath.computeLanes(depth: d, confidence: nil, width: 256, height: 192, config: c)
        #expect(distances(g) == [1, 4, 4])
    }

    /// CVPixelBuffer rows are padded. The raw entry point must honour both strides.
    @Test func rawEntrypointHonoursPaddedRowStrides() {
        let W = 256, H = 192, dbpr = 1088, cbpr = 320
        let scene = portraitBuffer { x, _ in x < 64 ? 1.0 : 4.0 }
        var dbuf = [UInt8](repeating: 0xFF, count: dbpr * H)       // 0xFF padding = NaN if read
        var cbuf = [UInt8](repeating: 0, count: cbpr * H)
        for by in 0..<H {
            for bx in 0..<W {
                var v = scene[by * W + bx]
                withUnsafeBytes(of: &v) { src in
                    for k in 0..<4 { dbuf[by * dbpr + bx * 4 + k] = src[k] }
                }
                cbuf[by * cbpr + bx] = 1
            }
        }
        var scratch = [Float]()
        let g = dbuf.withUnsafeBytes { d in
            cbuf.withUnsafeBytes { c in
                LaneMath.computeLanes(depth: d.baseAddress!, depthBytesPerRow: dbpr,
                                      confidence: c.baseAddress!, confidenceBytesPerRow: cbpr,
                                      width: W, height: H, config: LaneConfig(), scratch: &scratch)
            }
        }
        #expect(distances(g) == [1, 4, 4])
        #expect(Lane.allCases.allSatisfy { g[$0].blindFraction == 0 })
    }

    @Test func defaultsAreTheDesignValues() {
        let c = LaneConfig()
        #expect(c.rotateForPortrait && !c.mirrorLeftRight)
        #expect(c.minConfidence == 1)
        #expect(c.groundSkipFraction == 0.25)
        #expect(c.subsampleStep == 4)
        #expect(c.minSamplesPerLane == 8)
        #expect(c.percentile == 0.10)
        #expect(c.minValidFraction == 0.10)
        #expect(c.closeOverrideThresholdM == 0.35)
        #expect(LaneConfig.minValidDepthM == 0.05)
        #expect(c.cameraHeightCm == 95)
        #expect(c.floorMaxHeightCm == 25)
        #expect(c.ceilingHeightCm == 200)
        #expect(c.coverageRangeCm == 150)
    }

    @Test func laneNamesAndOrder() {
        #expect(Lane.allCases == [.left, .center, .right])
        #expect(Lane.allCases.map(\.name) == ["left", "center", "right"])
    }
}

@Suite("Publish gate")
struct PublishGateTests {
    /// 30 Hz ARKit frames through a 15 Hz cap publish every second frame (15 Hz), not every third.
    @Test func publishGateHitsFifteenHertzFromThirtyHertzFrames() {
        var g = PublishGate(maxRate: 15)
        #expect((0..<300).filter { g.shouldPublish(at: 1000 + Double($0) / 30) }.count == 150)
        var h = PublishGate(maxRate: 15)
        #expect((0..<600).filter { h.shouldPublish(at: 1000 + Double($0) / 60) }.count == 150)
        #expect(PublishGate.toleranceSeconds == 0.004)
    }
}
