import AVFoundation
import SwiftUI

// Raw collection plus an abstaining local diagnostic. No range, calibration or fusion.
final class AudioBench: ObservableObject {
    @Published private(set) var active = false
    @Published private(set) var status = "Idle. Physical capture UNTESTED."
    @Published private(set) var detail = "Label unknown. Range UNMEASURED."
    @Published private(set) var files: [URL] = []
    @Published private(set) var needsSave = false
    @Published private(set) var analyzing = false
    @Published private(set) var diagnostic = "No on-device diagnostic yet."
    @Published private(set) var assistantObservation = ""
    private var generation: UUID?
    private var engine: AVAudioEngine?
    private var player: AVAudioPlayerNode?
    private var samples: AudioBenchSamples?
    private var pending: AudioBenchSamples.Snapshot?
    private var metadata: [String: Any] = [:]
    private var observers: [NSObjectProtocol] = []
    private var ownsSession = false
    private var tapInstalled = false
    private var emitted = false
    private var chirpMode = false
    private var rate = 0.0
    private var duration = 0.0
    private var targetFrames = 0
    private var frameCount = 0

    func start(chirp: Bool) {
        guard !active, !needsSave, !analyzing else { return }
        let id = UUID()
        generation = id
        active = true
        status = "Requesting microphone"
        files = []; diagnostic = "No on-device diagnostic yet."; assistantObservation = ""
        AVAudioApplication.requestRecordPermission { [weak self] allowed in
            DispatchQueue.main.async {
                guard let self = self, self.generation == id else { return }
                guard allowed else {
                    self.active = false; self.generation = nil
                    self.status = "Microphone denied. Enable in Settings to record."
                    return
                }
                self.configure(id: id, chirp: chirp)
            }
        }
    }

    private func routeDescription(_ session: AVAudioSession) -> String {
        func describe(_ ports: [AVAudioSessionPortDescription]) -> String {
            ports.map { "\($0.portType.rawValue):\($0.uid):\($0.selectedDataSource?.dataSourceID.stringValue ?? "default")" }.joined(separator: ",")
        }
        return "in=\(describe(session.currentRoute.inputs));out=\(describe(session.currentRoute.outputs))"
    }

    private func configure(id: UUID, chirp: Bool) {
        let session = AVAudioSession.sharedInstance()
        do {
            try session.setCategory(.playAndRecord, mode: .measurement, options: [.defaultToSpeaker])
            try session.setPreferredSampleRate(48_000) // DESIGN request; actual rate checked below.
            try session.setActive(true)
            ownsSession = true
            guard let mic = session.availableInputs?.first(where: { $0.portType == .builtInMic }) else {
                throw CaptureError.message("Built-in microphone unavailable")
            }
            try session.setPreferredInput(mic)
            try session.overrideOutputAudioPort(.speaker)
            guard !session.currentRoute.inputs.isEmpty, !session.currentRoute.outputs.isEmpty,
                  session.currentRoute.inputs.allSatisfy({ $0.portType == .builtInMic }),
                  session.currentRoute.outputs.allSatisfy({ $0.portType == .builtInSpeaker }) else {
                throw CaptureError.message("Built-in microphone and speaker required. Disconnect external audio.")
            }
            let audio = AVAudioEngine()
            engine = audio
            let format = audio.inputNode.outputFormat(forBus: 0)
            rate = format.sampleRate
            guard rate.isFinite, rate > 0, rate <= 192_000, format.channelCount > 0,
                  !format.isInterleaved, format.commonFormat == .pcmFormatFloat32,
                  abs(session.sampleRate - rate) < 0.5 else {
                throw CaptureError.message("Unsupported input format or sample-rate mismatch")
            }
            if chirp && !AudioBenchPolicy.supportsChirp(rate: rate) {
                throw CaptureError.message("Chirp refused: actual rate fails Python 0.95 Nyquist margin")
            }
            chirpMode = chirp; emitted = false; frameCount = 0
            duration = chirp ? 2 : 10 // DESIGN bounded capture durations.
            targetFrames = Int(rate * duration)
            let collector = AudioBenchSamples(id: id, limit: targetFrames)
            samples = collector
            var system = utsname()
            uname(&system)
            let hardware = withUnsafeBytes(of: &system.machine) { bytes in
                String(decoding: bytes.prefix(while: { $0 != 0 }), as: UTF8.self)
            }
            metadata = [
                "capture_id": id.uuidString, "kind": chirp ? "echo_probe" : "ambient",
                "data_label": "UNVALIDATED", "label": "unknown", "range_status": "UNMEASURED",
                "physical_validation": "UNTESTED", "started_utc": ISO8601DateFormatter().string(from: Date()),
                "device_model": UIDevice.current.model, "hardware_identifier": hardware,
                "os_version": UIDevice.current.systemVersion,
                "app_build": Bundle.main.object(forInfoDictionaryKey: "CFBundleVersion") as? String ?? "unknown",
                "route": routeDescription(session), "sample_rate_hz": rate,
                "source_channels": format.channelCount, "saved_channels": 1,
                "output_sample_rate_hz": audio.outputNode.inputFormat(forBus: 0).sampleRate,
                "sample_encoding": "IEEE Float32 WAV, first input channel, no processing",
                "input_latency_s": session.inputLatency, "output_latency_s": session.outputLatency,
                "io_buffer_duration_s": session.ioBufferDuration, "output_volume": session.outputVolume,
                "latency_use": "metadata_only_not_tof_correction", "calibration_valid": false,
                "calibration_reason": "no_physical_calibration", "design_duration_s": duration,
                "design_chirp": ["f0_hz": 18_000, "f1_hz": 22_000, "duration_s": 0.005,
                                  "amplitude": AudioBenchPolicy.amplitude, "phase": "cosine", "window": "Hann"]
            ]
            if chirp {
                let node = AVAudioPlayerNode()
                player = node; audio.attach(node)
                audio.connect(node, to: audio.mainMixerNode, format: AVAudioFormat(standardFormatWithSampleRate: rate, channels: 1))
            }
            let expectedRate = rate
            audio.inputNode.installTap(onBus: 0, bufferSize: 1024, format: format) { [weak self] buffer, time in
                guard let channel = buffer.floatChannelData?[0], buffer.frameLength > 0 else { return }
                let values = Array(UnsafeBufferPointer(start: channel, count: Int(buffer.frameLength)))
                guard collector.append(values, at: time.isSampleTimeValid ? time.sampleTime : nil,
                                       hostTime: time.isHostTimeValid ? time.hostTime : nil, id: id) else { return }
                let inputRate = buffer.format.sampleRate
                let receivedFrames = values.count
                DispatchQueue.main.async {
                    guard let self = self, self.generation == id else { return }
                    if inputRate != expectedRate {
                        self.stop(reason: "sample_rate_changed"); return
                    }
                    self.frameCount = min(self.targetFrames, self.frameCount + receivedFrames)
                    if chirp && !self.emitted {
                        self.emitted = true
                        DispatchQueue.main.asyncAfter(deadline: .now() + 0.25) { [weak self] in
                            guard let self = self, self.generation == id else { return }
                            self.playProbe()
                        }
                    }
                    if self.frameCount >= self.targetFrames { self.stop(reason: nil) }
                }
            }
            tapInstalled = true
            observe(AVAudioSession.routeChangeNotification, id: id, reason: "route_changed")
            observe(AVAudioSession.interruptionNotification, id: id, reason: "audio_interrupted")
            observe(AVAudioSession.mediaServicesWereResetNotification, id: id, reason: "audio_services_reset")
            observe(UIApplication.willResignActiveNotification, id: id, reason: "app_inactive")
            try audio.start()
            status = chirp ? "Recording chirp. DESIGN cap 2 s." : "Recording ambient. DESIGN cap 10 s."
            detail = "\(Int(rate)) Hz actual, mono export. \(routeDescription(session))"
            // DESIGN timeout protects a silent/stalled tap; completion normally uses sample count.
            DispatchQueue.main.asyncAfter(deadline: .now() + duration + 1) { [weak self] in
                guard let self = self, self.generation == id else { return }
                self.stop(reason: "capture_timeout")
            }
        } catch {
            stop(reason: "setup_error")
            status = "Error: \(error.localizedDescription)"
        }
    }

    private func observe(_ name: Notification.Name, id: UUID, reason: String) {
        observers.append(NotificationCenter.default.addObserver(forName: name, object: nil, queue: .main) { [weak self] _ in
            guard let self = self, self.generation == id else { return }
            self.stop(reason: reason)
        })
    }

    private func playProbe() {
        guard let node = player, let format = AVAudioFormat(standardFormatWithSampleRate: rate, channels: 1) else { return }
        let values = AudioBenchPolicy.chirp(rate: rate)
        guard let buffer = AVAudioPCMBuffer(pcmFormat: format, frameCapacity: AVAudioFrameCount(values.count)),
              let channel = buffer.floatChannelData?[0] else { stop(reason: "probe_buffer_error"); return }
        buffer.frameLength = AVAudioFrameCount(values.count)
        for i in values.indices { channel[i] = values[i] }
        metadata["play_requested_host_time"] = String(mach_absolute_time())
        metadata["probe_scheduled"] = true // Scheduling is not proof of acoustic emission.
        node.scheduleBuffer(buffer)
        node.play()
    }

    func stop(reason: String? = "operator_stop") {
        guard let id = generation else { return }
        generation = nil // Invalidate permission, timer and audio callback work before teardown.
        let session = AVAudioSession.sharedInstance()
        let finalRoute = routeDescription(session)
        let changed = ownsSession && (finalRoute != metadata["route"] as? String
                                      || abs(session.sampleRate - rate) >= 0.5)
        metadata["final_route"] = finalRoute
        metadata["final_sample_rate_hz"] = session.sampleRate
        observers.forEach { NotificationCenter.default.removeObserver($0) }; observers = []
        player?.stop()
        if tapInstalled { engine?.inputNode.removeTap(onBus: 0); tapInstalled = false }
        engine?.stop(); engine = nil; player = nil
        if ownsSession {
            try? AVAudioSession.sharedInstance().setActive(false, options: .notifyOthersOnDeactivation)
            ownsSession = false
        }
        active = false
        guard var value = samples?.close(id: id) else { status = "Stopped"; return }
        samples = nil
        if let reason = reason { value.reasons.append(reason) }
        if changed { value.reasons.append("route_or_rate_changed") }
        if chirpMode && metadata["probe_scheduled"] == nil { value.reasons.append("probe_not_scheduled") }
        guard !value.samples.isEmpty else { status = "Stopped. No audio samples saved."; return }
        pending = value; needsSave = true
        save()
    }

    func save() {
        guard let value = pending else { return }
        status = "Saving"
        do {
            let root = try FileManager.default.url(for: .documentDirectory, in: .userDomainMask, appropriateFor: nil, create: true)
                .appendingPathComponent("AudioBench", isDirectory: true)
            try FileManager.default.createDirectory(at: root, withIntermediateDirectories: true)
            // Each retry also gets a fresh owned directory. No previous output is overwritten.
            let folder = root.appendingPathComponent(UUID().uuidString, isDirectory: true)
            try FileManager.default.createDirectory(at: folder, withIntermediateDirectories: false)
            let wav = folder.appendingPathComponent("capture.wav"), json = folder.appendingPathComponent("capture.json")
            guard let format = AVAudioFormat(standardFormatWithSampleRate: rate, channels: 1),
                  let buffer = AVAudioPCMBuffer(pcmFormat: format, frameCapacity: AVAudioFrameCount(value.samples.count)),
                  let channel = buffer.floatChannelData?[0] else { throw CaptureError.message("Cannot allocate WAV buffer") }
            buffer.frameLength = AVAudioFrameCount(value.samples.count)
            for i in value.samples.indices { channel[i] = value.samples[i] }
            var file: AVAudioFile? = try AVAudioFile(forWriting: wav, settings: format.settings)
            try file?.write(from: buffer)
            file = nil // Close before offering a share action.
            metadata["sample_count"] = value.samples.count
            metadata["duration_s"] = Double(value.samples.count) / rate
            metadata["first_input_sample_time"] = value.firstSampleTime.map(String.init) ?? "unavailable"
            metadata["first_input_host_time"] = value.firstHostTime.map(String.init) ?? "unavailable"
            metadata["integrity_valid"] = value.reasons.isEmpty
            metadata["integrity_reasons"] = value.reasons
            metadata["calibration_valid"] = false
            let data = try JSONSerialization.data(withJSONObject: metadata, options: [.prettyPrinted, .sortedKeys])
            try data.write(to: json, options: .withoutOverwriting)
            files = [wav, json]; pending = nil; needsSave = false
            status = value.reasons.isEmpty ? "Saved. Physical behavior UNTESTED." : "Saved, INVALID: \(value.reasons.joined(separator: ", "))"
            detail = "COMPUTED \(value.samples.count) samples, \(String(format: "%.3f", Double(value.samples.count) / rate)) s. Label unknown. Range UNMEASURED."
            analyze(value: value, folder: folder)
        } catch {
            status = "Save failed. Samples retained in memory. Retry save: \(error.localizedDescription)"
        }
    }

    private func analyze(value: AudioBenchSamples.Snapshot, folder: URL) {
        analyzing = true; diagnostic = "Running local Core ML diagnostic..."
        let sampleRate = rate
        var reasons = value.reasons
        if chirpMode { reasons.append("echo_probe_outside_activity_scope") }
        DispatchQueue.global(qos: .userInitiated).async { [weak self] in
            let result: OnDeviceAudioResult
            do {
                result = try OnDeviceAudioModel().analyze(samples: value.samples, sampleRate: sampleRate,
                                                          integrityReasons: reasons)
            } catch {
                result = OnDeviceAudioResult(rawInsectScore: nil, reason: "model_load_failed: " + error.localizedDescription)
            }
            let encoded = try? JSONEncoder().encode(result)
            var savedURL: URL?
            var saveError: String?
            if let data = encoded {
                let url = folder.appendingPathComponent("diagnostic.json")
                do { try data.write(to: url, options: .withoutOverwriting); savedURL = url }
                catch { saveError = error.localizedDescription }
            }
            DispatchQueue.main.async {
                guard let self = self else { return }
                self.analyzing = false
                self.diagnostic = "Operational decision: uncertain. " + result.reason
                if let score = result.rawInsectScore {
                    self.diagnostic += String(format: " Raw diagnostic score %.6f; NOT a calibrated probability or species ID.", score)
                }
                self.assistantObservation = "CAPTURED audio diagnostic, not field validated.\n"
                    + (encoded.flatMap { String(data: $0, encoding: .utf8) } ?? "decision: uncertain; diagnostic serialization unavailable")
                    + "\nLocalization gate is unknown here. Summarize limits and next evidence checks."
                if let url = savedURL { self.files.append(url) }
                if let error = saveError { self.diagnostic += " Diagnostic save failed: " + error }
            }
        }
    }

    private enum CaptureError: LocalizedError {
        case message(String)
        var errorDescription: String? { if case .message(let value) = self { return value }; return nil }
    }
}

struct AudioBenchView: View {
    @StateObject private var bench = AudioBench()
    @Environment(\.dismiss) private var dismiss
    @State private var confirmDiscard = false
    @State private var assistantPresented = false

    var body: some View {
        NavigationStack {
            Form {
                Section {
                    Text("Range UNMEASURED").font(.headline)
                    Text("Raw capture plus local acoustic diagnostic. Operational output remains uncertain. No range, species ID, training, fusion or treatment authority. Physical phone behavior UNTESTED.")
                    Text("Use LOW device volume. The high frequency probe may be audible. Built-in microphone and speaker only. Disconnect external audio.")
                }
                Section("Explicit capture") {
                    Button("Record ambient (DESIGN 10 s)") { bench.start(chirp: false) }
                        .disabled(bench.active || bench.needsSave || bench.analyzing).frame(minHeight: 44)
                    Button("Capture chirp (DESIGN 2 s)") { bench.start(chirp: true) }
                        .disabled(bench.active || bench.needsSave || bench.analyzing).frame(minHeight: 44)
                    Button("Stop", role: .destructive) { bench.stop() }
                        .disabled(!bench.active).frame(minHeight: 44)
                }
                Section("Capture status") {
                    Text(bench.status)
                    Text(bench.detail).font(.caption).textSelection(.enabled)
                    Text(bench.diagnostic).font(.caption).textSelection(.enabled)
                    if bench.analyzing { ProgressView() }
                    if !bench.assistantObservation.isEmpty {
                        Button("Explain this uncertain observation locally") { assistantPresented = true }
                            .disabled(bench.active || bench.analyzing)
                    }
                    if bench.needsSave {
                        Button("Retry save") { bench.save() }.frame(minHeight: 44)
                    }
                    if !bench.files.isEmpty {
                        ShareLink(items: bench.files) { Label("Share capture + diagnostic", systemImage: "square.and.arrow.up") }
                            .frame(minHeight: 44)
                    }
                }
            }
            .navigationTitle("Audio bench")
            .toolbar {
                ToolbarItem(placement: .confirmationAction) {
                    Button("Done") {
                        bench.stop(reason: "sheet_closed")
                        if bench.needsSave { confirmDiscard = true } else { dismiss() }
                    }
                }
            }
            .interactiveDismissDisabled(bench.active || bench.needsSave)
            .confirmationDialog("Discard unsaved audio samples?", isPresented: $confirmDiscard, titleVisibility: .visible) {
                Button("Discard unsaved samples", role: .destructive) { dismiss() }
                Button("Keep and retry save", role: .cancel) {}
            }
        }
        .sheet(isPresented: $assistantPresented) { LocalAssistantView(observations: bench.assistantObservation) }
        .onDisappear { bench.stop(reason: "sheet_closed") }
    }
}
