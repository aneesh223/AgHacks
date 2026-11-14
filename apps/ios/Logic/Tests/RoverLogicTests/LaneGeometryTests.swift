// Ported from OpenCane ios/Logic/Tests/CaneKitLogicTests/LaneGeometryTests.swift (commit fe86e10),
// author Aritro Bhattacharjee (repo aritroBh/OpenCane, predates this hackathon).
// Changed: one obstacle band (25 to 200 cm) instead of torso and head; MountTilt, HeadCoverNotice
// and head-cover-limit tests dropped; new tests for the 200 cm ceiling and a lens aimed at the
// ground (no coverage = NO DATA).
//
// Fixture: `syntheticDepth` renders a 256 x 192 landscape z-depth buffer through a pinhole
// (f = 128 / tan 33.5 deg, principal point at the centre) for a portrait phone pitched `pitchDeg`
// below the horizon and rolled `rollDeg`, `camH` metres above a flat floor, and returns the
// `LaneGeometry` built from the same rotation. A ray that hits nothing (sky) gets 6 m at
// confidence 0 (neither valid nor blind). World frame as ARKit: x right, y up, z back.
// Orientation on the real phone is only verifiable on hardware.

import Foundation
import Testing
@testable import RoverLogic

private enum Surface {
    case wall(forward: Float)
    case hangingSign(forward: Float, bottom: Float, top: Float, lateral: ClosedRange<Float>)
    case person(forward: Float, lateral: ClosedRange<Float>, top: Float)
    case box(forward: Float, top: Float, lateral: ClosedRange<Float>)
}

private let bufW = 256
private let bufH = 192
private let focal: Float = 128 / tan(33.5 * .pi / 180)
private let cx: Float = 128
private let cy: Float = 96

private func syntheticDepth(pitchDeg: Float, rollDeg: Float = 0, camH: Float = 0.95,
                            surfaces: [Surface] = []) -> (depth: [Float], confidence: [UInt8], geometry: LaneGeometry) {
    let t = pitchDeg * .pi / 180, r = rollDeg * .pi / 180
    let (s, c) = (sin(t), cos(t))
    let x0 = SIMD3<Float>(0, -c, s), y0 = SIMD3<Float>(1, 0, 0), z = SIMD3<Float>(0, s, c)
    let x = cos(r) * x0 + sin(r) * y0
    let y = -sin(r) * x0 + cos(r) * y0
    let geometry = LaneGeometry(fx: focal, fy: focal, cx: cx, cy: cy, upX: x.y, upY: y.y, upZ: z.y)
    var depth = [Float](repeating: 6, count: bufW * bufH)
    var conf = [UInt8](repeating: 0, count: bufW * bufH)
    for v in 0..<bufH {
        for u in 0..<bufW {
            let a = (Float(u) - cx) / focal, b = -(Float(v) - cy) / focal
            let dir = a * x + b * y - z
            let right = dir.x, up = dir.y, fwd = -dir.z
            var best = Float.infinity
            if up < 0 { best = min(best, camH / -up) }
            for surface in surfaces {
                let f: Float, inside: (Float, Float) -> Bool
                switch surface {
                case .wall(let w): f = w; inside = { _, _ in true }
                case .hangingSign(let w, let lo, let hi, let lat): f = w; inside = { h, l in h >= lo && h <= hi && lat.contains(l) }
                case .person(let w, let lat, let top): f = w; inside = { h, l in h >= 0 && h <= top && lat.contains(l) }
                case .box(let w, let top, let lat): f = w; inside = { h, l in h >= 0 && h <= top && lat.contains(l) }
                }
                guard fwd > 0 else { continue }
                let d = f / fwd
                if d < best, inside(camH + d * up, d * right) { best = d }
            }
            if best.isFinite, best < 6 {
                depth[v * bufW + u] = best
                conf[v * bufW + u] = 2
            }
        }
    }
    return (depth, conf, geometry)
}

private func lanes(_ scene: (depth: [Float], confidence: [UInt8], geometry: LaneGeometry),
                   config: LaneConfig = LaneConfig()) -> LaneGrid {
    LaneMath.computeLanes(depth: scene.depth, confidence: scene.confidence, width: bufW, height: bufH,
                          config: config, geometry: scene.geometry)
}

private func distances(_ g: LaneGrid) -> [Float] { Lane.allCases.map { g[$0].distance } }
private let inf: [Float] = [.infinity, .infinity, .infinity]

@Suite("Lane geometry and metric band")
struct LaneGeometryTests {

    // MARK: Floor rejection

    /// A forward-tilted LiDAR sees the ground. Metric mode drops it by height: at 45 deg the
    /// floor 1.3 m ahead is not an obstacle, and the lane is seen (clear, not no-data).
    @Test func metricBandDropsTheFloorAtFortyFiveDegrees() {
        let g = lanes(syntheticDepth(pitchDeg: 45))
        #expect(g.bandMode == .metric)
        #expect(distances(g) == inf)
        #expect(Lane.allCases.allSatisfy { g[$0].covered && g[$0].hasData })
    }

    @Test func metricBandDropsTheFloorAtFiveDegrees() {
        let g = lanes(syntheticDepth(pitchDeg: 5))
        #expect(distances(g) == inf)
        #expect(Lane.allCases.allSatisfy { g[$0].covered && g[$0].hasData })
    }

    @Test func rollDoesNotBreakTheBand() {
        #expect(distances(lanes(syntheticDepth(pitchDeg: 5, rollDeg: 10))) == inf)
    }

    // MARK: Obstacles

    @Test func aWallFillsEveryLane() {
        let g = lanes(syntheticDepth(pitchDeg: 5, surfaces: [.wall(forward: 1.0)]))
        for lane in Lane.allCases { #expect(abs(g[lane].distance - 1.0) < 0.1) }
    }

    @Test func aWallAtFortyFiveDegreesStillReads() {
        let g = lanes(syntheticDepth(pitchDeg: 45, surfaces: [.wall(forward: 1.0)]))
        #expect(g.center.distance > 0.8 && g.center.distance < 1.1)
    }

    @Test func aPersonInTheCentreLane() {
        let g = lanes(syntheticDepth(pitchDeg: 5, surfaces: [.person(forward: 1.5, lateral: -0.2...0.2, top: 1.75)]))
        #expect(abs(g.center.distance - 1.5) < 0.1)
        #expect(g.left.distance.isInfinite && g.right.distance.isInfinite)
    }

    @Test func aKneeHighBoxAtFortyFiveDegrees() {
        let g = lanes(syntheticDepth(pitchDeg: 45, surfaces: [.box(forward: 1.0, top: 0.5, lateral: -2...2)]))
        #expect(abs(g.center.distance - 1.0) < 0.2)
    }

    /// A branch or sign between the floor cut and the ceiling is an obstacle for the cart.
    @Test func aHangingSignUnderTheCeilingIsAnObstacle() {
        let g = lanes(syntheticDepth(pitchDeg: 5, surfaces: [.hangingSign(forward: 1.3, bottom: 1.5, top: 1.9, lateral: -0.2...0.2)]))
        #expect(abs(g.center.distance - 1.3) < 0.1)
        #expect(g.left.distance.isInfinite && g.right.distance.isInfinite)
    }

    /// Canopy above `ceilingHeightCm` (200 cm) is not an obstacle; the same board lower is.
    @Test func canopyAboveTheCeilingIsDropped() {
        let high = lanes(syntheticDepth(pitchDeg: 5, surfaces: [.hangingSign(forward: 3.0, bottom: 2.1, top: 2.4, lateral: -0.5...0.5)]))
        #expect(high.center.distance.isInfinite)
        let low = lanes(syntheticDepth(pitchDeg: 5, surfaces: [.hangingSign(forward: 3.0, bottom: 1.6, top: 1.9, lateral: -0.5...0.5)]))
        #expect(abs(low.center.distance - 3.0) < 0.15)
    }

    // MARK: Coverage

    /// A lens aimed at the ground cannot see obstacle height at 1.5 m: the lane is uncovered and
    /// NO DATA, never clear. Covered through 45 deg; gone by 70 deg.
    @Test func aLensAimedAtTheGroundHasNoCoverage() {
        #expect(Lane.allCases.allSatisfy { lanes(syntheticDepth(pitchDeg: 45))[$0].covered })
        let steep = lanes(syntheticDepth(pitchDeg: 70))
        #expect(Lane.allCases.allSatisfy { !steep[$0].covered && !steep[$0].hasData })
        #expect(distances(steep) == inf)
    }

    /// Blind samples count toward the band their ray normally feeds.
    @Test func blindSamplesCountTowardTheirNominalBand() {
        var scene = syntheticDepth(pitchDeg: 5)
        for v in 0..<bufH {
            for u in 0..<bufW where bufH - 1 - v < 64 { scene.depth[v * bufW + u] = 0 }
        }
        let g = lanes(scene)
        #expect(g.left.blindFraction > 0.95)
        #expect(g.center.blindFraction == 0)
    }

    // MARK: Geometry primitives

    @Test func pitchOnlyGeometryMatchesTheTransformRow() {
        for pitch: Float in [0, 5, 30, 45] {
            let fromRotation = syntheticDepth(pitchDeg: pitch).geometry
            let p = LaneGeometry.pitchOnly(downDeg: pitch, fx: focal, fy: focal, cx: cx, cy: cy)
            #expect(abs(fromRotation.upX - p.upX) < 1e-5)
            #expect(abs(fromRotation.upY - p.upY) < 1e-5)
            #expect(abs(fromRotation.upZ - p.upZ) < 1e-5)
            #expect(abs(p.pitchDownDeg - pitch) < 0.01)
        }
        let landscape = LaneGeometry.pitchOnly(downDeg: 10, portrait: false, fx: focal, fy: focal, cx: cx, cy: cy)
        #expect(landscape.upX == 0 && landscape.upY > 0.98)
    }

    @Test func heightIsLinearInDepth() {
        let level = LaneGeometry.pitchOnly(downDeg: 0, fx: focal, fy: focal, cx: cx, cy: cy)
        #expect(level.heightCm(u: 128, v: 96, depthM: 0, cameraHeightCm: 95) == 95)
        #expect(abs(level.heightCm(u: 128, v: 96, depthM: 3, cameraHeightCm: 95) - 95) < 1e-3)
        let steep = LaneGeometry.pitchOnly(downDeg: 45, fx: focal, fy: focal, cx: cx, cy: cy)
        let h1 = steep.heightCm(u: 128, v: 96, depthM: 1, cameraHeightCm: 95)
        let h2 = steep.heightCm(u: 128, v: 96, depthM: 2, cameraHeightCm: 95)
        #expect(abs(h1 - (95 - 70.71)) < 0.05)
        #expect(abs((h2 - 95) - 2 * (h1 - 95)) < 0.05)
    }

    /// Camera pitched down 5 deg: the transform's Z column has y = +sin 5 deg, read as +5 (down).
    @Test func tiltSignIsDownPositive() {
        let down5 = Float(sin(5.0 * Double.pi / 180))
        #expect(abs(LaneGeometry.downDegrees(cameraZColumnY: down5) - 5) < 0.01)
        #expect(LaneGeometry.downDegrees(cameraZColumnY: -down5) < 0)
        #expect(LaneGeometry.downDegrees(cameraZColumnY: 0) == 0)
        #expect(LaneGeometry.downDegrees(cameraZColumnY: 2) == 90)      // clamped, never NaN
    }
}
