import CryptoKit
import Foundation
import MLX
import MLXLLM
import MLXLMCommon
import Metal
import SwiftUI
import Tokenizers
import os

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
        let manifest = try JSONSerialization.jsonObject(with: Data(contentsOf: directory.appendingPathComponent("provenance.json"))) as? [String: Any]
        guard manifest?["revision"] as? String == LocalAssistantPolicy.modelRevision,
              manifest?["repository"] as? String == LocalAssistantPolicy.modelID else {
            throw failure("Missing pinned model provenance. Install the verified USB model folder first.")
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
        if let error = LocalAssistantPolicy.inputError(observation) { throw failure(error) }
        let input = try await model.prepare(input: UserInput(
            messages: [["role": "system", "content": LocalAssistantPolicy.systemPrompt],
                       ["role": "user", "content": observation]],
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
    private let engine = LocalAssistantEngine()
    private var work: Task<Void, Never>?

    func load(smokeTest: Bool = false) {
        guard !busy else { return }
        busy = true; status = "Checking model hashes and loading on this device..."
        work = Task {
            do {
                try await engine.load()
                loaded = true; status = "Loaded locally. No network inference."
                if smokeTest {
                    let (text, metrics) = try await engine.explain(LocalAssistantPolicy.demoObservation)
                    output = text; status = metrics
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
        if let error = LocalAssistantPolicy.inputError(text) { status = error; return }
        busy = true; output = ""; status = "Generating locally..."
        work = Task {
            do {
                let (answer, metrics) = try await engine.explain(text)
                output = answer; status = metrics
                saveBenchmark(text: answer, metrics: metrics, memory: await engine.memorySnapshot())
            } catch is CancellationError { status = "Stopped." }
            catch { status = error.localizedDescription }
            busy = false
        }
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
                      "metrics": metrics, "generated_text": text,
                      "boundary": "Generated commentary, no treatment authority; input provenance retained in prompt",
                      "time": ISO8601DateFormatter().string(from: Date())]
        do {
            let data = try JSONSerialization.data(withJSONObject: record, options: [.prettyPrinted, .sortedKeys])
            try data.write(to: URL.documentsDirectory.appendingPathComponent("assistant-benchmark.json"), options: .atomic)
            print("BITECOUNT_LOCAL_ASSISTANT \(metrics)")
        } catch { status += " Benchmark log could not be saved: \(error.localizedDescription)" }
    }
}

struct LocalAssistantView: View {
    @EnvironmentObject private var controller: DemoController
    @StateObject private var assistant = LocalAssistantState()
    @State private var observations = LocalAssistantPolicy.demoObservation
    @Environment(\.dismiss) private var dismiss
    init(observations: String = LocalAssistantPolicy.demoObservation) {
        _observations = State(initialValue: observations)
    }
    var body: some View {
        NavigationStack {
            Form {
                Section("Pretrained text assistant") {
                    Label("On this iPhone", systemImage: "iphone")
                        .font(.headline)
                    Text("Explain observations while preserving what remains uncertain.")
                    Text("Text only. Audio classification remains uncertain unless its independent policy passes. This assistant cannot change HOLD or authorize treatment.")
                        .font(.caption)
                }
                Section("Observations and question") {
                    TextEditor(text: $observations).frame(minHeight: 150)
                        .accessibilityLabel("Observations and question")
                    Text("The SYNTHETIC sample is editable. Add only observations you can support.").font(.caption)
                    Button("Restore SYNTHETIC sample") { observations = LocalAssistantPolicy.demoObservation }
                        .disabled(assistant.busy)
                }
                Section("Local inference") {
                    Button { assistant.load() } label: {
                        Label("Load local model", systemImage: "arrow.down.circle")
                            .frame(maxWidth: .infinity, minHeight: 44)
                    }
                    .buttonStyle(.bordered)
                    .disabled(assistant.loaded || assistant.busy || controller.isRecording)
                    Button { assistant.explain(observations) } label: {
                        Label("Explain observations", systemImage: "text.bubble")
                            .frame(maxWidth: .infinity, minHeight: 44)
                    }
                    .buttonStyle(.borderedProminent)
                    .disabled(!assistant.loaded || assistant.busy)
                    HStack {
                        Button("Stop") { assistant.stop() }.disabled(!assistant.busy)
                            .frame(maxWidth: .infinity, minHeight: 44)
                        Button("Unload model") { assistant.unload() }.disabled(!assistant.loaded || assistant.busy)
                            .frame(maxWidth: .infinity, minHeight: 44)
                    }
                    .buttonStyle(.borderless)
                    if assistant.busy { ProgressView() }
                    Text(assistant.status).font(.caption).textSelection(.enabled)
                }
                Section("Generated commentary: verify before relying on it") {
                    Text(assistant.output.isEmpty ? "No generated response yet." : assistant.output).textSelection(.enabled)
                    Text("Species and treatment decisions remain unknown. No dispatch or hardware control is connected.").font(.caption)
                }
                Section {
                    DisclosureGroup("Model details") {
                        Text("Qwen3.5-2B, community 4-bit. Apache-2.0. PRETRAINED, no project fine-tune.")
                            .font(.caption)
                        Text("Pinned model: \(LocalAssistantPolicy.modelRevision)").font(.caption2).textSelection(.enabled)
                        Text("One-time verified USB install: Documents/Models/Qwen3.5-2B-4bit. No model download or inference server is contacted by this screen.").font(.caption)
                        Text("DESIGN bounds: input \(LocalAssistantPolicy.maxInputCharacters) characters; output \(LocalAssistantPolicy.maxOutputTokens) tokens.").font(.caption)
                    }
                }
            }
            .navigationTitle("Local assistant")
            .toolbar { Button("Done") { dismiss() } }
        }
        .onDisappear { assistant.unload() }
        .task {
            if ProcessInfo.processInfo.arguments.contains("--assistant-smoke"), !controller.isRecording { assistant.load(smokeTest: true) }
        }
    }
}
