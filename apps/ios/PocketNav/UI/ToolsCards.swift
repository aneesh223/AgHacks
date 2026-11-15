// New for OpenRover: the Tools page cards (Laptop, Log) and the folded rows (This phone, Diagnostics, Faults, About).
import RoverLogic
import SwiftUI

/// The Laptop card's two text fields, for `@FocusState`.
enum ToolsField: Hashable { case address, port }

/// Which Tools disclosure rows are open. Lives for the app session, so a row stays as the operator
/// left it across tab changes (the page itself is rebuilt on every tab switch).
final class ToolsOpenRows: ObservableObject {
    static let shared = ToolsOpenRows()
    @Published var open: Set<String> = []

    func binding(_ title: String) -> Binding<Bool> {
        Binding(get: { self.open.contains(title) },
                set: { if $0 { self.open.insert(title) } else { self.open.remove(title) } })
    }
}

/// One row that opens its rows in place, remembered for the session. Several share one untitled
/// card, separated by `CKRowDivider`. `accessory` sits at the trailing end of the label (the
/// SIMULATED tag).
struct ToolsDisclosureRow<Content: View, Accessory: View>: View {
    let title: String
    let systemImage: String
    @ViewBuilder let content: () -> Content
    @ViewBuilder var accessory: () -> Accessory
    @ObservedObject private var rows = ToolsOpenRows.shared

    var body: some View {
        DisclosureGroup(isExpanded: rows.binding(title)) {
            VStack(alignment: .leading, spacing: CKSpacing.md) { content() }
                .padding(.top, CKSpacing.md)
        } label: {
            // The tag (SIMULATED) never shrinks or truncates: the title wraps beside it, and when
            // even that does not fit the tag drops under the title.
            ViewThatFits(in: .horizontal) {
                HStack(spacing: CKSpacing.sm) {
                    titleLabel
                    accessory().fixedSize()
                }
                VStack(alignment: .leading, spacing: CKSpacing.xs) {
                    titleLabel
                    accessory().fixedSize()
                }
            }
            .frame(minHeight: 44)
        }
        .tint(CKColor.textPrimary)
        .accessibilityIdentifier(Self.identifiers[title] ?? "")
    }

    private var titleLabel: some View {
        HStack(spacing: CKSpacing.sm) {
            CKIconBadge(systemImage: systemImage)
            // Leading, so a wrapped title at large text keeps one left edge.
            Text(title).font(CKFont.label).foregroundStyle(CKColor.textPrimary)
                .multilineTextAlignment(.leading)
                .fixedSize(horizontal: false, vertical: true)
                .frame(maxWidth: .infinity, alignment: .leading)
        }
    }

    /// UI test identifiers for the four rows.
    static var identifiers: [String: String] {
        ["This phone": "rowThisPhone", "Diagnostics": "rowDiagnostics",
         "Rehearsal faults": "rowFaults", "About": "rowAbout"]
    }
}

extension ToolsDisclosureRow where Accessory == EmptyView {
    init(title: String, systemImage: String, @ViewBuilder content: @escaping () -> Content) {
        self.init(title: title, systemImage: systemImage, content: content, accessory: { EmptyView() })
    }
}

struct ToolsPhoneRows: View {
    let capabilities: PhoneHardware

    var body: some View {
        ToolsDisclosureRow(title: "This phone", systemImage: "iphone") {
            ORCapabilityRow(name: "LiDAR depth", systemImage: "dot.viewfinder", available: capabilities.sceneDepth)
            CKRowDivider()
            ORCapabilityRow(name: "Scene mesh", systemImage: "cube.transparent", available: capabilities.sceneMesh)
            CKRowDivider()
            ORCapabilityRow(name: "UWB", systemImage: "dot.radiowaves.left.and.right", available: capabilities.uwb)
            CKRowDivider()
            ORCapabilityRow(name: "Haptics", systemImage: "hand.tap", available: capabilities.haptics)
            CKRowDivider()
            ORStatRow(label: "Suggested role", value: capabilities.profile.suggestedRole.title)
        }
    }
}

struct ToolsLaptopCard: View {
    @ObservedObject var controller: DemoController
    @ObservedObject var stream: StreamClient
    var focus: FocusState<ToolsField?>.Binding
    @EnvironmentObject private var pairing: PairingCoordinator
    @State private var scanning = false
    @State private var scanned: URL?

    var body: some View {
        // The caption says when the link opens; it goes while a capture runs, so no instruction
        // sits under a CONNECTED pill.
        CKCard(title: "Laptop", systemImage: "laptopcomputer",
               caption: controller.isRecording ? nil : "Start receiver.py, then Start capture.") {
            CKBigButton(title: "Scan laptop code", systemImage: "qrcode.viewfinder", role: .secondary,
                        hint: "Optional. Opens the camera to read the code receiver.py shows on the laptop") { scanning = true }
                .disabled(controller.isRecording)
                .accessibilityIdentifier("scanLaptopCode")
            field("Address", .address, placeholder: "192.168.1.20", text: $controller.serverHost,
                  label: "Laptop address, optional", identifier: "laptopAddress", keyboard: .numbersAndPunctuation)
            field("Port", .port, placeholder: "8765", text: $controller.serverPort,
                  label: "Receiver port", identifier: "laptopPort", keyboard: .numberPad)
            if let error = stream.lastError {
                Text(error).font(CKFont.body).foregroundStyle(CKColor.textPrimary)
                    .fixedSize(horizontal: false, vertical: true)
            }
        } accessory: {
            HStack(spacing: CKSpacing.sm) {
                if controller.isRecording { CKStatusPill.locked }
                CKStatusPill(text: link.toolsWord, tone: CKStatusPill.Tone(link.tone), spoken: link.spoken,
                             updatesFrequently: true)
            }
        }
        // The prompt opens from the app root once this sheet has gone.
        .sheet(isPresented: $scanning, onDismiss: {
            if let url = scanned { scanned = nil; pairing.receive(url) }
        }) {
            LaptopScannerSheet(onFound: { url in
                guard scanned == nil else { return }
                scanned = url
                scanning = false
            }, onCancel: { scanning = false })
        }
    }

    /// The same table as the Run laptop pill (`LaptopLinkStatus` in RoverLogic), so both tabs say
    /// the same thing: LOCAL LOG, SET, CONNECTING, CONNECTED or OFF (the card is titled Laptop).
    private var link: LaptopLinkStatus {
        LaptopLinkStatus(host: controller.serverHost, recording: controller.isRecording, stream: stream.state)
    }

    private func field(_ title: String, _ which: ToolsField, placeholder: String, text: Binding<String>, label: String,
                       identifier: String, keyboard: UIKeyboardType) -> some View {
        VStack(alignment: .leading, spacing: CKSpacing.xs) {
            Text(title).font(CKFont.secondary).foregroundStyle(CKColor.textSecondary)
            TextField(placeholder, text: text)
                .font(CKFont.body)
                .foregroundStyle(CKColor.textPrimary)
                .keyboardType(keyboard)
                .textInputAutocapitalization(.never)
                .autocorrectionDisabled()
                .focused(focus, equals: which)
                .padding(.horizontal, CKSpacing.lg)
                .frame(minHeight: CKMetrics.touchTarget)
                .background(CKColor.surfaceRaised, in: RoundedRectangle(cornerRadius: CKRadius.button, style: .continuous))
                .disabled(controller.isRecording)
                .opacity(controller.isRecording ? 0.4 : 1)
                .accessibilityLabel(label)
                .accessibilityIdentifier(identifier)
        }
    }
}

/// Shown only once a log exists.
struct ToolsLogCard: View {
    @ObservedObject var controller: DemoController
    let url: URL

    var body: some View {
        CKCard(title: "Log", systemImage: "doc.text") {
            ORStatRow(label: "File", value: controller.logFileName)
            CKRowDivider()
            ORStatRow(label: "Records", value: "\(controller.recordsWritten)")
            ShareLink(item: url) {
                ListenActionLabel(title: "Share log", systemImage: "square.and.arrow.up")
            }
            .buttonStyle(CKBigButtonStyle(role: .secondary))
        }
    }
}

struct ToolsDiagnosticsRows: View {
    @ObservedObject var ar: ARSessionManager
    @ObservedObject var motion: MotionManager
    @ObservedObject var uwb: UWBRangingManager
    @ObservedObject var stream: StreamClient

    var body: some View {
        ToolsDisclosureRow(title: "Diagnostics", systemImage: "stethoscope") {
            Group {
                ORStatRow(label: "Tracking", value: tracking)
                CKRowDivider()
                ORStatRow(label: "Path length", value: String(format: "%.1f m", ar.trajectoryLengthM))
                CKRowDivider()
                ORStatRow(label: "Messages sent", value: "\(stream.messagesSent)")
                CKRowDivider()
                ORStatRow(label: "Depth health", value: depth)
                CKRowDivider()
                ORStatRow(label: "Mesh anchors", value: "\(ar.meshAnchorCount)")
                CKRowDivider()
                ORStatRow(label: "Scene depth", value: ar.sceneDepthEnabled ? "on" : "off")
                CKRowDivider()
                ORStatRow(label: "Mesh recon", value: ar.meshEnabled ? "on" : "off")
                CKRowDivider()
                ORStatRow(label: "IMU samples", value: "\(motion.sampleCount)")
                CKRowDivider()
                ORStatRow(label: "UWB (\(uwb.deviceId))", value: uwb.state)
                HStack { CKStatusPill(text: uwbPill.word, tone: uwbPill.tone, updatesFrequently: true); Spacer(minLength: 0) }
                if uwb.state == "no relay host" || uwb.state == "relay unreachable" {
                    Text("Needs the laptop token relay.")
                        .font(CKFont.qualifier).foregroundStyle(CKColor.textSecondary)
                }
                CKRowDivider()
                checkpoints
                CKRowDivider()
                ORStatRow(label: "AR status", value: ar.statusMessage)
            }
        }
    }

    @ViewBuilder private var checkpoints: some View {
        if ar.checkpointsDetected.isEmpty {
            ORStatRow(label: "Checkpoints", value: "none yet")
        } else {
            ORStatRow(label: "Checkpoints", value: ar.checkpointsDetected.sorted { $0.key < $1.key }
                .map { "\($0.key) \($0.value)x" }.joined(separator: ", "))
        }
    }

    private var tracking: String {
        let reason: String
        switch ar.trackingReasonText {
        case "": reason = ""
        case "initializing": reason = "starting"
        case "excessive_motion": reason = "moving too fast"
        case "insufficient_features": reason = "low texture"
        case "relocalizing": reason = "relocalizing"
        default: reason = ar.trackingReasonText
        }
        return ar.trackingStateText + (reason.isEmpty ? "" : " (\(reason))")
    }

    private var depth: String {
        ar.depthHealth.valid
            ? String(format: "%.0f%% med/high (%dx%d)", ar.depthHealth.fractionMedHigh * 100,
                     ar.depthHealth.width, ar.depthHealth.height)
            : "no depth map"
    }

    /// Spec 4.7 UWB state mapping.
    private var uwbPill: (word: String, tone: CKStatusPill.Tone) {
        switch uwb.state {
        case "ranging": ("UWB ranging", .trusted)
        case "posting token", "waiting for peer token", "session running, waiting for distance",
             "resumed, waiting for distance": ("UWB waiting", .warning)
        case "suspended": ("UWB paused", .warning)
        case "no relay host", "relay unreachable": ("UWB no relay", .warning)
        case "unsupported: no UWB ranging": ("No UWB", .neutral)
        case "idle", "stopped": ("UWB idle", .neutral)
        default: ("UWB lost", .warning)
        }
    }
}

struct ToolsFaultsRows: View {
    @ObservedObject var health: HealthMonitor

    var body: some View {
        ToolsDisclosureRow(title: "Rehearsal faults", systemImage: "theatermasks") {
            Text("Rehearsal only. On stage, use the physical kills.")
                .font(CKFont.qualifier).foregroundStyle(CKColor.textSecondary)
                .fixedSize(horizontal: false, vertical: true)
            CKToggleRow(title: "Fail GPS", isOn: binding(.gps), identifier: "failGPS")
            CKRowDivider()
            CKToggleRow(title: "Fail VIO", isOn: binding(.vio), identifier: "failVIO")
            CKRowDivider()
            CKToggleRow(title: "Fail LiDAR", isOn: binding(.lidar), identifier: "failLiDAR")
        } accessory: {
            // A forced failure is never hidden behind a closed row.
            if !health.simulatedDead.isEmpty { ORSimTag() }
        }
    }

    private func binding(_ kind: SourceKind) -> Binding<Bool> {
        Binding(
            get: { health.simulatedDead.contains(kind) },
            set: { on in
                if on { health.simulatedDead.insert(kind) } else { health.simulatedDead.remove(kind) }
            })
    }
}

/// Every engineering label the minimal pass took off the main surface lives here, once.
struct ToolsAboutRows: View {
    var body: some View {
        ToolsDisclosureRow(title: "About", systemImage: "info.circle") {
            Group {
                Text("Position uncertainty is a COMPUTED one-sigma heuristic from source health. It is not a validated error bound and does not prove cart accuracy.")
                Text("GO, SLOW and STOP are source guidance from that heuristic. Nothing in this app authorizes treatment.")
                Text("Obstacle lanes use DESIGN thresholds for a cart and look 25 to 200 cm above the ground. Confident depth is COMPUTED from the LiDAR confidence map. The 95 cm camera height default is ASSUMED until measured.")
                Text("Haptics acknowledge what the lanes show; they are not a safety system.")
                Text("Audio results are experimental, trained on public data, and not field validated. Class percents are calibrated on public recordings, not field validated. The raw insect score of the older binary diagnostic is not a probability. A result is not a pest diagnosis or treatment decision. Listen uses only the built-in microphone and speaker, at low volume.")
                Text("DESIGN pairing: iPhone 16 Pro as Brain, iPhone 17 as Anchor.")
                Text("Anything marked SIMULATED is not real sensor data.")
            }
            .font(CKFont.body)
            .foregroundStyle(CKColor.textPrimary)
            .fixedSize(horizontal: false, vertical: true)
        }
    }
}
