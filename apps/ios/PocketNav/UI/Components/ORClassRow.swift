//
//  ORClassRow.swift
//  OpenRover
//
//  New for OpenRover (spec section 3.2, ORClassRow and ORMeter). One ranked audio class: its name
//  over a meter. Minimal pass (docs/design/MINIMAL-PASS.md 3.6): the rank number and the raw score
//  are no longer printed, because order already says the rank and a printed raw score reads as a
//  probability. VoiceOver still reads both.
//

import RoverLogic
import SwiftUI

/// A horizontal bar, `meterFill` over `meterTrack`, width proportional to `fraction` (0...1).
struct ORMeter: View {
    let fraction: Double
    /// Draws the fill at 50 percent opacity (a raw score that is not a call).
    var muted: Bool = false

    var body: some View {
        let shape = RoundedRectangle(cornerRadius: CKMetrics.meterRadius, style: .continuous)
        GeometryReader { geo in
            ZStack(alignment: .leading) {
                shape.fill(CKColor.meterTrack)
                shape.fill(CKColor.meterFill)
                    .opacity(muted ? 0.5 : 1)
                    .frame(width: geo.size.width * CGFloat(min(1, max(0, fraction.isFinite ? fraction : 0))))
            }
        }
        .frame(height: CKMetrics.meter)
        .accessibilityHidden(true)
    }
}

/// Class name with the meter under it. The score is spoken, not drawn; rank is the order.
struct ORClassRow: View {
    let rank: Int
    let name: String
    /// The classifier's probability (calibrated on public recordings, not field validated): the
    /// meter width, spoken as a whole percent. For the old binary diagnostic (`note` set) it is a
    /// raw score, spoken "%.2f" with the note.
    let score: Double
    /// The top row of a confident result is set in `CKFont.tile`, the size of GO, SLOW, STOP on
    /// Run and of the lane distance on Sense: the result is the largest text on Listen.
    var prominent: Bool = false
    /// Muted meter and an extra note line (abstained raw score: "raw, not a call").
    var note: String? = nil
    var muted: Bool = false

    var body: some View {
        VStack(alignment: .leading, spacing: CKSpacing.sm) {
            Text(name)
                .font(prominent ? CKFont.tile : CKFont.body.weight(.semibold))
                .foregroundStyle(CKColor.textPrimary)
                .fixedSize(horizontal: false, vertical: true)
            ORMeter(fraction: score, muted: muted)
            if let note {
                Text(note)
                    .font(CKFont.qualifier)
                    .foregroundStyle(CKColor.textSecondary)
            }
        }
        .frame(maxWidth: .infinity, alignment: .leading)
        .padding(.vertical, CKSpacing.xs)
        .accessibilityElement(children: .ignore)
        .accessibilityLabel(spoken)
    }

    /// "Insect activity, 82 percent, not field validated"; the old binary score keeps its raw form.
    var spoken: String {
        if let note { return "\(name), raw score \(String(format: "%.2f", score)), \(note)" }
        // Same rule as the assistant's observation: anything short of certain is spoken as at most 99.
        let percent = CalibratedPercent.shown(min(1, max(0, score)))
        return "\(name), \(percent) percent, not field validated"
    }
}

#Preview("Class rows") {
    CKCard(title: "Result") {
        ORClassRow(rank: 1, name: "Insect activity", score: 0.82, prominent: true)
        ORClassRow(rank: 2, name: "Wind", score: 0.11)
        ORClassRow(rank: 3, name: "Machinery", score: 0.04)
        ORClassRow(rank: 1, name: "Insect activity", score: 0.31, note: "raw, not a call", muted: true)
    }
    .padding(CKSpacing.gutter)
    .background(CKColor.background)
}
