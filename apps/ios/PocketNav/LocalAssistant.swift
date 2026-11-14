import CryptoKit
import Foundation
import MLX
import MLXLLM
import MLXLMCommon
import Metal
import SwiftUI
import Tokenizers
import os

/// Class names the bundled sound model can report. The assistant refuses any observation that
/// names something else, and an empty set (labels missing) refuses every named result.
private let assistantAllowedNames = ORAudioResult.allowedNames()
/// Classes the bundled model's rule never names. An observation that names one is refused.
private let assistantNeverNames: Set<String> = {
    guard let url = Bundle.main.url(forResource: "PestSoundLabels", withExtension: "json"),
          let data = try? Data(contentsOf: url) else { return [] }
    return AssistantObservation.neverNamedNames(labelsJSON: data)
}()

// Official MLX tokenizer protocol adapter; loading uses local files only.
private struct LocalTokenizerLoader: MLXLMCommon.TokenizerLoader {
    func load(from directory: URL) async throws -> any MLXLMCommon.Tokenizer {
        LocalTokenizer(upstream: try await AutoTokenizer.from(modelFolder: directory))
    }
}
private struct LocalTokenizer: MLXLMCommon.Tokenizer {
    let upstream: any Tokenizers.Tokenizer
    var bosToken: String? { upstream.bosToken }
    var eosToken: String? { upstream.eosToken }
    var unknownToken: String? { upstream.unknownToken }
    func encode(text: String, addSpecialTokens: Bool) -> [Int] {
        upstream.encode(text: text, addSpecialTokens: addSpecialTokens)
    }
    func decode(tokenIds: [Int], skipSpecialTokens: Bool) -> String {
        upstream.decode(tokens: tokenIds, skipSpecialTokens: skipSpecialTokens)
    }
    func convertTokenToId(_ token: String) -> Int? { upstream.convertTokenToId(token) }
    func convertIdToToken(_ id: Int) -> String? { upstream.convertIdToToken(id) }
    func applyChatTemplate(messages: [[String: any Sendable]], tools: [[String: any Sendable]]?,
                           additionalContext: [String: any Sendable]?) throws -> [Int] {
        try upstream.applyChatTemplate(messages: messages, tools: tools, additionalContext: additionalContext)
    }
}

private actor LocalAssistantEngine {
    private var model: ModelContainer?
    private var memoryDiagnostics: [String: UInt64] = [:]
    func memorySnapshot() -> [String: UInt64] { memoryDiagnostics }

    func load() async throws {
        guard model == nil else { return }
        memoryDiagnostics = ["available_before_hash_bytes": UInt64(os_proc_available_memory()),
                             "physical_memory_bytes": ProcessInfo.processInfo.physicalMemory,
                             "metal_recommended_working_set_bytes": MTLCreateSystemDefaultDevice()?.recommendedMaxWorkingSetSize ?? 0]
        let directory = LocalAssistantPolicy.modelDirectory(documents: URL.documentsDirectory)
        // A missing or unreadable manifest falls through to the plain message below, not a raw system error.
        let manifest = (try? Data(contentsOf: directory.appendingPathComponent("provenance.json")))
            .flatMap { try? JSONSerialization.jsonObject(with: $0) } as? [String: Any]
        guard manifest?["revision"] as? String == LocalAssistantPolicy.modelRevision,
              manifest?["repository"] as? String == LocalAssistantPolicy.modelID else {
            throw failure("Model not installed. Copy the verified model folder first.")
        }
        for (name, expected) in LocalAssistantPolicy.requiredHashes {
            let handle = try FileHandle(forReadingFrom: directory.appendingPathComponent(name))
            defer { try? handle.close() }
            var digest = SHA256()
            // Foundation read buffers otherwise accumulate until the outer pool drains.
            while try autoreleasepool(invoking: {
                try Task.checkCancellation()
                guard let bytes = try handle.read(upToCount: 1 << 20), !bytes.isEmpty else { return false }
                digest.update(data: bytes)
                return true
            }) {}
            guard digest.finalize().map({ String(format: "%02x", $0) }).joined() == expected else {
                throw failure("Model checksum failed: \(name). Recopy the verified USB folder.")
            }
        }
        let available = UInt64(os_proc_available_memory())
        memoryDiagnostics["available_after_hash_bytes"] = available
        guard available > 2_500_000_000 else {
            throw failure("Insufficient available app memory: \(available) bytes after hash, \(memoryDiagnostics["available_before_hash_bytes"] ?? 0) before hash; physical \(memoryDiagnostics["physical_memory_bytes"] ?? 0), Metal recommended \(memoryDiagnostics["metal_recommended_working_set_bytes"] ?? 0). DESIGN requires more than 2500000000 available bytes.")
        }
        // DESIGN caps reserve room for iOS and the app; physical RAM is not an app budget.
        Memory.cacheLimit = 64 * 1024 * 1024
        Memory.memoryLimit = 3 * 1024 * 1024 * 1024
        let loaded = try await LLMModelFactory.shared.loadContainer(
            from: directory, using: LocalTokenizerLoader())
        try Task.checkCancellation()
        model = loaded
    }

    func explain(_ observation: String) async throws -> (String, String) {
        guard let model else { throw failure("Load the local model first.") }
        if let error = LocalAssistantPolicy.inputError(observation, allowedNames: assistantAllowedNames,
                                                           neverNames: assistantNeverNames) { throw failure(error) }
        let input = try await model.prepare(input: UserInput(
            messages: [["role": "system", "content": LocalAssistantPolicy.systemPrompt],
                       ["role": "user", "content": LocalAssistantPolicy.modelInput(observation)]],
            additionalContext: ["enable_thinking": false]))
        guard input.text.tokens.size <= LocalAssistantPolicy.maxPromptTokens else {
            throw failure("Observations exceed the DESIGN token budget. Shorten the text.")
        }
        let stream = try await model.generate(input: input, parameters: GenerateParameters(
            maxTokens: LocalAssistantPolicy.maxOutputTokens,
            maxKVSize: LocalAssistantPolicy.maxKVTokens, temperature: 0))
        var output = ""
        var metrics = "No completed generation statistics."
        for await event in stream {
            try Task.checkCancellation()
            switch event {
            case .chunk(let text): output += text
            case .info(let info):
                metrics = String(format: "COMPUTED on this device: %d prompt tokens, %d generated tokens, %.2f s generation, %.2f tokens/s. Stop: %@.",
                                 info.promptTokenCount, info.generationTokenCount, info.generateTime,
                                 info.tokensPerSecond, String(describing: info.stopReason))
            default: break // No tools are supplied or executed.
            }
        }
        try Task.checkCancellation()
        metrics += " MLX lifetime peak allocated: \(Memory.peakMemory) bytes (not total app RAM)."
        Memory.clearCache()
        return (output, metrics)
    }

    func unload() {
        guard model != nil else { return }
        model = nil
        Memory.clearCache()
    }
    private func failure(_ message: String) -> NSError {
        NSError(domain: "BiteCount.LocalAssistant", code: 1, userInfo: [NSLocalizedDescriptionKey: message])
    }
}

@MainActor
private final class LocalAssistantState: ObservableObject {
    @Published var loaded = false
    @Published var busy = false
    @Published var status = "Local model not loaded."
    @Published var output = ""
    /// True when the shown answer is the policy's fixed text because the model's own answer broke
    /// a safety rule (`LocalAssistantPolicy.checkedAnswer`, wired by the assistant engineer). The
    /// view marks the response; it never calls the check itself.
    @Published var withheld = false
    /// Set when the benchmark log could not be written; shown on the main surface.
    @Published var saveProblem: String?
    private let engine = LocalAssistantEngine()
    private var work: Task<Void, Never>?

    func load(smokeTest: Bool = false) {
        guard !busy else { return }
        busy = true; saveProblem = nil; status = "Checking model hashes and loading on this device..."
        work = Task {
            do {
                try await engine.load()
                loaded = true; status = "Loaded locally. No network inference."
                if smokeTest {
                    let (text, metrics) = try await engine.explain(LocalAssistantPolicy.demoObservation)
                    show(text, observation: LocalAssistantPolicy.demoObservation); status = metrics
                    saveBenchmark(text: text, metrics: metrics, memory: await engine.memorySnapshot())
                }
            } catch is CancellationError { status = "Stopped." }
            catch {
                status = error.localizedDescription
                if smokeTest { saveSmokeFailure(error, memory: await engine.memorySnapshot()) }
            }
            busy = false
        }
    }

    func explain(_ text: String) {
        guard loaded, !busy else { return }
        if let error = LocalAssistantPolicy.inputError(text, allowedNames: assistantAllowedNames,
                                                           neverNames: assistantNeverNames) { status = error; return }
        busy = true; output = ""; withheld = false; saveProblem = nil; status = "Generating locally..."
        work = Task {
            do {
                let (answer, metrics) = try await engine.explain(text)
                show(answer, observation: text); status = metrics
                saveBenchmark(text: answer, metrics: metrics, memory: await engine.memorySnapshot())
            } catch is CancellationError { status = "Stopped." }
            catch { status = error.localizedDescription }
            busy = false
        }
    }

    /// Only checked text reaches the screen: an answer that breaks a rule is replaced by fixed
    /// text built from the observation, and the view marks it as withheld.
    private func show(_ generated: String, observation: String) {
        let checked = LocalAssistantPolicy.checkedAnswer(generated, observation: observation,
                                                         allowedNames: assistantAllowedNames,
                                                         neverNames: assistantNeverNames)
        output = checked.text; withheld = checked.withheld
    }

    func stop() { work?.cancel(); status = "Stopping..." }
    func unload() {
        work?.cancel()
        let previous = work
        busy = true
        work = Task {
            await previous?.value
            await engine.unload()
            loaded = false; busy = false; status = "Model unloaded."
        }
    }

    private func saveSmokeFailure(_ error: Error, memory: [String: UInt64]) {
        let message = String(error.localizedDescription.prefix(500))
        print("BITECOUNT_LOCAL_ASSISTANT failure: \(message)")
        let record: [String: Any] = ["status": "error", "error": message, "memory_bytes": memory, "model": LocalAssistantPolicy.modelID,
                      "revision": LocalAssistantPolicy.modelRevision, "runtime": "MLX Swift LM 3.32.3",
                      "time": ISO8601DateFormatter().string(from: Date())]
        do {
            let data = try JSONSerialization.data(withJSONObject: record, options: [.prettyPrinted, .sortedKeys])
            try data.write(to: URL.documentsDirectory.appendingPathComponent("assistant-benchmark.json"), options: .atomic)
        } catch { print("BITECOUNT_LOCAL_ASSISTANT error artifact save failed") }
    }

    private func saveBenchmark(text: String, metrics: String, memory: [String: UInt64]) {
        let record: [String: Any] = ["memory_bytes": memory, "model": LocalAssistantPolicy.modelID, "revision": LocalAssistantPolicy.modelRevision,
                      "runtime": "MLX Swift LM 3.32.3", "training": "PRETRAINED, no project fine-tune",
                      "device": ProcessInfo.processInfo.operatingSystemVersionString,
                      "metrics": metrics, "generated_text": text, "shown_text": output, "answer_withheld": withheld,
                      "boundary": "Generated commentary, no treatment authority; input provenance retained in prompt",
                      "time": ISO8601DateFormatter().string(from: Date())]
        do {
            let data = try JSONSerialization.data(withJSONObject: record, options: [.prettyPrinted, .sortedKeys])
            try data.write(to: URL.documentsDirectory.appendingPathComponent("assistant-benchmark.json"), options: .atomic)
            print("BITECOUNT_LOCAL_ASSISTANT \(metrics)")
        } catch {
            saveProblem = "Benchmark log not saved."
            status += " Benchmark log could not be saved: \(error.localizedDescription)"
        }
    }
}

struct LocalAssistantView: View {
    @EnvironmentObject private var controller: DemoController
    @StateObject private var assistant = LocalAssistantState()
    /// Read-only. Free text never reaches the model (red-team decision): the observation is the
    /// app's own formatter output from Listen, or the built-in SYNTHETIC sample from Tools.
    private let observations: String
    init(observations: String = LocalAssistantPolicy.demoObservation) {
        self.observations = observations
    }

    // Pushed from Listen and Tools, so there is no navigation container of its own.
    // The answer leads once there is one; model details fold away.
    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: CKSpacing.xl) {
                if !assistant.output.isEmpty { responseCard }
                observationCard
                modelCard
                detailsCard
            }
            .padding(.horizontal, CKSpacing.gutter)
            .padding(.vertical, CKSpacing.lg)
        }
        .background(CKColor.background.ignoresSafeArea())
        .navigationTitle("Local assistant")
        // Same title type and bar ground as the four tabs (ContentView), so the pushed page reads
        // as the same app; the system title stays for the back button and UI tests.
        .toolbar {
            ToolbarItem(placement: .principal) {
                Text("Local assistant")
                    .font(.title2.weight(.bold))
                    .foregroundStyle(CKColor.textPrimary)
                    .accessibilityHidden(true)
            }
        }
        .toolbarBackground(CKColor.background, for: .navigationBar)
        .toolbarBackground(.visible, for: .navigationBar)
        .navigationBarTitleDisplayMode(.inline)
        .onDisappear { assistant.unload() }
        .task {
            // The smoke run explains the built-in sample, so it runs only on the page that shows it.
            if ProcessInfo.processInfo.arguments.contains("--assistant-smoke"), isSample, !controller.isRecording {
                assistant.load(smokeTest: true)
            }
        }
    }

    private var isSample: Bool { observations == LocalAssistantPolicy.demoObservation }
    private var isEmpty: Bool { observations.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty }
    /// A COMPUTED run summary belongs in Model details, not on the main surface.
    private var isMetrics: Bool { assistant.status.hasPrefix("COMPUTED") }
    private var statusLine: String? {
        if isMetrics { return assistant.saveProblem }
        return assistant.status == "Local model not loaded." ? nil : assistant.status
    }

    private var observationCard: some View {
        CKCard(title: "Observation", systemImage: "text.alignleft") {
            if isEmpty {
                Text("No observation.")
                    .font(CKFont.body).foregroundStyle(CKColor.textSecondary)
                    .accessibilityIdentifier("assistantObservation")
            } else {
                // Plain static text: not editable, no paste or drop target. Selection is off, since
                // a selectable text exposed only its first line and was reported as clipped.
                Text(verbatim: observations)
                    .font(CKFont.body)
                    .foregroundStyle(CKColor.textPrimary)
                    .fixedSize(horizontal: false, vertical: true)
                    .frame(maxWidth: .infinity, alignment: .leading)
                    .padding(CKSpacing.md)
                    .background(CKColor.surfaceRaised, in: RoundedRectangle(cornerRadius: CKRadius.button, style: .continuous))
                    // One static element; the label is the whole observation on one line, because
                    // a multi-line label reached tests and the audit as its first line only.
                    .accessibilityElement(children: .ignore)
                    .accessibilityLabel(observations.split(whereSeparator: \.isNewline).joined(separator: " "))
                    .accessibilityAddTraits(.isStaticText)
                    .accessibilityIdentifier("assistantObservation")
            }
        } accessory: {
            if isSample { ORSimTag() }
        }
    }

    private var modelCard: some View {
        CKCard {
            if assistant.loaded {
                CKBigButton(title: "Explain", systemImage: "text.bubble",
                            hint: "Explains the observation with the local model") { assistant.explain(observations) }
                    .disabled(assistant.busy || isEmpty)
            } else {
                CKBigButton(title: "Load model", systemImage: "arrow.down.circle",
                            hint: "Checks the model files and loads them on this phone. No network inference.") { assistant.load() }
                    .disabled(assistant.busy || controller.isRecording)
            }
            if assistant.loaded || assistant.busy {
                HStack(spacing: CKSpacing.lg) {
                    if assistant.busy {
                        CKBigButton(title: "Stop", systemImage: "stop.fill", role: .secondary, layout: .tile,
                                    hint: "Stops the current step") { assistant.stop() }
                    }
                    if assistant.loaded {
                        CKBigButton(title: "Unload", systemImage: "eject.fill", role: .secondary, layout: .tile,
                                    hint: "Frees the model from memory") { assistant.unload() }
                            .disabled(assistant.busy)
                    }
                }
                .fixedSize(horizontal: false, vertical: true)
            }
            if controller.isRecording {
                Text("Stop capture first.")
                    .font(CKFont.secondary).foregroundStyle(CKColor.textSecondary)
                    .accessibilityLabel("Stop capture to load the assistant.")
            }
            if assistant.busy || statusLine != nil {
                HStack(alignment: .firstTextBaseline, spacing: CKSpacing.sm) {
                    if assistant.busy { ProgressView().tint(CKColor.textPrimary) }
                    if let statusLine {
                        Text(statusLine)
                            .font(CKFont.secondary).foregroundStyle(CKColor.textSecondary)
                            .textSelection(.enabled)
                            .fixedSize(horizontal: false, vertical: true)
                    }
                }
            }
        }
        .accessibilityLabel("Model")
    }

    private var responseCard: some View {
        CKCard {
            // The app writes the result, caveat and guidance itself; only the next check comes from
            // the model. When that sentence breaks a rule a fixed one replaces it, and the card says so.
            if assistant.withheld {
                CKStatusPill(text: "Fixed next check", tone: .neutral, systemImage: "checkmark.shield",
                             spoken: "The model's next check broke a rule, so a fixed next check is shown instead.")
            }
            Text(assistant.output)
                .font(CKFont.body)
                .foregroundStyle(CKColor.textPrimary)
                .textSelection(.enabled)
                .fixedSize(horizontal: false, vertical: true)
            if !assistant.withheld {
                Text("Last sentence generated. Check it.")
                    .font(CKFont.secondary).foregroundStyle(CKColor.textSecondary)
                    .accessibilityLabel("The last sentence is generated by the on-device model. Check before relying on it.")
            }
        }
        .accessibilityLabel("Response")
    }

    private var detailsCard: some View {
        CKCard {
            DisclosureGroup {
                VStack(alignment: .leading, spacing: CKSpacing.md) {
                    Text("Runs on this iPhone. No network inference.")
                    Text("Qwen3.5-2B, community 4-bit. Apache-2.0. PRETRAINED, no project fine-tune.")
                    Text("Pinned model: \(LocalAssistantPolicy.modelRevision)").textSelection(.enabled)
                    Text("One-time verified USB install: Documents/Models/Qwen3.5-2B-4bit. No model download or inference server is contacted by this screen.")
                    Text("DESIGN bounds: input \(LocalAssistantPolicy.maxInputCharacters) characters; output \(LocalAssistantPolicy.maxOutputTokens) tokens.")
                    Text("Text only. Species and treatment decisions remain unknown. This assistant cannot change HOLD or authorize treatment. No dispatch or hardware control is connected.")
                    if isMetrics { Text(assistant.status).textSelection(.enabled) }
                }
                .font(CKFont.secondary)
                .foregroundStyle(CKColor.textSecondary)
                .padding(.top, CKSpacing.sm)
            } label: {
                Text("Model details").font(CKFont.label).foregroundStyle(CKColor.textPrimary)
            }
            .tint(CKColor.textPrimary)
        }
    }
}
