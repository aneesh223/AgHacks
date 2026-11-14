// New for OpenRover. Obstacle pattern values are ported from OpenCane
// ios/CaneKit/Haptics/HapticPlayer.swift and docs/design.md section 5.2 (commit fe86e10), author
// Aritro Bhattacharjee (repo aritroBh/OpenCane, predates this hackathon); there they were built
// inside the CoreHaptics player. Here they are plain data. Cart status patterns are new.
//
// Every number in this file is DESIGN: chosen to be distinct by feel, not validated on a cart.
//
// Player contract (the CoreHaptics glue renders without further logic):
//   transient event  -> CHHapticEvent(.hapticTransient, intensity, sharpness, relativeTime)
//   continuous event -> CHHapticEvent(.hapticContinuous, intensity, sharpness, relativeTime, duration)
//   loopInterval != nil -> start the pattern again every loopInterval seconds until told otherwise.

import Foundation

/// One haptic event, relative to the start of its pattern.
public struct HapticEvent: Sendable, Equatable {
    public enum Kind: String, Sendable, Equatable {
        case transient, continuous
    }

    public var kind: Kind
    /// Seconds from the start of the pattern.
    public var relativeTime: TimeInterval
    /// 0 to 1.
    public var intensity: Float
    /// 0 (dull) to 1 (crisp).
    public var sharpness: Float
    /// Seconds; 0 for a transient.
    public var duration: TimeInterval

    public init(kind: Kind, relativeTime: TimeInterval, intensity: Float, sharpness: Float, duration: TimeInterval = 0) {
        self.kind = kind
        self.relativeTime = relativeTime
        self.intensity = intensity
        self.sharpness = sharpness
        self.duration = duration
    }
}

/// A renderable haptic pattern.
public struct HapticPattern: Sendable, Equatable {
    /// Events in time order.
    public var events: [HapticEvent]
    /// nil = play once; else repeat the pattern every `loopInterval` seconds.
    public var loopInterval: TimeInterval?

    public init(events: [HapticEvent], loopInterval: TimeInterval? = nil) {
        self.events = events
        self.loopInterval = loopInterval
    }

    /// End of the last event (s), one pass.
    public var totalDuration: TimeInterval {
        events.map { $0.relativeTime + $0.duration }.max() ?? 0
    }
}

/// The pattern table. See API.md for the same table in prose.
public enum CuePatterns {

    /// DESIGN (OpenCane HapticPlayer): soft continuous buzz intensity and sharpness.
    static let buzzIntensity: Float = 0.75
    static let buzzSharpness: Float = 0.15
    /// DESIGN (OpenCane HapticPlayer): pause between soft buzzes (s).
    static let buzzGap: TimeInterval = 0.18

    /// DESIGN (OpenCane HapticPlayer): centre tap sharpness, and intensity 0.6 at 2.0 m rising
    /// linearly to 1.0 at 0.5 m.
    static let centerSharpness: Float = 0.6
    static let centerIntensityFar: Float = 0.6
    static let centerIntensityNear: Float = 1.0
    static let centerRampFarM: Float = 2.0
    static let centerRampSpanM: Float = 1.5

    /// The pattern for a cue kind. `distance` (m) matters only for `.obstacleCenter`
    /// (nil = the 2.0 m pattern).
    public static func pattern(for kind: CueKind, distance: Float? = nil) -> HapticPattern {
        switch kind {
        case .clear:
            return HapticPattern(events: [])
        case .obstacleCenter:
            let d = distance ?? centerRampFarM
            let ramp = d.isFinite ? min(1, max(0, (centerRampFarM - d) / centerRampSpanM)) : 0
            let intensity = centerIntensityFar + (centerIntensityNear - centerIntensityFar) * ramp
            return HapticPattern(events: [HapticEvent(kind: .transient, relativeTime: 0,
                                                      intensity: intensity, sharpness: centerSharpness)],
                                 loopInterval: 1.0 / GeigerRate.hertz(distance: d))
        case .obstacleLeft:
            return taps(at: [0, 0.12], intensity: 0.9, sharpness: 0.5)
        case .obstacleRight:
            return taps(at: [0, 0.10, 0.20], intensity: 0.9, sharpness: 0.5)
        case .sourceQuarantined:
            // OpenCane's ground-hazard alarm: four heavy, dull taps.
            return taps(at: [0, 0.07, 0.14, 0.21], intensity: 1.0, sharpness: 0.3)
        case .sourceRecovered:
            // New: a rising pair, soft then strong.
            return HapticPattern(events: [
                HapticEvent(kind: .transient, relativeTime: 0, intensity: 0.5, sharpness: 0.8),
                HapticEvent(kind: .transient, relativeTime: 0.15, intensity: 1.0, sharpness: 0.8),
            ])
        case .guidanceGo:
            return buzzes([(0, 0.2)])
        case .guidanceSlow:
            return buzzes([(0, 0.35), (0.53, 0.35)])
        case .guidanceStop:
            // New: one long, strong, firmer buzz.
            return HapticPattern(events: [HapticEvent(kind: .continuous, relativeTime: 0,
                                                      intensity: 1.0, sharpness: 0.5, duration: 0.8)])
        case .captureStarted:
            return buzzes([(0, 0.12), (0.30, 0.4)])
        case .captureStopped:
            return buzzes([(0, 0.4), (0.58, 0.12)])
        }
    }

    // Start times are written out (not computed from a gap) so the table is exact.
    private static func taps(at times: [TimeInterval], intensity: Float, sharpness: Float) -> HapticPattern {
        HapticPattern(events: times.map {
            HapticEvent(kind: .transient, relativeTime: $0, intensity: intensity, sharpness: sharpness)
        })
    }

    /// Soft buzzes as (start, duration) pairs; starts are `buzzGap` after the previous buzz ends.
    private static func buzzes(_ parts: [(start: TimeInterval, duration: TimeInterval)]) -> HapticPattern {
        HapticPattern(events: parts.map {
            HapticEvent(kind: .continuous, relativeTime: $0.start, intensity: buzzIntensity,
                        sharpness: buzzSharpness, duration: $0.duration)
        })
    }
}
