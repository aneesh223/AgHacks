// New for OpenRover: the Listen result states, confident ranking and the designed "No call".
import RoverLogic
import SwiftUI

struct ListenResultBody: View {
    let result: ORAudioResult
    /// True while the cart capture is recording; the assistant stays disabled then.
    let assistantBlocked: Bool
    /// Whether this one result reached the laptop ("Sending to laptop", "Sent to laptop",
    /// "Not sent: laptop not connected"); nil draws no line.
    var laptopNote: String? = nil
    let explain: () -> Void

    var body: some View {
        VStack(alignment: .leading, spacing: CKSpacing.md) {
            if result.isConfident { confident } else { noCall }
            if let laptopNote {
                // Directly under the result: during a capture this is the line the operator waits
                // for, and under the button it sat behind the capture bar.
                Text(laptopNote)
                    .font(CKFont.qualifier).foregroundStyle(CKColor.textSecondary)
                    .accessibilityIdentifier("listenLaptopNote")
            }
            CKBigButton(title: "Explain with assistant", systemImage: "text.bubble",
                        role: result.isConfident ? .primary : .secondary,
                        hint: "Opens the local assistant with this observation", action: explain)
                .accessibilityIdentifier("explainWithAssistant")
                .disabled(assistantBlocked)
            if assistantBlocked {
                // It says when, it gives no order: stopping before "Sent to laptop" loses the result.
                Text(AssistantWords.availableAfterCapture)
                    .font(CKFont.qualifier).foregroundStyle(CKColor.textSecondary)
            }
        }
    }

    /// The one honesty mark kept on a classifier result: the ranking is experimental, not a
    /// pest diagnosis. The rest of the caveat lives in Tools > About.
    private var confident: some View {
        VStack(alignment: .leading, spacing: CKSpacing.md) {
            ORFlowLayout {
                if result.simulated { ORSimTag() }
#if targetEnvironment(simulator)
                if result.fileSource != nil { PestSoundFileTag() }
#endif
                CKStatusPill(text: "Experimental", tone: .neutral,
                             spoken: "Experimental. Calibrated on public recordings, not field validated, not a pest diagnosis")
            }
            ForEach(Array(result.displayedClasses.enumerated()), id: \.offset) { index, item in
                if index > 0 { CKRowDivider() }
                ORClassRow(rank: index + 1, name: item.displayName, score: item.probability, prominent: index == 0)
            }
        }
    }

    private var noCall: some View {
        VStack(alignment: .leading, spacing: CKSpacing.sm) {
            // SIMULATED leads the card, as on the confident result and on Sense.
            simTag
            noCallLine
            Text(result.reasonWords)
                .font(CKFont.body).foregroundStyle(CKColor.textPrimary)
                .fixedSize(horizontal: false, vertical: true)
                .accessibilityValue(result.reason ?? "")
        }
    }

    private var noCallLine: some View {
        Text("No call")
            .font(CKFont.tile).foregroundStyle(CKColor.textPrimary)
            .accessibilityValue(spokenNoCall)
    }

    @ViewBuilder private var simTag: some View {
        if result.simulated { ORSimTag().padding(.bottom, CKSpacing.xs) }
#if targetEnvironment(simulator)
        if result.fileSource != nil { PestSoundFileTag().padding(.bottom, CKSpacing.xs) }
#endif
    }

    /// The cut raw score stays available to VoiceOver, still marked as not a call.
    private var spokenNoCall: String {
        guard let raw = result.rawInsectScore else { return "" }
        return "Raw insect score \(String(format: "%.2f", raw)), not a call"
    }
}
