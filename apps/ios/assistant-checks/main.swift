import Foundation

func require(_ value: @autoclosure () -> Bool, _ message: String) {
    precondition(value(), message)
}
let root = URL(fileURLWithPath: "/tmp/Documents", isDirectory: true)
require(LocalAssistantPolicy.modelDirectory(documents: root).path == "/tmp/Documents/Models/Qwen3.5-2B-4bit", "Fixed USB model directory")
require(LocalAssistantPolicy.inputError("  ") != nil, "Empty request rejected")
require(LocalAssistantPolicy.inputError(String(repeating: "a", count: LocalAssistantPolicy.maxInputCharacters + 1)) != nil, "Input bounded")
require(LocalAssistantPolicy.inputError("a" + String(repeating: "\u{0301}", count: 8000)) != nil, "Combining Unicode bytes bounded")
require(LocalAssistantPolicy.inputError("Explain these uncertain observations.") == nil, "Ordinary request accepted")
require(LocalAssistantPolicy.systemPrompt.contains("Never authorize treatment"), "Treatment remains outside assistant")
require(LocalAssistantPolicy.systemPrompt.contains("uncertain"), "Abstention preserved")
require(LocalAssistantPolicy.demoObservation.contains("SYNTHETIC"), "Demo provenance preserved")
require(LocalAssistantPolicy.maxPromptTokens + LocalAssistantPolicy.maxOutputTokens <= LocalAssistantPolicy.maxKVTokens, "Cache covers bounded request")
require(LocalAssistantPolicy.modelRevision.count == 40, "Pinned revision")
require(LocalAssistantPolicy.requiredHashes["model.safetensors"] == "713fe7e5d3c3965f7106b0d0ee17615f7869c23c8d327996df8c1196fbcf07d5", "Pinned weight integrity")
require(LocalAssistantPolicy.requiredHashes.values.allSatisfy { $0.count == 64 }, "Pinned artifact SHA256 format")
print("COMPUTED: assistant policy self-check passed on SYNTHETIC inputs")
