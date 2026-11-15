//
//  RunPage.swift
//  OpenRover
//
//  New for OpenRover. The Run tab: readiness pills and the role when idle; position uncertainty
//  and source health while recording. Spec: docs/design/OPENROVER-DESIGN-SPEC.md sections 4.2 and
//  4.3, cut per docs/design/MINIMAL-PASS.md 3.2 and 3.3. Laptop setup lives on Tools; the laptop
//  pill links there.
//
//  Safety meaning kept: the uncertainty number is spoken as a COMPUTED one-sigma heuristic (the
//  long form is in Tools > About), GO / SLOW / STOP is source guidance and never treatment
//  authorization, an unused source says UNUSED in words, and the role is always the operator's
//  choice and locks while recording. The capture control is the shell's `ORCaptureBar`.
//

import ARKit
import CoreLocation
import SwiftUI

struct RunPage: View {
    @EnvironmentObject var controller: DemoController

    /// Hardware capabilities do not change while the app runs; read them once.
    static let capabilities = ARSessionManager.preflight()

    var body: some View {
        ORPage {
            if controller.isRecording {
                RunLiveSections(health: controller.health,
                                ar: controller.arManager,
                                location: controller.locationManager,
                                stream: controller.stream,
                                uwb: controller.uwb,
                                role: controller.role,
                                serverHost: controller.serverHost)
            } else {
                // No LiDAR pill: the "Suggested" role tile already follows the LiDAR check.
                ORFlowLayout {
                    RunGPSPill(location: controller.locationManager)
                    RunLaptopPill(stream: controller.stream, serverHost: controller.serverHost, recording: false)
                }
                roleCard
            }
        }
    }

    private var roleCard: some View {
        CKCard(title: "Role", systemImage: "iphone") {
            ORRoleChoice(selected: controller.role,
                         suggested: Self.capabilities.sceneDepth ? .brain : .anchor) { controller.setRole($0) }
        }
    }
}

// MARK: - Shared wording

/// Word and tone mappings used by Run (spec section 4.7 for UWB).
enum RunWords {
    /// GPS readiness pill; nil fix means searching.
    static func gpsPill(fix: CLLocation?, status: CLAuthorizationStatus) -> CKStatusPill {
        if status == .denied || status == .restricted {
            return CKStatusPill(text: "GPS off", tone: .neutral, spoken: "GPS off, location permission denied")
        }
        guard let accuracy = fix?.horizontalAccuracy, accuracy >= 0 else {
            return CKStatusPill(text: "GPS searching", tone: .neutral)
        }
        return CKStatusPill(text: "GPS ±\(Int(accuracy.rounded())) m",
                            tone: accuracy <= 5 ? .trusted : .warning,
                            spoken: "GPS plus or minus \(Int(accuracy.rounded())) meters")
    }

    static func gpsValue(_ fix: CLLocation?) -> String? {
        guard let accuracy = fix?.horizontalAccuracy, accuracy >= 0 else { return nil }
        return String(format: "±%.1f m", accuracy)
    }

    /// UWB pill, or nil when it would only say idle, stopped or unsupported (nothing to act on).
    static func uwbPill(_ state: String) -> CKStatusPill? {
        switch state {
        case "ranging":
            return CKStatusPill(text: "UWB ranging", tone: .trusted, updatesFrequently: true)
        case "posting token", "waiting for peer token", "session running, waiting for distance",
             "resumed, waiting for distance":
            return CKStatusPill(text: "UWB waiting", tone: .warning, updatesFrequently: true)
        case "suspended":
            return CKStatusPill(text: "UWB paused", tone: .warning, updatesFrequently: true)
        case "no relay host", "relay unreachable":
            return CKStatusPill(text: "UWB no relay", tone: .warning, updatesFrequently: true)
        case "idle", "stopped", "unsupported: no UWB ranging":
            return nil
        default:
            // Peer ended, peer lost or session invalidated: the operator may need to restart ranging.
            return CKStatusPill(text: "UWB lost", tone: .warning, updatesFrequently: true)
        }
    }

    /// The tracking problem in words plus what to do; nil while tracking is normal or not started.
    static func trackingProblem(state: String, reason: String) -> String? {
        switch state {
        case "normal", "not started": return nil
        case "not_available": return "Tracking lost. Hold steady."
        default: break
        }
        switch reason {
        case "excessive_motion": return "Moving too fast. Slow down."
        case "insufficient_features": return "Low texture. Aim at detail."
        case "initializing": return "Starting. Hold steady."
        case "relocalizing": return "Relocalizing. Hold steady."
        default: return "Tracking limited."
        }
    }

    /// The capture's ARKit feed stopped, in words; nil while frames arrive. Shown instead of the
    /// tracking problem, whose state is only the last one ARKit reported.
    static func captureProblem(_ problem: HealthMonitor.ARFeedProblem?) -> String? {
        switch problem {
        case .interrupted: return "Capture interrupted. No position updates."
        case .stalled: return "Camera frames stopped. No position updates."
        case nil: return nil
        }
    }

    static func sourceState(_ status: SourceStatus) -> ORSourceState {
        if status.detail == "no data yet" { return .noData }
        switch status.state {
        case .ok: return .ok
        case .degraded: return .degraded
        case .quarantined: return .quarantined
        }
    }
}

// MARK: - Pills

/// GPS accuracy as a pill; observes the location manager so a new fix redraws it.
private struct RunGPSPill: View {
    @ObservedObject var location: LocationManager

    var body: some View {
        RunWords.gpsPill(fix: location.lastFix, status: location.authorizationStatus)
    }
}

/// The laptop link as a pill that opens Tools, where the laptop is set (replaces the old Laptop
/// card, which repeated Tools). "Local log" when no laptop is set, idle or recording.
private struct RunLaptopPill: View {
    @ObservedObject var stream: StreamClient
    let serverHost: String
    let recording: Bool
    @EnvironmentObject var router: AppRouter

    var body: some View {
        Button { router.tab = .tools } label: {
            pill
                // A 44 pt hit area around the 32 pt capsule; the capsule stays on the row's line.
                .padding(.vertical, 6)
                .contentShape(Rectangle())
        }
        .buttonStyle(.plain)
        .padding(.vertical, -6)
        .accessibilityHint("Opens Tools to set the laptop")
        .accessibilityIdentifier("laptopPill")
    }

    private var pill: CKStatusPill {
        if serverHost.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty {
            return CKStatusPill(text: "Local log", tone: .neutral, systemImage: "laptopcomputer",
                                spoken: "Local log only, no laptop set")
        }
        guard recording else {
            return CKStatusPill(text: "Laptop set", tone: .neutral, systemImage: "laptopcomputer")
        }
        switch stream.state {
        case .connected:
            return CKStatusPill(text: "Laptop connected", tone: .trusted, systemImage: "laptopcomputer",
                                updatesFrequently: true)
        case .connecting:
            return CKStatusPill(text: "Laptop connecting", tone: .warning, systemImage: "laptopcomputer",
                                updatesFrequently: true)
        case .disconnected:
            return CKStatusPill(text: "Laptop off", tone: .neutral, systemImage: "laptopcomputer",
                                updatesFrequently: true)
        }
    }
}

// MARK: - Recording

/// Pill row and the hero card (uncertainty, guidance, the three sources). Observes the
/// sub-controllers directly so a health or tracking change redraws without waiting for the
/// controller's 1 Hz record count.
private struct RunLiveSections: View {
    @ObservedObject var health: HealthMonitor
    @ObservedObject var ar: ARSessionManager
    @ObservedObject var location: LocationManager
    @ObservedObject var stream: StreamClient
    @ObservedObject var uwb: UWBRangingManager
    let role: UWBRole
    let serverHost: String

    var body: some View {
        ORFlowLayout {
            CKStatusPill.lockedRole(role)
            RunLaptopPill(stream: stream, serverHost: serverHost, recording: true)
            if let pill = RunWords.uwbPill(uwb.state) { pill }
        }
        heroCard
    }

    /// Until GPS or VIO has reported real data (not forced dead by a rehearsal fault) there is no
    /// position estimate, so the hero shows no number (the sigma is a placeholder) and the
    /// guidance stays STOP. A forced fault never creates a number.
    private var waitingForPosition: Bool { !health.hasPositionEvidence }

    private var heroCard: some View {
        let sigma = ORHeroReadout.sigmaText(health.sigmaM)
        let spokenSigma = String(format: "%.2f", health.sigmaM)
        let problem = RunWords.captureProblem(health.arFeedProblem)
            ?? RunWords.trackingProblem(state: ar.trackingStateText, reason: ar.trackingReasonText)
        return CKCard {
            // SIMULATED leads the card while any rehearsal fault is forced: the state is rehearsed.
            if !health.simulatedDead.isEmpty { ORSimTag() }
            if waitingForPosition {
                ORHeroReadout(caption: "Uncertainty", value: "--",
                              qualifier: "Waiting for sensors",
                              guidance: ORGuidance(recommendation: health.recommendation),
                              spokenLabel: "Position uncertainty",
                              spokenValue: "no data yet, waiting for sensors")
            } else {
                ORHeroReadout(caption: "Uncertainty", value: sigma, unit: "m",
                              guidance: ORGuidance(recommendation: health.recommendation),
                              spokenLabel: "Position uncertainty",
                              spokenValue: "\(spokenSigma) meters, one sigma, computed heuristic")
            }
            if let problem {
                Label(problem, systemImage: "exclamationmark.triangle")
                    .font(CKFont.body.weight(.semibold))
                    .foregroundStyle(CKColor.textPrimary)
                    .fixedSize(horizontal: false, vertical: true)
                    .accessibilityAddTraits(.updatesFrequently)
            }
            ORSourceRow(sources: sources)
        }
    }

    private var sources: [ORSource] {
        let gpsText = RunWords.gpsValue(location.lastFix)
        let depth = ar.depthHealth
        let lidarPercent = Int((depth.fractionMedHigh * 100).rounded())
        let vioReported = RunWords.sourceState(health.vio) != .noData
        return [
            ORSource(name: "GPS", value: gpsText ?? "--", state: RunWords.sourceState(health.gps),
                     simulated: health.simulatedDead.contains(.gps),
                     spokenValue: gpsText.map { _ in
                         String(format: "plus or minus %.1f meters", location.lastFix?.horizontalAccuracy ?? 0)
                     } ?? "no fix"),
            ORSource(name: "VIO", value: vioReported ? String(format: "%.2f", health.vio.score) : "--",
                     state: RunWords.sourceState(health.vio),
                     simulated: health.simulatedDead.contains(.vio),
                     spokenValue: vioReported ? String(format: "score %.2f", health.vio.score) : "no data"),
            ORSource(name: "LiDAR", value: depth.valid ? "\(lidarPercent)%" : "--",
                     state: RunWords.sourceState(health.lidar),
                     simulated: health.simulatedDead.contains(.lidar),
                     spokenValue: depth.valid ? "\(lidarPercent) percent confident depth" : "no depth"),
        ]
    }
}

// MARK: - AR camera preview (ARSCNView sharing the manager session)

/// UIViewRepresentable wrapper around ARSCNView that renders the same
/// ARSession the manager runs. The view never calls run() itself; the
/// manager owns the session lifecycle. The preview exists so the
/// operator can aim the phone at markers and see the camera-blackout
/// kill land.
struct ARPreviewView: UIViewRepresentable {
    let session: ARSession

    func makeUIView(context: Context) -> ARSCNView {
        let view = ARSCNView(frame: .zero)
        view.session = session
        view.automaticallyUpdatesLighting = true
        return view
    }

    func updateUIView(_ uiView: ARSCNView, context: Context) {}
}
