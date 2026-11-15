// Listen tab: record ambient sound or a chirp probe and read the classifier result.
import RoverLogic
import SwiftUI

struct ListenPage: View {
    @EnvironmentObject var controller: DemoController
    @EnvironmentObject var bench: AudioBench
    @State private var assistantPushed = false
    @State private var confirmDiscard = false
    /// Built once from the bundled labels for the assistant handover.
    @State private var allowedNames = ORAudioResult.allowedNames()
    /// The observation handed to the assistant, fixed at the moment it opens.
    @State private var handedObservation = ""

    var body: some View {
        ORPage {
                if bench.active {
                    recordingCard
                    // Neutral, and never the word recording: a red button and that word mean the
                    // Run capture (the capture bar), which this button does not stop.
                    CKBigButton(title: ListenWords.stopTitle(chirp: bench.chirpMode), systemImage: "stop.fill",
                                role: .secondary,
                                hint: "Ends this recording and saves what was captured") { bench.stop() }
                } else if bench.analyzing {
                    analyzingCard
                } else {
                    if bench.needsSave { unsavedCard } else { recordButtons }
                    if let result = bench.result { resultCard(result) }
                    if !bench.files.isEmpty { shareRow }
                }
        }
        .navigationDestination(isPresented: $assistantPushed) {
            LocalAssistantView(observations: handedObservation)
        }
#if targetEnvironment(simulator)
        // `--open-assistant`: simulator-only end-to-end aid; opens the assistant once a result exists,
        // exactly as tapping "Explain with assistant" does.
        .onChange(of: bench.result) { _, result in
            if result != nil, ProcessInfo.processInfo.arguments.contains("--open-assistant") { openAssistant() }
        }
#endif
    }

    /// Guidance keeps changing while the cart moves. The observation is taken once, when the
    /// assistant opens, so the text on that page and the answer about it cannot drift apart.
    private func openAssistant() {
        handedObservation = bench.result?.assistantObservation(guidance: controller.health.recommendation,
                                                               allowedNames: allowedNames) ?? ""
        assistantPushed = true
    }

    // MARK: - Idle

    private var recordButtons: some View {
        CKCard {
            CKBigButton(title: "Record ambient", subtitle: "10 s", systemImage: "mic.fill",
                        hint: "Records ten seconds of sound from the built-in microphone") {
                bench.start(chirp: false)
            }
            CKBigButton(title: "Capture chirp", subtitle: "Plays sound", systemImage: "speaker.wave.2",
                        role: .secondary,
                        hint: "Plays a short high-pitched probe at low volume through the built-in speaker and records the echo") {
                bench.start(chirp: true)
            }
            if let problem { ORNotice(systemImage: "exclamationmark.circle", text: problem) }
        }
    }

    /// `bench.status` only when something went wrong; routine progress words stay off the page.
    private var problem: String? { AudioBenchPolicy.problemText(status: bench.status) }

    private func resultCard(_ result: ORAudioResult) -> some View {
        CKCard {
            ListenResultBody(result: result, assistantBlocked: controller.isRecording,
                             laptopNote: bench.laptopNote) {
                openAssistant()
            }
        }
        .accessibilityLabel("Result")
    }

    private var shareRow: some View {
        ShareLink(items: bench.files) {
            ListenActionLabel(title: "Share audio", systemImage: "square.and.arrow.up")
        }
        .buttonStyle(CKBigButtonStyle(role: .secondary))
    }

    /// Problem state: the save failed. One line, the error if there is one, then the two ways out.
    private var unsavedCard: some View {
        CKCard {
            // SIMULATED leads the card, the one position used everywhere.
            unsavedTag
            unsavedLine
            if let error = saveError {
                Text(error)
                    .font(CKFont.qualifier).foregroundStyle(CKColor.textSecondary)
                    .fixedSize(horizontal: false, vertical: true)
            }
            CKBigButton(title: "Retry save", systemImage: "arrow.clockwise", role: .secondary,
                        hint: "Tries again to save the captured audio") { bench.save() }
                .accessibilityIdentifier("retrySave")
            CKBigButton(title: "Discard recording", systemImage: "trash", role: .secondary,
                        hint: "Asks before throwing away the unsaved audio") { confirmDiscard = true }
                .accessibilityIdentifier("discardRecording")
        }
        .accessibilityLabel("Audio not saved")
        // An alert, not a confirmation dialog: on iOS 27 the dialog became a popover with no Cancel
        // and a duplicated destructive button. The alert is an explicit choice with exactly one
        // element per identifier; the title text is a test contract.
        .alert("Discard unsaved audio samples?", isPresented: $confirmDiscard) {
            Button("Cancel", role: .cancel) {}
            Button("Discard unsaved samples", role: .destructive) { bench.discardPending() }
                .accessibilityIdentifier("confirmDiscardRecording")
        }
    }

    private var unsavedLine: some View {
        Text("Audio not saved.")
            .font(CKFont.instruction).foregroundStyle(CKColor.textPrimary)
            .fixedSize(horizontal: false, vertical: true)
    }

    @ViewBuilder private var unsavedTag: some View {
        if bench.simulatedUnsaved { ORSimTag() }
    }

    /// The error after "Retry save: " in `bench.status`; none for the simulated fixture, whose tag says it.
    private var saveError: String? {
        guard !bench.simulatedUnsaved, let range = bench.status.range(of: "Retry save: ") else { return nil }
        let error = String(bench.status[range.upperBound...])
        return error.isEmpty ? nil : error
    }

    // MARK: - Recording and analyzing

    private var recordingCard: some View {
        let total = bench.chirpMode ? 2 : 10
        return CKCard {
            TimelineView(.periodic(from: .now, by: 0.5)) { context in
                let elapsed = bench.startedAt.map { min(total, max(0, Int(context.date.timeIntervalSince($0)))) } ?? 0
                ORHeroReadout(caption: bench.chirpMode ? "Chirping" : "Listening", value: "\(elapsed)",
                              unit: "/\(total) s",
                              spokenLabel: bench.chirpMode ? "Recording chirp" : "Recording ambient",
                              spokenValue: "\(elapsed) of \(total) seconds")
            }
        }
    }

    private var analyzingCard: some View {
        CKCard {
            HStack(spacing: CKSpacing.md) {
                Text("Analyzing")
                    .font(CKFont.instruction).foregroundStyle(CKColor.textPrimary)
                    .accessibilityLabel("Analyzing on this phone")
                    .accessibilityAddTraits(.updatesFrequently)
                ProgressView().tint(CKColor.textPrimary).accessibilityHidden(true)
                Spacer(minLength: 0)
            }
        }
    }
}

/// Label that matches `CKBigButton`'s row look, for a `ShareLink` styled with `CKBigButtonStyle`.
struct ListenActionLabel: View {
    let title: String
    let systemImage: String

    var body: some View {
        HStack(spacing: CKSpacing.md) {
            Image(systemName: systemImage).font(.title2.weight(.bold)).accessibilityHidden(true)
            Text(title).font(CKFont.button).multilineTextAlignment(.leading)
                .fixedSize(horizontal: false, vertical: true)
            Spacer(minLength: 0)
        }
        .padding(.horizontal, CKSpacing.lg)
        .padding(.vertical, CKSpacing.md)
        .frame(maxWidth: .infinity, minHeight: CKMetrics.bigButton)
        .contentShape(RoundedRectangle(cornerRadius: CKRadius.button))
    }
}
