//
//  ORSimTag.swift
//  OpenRover
//
//  New for OpenRover (spec section 3.2, ORSimTag). The SIMULATED mark: the only outlined pill in
//  the system, used only for simulated data (rehearsal faults, simulator lanes, simulator audio
//  fixtures), so simulated never looks like a live state.
//

import SwiftUI

/// "SIMULATED" with the theatre-masks symbol in an outlined capsule. VoiceOver: "Simulated".
struct ORSimTag: View {
    /// True when drawn on a coloured fill (a source tile): the outline and text use `ink` and the
    /// tag shrinks to caption size so it fits a third-width tile.
    var onFill: Bool = false

    @Environment(\.colorSchemeContrast) private var contrast

    var body: some View {
        if onFill {
            HStack(spacing: 2) {
                Image(systemName: "theatermasks").font(.caption2.weight(.bold))
                Text("SIMULATED")
                    .font(.caption2.weight(.bold))
                    .kerning(0.5)
                    .lineLimit(1)
                    .minimumScaleFactor(0.6)
            }
            .foregroundStyle(CKColor.ink)
            .padding(.horizontal, CKSpacing.sm)
            .padding(.vertical, 2)
            .overlay(Capsule().strokeBorder(CKColor.ink, lineWidth: CKMetrics.outline(for: contrast)))
            .accessibilityElement(children: .ignore)
            .accessibilityLabel("Simulated")
        } else {
            CKStatusPill(text: "Simulated", tone: .outline, systemImage: "theatermasks", spoken: "Simulated")
        }
    }
}

#Preview("Simulated tag") {
    VStack(spacing: CKSpacing.lg) {
        ORSimTag()
        ORSimTag(onFill: true)
            .padding(CKSpacing.md)
            .background(CKColor.laneUrgent)
    }
    .padding(CKSpacing.gutter)
    .background(CKColor.background)
}
