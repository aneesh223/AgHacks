import Foundation
import CoreML

// Pest and nuisance animal sound classifier. A listening aid trained and tested on public
// recordings; field performance UNMEASURED. Not a pest diagnosis or a treatment decision.

struct PestSoundPrediction: Equatable { let label: String; let displayName: String; let probability: Double }

struct PestSoundResult: Equatable {
    let ranked: [PestSoundPrediction]   // highest first, calibrated probabilities
    let abstained: Bool                 // true when the frozen rule says do not name a class
    let reason: String?                 // short machine reason when abstained or failed
    let modelVersion: String
}

struct PestSoundLabels: Decodable {
    struct CoreMLSpec: Decodable { let resource: String; let input: String; let input_shape: [Int]; let output: String }
    struct ClassEntry: Decodable { let label: String; let display_name: String }
    struct Calibration: Decodable { let temperature: Double }
    struct Abstain: Decodable { let threshold: Double?; let target_precision: Double; let never_name: [String]? }
    let schema: String
    let model_version: String
    let coreml: CoreMLSpec
    let classes: [ClassEntry]
    let calibration: Calibration
    let abstain: Abstain
    let input: PestSoundInputSpec
}

final class PestSoundClassifier {
    private let model: MLModel
    private let labels: PestSoundLabels
    private let frontend: PestSoundFrontend

    convenience init(bundle: Bundle = .main) throws {
        guard let labelsURL = bundle.url(forResource: "PestSoundLabels", withExtension: "json") else {
            throw PestSoundError(reason: "bundled_labels_missing")
        }
        guard let modelURL = bundle.url(forResource: "PestSound", withExtension: "mlmodelc") else {
            throw PestSoundError(reason: "bundled_model_missing")
        }
        try self.init(compiledModelURL: modelURL, labelsURL: labelsURL)
    }

    init(compiledModelURL: URL, labelsURL: URL, computeUnits: MLComputeUnits = .all) throws {
        let decoded = try JSONDecoder().decode(PestSoundLabels.self, from: Data(contentsOf: labelsURL))
        guard decoded.schema == "openrover.pest_sound_labels/v1", !decoded.classes.isEmpty,
              decoded.calibration.temperature.isFinite, decoded.calibration.temperature > 0,
              decoded.coreml.input_shape == [1, 1, decoded.input.n_mels, decoded.input.n_frames] else {
            throw PestSoundError(reason: "invalid_labels_json")
        }
        let config = MLModelConfiguration()
        config.computeUnits = computeUnits
        let loaded = try MLModel(contentsOf: compiledModelURL, configuration: config)
        if let shape = loaded.modelDescription.outputDescriptionsByName[decoded.coreml.output]?
            .multiArrayConstraint?.shape, let last = shape.last, last.intValue != decoded.classes.count {
            throw PestSoundError(reason: "model_label_count_mismatch")
        }
        model = loaded
        labels = decoded
        frontend = try PestSoundFrontend(spec: decoded.input)
    }

    var modelVersion: String { labels.model_version }

    // Call off the main thread. Mono Float32 at 16 or 48 kHz (32 kHz also accepted), 1 to 30 s.
    func classify(samples: [Float], sampleRate: Double) -> PestSoundResult {
        if let problem = frontend.inputProblem(samples: samples, sampleRate: sampleRate) {
            return failed(problem)
        }
        do {
            let y = try frontend.to32k(samples, sampleRate: Int(sampleRate))
            return score(logmelWindows: try frontend.windows(y).map { try frontend.logmel($0) })
        } catch let error as PestSoundError {
            return failed(error.reason)
        } catch {
            return failed("inference_failed")
        }
    }

    /// Scores precomputed log-mel windows (each n_mels * n_frames, mel band major). `classify`
    /// uses it after the front end; the Mac check feeds it stored held-out windows directly.
    /// A never_name class is removed from `ranked` everywhere, so no caller can display it; if it
    /// was the top class the result abstains with "unreliable_class". Remaining probabilities are
    /// left as calibrated (they no longer sum to 1 when a class was removed).
    func score(logmelWindows: [[Float]]) -> PestSoundResult {
        guard !logmelWindows.isEmpty else { return failed("empty") }
        do {
            let k = labels.classes.count
            var mean = [Double](repeating: 0, count: k)
            for w in logmelWindows {
                let logits = try predict(w)
                let z = logits.map { $0 / labels.calibration.temperature }
                let peak = z.max() ?? 0
                let e = z.map { exp($0 - peak) }
                let total = e.reduce(0, +)
                for i in 0..<k { mean[i] += e[i] / total / Double(logmelWindows.count) }
            }
            let order = mean.indices.sorted { mean[$0] > mean[$1] || (mean[$0] == mean[$1] && $0 < $1) }
            let hidden = Set(labels.abstain.never_name ?? [])
            let ranked = order.filter { !hidden.contains(labels.classes[$0].label) }
                .map { PestSoundPrediction(label: labels.classes[$0].label,
                                           displayName: labels.classes[$0].display_name,
                                           probability: mean[$0]) }
            guard let threshold = labels.abstain.threshold else {
                return PestSoundResult(ranked: ranked, abstained: true, reason: "no_validated_threshold",
                                       modelVersion: modelVersion)
            }
            if hidden.contains(labels.classes[order[0]].label) {
                return PestSoundResult(ranked: ranked, abstained: true, reason: "unreliable_class",
                                       modelVersion: modelVersion)
            }
            if mean[order[0]] < threshold {
                return PestSoundResult(ranked: ranked, abstained: true, reason: "below_threshold",
                                       modelVersion: modelVersion)
            }
            return PestSoundResult(ranked: ranked, abstained: false, reason: nil, modelVersion: modelVersion)
        } catch let error as PestSoundError {
            return failed(error.reason)
        } catch {
            return failed("inference_failed")
        }
    }

    private func failed(_ reason: String) -> PestSoundResult {
        PestSoundResult(ranked: [], abstained: true, reason: reason, modelVersion: modelVersion)
    }

    private func predict(_ features: [Float]) throws -> [Double] {
        let shape = labels.coreml.input_shape.map { NSNumber(value: $0) }
        let input = try MLMultiArray(shape: shape, dataType: .float32)
        guard input.count == features.count else { throw PestSoundError(reason: "bad_feature_count") }
        let ptr = input.dataPointer.bindMemory(to: Float.self, capacity: features.count)
        features.withUnsafeBufferPointer { src in ptr.update(from: src.baseAddress!, count: features.count) }
        let provider = try MLDictionaryFeatureProvider(
            dictionary: [labels.coreml.input: MLFeatureValue(multiArray: input)])
        let out = try model.prediction(from: provider)
        guard let logits = out.featureValue(for: labels.coreml.output)?.multiArrayValue,
              logits.count == labels.classes.count else {
            throw PestSoundError(reason: "invalid_model_output_shape")
        }
        let values = (0..<logits.count).map { logits[$0].doubleValue }
        guard values.allSatisfy({ $0.isFinite }) else { throw PestSoundError(reason: "nonfinite_model_output") }
        return values
    }
}
