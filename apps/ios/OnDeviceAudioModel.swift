import Foundation
import CoreML

// Binary acoustic diagnostic only. No crop pest species or treatment inference.
struct OnDeviceAudioResult: Encodable {
    let decision = "uncertain"
    let rawInsectScore: Double?
    let reason: String
    let scoreKind = "raw model score; NOT a calibrated probability"
}

final class OnDeviceAudioModel {
    private let model: MLModel
    private let frontend: OnDeviceAudioFeatures

    convenience init(bundle: Bundle = .main) throws {
        guard let url = bundle.url(forResource: "InsectActivity", withExtension: "mlmodelc") else {
            throw OnDeviceAudioError(reason: "bundled_model_missing")
        }
        try self.init(compiledURL: url)
    }

    init(compiledURL: URL) throws {
        let config = MLModelConfiguration()
        config.computeUnits = .all
        model = try MLModel(contentsOf: compiledURL, configuration: config)
        let metadata = model.modelDescription.metadata[.creatorDefinedKey] as? [String: String] ?? [:]
        guard metadata["threshold"] == "null",
              metadata["checkpoint_sha256"] == "04472920c8009c074203a41f8a7056bc270466fb608fd3cfda56dc1ad074af72",
              metadata["inference_card_sha256"] == "0824f5cd2a0d891502fd9b39910dc7a693e894f13e06e3d2c3b645dd7f98aa84",
              let data = metadata["frontend"]?.data(using: .utf8) else {
            throw OnDeviceAudioError(reason: "frozen_model_metadata_mismatch")
        }
        frontend = try OnDeviceAudioFeatures(parameters: data)
    }

    static func operationalDecision(rawScore: Double) -> String {
        // Frozen validation found no threshold meeting its policy. Never promote a diagnostic score.
        "uncertain"
    }

    // Call on a worker queue. DESIGN input mono Float32 PCM, 16 or 48 kHz; other rates abstain.
    func analyze(samples: [Float], sampleRate: Double, integrityReasons: [String] = []) -> OnDeviceAudioResult {
        guard integrityReasons.isEmpty else {
            return OnDeviceAudioResult(rawInsectScore: nil,
                reason: "capture_integrity_failed: " + integrityReasons.joined(separator: ", "))
        }
        do {
            let values = try frontend.logmel(samples: samples, sampleRate: sampleRate)
            let input = try MLMultiArray(shape: [1, 1, 64, 157], dataType: .float32)
            for (index, value) in values.enumerated() { input[index] = NSNumber(value: value) }
            let features = try MLDictionaryFeatureProvider(dictionary: ["logmel": MLFeatureValue(multiArray: input)])
            let prediction = try model.prediction(from: features)
            guard let logits = prediction.featureValue(for: "logits")?.multiArrayValue,
                  logits.count == 2 else { throw OnDeviceAudioError(reason: "invalid_model_output_shape") }
            let background = logits[0].doubleValue, insect = logits[1].doubleValue
            guard background.isFinite, insect.isFinite else {
                throw OnDeviceAudioError(reason: "nonfinite_model_output")
            }
            let peak = max(background, insect)
            let score = exp(insect - peak) / (exp(background - peak) + exp(insect - peak))
            return OnDeviceAudioResult(rawInsectScore: score, reason: "frozen_validation_threshold_unavailable")
        } catch let error as OnDeviceAudioError {
            return OnDeviceAudioResult(rawInsectScore: nil, reason: error.reason)
        } catch {
            return OnDeviceAudioResult(rawInsectScore: nil, reason: "on_device_inference_failed: \(error.localizedDescription)")
        }
    }
}
