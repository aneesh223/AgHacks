//
//  ORHeroReadout.swift
//  OpenRover
//
//  New for OpenRover (spec section 3.2, ORHeroReadout and ORGuidanceBadge). One big number with
//  its unit, an optional line under it, plus the optional GO / SLOW / STOP slab. Minimal pass:
//  the qualifier is optional and shown only when it tells the operator something (a problem
//  state); the engineering wording lives in the VoiceOver value and in Tools > About.
//

import SwiftUI

/// Source guidance from the uncertainty heuristic. Not treatment authorization.
enum ORGuidance: String, CaseIterable {
    case go, slow, stop

    /// Maps the controller's `recommendation` string; anything unknown reads as STOP.
    init(recommendation: String) {
        self = ORGuidance(rawValue: recommendation.lowercased()) ?? .stop
    }

    /// GO, SLOW, STOP.
    var word: String { rawValue.uppercased() }

    var fill: Color {
        switch self {
        case .go: CKColor.guideGo
        case .slow: CKColor.guideSlow
        case .stop: CKColor.guideStop
        }
    }
}

/// Name / number with unit / qualifier, and an optional `ORGuidanceBadge` beside it.
struct ORHeroReadout: View {
    /// The name of the number in full: "Position uncertainty", "Nearest obstacle", "Listening".
    let caption: String
    /// The formatted number, or "--" when there is no data.
    let value: String
    /// "m", "s"; nil draws none.
    var unit: String? = nil
    /// Optional line under the number, for problem states ("Waiting for sensors").
    var qualifier: String? = nil
    /// Optional trailing badge.
    var guidance: ORGuidance? = nil
    /// VoiceOver label; defaults to `caption`.
    var spokenLabel: String? = nil
    /// VoiceOver value; defaults to the number, unit and qualifier as written.
    var spokenValue: String? = nil

    @ScaledMetric(relativeTo: .largeTitle) private var heroSize: CGFloat = 64
    @Environment(\.dynamicTypeSize) private var typeSize

    var body: some View {
        if typeSize.isAccessibilitySize {
            // The badge leads at accessibility sizes: it is the decision, and below the stacked
            // number it fell under the capture bar until scrolled.
            VStack(alignment: .leading, spacing: CKSpacing.md) {
                if let guidance { ORGuidanceBadge(guidance: guidance) }
                readout
            }
        } else {
            HStack(alignment: .center, spacing: CKSpacing.lg) {
                readout
                if let guidance { ORGuidanceBadge(guidance: guidance) }
            }
        }
    }

    private var readout: some View {
        VStack(alignment: .leading, spacing: CKSpacing.xs) {
            Text(caption)
                .font(CKFont.heroCaption)
                .foregroundStyle(CKColor.textPrimary)
                .fixedSize(horizontal: false, vertical: true)
            HStack(alignment: .firstTextBaseline, spacing: CKSpacing.xs) {
                Text(value)
                    .font(CKFont.hero(min(heroSize, 80)))
                    .foregroundStyle(CKColor.textPrimary)
                    .lineLimit(1)
                    .minimumScaleFactor(0.5)
                    // Rounded heavy digits carry a side bearing of about 6 percent of the size;
                    // pull the number back so its stem sits on the caption's left edge.
                    .padding(.leading, -min(heroSize, 80) * 0.06)
                if let unit, value != "--" {
                    Text(unit)
                        .font(CKFont.heroUnit)
                        .foregroundStyle(CKColor.textSecondary)
                }
            }
            if let qualifier {
                Text(qualifier)
                    .font(CKFont.qualifier)
                    .foregroundStyle(CKColor.textSecondary)
                    .fixedSize(horizontal: false, vertical: true)
            }
        }
        .frame(maxWidth: .infinity, alignment: .leading)
        .accessibilityElement(children: .ignore)
        .accessibilityLabel(spokenLabel ?? caption)
        .accessibilityValue(spokenValue ?? [value, unit, qualifier].compactMap { $0 }.joined(separator: " "))
        .accessibilityAddTraits(.updatesFrequently)
    }

    /// Run sigma, one decimal: the second decimal carries no decision. Under 0.1 m it reads
    /// "<0.1", so a small value never shows as 0.0 (which would read as certainty).
    static func sigmaText(_ metres: Double) -> String {
        guard metres.isFinite else { return "--" }
        return metres < 0.05 ? "<0.1" : String(format: "%.1f", metres)
    }
}

/// GO / SLOW / STOP on a slab (radius `tile`, not a capsule). The word alone; VoiceOver says
/// "Source guidance".
struct ORGuidanceBadge: View {
    let guidance: ORGuidance

    var body: some View {
        Text(guidance.word)
            .font(CKFont.tile)
            .foregroundStyle(CKColor.ink)
            .lineLimit(1)
            .minimumScaleFactor(0.5)
            .padding(.horizontal, CKSpacing.lg)
            .frame(minWidth: CKMetrics.bigButton, minHeight: CKMetrics.bigButton)
        .background(guidance.fill, in: RoundedRectangle(cornerRadius: CKRadius.tile, style: .continuous))
        // A slab, not a paragraph: its text stops growing at the second accessibility size.
        .dynamicTypeSize(...DynamicTypeSize.accessibility2)
        .accessibilityElement(children: .ignore)
        .accessibilityLabel("Source guidance: \(guidance.rawValue)")
        .accessibilityAddTraits(.updatesFrequently)
    }
}

#Preview("Hero readout") {
    VStack(spacing: CKSpacing.xl) {
        CKCard {
            ORHeroReadout(caption: "Position uncertainty", value: ORHeroReadout.sigmaText(0.12), unit: "m",
                          guidance: .go,
                          spokenValue: "0.12 meters, one sigma, heuristic")
        }
        CKCard {
            ORHeroReadout(caption: "Nearest obstacle", value: "--", unit: "m", qualifier: "Waiting for sensors")
        }
        HStack { ForEach(ORGuidance.allCases, id: \.self) { ORGuidanceBadge(guidance: $0) } }
    }
    .padding(CKSpacing.gutter)
    .background(CKColor.background)
}
