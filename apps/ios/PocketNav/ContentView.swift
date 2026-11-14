// ContentView.swift
// PocketNav iOS demo app
//
// Health UI: the stage-facing screen. From the back row a judge must
// be able to read three things: the uncertainty number, which sources
// are alive, and whether the system says go, slow, or stop.
//
// Layout, top to bottom:
// 1. Live camera preview (aim the phone, see the hand-over-lens kill).
// 2. Big uncertainty readout: sigma in meters plus GO / SLOW / STOP.
// 3. Per-source health bars: GPS, VIO, LiDAR, with quarantine badges.
// 4. Run stats: trajectory length, checkpoints, tracking, depth, mesh.
// 5. SIMULATED kill toggles for rehearsal (always labeled SIMULATED).
// 6. Stream controls: laptop host, port, connection state.
// 7. Start / Stop and the log file share button.
//
// The SIMULATED toggles exist only for rehearsal. The real stage
// moments are physical: hand over the lens, cloth canopy over the
// cart, blank wall for LiDAR. A simulated kill must never be
// presented as a real sensor failure.

import ARKit
import SwiftUI

struct ContentView: View {
    @EnvironmentObject var controller: DemoController

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 16) {
                header
                cameraPreview
                uncertaintyCard
                healthBars
                runStats
                killToggles
                streamControls
                roleControls
                runControls
                logSection
                honestyFooter
            }
            .padding()
        }
    }

    // MARK: - Header

    private var header: some View {
        VStack(alignment: .leading, spacing: 2) {
            Text("PocketNav")
                .font(.largeTitle.bold())
            Text("Degradation-aware localization integrity layer")
                .font(.subheadline)
                .foregroundStyle(.secondary)
            Text(controller.isRecording
                 ? "RUNNING: \(controller.runID)"
                 : "Idle. Enter the laptop IP, then tap Start.")
                .font(.system(.caption, design: .monospaced))
                .foregroundStyle(controller.isRecording ? .red : .secondary)
        }
    }

    // MARK: - Camera preview

    private var cameraPreview: some View {
        ARPreviewView(session: controller.arManager.session)
            .frame(height: 220)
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
        return VStack(alignment: .leading, spacing: 4) {
            Text("POSITION UNCERTAINTY (1-SIGMA, COMPUTED)")
                .font(.caption.bold())
                .foregroundStyle(.secondary)
            HStack(alignment: .firstTextBaseline, spacing: 12) {
                Text(String(format: "%.2f m", sigma))
                    .font(.system(size: 54, weight: .bold, design: .monospaced))
                Text(rec.uppercased())
                    .font(.title.bold())
                    .foregroundStyle(.white)
                    .padding(.horizontal, 14)
                    .padding(.vertical, 6)
                    .background(recommendationColor(rec))
                    .clipShape(RoundedRectangle(cornerRadius: 8))
            }
            Text("Heuristic from live sources plus drift since last anchor. Not a proved bound.")
                .font(.caption)
                .foregroundStyle(.secondary)
        }
        .padding()
        .background(Color(.secondarySystemBackground))
        .clipShape(RoundedRectangle(cornerRadius: 12))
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
            Text("SOURCE HEALTH")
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
        .background(Color(.secondarySystemBackground))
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
        .background(Color(.secondarySystemBackground))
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
        .background(Color(.secondarySystemBackground))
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
            Text("LAPTOP STREAM (WEBSOCKET)")
                .font(.caption.bold())
                .foregroundStyle(.secondary)
            HStack {
                Text("Laptop IP")
                TextField("192.168.1.100", text: $controller.serverHost)
                    .textFieldStyle(.roundedBorder)
                    .keyboardType(.decimalPad)
                    .autocorrectionDisabled()
                    .textInputAutocapitalization(.never)
            }
            HStack {
                Text("Port")
                TextField("8765", text: $controller.serverPort)
                    .textFieldStyle(.roundedBorder)
                    .keyboardType(.numberPad)
            }
            HStack {
                Text("Stream:")
                Text(controller.stream.state.rawValue.uppercased())
                    .bold()
                    .foregroundStyle(controller.stream.state == .connected ? .green : .orange)
                Spacer()
                Text("\(controller.stream.messagesSent) sent")
                    .font(.system(.caption, design: .monospaced))
                    .foregroundStyle(.secondary)
            }
            if let error = controller.stream.lastError {
                Text("Stream error: \(error)")
                    .font(.caption)
                    .foregroundStyle(.red)
            }
            Text("Run receiver.py on the laptop first; it prints the IP to type here. The local log keeps every record even if Wi-Fi drops.")
                .font(.caption)
                .foregroundStyle(.secondary)
        }
        .padding()
        .background(Color(.secondarySystemBackground))
        .clipShape(RoundedRectangle(cornerRadius: 12))
    }

    // MARK: - UWB Role controls

    private var roleControls: some View {
        VStack(alignment: .leading, spacing: 8) {
            Text("UWB ROLE")
                .font(.caption.bold())
                .foregroundStyle(.secondary)
            Picker("UWB Role", selection: $controller.role) {
                ForEach(UWBRole.allCases, id: \.self) { role in
                    Text(role.title).tag(role)
                }
            }
            .pickerStyle(.segmented)
            .disabled(controller.isRecording)
            Text(controller.role == .brain
                 ? "Brain (cart): posts device_id brain, reads peer anchor."
                 : "Anchor (fixed): posts device_id anchor, reads peer brain.")
                .font(.caption)
                .foregroundStyle(.secondary)
        }
        .padding()
        .background(Color(.secondarySystemBackground))
        .clipShape(RoundedRectangle(cornerRadius: 12))
    }

    // MARK: - Run controls

    private var runControls: some View {
        HStack(spacing: 12) {
            Button(action: { controller.startRun() }) {
                Label("Start run", systemImage: "record.circle")
                    .frame(maxWidth: .infinity)
            }
            .buttonStyle(.borderedProminent)
            .disabled(controller.isRecording)
            Button(action: { controller.stopRun() }) {
                Label("Stop run", systemImage: "stop.circle")
                    .frame(maxWidth: .infinity)
            }
            .buttonStyle(.bordered)
            .tint(.red)
            .disabled(!controller.isRecording)
        }
    }

    // MARK: - Log file

    private var logSection: some View {
        VStack(alignment: .leading, spacing: 6) {
            Text("LOCAL LOG (BACKUP)")
                .font(.caption.bold())
                .foregroundStyle(.secondary)
            Text(controller.logFileName)
                .font(.system(.caption, design: .monospaced))
            Text("\(controller.recordsWritten) records written")
                .font(.caption)
                .foregroundStyle(.secondary)
            if let url = controller.logFileURL {
                ShareLink(item: url) {
                    Label("Share log file", systemImage: "square.and.arrow.up")
                }
            }
        }
        .padding()
        .background(Color(.secondarySystemBackground))
        .clipShape(RoundedRectangle(cornerRadius: 12))
    }

    // MARK: - Honesty footer

    private var honestyFooter: some View {
        Text("ARKit is Apple's VIO; this team did not build a SLAM system. Contribution: fusion layer, health monitor, evaluation harness. Phone LiDAR range 5 m. Phone GPS 0.5-1.8 m open sky, far worse than RTK. Phone accuracy does not transfer to a robot.")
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
                    .foregroundStyle(.white)
                    .padding(.horizontal, 6)
                    .padding(.vertical, 2)
                    .background(stateColor)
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
