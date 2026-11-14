// OpenRover task navigation. Controllers own capture, role locks and model policy.
import ARKit
import SwiftUI

struct ContentView: View {
    @EnvironmentObject var controller: DemoController
    @State private var audioBenchPresented = false
    @State private var localAssistantPresented = false

    @FocusState private var connectionFieldFocused: Bool

    var body: some View {
        TabView {
            NavigationStack {
                runPage
                    .safeAreaInset(edge: .bottom) { runControls }
                    .navigationTitle("OpenRover")
                    .navigationBarTitleDisplayMode(.inline)
                    .toolbar {
                        ToolbarItemGroup(placement: .keyboard) {
                            Spacer()
                            Button("Done") { connectionFieldFocused = false }
                        }
                    }
            }
            .tabItem { Label("Run", systemImage: "location.fill") }

            NavigationStack {
                listenPage
                    .safeAreaInset(edge: .bottom) {
                        if controller.isRecording { runControls }
                    }
                    .navigationTitle("Listen")
            }
            .tabItem { Label("Listen", systemImage: "waveform") }

            NavigationStack {
                toolsPage
                    .safeAreaInset(edge: .bottom) {
                        if controller.isRecording { runControls }
                    }
                    .navigationTitle("Tools")
            }
            .tabItem { Label("Tools", systemImage: "slider.horizontal.3") }
        }
        .sheet(isPresented: $audioBenchPresented) { AudioBenchView() }
        .sheet(isPresented: $localAssistantPresented) { LocalAssistantView() }
        .sensoryFeedback(.selection, trigger: controller.role)
        .sensoryFeedback(.start, trigger: controller.isRecording) { _, recording in recording }
        .sensoryFeedback(.stop, trigger: controller.isRecording) { _, recording in !recording }
        .task {
            if ProcessInfo.processInfo.arguments.contains("--assistant-smoke") { localAssistantPresented = true }
        }
    }

    private var runPage: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 20) {
                VStack(alignment: .leading, spacing: 8) {
                    Text(controller.isRecording ? "Recording" : "Prepare a capture")
                        .font(.largeTitle.bold())
                    Text(controller.isRecording
                         ? "A local log is recording. Check source and connection status below."
                         : "Choose this phone's role. Connect a laptop if you want to stream.")
                        .font(.body)
                        .foregroundStyle(.secondary)
                }
                if controller.isRecording {
                    uncertaintyCard
                    cameraPreview
                    healthBars
                    DisclosureGroup("Capture setup") {
                        roleControls
                        streamControls
                    }
                } else {
                    roleControls
                    DisclosureGroup {
                        streamControls
                    } label: {
                        VStack(alignment: .leading, spacing: 4) {
                            Text("Laptop connection (optional)").font(.headline)
                            Text(controller.serverHost.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty
                                 ? "Local log only"
                                 : "Configured: \(controller.serverHost)")
                                .font(.subheadline)
                                .foregroundStyle(.secondary)
                        }
                        .frame(minHeight: 44)
                    }
                    .padding()
                    .background(Color(.secondarySystemGroupedBackground), in: RoundedRectangle(cornerRadius: 16))
                    Label("Experimental capture. Not treatment authorization.", systemImage: "info.circle")
                        .font(.subheadline)
                        .foregroundStyle(.secondary)
                }
            }
            .padding(20)
        }
        .background(Color(.systemGroupedBackground))
        .scrollDismissesKeyboard(.interactively)
    }

    private var listenPage: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 24) {
                Image(systemName: "waveform.circle")
                    .font(.largeTitle)
                    .accessibilityHidden(true)
                Text("Capture audio")
                    .font(.largeTitle.bold())
                Text("Record ambient sound or capture a chirp probe. Permission, recording and save status appear in the audio bench.")
                    .font(.body)
                    .foregroundStyle(.secondary)
                Button { audioBenchPresented = true } label: {
                    Label("Open audio bench", systemImage: "mic")
                        .font(.headline)
                        .frame(maxWidth: .infinity, minHeight: 52)
                }
                .buttonStyle(.borderedProminent)
                Text("Experimental acoustic checks are not calibrated field range. Audio activity is not pest species identification.")
                    .font(.subheadline)
                    .foregroundStyle(.secondary)
            }
            .padding(20)
        }
        .background(Color(.systemGroupedBackground))
    }

    private var toolsPage: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 20) {
                logSection
                VStack(alignment: .leading, spacing: 12) {
                    Text("Local assistant").font(.title2.bold())
                    Text("Explain text observations on this phone. No treatment authority. Model status is shown after opening.")
                        .foregroundStyle(.secondary)
                    Button { localAssistantPresented = true } label: {
                        Label("Open local assistant", systemImage: "text.bubble")
                            .font(.headline)
                            .frame(maxWidth: .infinity, minHeight: 52)
                    }
                    .buttonStyle(.borderedProminent)
                    .disabled(controller.isRecording)
                    if controller.isRecording {
                        Text("Stop capture before loading the local assistant.")
                            .font(.subheadline)
                            .foregroundStyle(.secondary)
                    }
                }
                .padding()
                .background(Color(.secondarySystemGroupedBackground), in: RoundedRectangle(cornerRadius: 16))
                DisclosureGroup("Run diagnostics") { runStats }
                    .padding()
                    .background(Color(.secondarySystemGroupedBackground), in: RoundedRectangle(cornerRadius: 16))
                DisclosureGroup("Rehearsal faults (SIMULATED)") { killToggles }
                    .padding()
                    .background(Color(.secondarySystemGroupedBackground), in: RoundedRectangle(cornerRadius: 16))
                DisclosureGroup("About these estimates") { honestyFooter.padding(.top, 8) }
                    .padding()
            }
            .padding(20)
        }
        .background(Color(.systemGroupedBackground))
    }

    // MARK: - Camera preview

    private var cameraPreview: some View {
        ARPreviewView(session: controller.arManager.session)
            .frame(height: 180)
            .clipShape(RoundedRectangle(cornerRadius: 12))
            .overlay(
                RoundedRectangle(cornerRadius: 12)
                    .stroke(.secondary.opacity(0.4), lineWidth: 1)
            )
    }

    // MARK: - Uncertainty readout

    private var uncertaintyCard: some View {
        let sigma = controller.health.sigmaM
        let rec = controller.health.recommendation
        return VStack(alignment: .leading, spacing: 8) {
            Text("Position estimate").font(.headline)
            Text(String(format: "%.2f m", sigma))
                .font(.largeTitle.bold())
                .monospacedDigit()
            Text("COMPUTED / one-sigma heuristic")
                .font(.subheadline)
                .foregroundStyle(.secondary)
            HStack {
                Image(systemName: "circle.fill")
                    .foregroundStyle(recommendationColor(rec))
                    .accessibilityHidden(true)
                Text("Source guidance: \(rec.uppercased())").font(.headline)
            }
            Text("Not a validated error bound or treatment authorization.")
                .font(.subheadline)
                .foregroundStyle(.secondary)
        }
        .padding()
        .frame(maxWidth: .infinity, alignment: .leading)
        .background(Color(.secondarySystemGroupedBackground), in: RoundedRectangle(cornerRadius: 16))
    }

    private func recommendationColor(_ rec: String) -> Color {
        switch rec {
        case "go": return .green
        case "slow": return .orange
        default: return .red
        }
    }

    // MARK: - Health bars

    private var healthBars: some View {
        VStack(alignment: .leading, spacing: 10) {
            Text("Source health")
                .font(.caption.bold())
                .foregroundStyle(.secondary)
            HealthBarRow(
                title: "GPS",
                status: controller.health.gps,
                simulated: controller.health.simulatedDead.contains(.gps)
            )
            HealthBarRow(
                title: "VIO (ARKit)",
                status: controller.health.vio,
                simulated: controller.health.simulatedDead.contains(.vio)
            )
            HealthBarRow(
                title: "LiDAR",
                status: controller.health.lidar,
                simulated: controller.health.simulatedDead.contains(.lidar)
            )
            if !controller.health.quarantined.isEmpty {
                Text("QUARANTINED: \(controller.health.quarantined.map { $0.rawValue }.joined(separator: ", ").uppercased())")
                    .font(.caption.bold())
                    .foregroundStyle(.red)
            } else {
                Text("Quarantined: none")
                    .font(.caption)
                    .foregroundStyle(.secondary)
            }
        }
        .padding()
        .background(Color(.secondarySystemGroupedBackground))
        .clipShape(RoundedRectangle(cornerRadius: 12))
    }

    // MARK: - Run stats

    private var runStats: some View {
        VStack(alignment: .leading, spacing: 6) {
            Text("RUN STATS")
                .font(.caption.bold())
                .foregroundStyle(.secondary)
            statRow("Trajectory length",
                    String(format: "%.2f m", controller.arManager.trajectoryLengthM))
            statRow("Tracking",
                    controller.arManager.trackingStateText
                    + (controller.arManager.trackingReasonText.isEmpty
                       ? "" : " (\(controller.arManager.trackingReasonText))"))
            statRow("Depth health",
                    controller.arManager.depthHealth.valid
                    ? String(format: "%.0f%% med/high conf (%dx%d)",
                             controller.arManager.depthHealth.fractionMedHigh * 100,
                             controller.arManager.depthHealth.width,
                             controller.arManager.depthHealth.height)
                    : "no depth map")
            statRow("Mesh anchors", "\(controller.arManager.meshAnchorCount)")
            statRow("Scene depth", controller.arManager.sceneDepthEnabled ? "on" : "off")
            statRow("Mesh recon", controller.arManager.meshEnabled ? "on" : "off")
            statRow("GPS fix",
                    gpsSummary)
            statRow("IMU samples", "\(controller.motionManager.sampleCount)")
            statRow("UWB (\(controller.uwb.deviceId))", controller.uwb.state)
            if controller.arManager.checkpointsDetected.isEmpty {
                statRow("Checkpoints", "none yet")
            } else {
                ForEach(controller.arManager.checkpointsDetected.sorted(by: { $0.key < $1.key }),
                        id: \.key) { name, count in
                    statRow(name, "seen \(count)x")
                }
            }
            Text(controller.arManager.statusMessage)
                .font(.caption)
                .foregroundStyle(.secondary)
        }
        .padding()
        .background(Color(.secondarySystemGroupedBackground))
        .clipShape(RoundedRectangle(cornerRadius: 12))
    }

    private var gpsSummary: String {
        guard let fix = controller.locationManager.lastFix else { return "no fix yet" }
        if fix.horizontalAccuracy < 0 { return "invalid fix" }
        return String(format: "h_acc %.1f m", fix.horizontalAccuracy)
    }

    private func statRow(_ label: String, _ value: String) -> some View {
        HStack {
            Text(label).foregroundStyle(.secondary)
            Spacer()
            Text(value).font(.system(.body, design: .monospaced)).multilineTextAlignment(.trailing)
        }
        .font(.subheadline)
    }

    // MARK: - Kill toggles (SIMULATED, rehearsal only)

    private var killToggles: some View {
        VStack(alignment: .leading, spacing: 10) {
            Text("REHEARSAL KILLS (SIMULATED)")
                .font(.caption.bold())
                .foregroundStyle(.secondary)
            Text("Software toggles for rehearsal only. On stage, use the physical kills: hand over the lens, cloth canopy, blank wall.")
                .font(.caption)
                .foregroundStyle(.secondary)
            Toggle("SIMULATED: GPS dead", isOn: simulatedBinding(for: .gps))
            Toggle("SIMULATED: VIO dead", isOn: simulatedBinding(for: .vio))
            Toggle("SIMULATED: LiDAR dead", isOn: simulatedBinding(for: .lidar))
        }
        .padding()
        .background(Color(.secondarySystemGroupedBackground))
        .clipShape(RoundedRectangle(cornerRadius: 12))
    }

    private func simulatedBinding(for kind: SourceKind) -> Binding<Bool> {
        Binding(
            get: { controller.health.simulatedDead.contains(kind) },
            set: { on in
                if on {
                    controller.health.simulatedDead.insert(kind)
                } else {
                    controller.health.simulatedDead.remove(kind)
                }
            }
        )
    }

    // MARK: - Stream controls

    private var streamControls: some View {
        VStack(alignment: .leading, spacing: 10) {
            Text("Laptop connection")
                .font(.headline)
                .foregroundStyle(.secondary)
            HStack {
                Text("Address")
                TextField("Laptop address (optional)", text: $controller.serverHost)
                    .textFieldStyle(.roundedBorder)
                    .accessibilityLabel("Laptop address, optional")
                    .keyboardType(.URL)
                    .focused($connectionFieldFocused)
                    .frame(minHeight: 44)
                    .disabled(controller.isRecording)
                    .autocorrectionDisabled()
                    .textInputAutocapitalization(.never)
            }
            HStack {
                Text("Port")
                TextField("8765", text: $controller.serverPort)
                    .textFieldStyle(.roundedBorder)
                    .accessibilityLabel("Receiver port")
                    .keyboardType(.numberPad)
                    .focused($connectionFieldFocused)
                    .frame(minHeight: 44)
                    .disabled(controller.isRecording)
            }
            VStack(alignment: .leading, spacing: 4) {
                Text("Stream: \(controller.stream.state.rawValue.uppercased())")
                    .font(.subheadline.bold())
                Text("\(controller.stream.messagesSent) messages sent")
                    .font(.subheadline)
                    .monospacedDigit()
                    .foregroundStyle(.secondary)
            }
            if let error = controller.stream.lastError {
                Text("Stream error: \(error)")
                    .font(.subheadline)
                    .foregroundStyle(.red)
            }
            Text("Optional: leave the address blank to record only on this phone. To stream, start receiver.py on the laptop and use its address. The local log is kept if Wi-Fi drops.")
                .font(.subheadline)
                .foregroundStyle(.secondary)
        }
        .padding()
        .background(Color(.secondarySystemGroupedBackground))
        .clipShape(RoundedRectangle(cornerRadius: 12))
    }

    // MARK: - UWB Role controls

    private var roleControls: some View {
        VStack(alignment: .leading, spacing: 8) {
            Text("This phone")
                .font(.headline)
                .foregroundStyle(.secondary)
            Picker("UWB Role", selection: $controller.role) {
                ForEach(UWBRole.allCases, id: \.self) { role in
                    Text(role.title).tag(role)
                }
            }
            .pickerStyle(.menu)
            .frame(minHeight: 44)
            .disabled(controller.isRecording)
            Text(controller.role == .brain
                 ? "Brain: travels on the cart. Choose Anchor on the fixed phone."
                 : "Anchor: stays fixed. Choose Brain on the cart phone.")
                .font(.subheadline)
                .foregroundStyle(.secondary)
            Text(controller.isRecording ? "Role is locked during capture." : "Role locks while recording.")
                .font(.subheadline)
                .foregroundStyle(.secondary)
            Text(ARWorldTrackingConfiguration.supportsFrameSemantics(.sceneDepth)
                 ? "This phone supports scene depth. Capability is not an accuracy result."
                 : "Scene depth is not available on this phone.")
                .font(.subheadline)
                .foregroundStyle(.secondary)
            Text("DESIGN pairing: iPhone 16 Pro as Brain, regular iPhone 17 as Anchor. Select roles manually. UWB needs the laptop token relay.")
                .font(.subheadline)
                .foregroundStyle(.secondary)
        }
        .padding()
        .background(Color(.secondarySystemGroupedBackground), in: RoundedRectangle(cornerRadius: 16))
    }

    // MARK: - Run controls

    private var runControls: some View {
        Group {
            if controller.isRecording {
                Button(role: .destructive, action: { controller.stopRun() }) {
                    Label("Stop capture", systemImage: "stop.fill")
                        .font(.headline)
                        .frame(maxWidth: .infinity, minHeight: 52)
                }
                .buttonStyle(.borderedProminent)
                .tint(.red)
                .accessibilityIdentifier("stopCapture")
            } else {
                Button(action: { controller.startRun() }) {
                    Label("Start capture", systemImage: "record.circle")
                        .font(.headline)
                        .frame(maxWidth: .infinity, minHeight: 52)
                }
                .buttonStyle(.borderedProminent)
                .accessibilityIdentifier("startCapture")
            }
        }
        .padding(.horizontal, 20)
        .padding(.vertical, 12)
        .background(.bar)
    }

    // MARK: - Log file

    private var logSection: some View {
        VStack(alignment: .leading, spacing: 6) {
            Text("Capture log")
                .font(.headline)
                .foregroundStyle(.secondary)
            Text(controller.logFileName)
                .font(.subheadline)
                .textSelection(.enabled)
            Text(controller.logFileURL == nil ? "No capture yet. Start from Run." : "\(controller.recordsWritten) records written")
                .font(.subheadline)
                .foregroundStyle(.secondary)
            if let url = controller.logFileURL {
                ShareLink(item: url) {
                    Label("Share log file", systemImage: "square.and.arrow.up")
                        .frame(minHeight: 44)
                }
            }
        }
        .padding()
        .background(Color(.secondarySystemGroupedBackground))
        .clipShape(RoundedRectangle(cornerRadius: 12))
    }

    // MARK: - Honesty footer

    private var honestyFooter: some View {
        Text("ARKit provides phone visual-inertial tracking. This app's source scores and position estimate are experimental, not a validated error bound. They do not establish robot accuracy or authorize treatment.")
            .font(.caption)
            .foregroundStyle(.secondary)
    }
}

// MARK: - One health bar row

struct HealthBarRow: View {
    let title: String
    let status: SourceStatus
    let simulated: Bool

    var body: some View {
        VStack(alignment: .leading, spacing: 4) {
            HStack {
                Text(title).bold()
                Spacer()
                if simulated {
                    Text("SIMULATED")
                        .font(.caption.bold())
                        .foregroundStyle(.white)
                        .padding(.horizontal, 6)
                        .padding(.vertical, 2)
                        .background(.purple)
                        .clipShape(RoundedRectangle(cornerRadius: 4))
                }
                Text(status.state.rawValue.uppercased())
                    .font(.caption.bold())
                    .foregroundStyle(.primary)
                    .padding(.horizontal, 6)
                    .padding(.vertical, 2)
                    .background(stateColor.opacity(0.18))
                    .clipShape(RoundedRectangle(cornerRadius: 4))
            }
            GeometryReader { geo in
                ZStack(alignment: .leading) {
                    RoundedRectangle(cornerRadius: 4)
                        .fill(Color(.systemGray5))
                    RoundedRectangle(cornerRadius: 4)
                        .fill(stateColor)
                        .frame(width: geo.size.width * CGFloat(max(0, min(1, status.score))))
                }
            }
            .frame(height: 10)
            HStack {
                Text(status.detail)
                    .font(.caption)
                    .foregroundStyle(.secondary)
                Spacer()
                Text(String(format: "%.2f", status.score))
                    .font(.system(.caption, design: .monospaced))
                    .foregroundStyle(.secondary)
            }
        }
    }

    private var stateColor: Color {
        switch status.state {
        case .ok: return .green
        case .degraded: return .orange
        case .quarantined: return .red
        }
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
