// ORHaptics.swift
// OpenRover
//
// Renders RoverLogic `CueOutput`s on the Taptic Engine. Adapted from OpenCane
// ios/CaneKit/Haptics/HapticPlayer.swift (repo aritroBh/OpenCane, commit fe86e10, author Aritro
// Bhattacharjee; that repository predates this hackathon): the engine setup (playsHapticsOnly,
// stopped and reset handlers) and the Geiger loop idea. Changed: patterns are RoverLogic data
// (`CuePatterns`), rendered generically; the loop is a main-queue timer chain, not a Task; the
// engine starts lazily on the first cue and restarts lazily after a stop, a reset or backgrounding;
// `CueDecider` lives here, fed by `DepthLanes`.
//
// Player contract (apps/ios/Logic/API.md): `.play` stops the obstacle channel (including a loop)
// and plays the pattern, looping every `loopInterval` when set; `.updateLoop` keeps the loop and
// uses the new pattern from the next repetition; `.stop` stops the obstacle channel; `.overlay`
// plays a one-shot on top without touching the obstacle channel.
//
// Microphone rule: this class never calls
// `AVAudioSession.setAllowHapticsAndSystemSoundsDuringRecording(true)`. iOS keeps haptics off while
// the app records audio, which is what we want: a vibrating phone would contaminate the app's
// acoustic captures. The engine is attached to the shared audio session so that system rule
// applies to it. Whether the suppression is complete on the handset is UNTESTED.
//
// Threading: main thread only. Core Haptics calls the handlers on its own queue; they hop to main.
// Honesty: cue timings are DESIGN values, the feel is UNTESTED, and cues are an operator
// advisory, not a safety system.

import AVFoundation
import CoreHaptics
import Foundation
import RoverLogic

/// The three Sense test buttons.
enum ORHapticTest {
    /// Centre cue at 1.2 m (NEAR) for about one second.
    case near
    /// Centre cue at 0.5 m (STOP) for about one second.
    case stop
    /// The clear pattern: the obstacle channel goes silent.
    case clear
}

/// Obstacle and status haptics. Owned by `DepthLanes` (`haptics`).
final class ORHaptics: ObservableObject {

    static let obstacleHapticsKey = "openrover.obstacleHapticsOn"
    /// DESIGN. How long a Near or Stop test cue loops (s).
    static let testDurationS: TimeInterval = 1.0
    /// DESIGN. Test distances (m): inside the NEAR and STOP tiles of the cart ladder.
    static let testNearM: Float = 1.2
    static let testStopM: Float = 0.5
    /// DESIGN. After an engine or player failure, no restart is tried for this long (s), so a
    /// failing engine is not restarted on the main thread several times a second.
    static let retryBackoffS: TimeInterval = 2.0

    /// The hardware has a Taptic Engine (false in the simulator).
    let isAvailable = CHHapticEngine.capabilitiesForHardware().supportsHaptics

    /// Live obstacle cues on or off. Persisted, default on. Test cues ignore it.
    @Published var obstacleHapticsOn: Bool {
        didSet {
            guard obstacleHapticsOn != oldValue else { return }
            UserDefaults.standard.set(obstacleHapticsOn, forKey: Self.obstacleHapticsKey)
            if !obstacleHapticsOn { stopLiveCues() }
        }
    }
    /// Last engine or player error, shown on the Haptics card; nil after a successful start.
    @Published private(set) var lastError: String?
    /// True while a live obstacle cue is active (the decider is not clear). Test buttons are off
    /// then, so a test cannot overwrite the live cue or stop it.
    @Published private(set) var liveCueActive = false

    private let decider = CueDecider()
    private var engine: CHHapticEngine?
    private var engineRunning = false
    private var obstaclePlayer: CHHapticPatternPlayer?
    private var overlayPlayer: CHHapticPatternPlayer?
    /// The looping cue, or nil. The next repetition reads it, so `.updateLoop` only swaps it.
    private var loopCue: HapticCue?
    /// Bumped whenever the obstacle channel stops, so a pending repetition or test end is void.
    private var channelToken = 0
    /// No engine start before this time (systemUptime) after a failure.
    private var retryNotBefore: TimeInterval = 0

    init() {
        obstacleHapticsOn = UserDefaults.standard.object(forKey: Self.obstacleHapticsKey) as? Bool ?? true
    }

    // MARK: Live cues (from DepthLanes)

    /// Feeds the decider while depth is `ready` and the toggle is on; otherwise stops live cues
    /// and resets the decider (depth left ready, capture stopped, or toggle off).
    func follow(report: LaneReport?, readiness: DepthReadinessState) {
        guard readiness == .ready, obstacleHapticsOn, let report else {
            stopLiveCues()
            return
        }
        if let output = decider.update(report, now: report.timestamp) { render(output) }
        liveCueActive = decider.active != .clear
    }

    /// Stops a live cue and resets the decider. A test cue (decider idle) is left alone.
    func stopLiveCues() {
        guard decider.active != .clear else { return }
        decider.reset()
        liveCueActive = false
        render(.stop)
    }

    // MARK: Player contract

    func render(_ output: CueOutput) {
        switch output {
        case .play(let cue):
            stopObstacleChannel()
            playObstacle(cue)
        case .updateLoop(let cue):
            if loopCue == nil { playObstacle(cue) } else { loopCue = cue }
        case .stop:
            stopObstacleChannel()
        case .overlay(let cue):
            overlayPlayer = start(cue.pattern)
        }
    }

    // MARK: Test buttons

    /// Plays a test cue whatever the toggle says, unless a live cue is active. Near and Stop loop
    /// for `testDurationS`.
    func test(_ which: ORHapticTest) {
        guard !liveCueActive else { return }   // the Sense page disables the buttons too
        switch which {
        case .near: render(.play(HapticCue(.obstacleCenter, distance: Self.testNearM)))
        case .stop: render(.play(HapticCue(.obstacleCenter, distance: Self.testStopM)))
        case .clear:
            render(.play(HapticCue(.clear)))
            return
        }
        let token = channelToken
        DispatchQueue.main.asyncAfter(deadline: .now() + Self.testDurationS) { [weak self] in
            guard let self, self.channelToken == token else { return }
            self.render(.stop)
        }
    }

    // MARK: Private

    private func playObstacle(_ cue: HapticCue) {
        obstaclePlayer = start(cue.pattern)
        // No loop when nothing played (no hardware, or the engine failed and is backing off).
        guard obstaclePlayer != nil, let interval = cue.pattern.loopInterval else { return }
        loopCue = cue
        scheduleRepetition(after: interval, token: channelToken)
    }

    private func scheduleRepetition(after interval: TimeInterval, token: Int) {
        DispatchQueue.main.asyncAfter(deadline: .now() + interval) { [weak self] in
            guard let self, self.channelToken == token, let cue = self.loopCue,
                  let next = cue.pattern.loopInterval else { return }
            self.obstaclePlayer = self.start(cue.pattern)
            guard self.obstaclePlayer != nil else {
                self.stopObstacleChannel()   // engine failed: end the loop, back off
                return
            }
            self.scheduleRepetition(after: next, token: token)
        }
    }

    private func stopObstacleChannel() {
        channelToken += 1
        loopCue = nil
        try? obstaclePlayer?.stop(atTime: CHHapticTimeImmediate)
        obstaclePlayer = nil
    }

    /// Starts one pass of `pattern` now. Nil when there is nothing to play or no engine.
    private func start(_ pattern: HapticPattern) -> CHHapticPatternPlayer? {
        guard isAvailable, !pattern.events.isEmpty, let engine = runningEngine() else { return nil }
        do {
            let player = try engine.makePlayer(with: Self.chPattern(pattern))
            try player.start(atTime: CHHapticTimeImmediate)
            return player
        } catch {
            lastError = "Haptic play: \(error.localizedDescription)"
            engineRunning = false
            retryNotBefore = ProcessInfo.processInfo.systemUptime + Self.retryBackoffS
            return nil
        }
    }

    /// Creates the engine on first use and (re)starts it when it is not running.
    private func runningEngine() -> CHHapticEngine? {
        if !engineRunning, ProcessInfo.processInfo.systemUptime < retryNotBefore { return nil }
        do {
            if engine == nil {
                let e = try CHHapticEngine(audioSession: AVAudioSession.sharedInstance())
                e.playsHapticsOnly = true
                e.stoppedHandler = { [weak self] reason in
                    // Suspension, audio interruption and idle stops are normal; the next cue
                    // restarts the engine. Anything else is shown on the card.
                    let normal: Set<CHHapticEngine.StoppedReason> = [.applicationSuspended, .audioSessionInterrupt, .idleTimeout]
                    DispatchQueue.main.async {
                        self?.engineRunning = false
                        if !normal.contains(reason) { self?.lastError = "Haptic engine stopped (\(reason.rawValue))" }
                    }
                }
                e.resetHandler = { [weak self] in
                    DispatchQueue.main.async { self?.engineRunning = false }
                }
                engine = e
            }
            if !engineRunning {
                try engine?.start()
                engineRunning = true
                lastError = nil
            }
            return engine
        } catch {
            lastError = "Haptic engine: \(error.localizedDescription)"
            engineRunning = false
            retryNotBefore = ProcessInfo.processInfo.systemUptime + Self.retryBackoffS
            return nil
        }
    }

    /// `HapticEvent` maps 1:1 onto `CHHapticEvent`.
    private static func chPattern(_ pattern: HapticPattern) throws -> CHHapticPattern {
        let events = pattern.events.map { e -> CHHapticEvent in
            let params = [CHHapticEventParameter(parameterID: .hapticIntensity, value: e.intensity),
                          CHHapticEventParameter(parameterID: .hapticSharpness, value: e.sharpness)]
            switch e.kind {
            case .transient:
                return CHHapticEvent(eventType: .hapticTransient, parameters: params, relativeTime: e.relativeTime)
            case .continuous:
                return CHHapticEvent(eventType: .hapticContinuous, parameters: params,
                                     relativeTime: e.relativeTime, duration: e.duration)
            }
        }
        return try CHHapticPattern(events: events, parameters: [])
    }
}
