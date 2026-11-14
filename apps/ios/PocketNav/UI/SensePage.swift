//
//  SensePage.swift
//  OpenRover
//
//  Sense tab (spec section 4.4, cut per docs/design/MINIMAL-PASS.md 3.4 and 3.5): one card with
//  the nearest obstacle, a problem line and the three lanes; the camera; one Setup card with the
//  haptics switch, camera height and folded details. A phone without LiDAR gets one card (4.4.3).
//  Every level, word and "--" comes from RoverLogic; this file only lays them out.
//  Obstacle output is an operator advisory. It gates nothing and is not a safety system, so the
//  card always carries "Advisory only" and VoiceOver reads the full RoverLogic disclaimer.
//

import RoverLogic
import SwiftUI

struct SensePage: View {
    @EnvironmentObject var controller: DemoController

    /// The shell (`ContentView`) owns the navigation stack and the title.
    var body: some View {
        SenseContent(depth: controller.arManager.depthLanes,
                     haptics: controller.arManager.depthLanes.haptics,
                     arManager: controller.arManager)
    }
}

/// Observes the depth publisher and the haptics player directly (they are not republished by
/// `DemoController`).
private struct SenseContent: View {
    @ObservedObject var depth: DepthLanes
    @ObservedObject var haptics: ORHaptics
    @ObservedObject var arManager: ARSessionManager
    @EnvironmentObject var controller: DemoController
    @EnvironmentObject var router: AppRouter

    var body: some View {
        ORPage {
            if depth.readiness == .unsupported {
                NoLidarCard(uwb: controller.uwb, role: controller.role)
            } else {
                mainCard
                if arManager.isRunning && !depth.isSimulated { cameraCard }
                SenseSetupCard(depth: depth, haptics: haptics,
                               sceneDepthOn: arManager.sceneDepthEnabled && arManager.isRunning)
            }
        }
    }

    // MARK: Data, all from RoverLogic

    /// The report the tiles may show: only while depth is ready and the frame was trusted with
    /// normal tracking (the same rule ObstacleAdvisory applies).
    private var liveReport: LaneReport? {
        guard depth.readiness == .ready, let r = depth.report, r.isTrusted, r.trackingNormal else { return nil }
        return r
    }

    private var lanes: [ORLaneValue] {
        Lane.allCases.map { lane in
            let reading = liveReport?.grid[lane] ?? .noData
            return ORLaneValue(lane: lane.name.capitalized, distance: reading.displayDistance,
                               level: TileLevel.level(for: reading), spokenDistance: reading.spokenDistance)
        }
    }

    /// Readiness pill, shown only when depth is not ready (the numbers say ready).
    private var pill: (text: String, tone: CKStatusPill.Tone)? {
        switch depth.readiness {
        case .ready: nil
        case .warmingUp: ("Warming up", .warning)
        case .stale: ("Stale", .warning)
        case .interrupted: ("Interrupted", .warning)
        case .timedOut: ("No depth", .warning)
        case .off, .unsupported: ("Depth off", .neutral)
        }
    }

    // MARK: Main card

    private var mainCard: some View {
        CKCard {
            if pill != nil || depth.isSimulated {
                ORFlowLayout {
                    if let pill {
                        CKStatusPill(text: pill.text, tone: pill.tone, spoken: "Depth \(pill.text.lowercased())",
                                     updatesFrequently: true)
                    }
                    if depth.isSimulated { ORSimTag() }
                }
            }
            ORHeroReadout(caption: "Nearest", value: hero.value, unit: hero.unit,
                          spokenLabel: "Nearest obstacle",
                          spokenValue: hero.spoken + (depth.isSimulated ? ", simulated" : ""))
            if let line = problemLine {
                Text(line)
                    .font(CKFont.instruction)
                    .foregroundStyle(CKColor.textPrimary)
                    .fixedSize(horizontal: false, vertical: true)
                    .accessibilityAddTraits(.updatesFrequently)
            }
            if depth.readiness == .off {
                CKBigButton(title: "Go to Run", systemImage: "cart", role: .secondary,
                            hint: "Opens Run, where capture starts") { router.tab = .run }
            } else {
                ORLaneGrid(lanes: lanes)
                Text("Advisory only")
                    .font(CKFont.qualifier)
                    .foregroundStyle(CKColor.textSecondary)
                    // The full disclaimer as the hint: a label longer than the visible words is
                    // reported as clipped text by the accessibility audit.
                    .accessibilityHint(ObstacleAdvisory.disclaimer)
            }
        }
    }

    private var hero: (value: String, unit: String?, spoken: String) {
        guard let report = liveReport else {
            let why: String
            switch depth.advisory {
            case .noDepth(.untrusted): why = "turning too fast"
            case .noDepth(.trackingLimited): why = "tracking limited"
            default:
                switch depth.readiness {
                case .off: why = "not capturing"
                case .timedOut: why = "depth did not start"
                default: why = "waiting for depth"
                }
            }
            return ("--", "m", "no data, \(why)")
        }
        guard let lane = report.nearestLane else {
            return report.lanesWithData == Lane.allCases.count
                ? ("None", nil, "none, no obstacle seen in the lanes")
                : ("--", "m", "no data, no lane reading")
        }
        // RoverLogic formats it: a lane held by NearHold reads "<0.6", never its 0.1 m sentinel.
        let reading = report.grid[lane]
        return (reading.displayNumber ?? "--", "m", "\(reading.spokenDistance), \(lane.name) lane")
    }

    /// One short line, only when there is something to do (MINIMAL-PASS.md 3.4). Not ready: what
    /// to do about it. Ready: slow down or stop; nothing when the number and tiles say it all.
    private var problemLine: String? {
        switch depth.readiness {
        case .off, .unsupported: return nil
        case .warmingUp, .timedOut: return "Move the cart slowly."
        case .stale: return "Hold steady."
        case .interrupted: return "Resumes on its own."
        case .ready: break
        }
        switch depth.advisory {
        case .obstacleAhead(_, _, let level):
            switch level {
            case .near: return "Slow down."
            case .urgent: return "Stop the cart."
            default: return nil
            }
        case .pathBlocked(let d):
            return TileLevel.level(distance: d, hasData: true) == .urgent
                ? "Path blocked. Stop the cart." : "Path blocked. Slow down."
        case .noDepth(.untrusted):
            return "Turn slower."
        case .noDepth(.trackingLimited):
            return "Tracking limited. Hold steady."
        case .pathClear, .noDepth:
            return nil
        }
    }

    // MARK: Camera

    /// Untitled: the picture names itself. VoiceOver label "Camera preview".
    private var cameraCard: some View {
        CKCard {
            ARPreviewView(session: arManager.session)
                .aspectRatio(CKMetrics.previewAspect, contentMode: .fit)
                .frame(maxWidth: .infinity)
                .background(CKColor.previewGround)
                .clipShape(RoundedRectangle(cornerRadius: CKRadius.tile, style: .continuous))
                .accessibilityHidden(true)
        }
        .accessibilityLabel("Camera preview")
    }
}

// MARK: - Setup card

/// Haptics switch, camera height, and the rarely used rows folded under Details.
private struct SenseSetupCard: View {
    @ObservedObject var depth: DepthLanes
    @ObservedObject var haptics: ORHaptics
    let sceneDepthOn: Bool
    @EnvironmentObject var audioBench: AudioBench
    @State private var detailsOpen = false

    var body: some View {
        CKCard(title: "Setup", systemImage: "slider.horizontal.3") {
            CKToggleRow(title: "Obstacle haptics", isOn: $haptics.obstacleHapticsOn,
                        hint: "Taps on NEAR and STOP in the center lane. Not a safety system.", identifier: "obstacleHaptics")
            if let line = hapticsProblem?.line { note(line) }
            if let error = haptics.lastError {
                Label(error, systemImage: "exclamationmark.triangle")
                    .font(CKFont.secondary)
                    .foregroundStyle(CKColor.textPrimary)
                    .fixedSize(horizontal: false, vertical: true)
            }
            CKRowDivider()
            heightRow
            CKRowDivider()
            DisclosureGroup(isExpanded: $detailsOpen) {
                details.padding(.top, CKSpacing.md)
            } label: {
                Text("Details")
                    .font(CKFont.body)
                    .foregroundStyle(CKColor.textPrimary)
                    .frame(minHeight: 44)
            }
            .tint(CKColor.textPrimary)
        } accessory: {
            // The card's pill slot, like LOCKED elsewhere: a problem pill never sits alone on a row.
            if let problem = hapticsProblem {
                CKStatusPill(text: problem.pill, tone: problem.tone, spoken: problem.spoken)
            }
        }
    }

    // MARK: Haptics

    /// Only the states that need attention; the switch itself shows on or off.
    private var hapticsProblem: (pill: String, tone: CKStatusPill.Tone, spoken: String?, line: String?)? {
        if !haptics.isAvailable { return ("No haptics", .neutral, nil, nil) }
        if haptics.lastError != nil { return ("Haptics fault", .warning, "Haptics fault, see the message below", nil) }
        if audioBench.active { return ("Paused", .neutral, "Haptics paused during recording", "Paused while Listen records.") }
        return nil
    }

    private func note(_ text: String) -> some View {
        Text(text)
            .font(CKFont.qualifier)
            .foregroundStyle(CKColor.textSecondary)
            .fixedSize(horizontal: false, vertical: true)
    }

    // MARK: Camera height

    /// Stays visible: a wrong height makes the ground read as an obstacle.
    private var heightRow: some View {
        VStack(alignment: .leading, spacing: CKSpacing.xs) {
            // Own 60 x 44 pt buttons (the system stepper's are 47 x 32 pt), named and valued the way
            // the system stepper's are (Decrement, Increment, "95 centimeters"), so VoiceOver and
            // the UI tests read them the same.
            HStack(alignment: .center, spacing: CKSpacing.sm) {
                HStack(alignment: .firstTextBaseline) {
                    Text("Camera height")
                        .font(CKFont.body)
                        .foregroundStyle(CKColor.textPrimary)
                    Spacer(minLength: CKSpacing.sm)
                    Text("\(depth.cameraHeightCm) cm")
                        .font(CKFont.stat)
                        .foregroundStyle(CKColor.textPrimary)
                }
                .accessibilityElement(children: .ignore)
                .accessibilityLabel("Camera height")
                .accessibilityValue(heightSpoken)
                .accessibilityHint("Set the measured height of the phone camera above the ground")
                .accessibilityIdentifier("cameraHeight")
                stepButton("minus", label: "Decrement", by: -DepthLanes.cameraHeightStepCm)
                stepButton("plus", label: "Increment", by: DepthLanes.cameraHeightStepCm)
            }
            .frame(minHeight: 44)
            if depth.cameraHeightIsDefault {
                note("Assumed. Measure and set.")
            }
        }
    }

    /// One step of the camera height, clamped to the DESIGN range; dims at the end of the range.
    private var heightSpoken: String {
        "\(depth.cameraHeightCm) centimeters" + (depth.cameraHeightIsDefault ? ", assumed, not measured" : ", operator entry")
    }

    private func stepButton(_ symbol: String, label: String, by step: Int) -> some View {
        let range = DepthLanes.cameraHeightRangeCm
        let next = depth.cameraHeightCm + step
        return Button { depth.cameraHeightCm = min(range.upperBound, max(range.lowerBound, next)) } label: {
            Image(systemName: symbol)
                .font(.body.weight(.semibold))
                .frame(width: CKMetrics.touchTarget, height: 44)
                .contentShape(Rectangle())
        }
        .buttonStyle(CKBigButtonStyle(role: .secondary))
        .disabled(!range.contains(next))
        .accessibilityLabel(label)
        .accessibilityValue(heightSpoken)
    }

    // MARK: Details (folded)

    @ViewBuilder private var details: some View {
        VStack(alignment: .leading, spacing: CKSpacing.md) {
            HStack(spacing: CKSpacing.sm) {
                testButton("Near", "hand.tap", .near, hint: "Plays the near cue for one second")
                testButton("Stop", "exclamationmark.octagon", .stop, hint: "Plays the stop cue for one second")
                testButton("Clear", "checkmark", .clear, hint: "Stops any cue; clear is silent")
            }
            .fixedSize(horizontal: false, vertical: true)
            .disabled(!haptics.isAvailable || haptics.liveCueActive)
            if haptics.liveCueActive {
                note("Tests are off while a live obstacle cue plays.")
            }
            ORStatRow(label: "Confident depth", value: confident)
            CKRowDivider()
            ORStatRow(label: "Depth map", value: depth.stats.map { "\($0.width) x \($0.height)" } ?? "--")
            CKRowDivider()
            ORStatRow(label: "Scene depth", value: sceneDepth)
        }
    }

    private func testButton(_ title: String, _ symbol: String, _ test: ORHapticTest, hint: String) -> some View {
        Button { haptics.test(test) } label: {
            VStack(spacing: CKSpacing.xs) {
                Image(systemName: symbol).font(.title3.weight(.bold)).accessibilityHidden(true)
                Text(title)
                    .font(.caption.weight(.semibold))
                    .lineLimit(1)
                    .minimumScaleFactor(0.7)
            }
            .padding(.vertical, CKSpacing.sm)
            .frame(maxWidth: .infinity, minHeight: CKMetrics.touchTarget, maxHeight: .infinity)
        }
        .buttonStyle(CKBigButtonStyle(role: .secondary))
        .accessibilityLabel("Test \(title.lowercased()) haptic")
        .accessibilityHint(hint)
    }

    private var confident: String {
        guard let f = depth.stats?.confidentFraction else { return "--" }
        return "\(Int((f * 100).rounded()))%"
    }

    private var sceneDepth: String {
        guard sceneDepthOn else { return "Off" }
        return depth.stats?.smoothed == true ? "On, smoothed" : "On"
    }
}

// MARK: - No LiDAR (spec 4.4.3)

private struct NoLidarCard: View {
    @ObservedObject var uwb: UWBRangingManager
    let role: UWBRole

    var body: some View {
        CKCard(title: "No LiDAR", systemImage: "sensor.fill") {
            Text(role == .brain ? "Choose Anchor on Run." : "Expected on the Anchor.")
                .font(CKFont.body)
                .foregroundStyle(CKColor.textPrimary)
                .fixedSize(horizontal: false, vertical: true)
                .accessibilityLabel(role == .brain
                    ? "This phone has no LiDAR, so it does not see obstacles. Brain is usually the LiDAR phone; choose Anchor on Run."
                    : "This phone has no LiDAR, so it does not see obstacles. That is expected for the Anchor.")
            CKRowDivider()
            ORStatRow(label: "UWB", value: uwbValue)
            if uwb.state == "no relay host" || uwb.state == "relay unreachable" {
                Text("Start the relay on the laptop.")
                    .font(CKFont.qualifier)
                    .foregroundStyle(CKColor.textSecondary)
                    .fixedSize(horizontal: false, vertical: true)
            }
        }
    }

    /// Spec section 4.7 mapping, in sentence case, plus the distance while ranging.
    private var uwbValue: String {
        switch uwb.state {
        case "ranging":
            guard let d = uwb.latest?.distanceM else { return "Ranging" }
            return "Ranging, " + String(format: "%.1f m", d)
        case "posting token", "waiting for peer token", "session running, waiting for distance",
             "resumed, waiting for distance":
            return "Waiting"
        case "suspended": return "Paused"
        case "no relay host", "relay unreachable": return "No relay"
        case "unsupported: no UWB ranging": return "No UWB"
        default: return "Idle"
        }
    }
}
