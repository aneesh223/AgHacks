import Foundation

// Mac check for PestSound.swift: run ./run.sh from this directory.
// args: compiled .mlmodelc, labels JSON, reference.json, fixture directory
let args = CommandLine.arguments
guard args.count == 5 else { fatalError("usage: check <mlmodelc> <labels.json> <reference.json> <fixtures dir>") }
let modelURL = URL(fileURLWithPath: args[1]), labelsURL = URL(fileURLWithPath: args[2])
let referenceURL = URL(fileURLWithPath: args[3]), fixtureDir = URL(fileURLWithPath: args[4])

struct Reference: Decodable {
    struct Ranked: Decodable { let label: String; let probability: Double }
    struct Result: Decodable { let ranked: [Ranked]; let abstained: Bool; let reason: String? }
    struct Probe: Decodable { let index: [Int]; let value: [Double]; let mean: Double }
    struct Fixture: Decodable {
        let file: String?; let synthetic: String?; let sample_rate: Int; let samples: Int
        let true_label: String?; let result: Result; let logmel_probe: Probe?
    }
    struct LogmelFixture: Decodable {
        let file: String; let true_label: String; let license: String; let result: Result
    }
    struct PcmFixture: Decodable {
        let file: String; let true_label: String; let license: String; let license_url: String
        let sample_rate: Int; let samples: Int; let result: Result
    }
    let model_version: String
    let fixtures: [Fixture]
    let logmel_fixtures: [LogmelFixture]
    let pcm_fixtures: [PcmFixture]
    let pcm_abstain_fixtures: [PcmFixture]
}

func synthetic(_ kind: String, rate: Int, count: Int) -> [Float] {
    switch kind {
    case "tone_chirp":
        return (0..<count).map { i in
            let t = Double(i) / Double(rate)
            return Float(0.2 * sin(2 * Double.pi * 4000 * t) * (0.5 + 0.5 * sin(2 * Double.pi * 3 * t)))
        }
    case "lcg_noise":
        var state: UInt64 = 12345
        return (0..<count).map { _ in
            state = (1_103_515_245 &* state &+ 12345) % 2_147_483_648
            return Float((Double(state) / 2_147_483_648.0 - 0.5) * 0.2)
        }
    case "too_short": return [Float](repeating: 0.1, count: count)
    case "silent": return [Float](repeating: 0, count: count)
    default: fatalError("unknown synthetic fixture \(kind)")
    }
}

let PROB_TOL = 1e-3  // DESIGN: fp32 Core ML in Swift versus fp32 torch reference in Python
let PROBE_TOL = 1e-4 // DESIGN: Swift float64 front end versus numpy float64
let reference = try JSONDecoder().decode(Reference.self, from: Data(contentsOf: referenceURL))
let classifier = try PestSoundClassifier(compiledModelURL: modelURL, labelsURL: labelsURL)
var checks = 0, failures = 0, skipped = 0, maxProbDiff = 0.0, maxProbeDiff = 0.0, correct = 0, real = 0
func check(_ ok: Bool, _ message: String) {
    checks += 1
    if !ok { failures += 1; print("FAIL: \(message)") }
}
check(classifier.modelVersion == reference.model_version, "model version matches reference")

let decodedLabels = try JSONDecoder().decode(PestSoundLabels.self, from: Data(contentsOf: labelsURL))
let spec = decodedLabels.input
let hiddenLabels = Set(decodedLabels.abstain.never_name ?? [])
let frontend = try PestSoundFrontend(spec: spec)
for fixture in reference.fixtures {
    let name = fixture.file ?? fixture.synthetic ?? "?"
    let samples: [Float]
    if let file = fixture.file {
        guard let data = try? Data(contentsOf: fixtureDir.appendingPathComponent(file)) else {
            skipped += 1; print("SKIP: \(file) not on this machine"); continue
        }
        samples = data.withUnsafeBytes { Array($0.bindMemory(to: Float.self)) }
        real += 1
    } else {
        samples = synthetic(fixture.synthetic!, rate: fixture.sample_rate, count: fixture.samples)
    }
    check(samples.count == fixture.samples, "\(name): sample count")
    if let probe = fixture.logmel_probe {
        let y = try frontend.to32k(samples, sampleRate: fixture.sample_rate)
        let m = try frontend.logmel(frontend.windows(y)[0])
        for (i, v) in zip(probe.index, probe.value) {
            maxProbeDiff = max(maxProbeDiff, abs(Double(m[i]) - v))
        }
        let mean = m.reduce(0.0) { $0 + Double($1) } / Double(m.count)
        maxProbeDiff = max(maxProbeDiff, abs(mean - probe.mean))
    }
    let t0 = Date()
    let got = classifier.classify(samples: samples, sampleRate: Double(fixture.sample_rate))
    let ms = Date().timeIntervalSince(t0) * 1000
    let want = fixture.result
    check(got.abstained == want.abstained, "\(name): abstained \(got.abstained) vs \(want.abstained)")
    check(got.reason == want.reason, "\(name): reason \(got.reason ?? "nil") vs \(want.reason ?? "nil")")
    check(got.ranked.count == want.ranked.count, "\(name): ranked count")
    if let top = got.ranked.first, let wantTop = want.ranked.first {
        check(top.label == wantTop.label, "\(name): top label \(top.label) vs \(wantTop.label)")
        if fixture.true_label == top.label { correct += 1 }
    }
    check(hiddenLabels.isDisjoint(with: got.ranked.map { $0.label }), "\(name): never_name class ranked")
    let wantByLabel = Dictionary(uniqueKeysWithValues: want.ranked.map { ($0.label, $0.probability) })
    for p in got.ranked {
        let d = abs(p.probability - (wantByLabel[p.label] ?? -1))
        maxProbDiff = max(maxProbDiff, d)
        check(d <= PROB_TOL, "\(name): \(p.label) probability diff \(d)")
    }
    let top = got.ranked.first.map { "\($0.label) \(String(format: "%.3f", $0.probability))" } ?? "none"
    print("\(name) @\(fixture.sample_rate) Hz: top \(top), abstained \(got.abstained), reason \(got.reason ?? "nil"), true \(fixture.true_label ?? "n/a"), \(String(format: "%.0f", ms)) ms")
}
// Committed positive cases: stored float16 log-mel of real held-out windows (cc0, cc-by or
// CC BY sources). These run with no external fixtures, and the model has to name the class.
let MIN_POSITIVES = 3  // DESIGN: a run with fewer positive cases fails instead of passing vacuously
let labelsDoc = try JSONSerialization.jsonObject(with: Data(contentsOf: labelsURL)) as? [String: Any]
let hidden = Set(((labelsDoc?["abstain"] as? [String: Any])?["never_name"] as? [String]) ?? [])
var positives = 0
let logmelDir = referenceURL.deletingLastPathComponent().appendingPathComponent("fixtures")
for fixture in reference.logmel_fixtures {
    let data = try Data(contentsOf: logmelDir.appendingPathComponent(fixture.file))
    let halves = data.withUnsafeBytes { Array($0.bindMemory(to: UInt16.self)) }
    let window = halves.map { Float(Float16(bitPattern: UInt16(littleEndian: $0))) }
    check(window.count == spec.n_mels * spec.n_frames, "\(fixture.file): log-mel size")
    let got = classifier.score(logmelWindows: [window])
    check(got.abstained == fixture.result.abstained, "\(fixture.file): abstained")
    check(got.reason == fixture.result.reason, "\(fixture.file): reason")
    check(!got.abstained && got.ranked.first?.label == fixture.true_label,
          "\(fixture.file): names \(fixture.true_label), got \(got.ranked.first?.label ?? "none")")
    if !got.abstained && got.ranked.first?.label == fixture.true_label { positives += 1 }
    check(hidden.isDisjoint(with: got.ranked.map { $0.label }), "\(fixture.file): never_name class ranked")
    let want = Dictionary(uniqueKeysWithValues: fixture.result.ranked.map { ($0.label, $0.probability) })
    check(got.ranked.count == want.count, "\(fixture.file): ranked count")
    for p in got.ranked {
        let d = abs(p.probability - (want[p.label] ?? -1))
        maxProbDiff = max(maxProbDiff, d)
        check(d <= PROB_TOL, "\(fixture.file): \(p.label) probability diff \(d)")
    }
    print("logmel \(fixture.file) (\(fixture.license)): top \(got.ranked.first.map { "\($0.label) \(String(format: "%.3f", $0.probability))" } ?? "none"), abstained \(got.abstained)")
}
check(positives >= MIN_POSITIVES, "only \(positives) committed positive cases named their class (need \(MIN_POSITIVES))")

// Committed PCM clips through the production path classify(samples:sampleRate:) (resampling,
// windowing, abstain rule). DESIGN: at least 2 must name their class or the check fails.
let MIN_PCM_POSITIVES = 2
var pcmPositives = 0
for fixture in reference.pcm_fixtures {
    let data = try Data(contentsOf: logmelDir.appendingPathComponent(fixture.file))
    let pcm = data.withUnsafeBytes { Array($0.bindMemory(to: Int16.self)) }.map { Float(Int16(littleEndian: $0)) / 32768 }
    check(pcm.count == fixture.samples, "\(fixture.file): sample count")
    check(fixture.license_url.hasPrefix("https://creativecommons.org/"), "\(fixture.file): licence link")
    let got = classifier.classify(samples: pcm, sampleRate: Double(fixture.sample_rate))
    let named = !got.abstained && got.ranked.first?.label == fixture.true_label
    check(named, "\(fixture.file): classify names \(fixture.true_label), got \(got.ranked.first?.label ?? "none") abstained \(got.abstained)")
    if named { pcmPositives += 1 }
    check(hidden.isDisjoint(with: got.ranked.map { $0.label }), "\(fixture.file): never_name class ranked")
    let want = Dictionary(uniqueKeysWithValues: fixture.result.ranked.map { ($0.label, $0.probability) })
    for p in got.ranked {
        let d = abs(p.probability - (want[p.label] ?? -1))
        maxProbDiff = max(maxProbDiff, d)
        check(d <= PROB_TOL, "\(fixture.file): \(p.label) probability diff \(d)")
    }
    print("pcm \(fixture.file) @\(fixture.sample_rate) Hz (\(fixture.license)): top \(got.ranked.first.map { "\($0.label) \(String(format: "%.3f", $0.probability))" } ?? "none"), abstained \(got.abstained)")
}
// Committed below-threshold clips through classify(): these must abstain, so an always-answer
// regression (threshold 0, a lost abstain path) fails the default run. DESIGN: all must abstain.
var pcmAbstains = 0
for fixture in reference.pcm_abstain_fixtures {
    let data = try Data(contentsOf: logmelDir.appendingPathComponent(fixture.file))
    let pcm = data.withUnsafeBytes { Array($0.bindMemory(to: Int16.self)) }.map { Float(Int16(littleEndian: $0)) / 32768 }
    let got = classifier.classify(samples: pcm, sampleRate: Double(fixture.sample_rate))
    let ok = got.abstained && got.reason == "below_threshold"
    check(ok, "\(fixture.file): must abstain below_threshold, got abstained \(got.abstained) reason \(got.reason ?? "nil") top \(got.ranked.first?.label ?? "none")")
    if ok { pcmAbstains += 1 }
    let want = Dictionary(uniqueKeysWithValues: fixture.result.ranked.map { ($0.label, $0.probability) })
    for p in got.ranked {
        let d = abs(p.probability - (want[p.label] ?? -1))
        maxProbDiff = max(maxProbDiff, d)
        check(d <= PROB_TOL, "\(fixture.file): \(p.label) probability diff \(d)")
    }
    print("pcm abstain \(fixture.file) @\(fixture.sample_rate) Hz: abstained \(got.abstained), reason \(got.reason ?? "nil"), top \(got.ranked.first.map { "\($0.label) \(String(format: "%.3f", $0.probability))" } ?? "none")")
}
check(!reference.pcm_abstain_fixtures.isEmpty && pcmAbstains == reference.pcm_abstain_fixtures.count,
      "\(pcmAbstains) of \(reference.pcm_abstain_fixtures.count) committed below-threshold clips abstained (need all, at least 1)")
check(pcmPositives >= MIN_PCM_POSITIVES, "only \(pcmPositives) committed PCM clips named their class through classify (need \(MIN_PCM_POSITIVES))")

// Listen model rule: a capture that failed integrity is "No call", whatever the classifier said.
let confident = PestSoundResult(ranked: [PestSoundPrediction(label: "cicada", displayName: "Cicada", probability: 0.99)],
                                abstained: false, reason: nil, modelVersion: "check")
let gap = ORAudioResult.make(classifier: confident, classifierFailure: nil,
                             integrityReasons: ["input_sample_gap"],
                             rawInsectScore: nil, chirp: false)
check(gap.abstained && gap.classes.isEmpty && !gap.isConfident, "integrity failure forces No call")
check(gap.reasonWords == "Capture not clean. Try again.", "integrity failure words: \(gap.reasonWords)")
// Codex P2: the binary diagnostic failing to load must not erase a failed integrity verdict.
let gapAndLoadFailure = ORAudioResult.make(classifier: confident, classifierFailure: nil,
                                           integrityReasons: ["input_sample_gap"], rawInsectScore: nil, chirp: false,
                                           captureSeconds: 10)
check(gapAndLoadFailure.abstained && gapAndLoadFailure.classes.isEmpty && gapAndLoadFailure.integrityFlagged,
      "integrity failure survives a binary model load failure")
let clean = ORAudioResult.make(classifier: confident, classifierFailure: nil,
                               integrityReasons: [],
                               rawInsectScore: nil, chirp: false)
check(clean.isConfident && clean.classes.first?.label == "cicada", "clean capture keeps the classifier call")

// Listen result to assistant text (AssistantObservation.format of the classes on the card).
let hiddenNames = Set(decodedLabels.classes.filter { hiddenLabels.contains($0.label) }.map { $0.display_name })
let allowed = AssistantObservation.allowedNames(labelsJSON: try Data(contentsOf: labelsURL))
check(allowed.count == decodedLabels.classes.count, "every display name loads into the allow list")
func observation(_ r: ORAudioResult, _ guidance: String? = "go") -> String {
    let text = r.assistantObservation(guidance: guidance, allowedNames: allowed)
    check(LocalAssistantPolicy.inputError(text) == nil, "assistant accepts the handed-over text:\n\(text)")
    return text
}
let confidentText = observation(ORAudioResult.make(classifier: confident, classifierFailure: nil,
                                                   integrityReasons: [],
                                                   rawInsectScore: nil, chirp: false, captureSeconds: 10))
check(confidentText.contains("Classifier result: named a class.") && confidentText.contains("Top: Cicada, 99 percent."),
      "confident result names its top class for the assistant")
check(confidentText.contains("Capture: 10.0 s, integrity ok.") && confidentText.contains("Localization guidance: GO."),
      "capture seconds and guidance reach the assistant")
check(!confidentText.hasPrefix("SYNTHETIC"), "a real capture is not labelled SYNTHETIC")
let unsure = PestSoundResult(ranked: [PestSoundPrediction(label: "cicada", displayName: "Cicada", probability: 0.4)],
                             abstained: true, reason: "below_threshold", modelVersion: "check")
let abstainedText = observation(ORAudioResult.make(classifier: unsure, classifierFailure: nil, integrityReasons: [],
                                                   rawInsectScore: nil, chirp: false, captureSeconds: 10), "slow")
check(abstainedText.contains("abstained, no class named") && !abstainedText.contains("Top: "), "abstained names no class")
let flaggedText = observation(gap)
check(observation(gapAndLoadFailure).contains("integrity FLAGGED") && !observation(gapAndLoadFailure).contains("Top: "),
      "assistant sees the integrity failure even when the binary diagnostic failed")
check(flaggedText.contains("not usable, capture flagged") && flaggedText.contains("integrity FLAGGED")
      && !flaggedText.contains("Top: "), "integrity flagged capture is not usable for the assistant")
let failedText = observation(ORAudioResult.make(classifier: nil, classifierFailure: "model_load_failed: x",
                                                integrityReasons: [], rawInsectScore: nil, chirp: false))
check(failedText.contains("abstained, no class named")
      && !failedText.contains("Top: "), "failed classifier names no class")
let chirpText = observation(ORAudioResult.make(classifier: confident, classifierFailure: nil, integrityReasons: [],
                                               rawInsectScore: nil, chirp: true))
check(chirpText.contains("abstained") && !chirpText.contains("Top: ") && !chirpText.contains("Cicada"),
      "chirp probe names no class")
var simulatedFixture = ORAudioResult(classes: confident.ranked, abstained: false, reason: nil, rawInsectScore: nil,
                                     simulated: true)
simulatedFixture.modelVersion = "check"
check(observation(simulatedFixture).hasPrefix("SYNTHETIC rehearsal observation"), "simulator fixture labelled SYNTHETIC")
// Every real classification: the never_name class never reaches the assistant by name.
var observed = 0
for fixture in reference.fixtures {
    guard let file = fixture.file, let data = try? Data(contentsOf: fixtureDir.appendingPathComponent(file)) else { continue }
    let samples = data.withUnsafeBytes { Array($0.bindMemory(to: Float.self)) }
    let got = classifier.classify(samples: samples, sampleRate: Double(fixture.sample_rate))
    let text = observation(ORAudioResult.make(classifier: got, classifierFailure: nil, integrityReasons: [],
                                              rawInsectScore: nil, chirp: false, captureSeconds: 12))
    check(hiddenNames.allSatisfy { !text.contains($0) }, "\(file): never_name class reached the assistant")
    if !got.abstained { check(text.contains("Top: "), "\(file): named result lists Top") }
    let card = ORAudioResult.make(classifier: got, classifierFailure: nil, integrityReasons: [],
                                  rawInsectScore: nil, chirp: false, captureSeconds: 12)
    check(listedNames(text) == (card.isConfident ? card.displayedClasses.map { $0.displayName } : []),
          "\(file): card rows equal assistant rows")
    observed += 1
}
for fixture in reference.logmel_fixtures {
    let data = try Data(contentsOf: logmelDir.appendingPathComponent(fixture.file))
    let halves = data.withUnsafeBytes { Array($0.bindMemory(to: UInt16.self)) }
    let got = classifier.score(logmelWindows: [halves.map { Float(Float16(bitPattern: UInt16(littleEndian: $0))) }])
    let text = observation(ORAudioResult.make(classifier: got, classifierFailure: nil, integrityReasons: [],
                                              rawInsectScore: nil, chirp: false, captureSeconds: 5))
    check(hiddenNames.allSatisfy { !text.contains($0) }, "\(fixture.file): never_name class reached the assistant")
    observed += 1
}
// Card rows and assistant rows follow one display rule.
func listedNames(_ text: String) -> [String] {
    text.split(separator: "\n").compactMap { line -> String? in
        for o in ["Top: ", "Second: ", "Third: "] where line.hasPrefix(o) {
            return String(line.dropFirst(o.count).split(separator: ",").first ?? "")
        }
        return nil
    }
}
let spread = PestSoundResult(ranked: [PestSoundPrediction(label: "raccoon", displayName: "Raccoon", probability: 0.989),
                                      PestSoundPrediction(label: "coyote", displayName: "Coyote", probability: 0.006),
                                      PestSoundPrediction(label: "crow", displayName: "Crow", probability: 0.004),
                                      PestSoundPrediction(label: "deer", displayName: "White-tailed deer", probability: 0.001)],
                             abstained: false, reason: nil, modelVersion: "check")
let spreadCard = ORAudioResult.make(classifier: spread, classifierFailure: nil, integrityReasons: [],
                                    rawInsectScore: nil, chirp: false, captureSeconds: 10)
check(spreadCard.displayedClasses.map { $0.displayName } == ["Raccoon", "Coyote"], "card drops rows under 1 percent")
check(listedNames(observation(spreadCard)) == spreadCard.displayedClasses.map { $0.displayName },
      "card rows equal assistant rows")
let single = PestSoundResult(ranked: [PestSoundPrediction(label: "raccoon", displayName: "Raccoon", probability: 0.997),
                                      PestSoundPrediction(label: "coyote", displayName: "Coyote", probability: 0.003)],
                             abstained: false, reason: nil, modelVersion: "check")
let singleCard = ORAudioResult.make(classifier: single, classifierFailure: nil, integrityReasons: [],
                                    rawInsectScore: nil, chirp: false)
check(singleCard.displayedClasses.count == 1 && listedNames(observation(singleCard)) == ["Raccoon"], "single row result")
check(!observation(ORAudioResult.make(classifier: nil, classifierFailure: "model_load_failed: disk", integrityReasons: [],
                                      rawInsectScore: nil, chirp: false)).contains("disk"), "failure message stripped")

print("COMPUTED assistant observation mapping checked on \(observed) real classifications plus 7 constructed cases")

check(maxProbeDiff <= PROBE_TOL, "log-mel probe diff \(maxProbeDiff)")
print("COMPUTED Swift vs Python reference: \(checks) checks, \(failures) failures, \(skipped) skipped fixtures, \(positives) committed log-mel and \(pcmPositives) committed PCM positive cases, \(pcmAbstains) committed abstain cases")
print("COMPUTED max calibrated probability diff \(maxProbDiff); max log-mel probe diff \(maxProbeDiff)")
print("COMPUTED real held-out fixtures with correct top label: \(correct) of \(real) (tiny sample, not a metric)")
if failures > 0 { exit(1) }
