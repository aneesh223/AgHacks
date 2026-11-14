// Ported from OpenCane ios/Logic/Tests/CaneKitLogicTests/DepthReadinessTests.swift (commit fe86e10),
// author Aritro Bhattacharjee (repo aritroBh/OpenCane, predates this hackathon).
// Changed: route-start begin / cancel became start / stop; DepthFrameContinuity tests dropped
// with the type; new tests for unsupported, stale, interrupted and recovery after a timeout.

import Testing
@testable import RoverLogic

private func good(_ gate: inout DepthReadiness, at t: Double) -> DepthReadinessState {
    gate.frame(at: t, trackingNormal: true, depthAvailable: true, trusted: true)
}

@Suite("Depth readiness")
struct DepthReadinessTests {

    @Test func defaultsAreTheDesignConstants() {
        let c = DepthReadiness.Configuration()
        #expect(c.requiredFrames == 3)
        #expect(c.maxFrameGap == 0.5)
        #expect(c.warmupTimeout == 5.0)
        #expect(c.staleAfter == 1.0)
        let clamped = DepthReadiness.Configuration(requiredFrames: 0, maxFrameGap: -1, warmupTimeout: -1, staleAfter: -1)
        #expect(clamped.requiredFrames == 1 && clamped.maxFrameGap == 0 && clamped.warmupTimeout == 0 && clamped.staleAfter == 0)
    }

    @Test func unsupportedNeverLeavesUnsupported() {
        var gate = DepthReadiness(sceneDepthSupported: false)
        #expect(gate.state == .unsupported)
        #expect(gate.start(at: 0) == .unsupported)
        #expect(good(&gate, at: 0.1) == .unsupported)
        #expect(gate.interrupt() == .unsupported)
        #expect(gate.resume(at: 1) == .unsupported)
        #expect(gate.poll(at: 10) == .unsupported)
        #expect(gate.stop() == .unsupported)
    }

    @Test func offIgnoresFramesUntilStarted() {
        var gate = DepthReadiness(sceneDepthSupported: true)
        #expect(gate.state == .off)
        #expect(good(&gate, at: 0.1) == .off)
        #expect(gate.poll(at: 100) == .off)
        #expect(gate.interrupt() == .off)
    }

    @Test func coldStartNeedsConsecutiveQualifyingFrames() {
        var gate = DepthReadiness(sceneDepthSupported: true)
        #expect(gate.start(at: 10) == .warmingUp)
        #expect(gate.frame(at: 10.01, trackingNormal: false, depthAvailable: true, trusted: true) == .warmingUp)
        #expect(gate.frame(at: 10.04, trackingNormal: true, depthAvailable: false, trusted: true) == .warmingUp)
        #expect(gate.frame(at: 10.07, trackingNormal: true, depthAvailable: true, trusted: false) == .warmingUp)
        #expect(gate.consecutiveFrames == 0)
        #expect(good(&gate, at: 10.10) == .warmingUp)
        #expect(good(&gate, at: 10.14) == .warmingUp)
        #expect(good(&gate, at: 10.18) == .ready)
        #expect(gate.consecutiveFrames == 3)
    }

    @Test func gapLongerThanMaxFrameGapRestartsTheRun() {
        var gate = DepthReadiness(sceneDepthSupported: true)
        gate.start(at: 0)
        _ = good(&gate, at: 0.125)
        _ = good(&gate, at: 0.25)
        #expect(gate.consecutiveFrames == 2)
        _ = good(&gate, at: 0.75)                       // exactly 0.5 s gap: still contiguous
        #expect(gate.state == .ready)
        var g2 = DepthReadiness(sceneDepthSupported: true)
        g2.start(at: 0)
        _ = good(&g2, at: 0.125)
        _ = good(&g2, at: 0.25)
        _ = good(&g2, at: 0.8125)                       // 0.5625 s gap: run restarts at 1
        #expect(g2.state == .warmingUp && g2.consecutiveFrames == 1)
    }

    @Test func warmupTimesOutAtTheDeadline() {
        var gate = DepthReadiness(sceneDepthSupported: true)
        gate.start(at: 100)
        #expect(gate.poll(at: 104.99) == .warmingUp)
        #expect(gate.poll(at: 105) == .timedOut)
        #expect(gate.timeoutReason == .depthMissing)
    }

    @Test func timeoutReasons() {
        var dark = DepthReadiness(sceneDepthSupported: true)
        dark.start(at: 0)
        var t = 0.0
        while t < 4.9 { t += 1.0 / 30; _ = dark.frame(at: t, trackingNormal: false, depthAvailable: true, trusted: true) }
        #expect(dark.timeoutReason == nil)
        #expect(dark.frame(at: 5.1, trackingNormal: false, depthAvailable: true, trusted: true) == .timedOut)
        #expect(dark.timeoutReason == .trackingLimitedDepthLive)

        var turning = DepthReadiness(sceneDepthSupported: true)
        turning.start(at: 0)
        t = 0
        while t < 5 { t += 1.0 / 30; _ = turning.frame(at: t, trackingNormal: true, depthAvailable: true, trusted: false) }
        #expect(turning.state == .timedOut && turning.timeoutReason == .depthUnsteady)
        #expect(DepthReadiness.TimeoutReason.depthMissing.rawValue == "depth_missing")
    }

    /// RoverLogic monitors continuously: a sensor that recovers after a timeout earns ready again.
    @Test func timedOutRecoversWithAFreshRun() {
        var gate = DepthReadiness(sceneDepthSupported: true)
        gate.start(at: 0)
        #expect(gate.poll(at: 5) == .timedOut)
        _ = good(&gate, at: 6.00)
        _ = good(&gate, at: 6.03)
        #expect(gate.state == .timedOut)
        #expect(good(&gate, at: 6.06) == .ready)
        #expect(gate.timeoutReason == nil)
    }

    @Test func readyGoesStaleWithoutQualifyingReports() {
        var gate = DepthReadiness(sceneDepthSupported: true)
        gate.start(at: 0)
        for t in [0.125, 0.25, 0.375] { _ = good(&gate, at: t) }
        #expect(gate.state == .ready)
        // Non-qualifying frames do not drop ready at once ...
        #expect(gate.frame(at: 0.5, trackingNormal: true, depthAvailable: false, trusted: true) == .ready)
        #expect(gate.poll(at: 1.25) == .ready)          // 0.875 s since the last qualifying report
        // ... but 1.0 s without one is stale.
        #expect(gate.poll(at: 1.375) == .stale)
        // Stale has no deadline; a fresh run of three brings it back.
        #expect(gate.poll(at: 60) == .stale)
        _ = good(&gate, at: 60.0)
        _ = good(&gate, at: 60.03)
        #expect(gate.state == .stale)
        #expect(good(&gate, at: 60.06) == .ready)
    }

    @Test func frameItselfDetectsStaleness() {
        var gate = DepthReadiness(sceneDepthSupported: true)
        gate.start(at: 0)
        for t in [0.01, 0.04, 0.07] { _ = good(&gate, at: t) }
        #expect(gate.frame(at: 2.0, trackingNormal: false, depthAvailable: true, trusted: true) == .stale)
    }

    @Test func interruptAndResumeRequireFreshEvidence() {
        var gate = DepthReadiness(sceneDepthSupported: true)
        gate.start(at: 0)
        for t in [0.01, 0.04, 0.07] { _ = good(&gate, at: t) }
        #expect(gate.interrupt() == .interrupted)
        #expect(good(&gate, at: 1.0) == .interrupted)   // frames during an interruption are ignored
        #expect(gate.poll(at: 100) == .interrupted)     // and it never times out
        #expect(gate.resume(at: 200) == .warmingUp)
        #expect(gate.consecutiveFrames == 0)
        _ = good(&gate, at: 200.01)
        _ = good(&gate, at: 200.04)
        #expect(good(&gate, at: 200.07) == .ready)
        // The warm-up window restarts at resume: 5 s from 300, not from the original start.
        gate.interrupt()
        gate.resume(at: 300)
        #expect(gate.poll(at: 304.99) == .warmingUp)
        #expect(gate.poll(at: 305) == .timedOut)
    }

    @Test func resumeOnlyActsWhenInterrupted() {
        var gate = DepthReadiness(sceneDepthSupported: true)
        #expect(gate.resume(at: 1) == .off)
        gate.start(at: 0)
        #expect(gate.resume(at: 1) == .warmingUp)
    }

    @Test func stopTurnsDepthOffAndClearsEverything() {
        var gate = DepthReadiness(sceneDepthSupported: true)
        gate.start(at: 0)
        _ = gate.poll(at: 5)
        #expect(gate.stop() == .off)
        #expect(gate.timeoutReason == nil && gate.consecutiveFrames == 0)
    }

    @Test func displayWords() {
        #expect(DepthReadinessState.allCases.map(\.word) ==
                ["NO LIDAR", "OFF", "WARMING UP", "READY", "STALE", "INTERRUPTED", "NOT READY"])
    }
}
