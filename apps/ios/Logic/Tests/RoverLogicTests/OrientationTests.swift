// New for OpenRover. Metric-mode lane mapping must follow the phone's actual orientation
// (review of the on-device path: a landscape phone with an obstacle only on the physical left
// reported it in every lane; an upside-down phone swapped left and right). Also pins that a
// tracking-limited report freezes CueDecider like an untrusted one. All scenes are SYNTHETIC.
//
// Renderer: the same pinhole as LaneGeometryTests (256 x 192 landscape z-depth buffer,
// f = 128 / tan 33.5 deg, principal point at the centre, camera `camH` m above a flat floor,
// sky = 6 m at confidence 0). The phone starts upright portrait and is rolled `rollDeg` about
// the optical axis: 0 upright portrait, 90 and 270 the two landscapes, 180 upside-down portrait.
// Lateral is metres to the operator's right (negative = left), as in the world frame.

import Foundation
import Testing
@testable import RoverLogic

private let bufW = 256
private let bufH = 192
private let focal: Float = 128 / tan(33.5 * .pi / 180)

private struct Box {
    var forward: Float
    var top: Float
    var lateral: ClosedRange<Float>
}

private func render(pitchDeg: Float, rollDeg: Float, camH: Float = 0.95,
                    boxes: [Box] = []) -> (depth: [Float], confidence: [UInt8], geometry: LaneGeometry) {
    let t = pitchDeg * .pi / 180, r = rollDeg * .pi / 180
    let (s, c) = (sin(t), cos(t))
    let x0 = SIMD3<Float>(0, -c, s), y0 = SIMD3<Float>(1, 0, 0), z = SIMD3<Float>(0, s, c)
    let x = cos(r) * x0 + sin(r) * y0
    let y = -sin(r) * x0 + cos(r) * y0
    let geometry = LaneGeometry(fx: focal, fy: focal, cx: 128, cy: 96, upX: x.y, upY: y.y, upZ: z.y)
    var depth = [Float](repeating: 6, count: bufW * bufH)
    var conf = [UInt8](repeating: 0, count: bufW * bufH)
    for v in 0..<bufH {
        for u in 0..<bufW {
            let a = (Float(u) - 128) / focal, b = -(Float(v) - 96) / focal
            let dir = a * x + b * y - z
            let right = dir.x, up = dir.y, fwd = -dir.z
            var best = Float.infinity
            if up < 0 { best = camH / -up }
            for box in boxes where fwd > 0 {
                let d = box.forward / fwd
                let h = camH + d * up, l = d * right
                if d < best, h >= 0, h <= box.top, box.lateral.contains(l) { best = d }
            }
            if best < 6 { depth[v * bufW + u] = best; conf[v * bufW + u] = 2 }
        }
    }
    return (depth, conf, geometry)
}

private func lanes(_ scene: (depth: [Float], confidence: [UInt8], geometry: LaneGeometry)) -> LaneGrid {
    LaneMath.computeLanes(depth: scene.depth, confidence: scene.confidence, width: bufW, height: bufH,
                          geometry: scene.geometry)
}

private let rolls: [Float] = [0, 90, 180, 270]
private let boxAt: [Lane: ClosedRange<Float>] = [.left: -0.6 ... -0.35, .center: -0.1...0.1, .right: 0.35...0.6]

@Suite("Lane orientation (metric mode)")
struct OrientationTests {

    @Test(arguments: [Float(0), 90, 180, 270])
    func aBoxIsReportedInItsPhysicalLane(rollDeg: Float) {
        for (lane, lateral) in boxAt {
            let g = lanes(render(pitchDeg: 10, rollDeg: rollDeg, boxes: [Box(forward: 1.2, top: 0.6, lateral: lateral)]))
            #expect(g.bandMode == .metric)
            for other in Lane.allCases {
                if other == lane {
                    #expect(abs(g[other].distance - 1.2) < 0.3, "roll \(rollDeg): box \(lane) read \(g[other].distance)")
                } else {
                    #expect(g[other].distance.isInfinite, "roll \(rollDeg): box \(lane) leaked into \(other)")
                    #expect(g[other].hasData, "roll \(rollDeg): \(other) should be seen and clear")
                }
            }
        }
    }

    @Test(arguments: [Float(0), 90, 180, 270])
    func anEmptyTiltedFloorIsClearInEveryLane(rollDeg: Float) {
        for pitch: Float in [10, 30, 45] {
            let g = lanes(render(pitchDeg: pitch, rollDeg: rollDeg))
            for lane in Lane.allCases {
                #expect(g[lane].distance.isInfinite && g[lane].covered && g[lane].hasData,
                        "roll \(rollDeg) pitch \(pitch) lane \(lane)")
            }
        }
    }

    /// Camera within about 15 deg of straight down: the horizontal image axis cannot be told
    /// from gravity, so every lane is uncovered and NO DATA (never CLEAR, never a guessed side).
    @Test func gravityAlongTheOpticalAxisMeansNoCoverage() {
        for roll in rolls {
            let g = lanes(render(pitchDeg: 80, rollDeg: roll, boxes: [Box(forward: 0.3, top: 0.6, lateral: -0.6 ... -0.35)]))
            #expect(Lane.allCases.allSatisfy { !g[$0].covered && !g[$0].hasData && g[$0].distance.isInfinite },
                    "roll \(roll)")
            #expect(g.bandMode == .metric)
        }
        #expect(LaneConfig.minLevelAxisUp == 0.26)
    }

    /// Upright portrait keeps the exact pre-change mapping: same distances, fractions and flags.
    @Test func uprightPortraitMatchesThePitchOnlyGeometry() {
        let scene = render(pitchDeg: 10, rollDeg: 0, boxes: [Box(forward: 1.2, top: 0.6, lateral: -0.6 ... -0.35)])
        let p = LaneGeometry.pitchOnly(downDeg: 10, fx: focal, fy: focal, cx: 128, cy: 96)
        let a = lanes(scene)
        let b = LaneMath.computeLanes(depth: scene.depth, confidence: scene.confidence, width: bufW, height: bufH, geometry: p)
        for lane in Lane.allCases {
            #expect(a[lane].distance == b[lane].distance)
            #expect(abs(a[lane].validFraction - b[lane].validFraction) < 1e-6)
        }
    }

    /// `pitchOnly(portrait: false)` is the roll-90 landscape: right is +u.
    @Test func landscapePitchOnlyMapsLeftToLowU() {
        var depth = [Float](repeating: 4, count: bufW * bufH)
        for v in 0..<bufH { for u in 0..<85 { depth[v * bufW + u] = 1.0 } }
        let geo = LaneGeometry(fx: focal, fy: focal, cx: 128, cy: 96, upX: 0, upY: 1, upZ: 0)  // level landscape
        var config = LaneConfig()
        config.cameraHeightCm = 100
        config.floorMaxHeightCm = -1000
        config.ceilingHeightCm = 1000                               // keep every sample: test the axis only
        let g = LaneMath.computeLanes(depth: depth, confidence: nil, width: bufW, height: bufH, config: config, geometry: geo)
        #expect(g.left.distance == 1 && g.center.distance == 4 && g.right.distance == 4)
    }
}

@Suite("Cue decider: tracking-limited frames")
struct TrackingLimitedCueTests {

    private func report(center: Float, tracking: Bool) -> LaneReport {
        LaneReport(grid: LaneGrid(left: LaneReading(distance: 4), center: LaneReading(distance: center),
                                  right: LaneReading(distance: 4)),
                   timestamp: 0, depthAvailable: true, isTrusted: true, trackingNormal: tracking)
    }

    @Test func trackingLimitedReportDoesNotStartACue() {
        let d = CueDecider()
        #expect(d.update(report(center: 0.6, tracking: false), now: 0) == nil)
        #expect(d.active == .clear)
    }

    @Test func trackingLimitedReportFreezesARunningLoop() {
        let d = CueDecider()
        #expect(d.update(report(center: 1.0, tracking: true), now: 0) == .play(HapticCue(.obstacleCenter, distance: 1.0)))
        #expect(d.update(report(center: 0.6, tracking: false), now: 0.5) == nil)   // no retune
        #expect(d.update(report(center: 4.0, tracking: false), now: 1.0) == nil)   // no clear
        #expect(d.active == .obstacleCenter)
        #expect(d.update(report(center: 4.0, tracking: true), now: 1.5) == .stop)
    }
}
