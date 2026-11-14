// Ported from OpenCane ios/Logic/Sources/CaneKitLogic/LaneMath.swift (commit fe86e10),
// author Aritro Bhattacharjee (repo aritroBh/OpenCane, predates this hackathon).
// Changed: one obstacle band per lane (floor cut to a 200 cm ceiling) instead of head and torso
// bands; per-lane quality fields (valid fraction, hasData) added; the centre window used for
// ARKit mesh names, MountTilt and the cane head-cover helpers removed.
//
// Reduces one LiDAR depth map to three lanes (left, center, right) in front of the phone and
// reports the 10th-percentile depth per lane. Pure function over raw buffers so the glue can pass
// CVPixelBuffer memory without copying and the tests can pass plain arrays.
//
// Two band modes:
//   metric (ARKit has a pose): every sample is placed by its height above the ground,
//     h = cameraHeight + depth * g(u, v), g from the world-up row of ARKit's gravity-aligned
//     camera transform (`LaneGeometry`). Below `floorMaxHeightCm` is ground and is dropped (a
//     forward-tilted LiDAR sees the ground); at or above `ceilingHeightCm` is canopy and is
//     dropped. A lane whose rays cannot reach the band at `coverageRangeCm` is uncovered.
//   rows (no pose yet): the bottom `groundSkipFraction` of the upright image is ground, the rest
//     of the lane is one band.
//
// Invariants:
//   Depth is Float32 metres; confidence is UInt8 (0 low, 1 medium, 2 high; medium accepted).
//   A sample is valid only if finite and > 0.05 m and confident enough (or closer than 0.35 m,
//   where LiDAR saturation drops confidence). Non-finite or <= 0.05 m is blind. A far
//   low-confidence sample is rejected: neither valid nor blind.
//   Both row strides are honoured (CVPixelBuffer rows are padded).
//   Lane axis: metric mode takes it from gravity (any roll: portrait, upside down, landscape);
//   rows mode assumes upright portrait: bufX = sceneY, bufY = bufH - 1 - sceneX.
//   `.infinity` distance = nothing in the band (or too few samples). Whether that means CLEAR or
//   NO DATA is `LaneReading.hasData`.

import Foundation

/// The three lanes in front of the phone, in display order.
public enum Lane: Int, Sendable, CaseIterable, Hashable {
    case left = 0, center, right

    /// Lower-case word for UI strings ("left", "center", "right").
    public var name: String {
        switch self {
        case .left: return "left"
        case .center: return "center"
        case .right: return "right"
        }
    }
}

/// How the band was cut this frame.
public enum LaneBandMode: String, Sendable, Equatable {
    /// Bottom `groundSkipFraction` of the image skipped; no pose yet.
    case rows
    /// Every sample bucketed by its height above the ground (`LaneGeometry`).
    case metric
}

/// Scaled depth-map intrinsics plus the world-up components of the camera's three axes: what the
/// height of a depth sample needs.
///
/// Height above the ground of buffer pixel (u, v) with z-depth d (metres):
/// h = cameraHeight + d * g(u, v), g = upX * (u - cx) / fx - upY * (v - cy) / fy - upZ.
/// This is the y component of T * (xc, yc, -d, 1) with xc = (u - cx) / fx * d and
/// yc = -(v - cy) / fy * d, the same back-projection OpenCane's GroundSampler uses, so roll is
/// compensated for free.
///
/// Glue (per ARFrame, skip while `camera.trackingState == .notAvailable`):
///     let sx = Float(depthW) / Float(camera.imageResolution.width)
///     let sy = Float(depthH) / Float(camera.imageResolution.height)
///     let K = camera.intrinsics, T = camera.transform
///     LaneGeometry(fx: K[0][0] * sx, fy: K[1][1] * sy, cx: K[2][0] * sx, cy: K[2][1] * sy,
///                  upX: T.columns.0.y, upY: T.columns.1.y, upZ: T.columns.2.y)
/// The world must be gravity-aligned (`worldAlignment = .gravity`, the ARKit default).
public struct LaneGeometry: Sendable, Equatable {
    /// Focal lengths in depth-map pixels (landscape buffer coordinates).
    public var fx, fy: Float
    /// Principal point in depth-map pixels (landscape buffer coordinates).
    public var cx, cy: Float
    /// World-up component of the camera's x, y and z axes (`T.columns.0.y`, `.1.y`, `.2.y`).
    public var upX, upY, upZ: Float

    public init(fx: Float, fy: Float, cx: Float, cy: Float, upX: Float, upY: Float, upZ: Float) {
        self.fx = fx
        self.fy = fy
        self.cx = cx
        self.cy = cy
        self.upX = upX
        self.upY = upY
        self.upZ = upZ
    }

    /// Tests and offline replay: a camera with no roll, pitched `downDeg` below the horizon.
    /// Portrait: up components (-cos, 0, sin). Landscape: (0, cos, sin).
    public static func pitchOnly(downDeg: Float, portrait: Bool = true, fx: Float, fy: Float, cx: Float, cy: Float) -> LaneGeometry {
        let rad = downDeg * .pi / 180
        if portrait {
            return LaneGeometry(fx: fx, fy: fy, cx: cx, cy: cy, upX: -cos(rad), upY: 0, upZ: sin(rad))
        }
        return LaneGeometry(fx: fx, fy: fy, cx: cx, cy: cy, upX: 0, upY: cos(rad), upZ: sin(rad))
    }

    /// Height gained per metre of z-depth along the ray through buffer pixel (u, v).
    @inline(__always)
    public func heightGain(u: Int, v: Int) -> Float {
        upX * (Float(u) - cx) / fx - upY * (Float(v) - cy) / fy - upZ
    }

    /// Height above the ground (cm) of the sample at (u, v) with z-depth `depthM` metres.
    @inline(__always)
    public func heightCm(u: Int, v: Int, depthM: Float, cameraHeightCm: Float) -> Float {
        cameraHeightCm + depthM * 100 * heightGain(u: u, v: v)
    }

    /// Pitch below the horizon, degrees (positive = down).
    public var pitchDownDeg: Float { Self.downDegrees(cameraZColumnY: upZ) }

    /// Camera angle below the horizon (degrees, positive = down) from `T.columns.2.y` of ARKit's
    /// gravity-aligned camera transform. The camera looks along -Z, so pitched down by t the
    /// Z column has y = +sin t. Clamped so a bad input never yields NaN.
    public static func downDegrees(cameraZColumnY y: Float) -> Float {
        asin(max(-1, min(1, y))) * 180 / .pi
    }
}

/// Tunables for `LaneMath.computeLanes`. Every default is DESIGN: inherited from the OpenCane
/// cane mount (or chosen for the cart where noted) and not validated on the cart.
public struct LaneConfig: Sendable, Equatable {
    /// DESIGN. Samples at or below this depth (m) are blind: the LiDAR returns 0 or tiny values
    /// inside its saturation range.
    public static let minValidDepthM: Float = 0.05
    /// DESIGN, new for OpenRover. Metric mode: the in-image part of world-up (hypot(upX, upY))
    /// must be at least this to tell the horizontal image axis from gravity. 0.26 is about
    /// sin 15 deg: the camera within roughly 15 deg of straight down or up. Below it every lane
    /// is uncovered (NO DATA).
    public static let minLevelAxisUp: Float = 0.26

    /// DESIGN. Rows mode only (no pose yet): treat the phone as upright portrait (the landscape
    /// sensor buffer is the scene rotated 90 deg). Ignored in metric mode, which derives the
    /// lane axis and its direction from gravity (`LaneGeometry`), so it is redundant there.
    public var rotateForPortrait = true
    /// DESIGN. Swap left and right after mapping, in both modes. In OpenCane this compensated a
    /// phone mounted the other way up; in metric mode that case is now automatic, so leave it
    /// false unless the screen is read by someone facing the camera.
    public var mirrorLeftRight = false
    /// DESIGN. ARKit confidence floor: 0 low, 1 medium, 2 high. Lower pixels are rejected.
    public var minConfidence: UInt8 = 1
    /// DESIGN. Rows mode only: bottom fraction of the upright image skipped as ground.
    public var groundSkipFraction: Float = 0.25
    /// DESIGN. Sample every Nth pixel on both axes (clamped to >= 1).
    public var subsampleStep = 4
    /// DESIGN. Fewer band samples than this: the lane reports `.infinity`. In metric mode also
    /// the coverage bar (rays reaching the band at `coverageRangeCm`).
    public var minSamplesPerLane = 8
    /// DESIGN. Percentile of the sorted band samples to report (0.10 = the nearest 10 percent).
    public var percentile: Float = 0.10
    /// DESIGN, new for OpenRover. A lane with no distance claims CLEAR only when at least this
    /// share of its sampled pixels gave a usable depth; otherwise it is NO DATA.
    public var minValidFraction: Float = 0.10
    /// DESIGN. Below this depth (m) a low-confidence reading is still accepted: LiDAR SPAD
    /// saturation marks point-blank returns confidence 0.
    public var closeOverrideThresholdM: Float = 0.35
    /// DESIGN. Metric mode: camera height above the ground (cm). OpenCane's cane mount value;
    /// the glue must set the measured cart mount height.
    public var cameraHeightCm: Float = 95
    /// DESIGN. Metric mode: samples lower than this (cm) are ground and dropped.
    public var floorMaxHeightCm: Float = 25
    /// DESIGN, new for OpenRover. Metric mode: samples at or above this (cm) are canopy and
    /// dropped (OpenCane's head band had no upper bound).
    public var ceilingHeightCm: Float = 200
    /// DESIGN. Metric mode: range (cm of z-depth) at which coverage and blind bucketing are judged.
    public var coverageRangeCm: Float = 150

    public init() {}
}

/// One lane's result for one frame.
public struct LaneReading: Sendable, Equatable {
    /// Nearest obstacle (10th percentile of the band), metres. `.infinity` = nothing in the band.
    public var distance: Float
    /// Share (0 to 1) of the lane's sampled pixels that gave a usable depth (any height).
    public var validFraction: Float
    /// Share (0 to 1) of the rays nominally in the band that were blind (0, NaN, <= 5 cm), out of
    /// those rays that were blind or gave any valid return (floor and canopy included).
    public var blindFraction: Float
    /// Metric mode: enough rays reach the band at `coverageRangeCm`. Always true in rows mode.
    public var covered: Bool
    /// False = the lane cannot say CLEAR: uncovered, or no distance and under `minValidFraction`.
    /// A measured distance always counts as data; a held lane (`NearHold`) is data.
    public var hasData: Bool
    /// The distance was substituted by `NearHold` (point-blank), not measured this frame.
    public var held: Bool

    public init(distance: Float, validFraction: Float = 1, blindFraction: Float = 0,
                covered: Bool = true, hasData: Bool = true, held: Bool = false) {
        self.distance = distance
        self.validFraction = validFraction
        self.blindFraction = blindFraction
        self.covered = covered
        self.hasData = hasData
        self.held = held
    }

    /// A lane with no data at all (no depth frame yet).
    public static let noData = LaneReading(distance: .infinity, validFraction: 0, blindFraction: 0,
                                           covered: false, hasData: false)

    /// The distance consumers should act on: `.infinity` when the lane has no data.
    public var effectiveDistance: Float { hasData ? distance : .infinity }

    /// DESIGN. The bound a held lane shows (m). A lane is held only after its last measured
    /// distance was under `NearHoldConfig.armBelowM` and the sensor then went blind, so all that is
    /// known is "closer than that", never the `pointBlankM` sentinel the decision logic uses.
    public static let heldBoundM: Float = NearHoldConfig().armBelowM

    /// UI number without unit: "1.3", "<0.6" for a held lane, nil for no data or a clear lane.
    public var displayNumber: String? {
        guard hasData else { return nil }
        if held { return "<" + String(format: "%.1f", LaneReading.heldBoundM) }
        guard distance.isFinite else { return nil }
        return String(format: "%.1f", distance)
    }

    /// UI text: "--" for no data, "clear" for a seen, empty lane, "<0.6 m" for a held lane (too
    /// close to measure), else one decimal ("1.3 m"). Never the held sentinel.
    public var displayDistance: String {
        guard hasData else { return "--" }
        if let number = displayNumber { return number + " m" }
        return "clear"
    }

    /// VoiceOver text: "no data", "clear", "closer than 0.6 meters, too close to measure",
    /// else "1.3 meters".
    public var spokenDistance: String {
        guard hasData else { return "no data" }
        if held {
            return "closer than " + String(format: "%.1f", LaneReading.heldBoundM) + " meters, too close to measure"
        }
        guard distance.isFinite else { return "clear" }
        return String(format: "%.1f meters", distance)
    }
}

/// One frame's three lane readings.
public struct LaneGrid: Sendable, Equatable {
    public var left: LaneReading
    public var center: LaneReading
    public var right: LaneReading
    /// How the band was cut this frame.
    public var bandMode: LaneBandMode

    public init(left: LaneReading, center: LaneReading, right: LaneReading, bandMode: LaneBandMode = .rows) {
        self.left = left
        self.center = center
        self.right = right
        self.bandMode = bandMode
    }

    /// Every lane no-data: the value before the first depth frame.
    public static let noDepth = LaneGrid(left: .noData, center: .noData, right: .noData)

    public subscript(lane: Lane) -> LaneReading {
        get {
            switch lane {
            case .left: return left
            case .center: return center
            case .right: return right
            }
        }
        set {
            switch lane {
            case .left: left = newValue
            case .center: center = newValue
            case .right: right = newValue
            }
        }
    }
}

/// Depth map to lane grid. Stateless.
public enum LaneMath {

    private enum Sample {
        case valid(Float)
        case blind
        case rejected
    }

    /// Reduce one depth frame to a `LaneGrid` (raw entry point over CVPixelBuffer memory).
    /// - Parameters:
    ///   - depth: base address of a Float32 depth map (metres), row stride `depthBytesPerRow`.
    ///   - confidence: optional UInt8 map with the same dimensions (nil = every pixel confident).
    ///   - width, height: sensor buffer size in pixels (landscape).
    ///   - scratch: reusable sample buffer owned by the caller (no per-frame allocation).
    ///   - geometry: camera pose and intrinsics for the metric band; nil = rows mode.
    public static func computeLanes(
        depth: UnsafeRawPointer,
        depthBytesPerRow: Int,
        confidence: UnsafeRawPointer?,
        confidenceBytesPerRow: Int,
        width bufW: Int,
        height bufH: Int,
        config: LaneConfig = LaneConfig(),
        scratch: inout [Float],
        geometry: LaneGeometry? = nil
    ) -> LaneGrid {
        let step = max(1, config.subsampleStep)

        // Lane axis. Lane position p runs from the operator's left (0) to right (laneLength - 1);
        // scan position q runs across it. Metric mode derives both from gravity: the operator's
        // right in camera coordinates is forward x up = (upY, -upX, 0), which in buffer pixels is
        // (du, dv) = (upY, upX) (camera y is -v). The image axis with the larger component is the
        // horizontal one; its sign says which end is right. Rows mode (no pose) assumes the
        // configured orientation: upright portrait by default (`rotateForPortrait`).
        let lanesAlongU: Bool
        let rightTowardHigh: Bool
        if let geometry {
            let du = geometry.upY, dv = geometry.upX
            guard (du * du + dv * dv).squareRoot() >= LaneConfig.minLevelAxisUp else {
                var unseen = LaneGrid.noDepth
                unseen.bandMode = .metric
                return unseen
            }
            lanesAlongU = abs(du) > abs(dv)
            rightTowardHigh = lanesAlongU ? du > 0 : dv > 0
        } else {
            lanesAlongU = !config.rotateForPortrait
            rightTowardHigh = !config.rotateForPortrait
        }
        let laneLength = lanesAlongU ? bufW : bufH
        let scanLength = lanesAlongU ? bufH : bufW
        let laneW = laneLength / 3
        // Rows mode reads only the scan rows above the ground skip; metric mode reads them all.
        let rowEnd = geometry == nil ? max(2, Int(Float(scanLength) * (1 - config.groundSkipFraction))) : scanLength
        let camCm = config.cameraHeightCm
        let rangeCm = config.coverageRangeCm

        @inline(__always) func read(bx: Int, by: Int) -> Sample {
            let d = depth.load(fromByteOffset: by * depthBytesPerRow + bx * MemoryLayout<Float>.stride, as: Float.self)
            guard d.isFinite, d > LaneConfig.minValidDepthM else { return .blind }
            if d < config.closeOverrideThresholdM { return .valid(d) }
            if let confidence {
                let c = confidence.load(fromByteOffset: by * confidenceBytesPerRow + bx, as: UInt8.self)
                if c < config.minConfidence { return .rejected }
            }
            return .valid(d)
        }

        @inline(__always) func inBand(_ hCm: Float) -> Bool {
            hCm >= config.floorMaxHeightCm && hCm < config.ceilingHeightCm
        }

        var grid = LaneGrid.noDepth
        grid.bandMode = geometry == nil ? .rows : .metric

        for lane in Lane.allCases {
            let sx0 = lane.rawValue * laneW
            let sx1 = sx0 + laneW
            scratch.removeAll(keepingCapacity: true)
            var sampled = 0, valid = 0, blind = 0, nominalRays = 0, readableNominal = 0

            var sy = 0
            while sy < rowEnd {
                var sx = sx0
                while sx < sx1 {
                    let p = rightTowardHigh ? sx : laneLength - 1 - sx
                    let bx = lanesAlongU ? p : sy
                    let by = lanesAlongU ? sy : p
                    sampled += 1
                    var gain: Float = 0
                    var nominalInBand = true
                    if let geometry {
                        gain = geometry.heightGain(u: bx, v: by)
                        nominalInBand = inBand(camCm + rangeCm * gain)
                        if nominalInBand { nominalRays += 1 }
                    }
                    switch read(bx: bx, by: by) {
                    case .blind:
                        // A blind pixel counts toward the band its ray normally feeds, so a
                        // surface against the lens blinds the lane it would fill.
                        if nominalInBand { blind += 1 }
                    case .valid(let d):
                        valid += 1
                        // Readable on a ray that normally feeds the band, even when this return
                        // is floor or canopy and is dropped from the distance samples.
                        if nominalInBand { readableNominal += 1 }
                        if geometry == nil || inBand(camCm + d * 100 * gain) { scratch.append(d) }
                    case .rejected:
                        break
                    }
                    sx += step
                }
                sy += step
            }

            let covered = geometry == nil || nominalRays >= config.minSamplesPerLane
            // Blind share over comparable rays (nominally in the band): blind plus every
            // readable return on them, floor and canopy included. Rows mode: every sampled ray.
            let readable = blind + readableNominal
            let blindFraction: Float = readable > 0 ? Float(blind) / Float(readable) : 0
            let validFraction: Float = sampled > 0 ? Float(valid) / Float(sampled) : 0
            var distance: Float = .infinity
            if covered, scratch.count >= config.minSamplesPerLane {
                scratch.sort()
                distance = scratch[min(scratch.count - 1, Int(Float(scratch.count) * config.percentile))]
            }
            let hasData = covered && (distance.isFinite || validFraction >= config.minValidFraction)
            let outLane = config.mirrorLeftRight ? Lane(rawValue: 2 - lane.rawValue)! : lane
            grid[outLane] = LaneReading(distance: distance, validFraction: validFraction,
                                        blindFraction: blindFraction, covered: covered,
                                        hasData: hasData, held: false)
        }
        return grid
    }

    /// Tests and offline replay: arrays instead of raw pointers, tight rows.
    /// - Precondition: array sizes equal `width * height`.
    public static func computeLanes(
        depth: [Float],
        confidence: [UInt8]?,
        width: Int,
        height: Int,
        config: LaneConfig = LaneConfig(),
        geometry: LaneGeometry? = nil
    ) -> LaneGrid {
        precondition(depth.count == width * height)
        var scratch = [Float]()
        scratch.reserveCapacity(1024)
        return depth.withUnsafeBytes { dbuf in
            if let confidence {
                precondition(confidence.count == width * height)
                return confidence.withUnsafeBytes { cbuf in
                    computeLanes(depth: dbuf.baseAddress!, depthBytesPerRow: width * 4,
                                 confidence: cbuf.baseAddress!, confidenceBytesPerRow: width,
                                 width: width, height: height, config: config, scratch: &scratch,
                                 geometry: geometry)
                }
            }
            return computeLanes(depth: dbuf.baseAddress!, depthBytesPerRow: width * 4,
                                confidence: nil, confidenceBytesPerRow: 0,
                                width: width, height: height, config: config, scratch: &scratch,
                                geometry: geometry)
        }
    }
}
