// New for OpenRover. Pins every haptic pattern in CuePatterns.swift (the table in API.md).
// Obstacle patterns are the OpenCane HapticPlayer values (commit fe86e10); the cart status
// patterns are new DESIGN values.

import Foundation
import Testing
@testable import RoverLogic

private func t(_ time: Double, _ i: Float, _ s: Float) -> HapticEvent {
    HapticEvent(kind: .transient, relativeTime: time, intensity: i, sharpness: s)
}
private func c(_ time: Double, _ dur: Double, _ i: Float, _ s: Float) -> HapticEvent {
    HapticEvent(kind: .continuous, relativeTime: time, intensity: i, sharpness: s, duration: dur)
}

@Suite("Cue patterns")
struct CuePatternTests {

    @Test func obstacleSidePatternsAreTheOpenCaneTaps() {
        #expect(CuePatterns.pattern(for: .obstacleLeft).events == [t(0, 0.9, 0.5), t(0.12, 0.9, 0.5)])
        #expect(CuePatterns.pattern(for: .obstacleRight).events == [t(0, 0.9, 0.5), t(0.10, 0.9, 0.5), t(0.20, 0.9, 0.5)])
        #expect(CuePatterns.pattern(for: .obstacleLeft).loopInterval == nil)
    }

    @Test func centerLoopFollowsDistance() {
        let far = CuePatterns.pattern(for: .obstacleCenter, distance: 2.0)
        #expect(far.events == [t(0, 0.6, 0.6)])
        #expect(far.loopInterval == 0.5)                               // 2 Hz
        let mid = CuePatterns.pattern(for: .obstacleCenter, distance: 1.0)
        #expect(abs(mid.events[0].intensity - (0.6 + 0.4 * (1.0 / 1.5))) < 1e-6)
        #expect(mid.loopInterval == 0.25)                              // 4 Hz
        let near = CuePatterns.pattern(for: .obstacleCenter, distance: 0.5)
        #expect(near.events[0].intensity == 1.0)
        #expect(near.loopInterval == 0.125)                            // 8 Hz
        // No distance: the 2 m pattern.
        #expect(CuePatterns.pattern(for: .obstacleCenter) == far)
    }

    @Test func statusPatterns() {
        #expect(CuePatterns.pattern(for: .sourceQuarantined).events ==
                [t(0, 1.0, 0.3), t(0.07, 1.0, 0.3), t(0.14, 1.0, 0.3), t(0.21, 1.0, 0.3)])
        #expect(CuePatterns.pattern(for: .sourceRecovered).events == [t(0, 0.5, 0.8), t(0.15, 1.0, 0.8)])
        #expect(CuePatterns.pattern(for: .guidanceGo).events == [c(0, 0.2, 0.75, 0.15)])
        #expect(CuePatterns.pattern(for: .guidanceSlow).events == [c(0, 0.35, 0.75, 0.15), c(0.53, 0.35, 0.75, 0.15)])
        #expect(CuePatterns.pattern(for: .guidanceStop).events == [c(0, 0.8, 1.0, 0.5)])
        #expect(CuePatterns.pattern(for: .captureStarted).events == [c(0, 0.12, 0.75, 0.15), c(0.30, 0.4, 0.75, 0.15)])
        #expect(CuePatterns.pattern(for: .captureStopped).events == [c(0, 0.4, 0.75, 0.15), c(0.58, 0.12, 0.75, 0.15)])
        #expect(CuePatterns.pattern(for: .clear).events.isEmpty)
    }

    /// Soft buzzes follow the previous one after `buzzGap` (0.18 s).
    @Test func buzzStartsFollowTheGap() {
        for kind in [CueKind.guidanceSlow, .captureStarted, .captureStopped] {
            let e = CuePatterns.pattern(for: kind).events
            #expect(abs(e[1].relativeTime - (e[0].duration + CuePatterns.buzzGap)) < 1e-9, "\(kind)")
        }
    }

    @Test func everyPatternIsRenderable() {
        for kind in CueKind.allCases {
            let p = CuePatterns.pattern(for: kind, distance: 1.0)
            for e in p.events {
                #expect((0...1).contains(e.intensity) && (0...1).contains(e.sharpness), "\(kind)")
                #expect(e.relativeTime >= 0 && e.duration >= 0, "\(kind)")
                if e.kind == .transient { #expect(e.duration == 0, "\(kind)") }
            }
            #expect(p.totalDuration <= 1.0, "\(kind)")
            #expect(p.events == p.events.sorted { $0.relativeTime < $1.relativeTime }, "\(kind)")
        }
    }

    @Test func everyPatternIsDistinct() {
        let kinds = CueKind.allCases.filter { $0 != .clear }
        let patterns = kinds.map { CuePatterns.pattern(for: $0, distance: 1.0) }
        #expect(Set(patterns.map { "\($0.events)" }).count == kinds.count)
    }

    @Test func totalDuration() {
        #expect(abs(CuePatterns.pattern(for: .guidanceSlow).totalDuration - 0.88) < 1e-9)
        #expect(CuePatterns.pattern(for: .obstacleRight).totalDuration == 0.20)
        #expect(HapticPattern(events: []).totalDuration == 0)
    }

    @Test func kindsAndChannels() {
        #expect(CueKind.allCases.count == 11)
        #expect(CueKind.obstacleCenter.isObstacle && !CueKind.captureStarted.isObstacle)
        #expect(CueKind.clear.rawValue == "clear")
    }
}
