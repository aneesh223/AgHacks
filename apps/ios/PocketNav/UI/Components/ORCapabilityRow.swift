//
//  ORCapabilityRow.swift
//  OpenRover
//
//  New for OpenRover (spec section 3.2, ORCapabilityRow). One hardware capability with a YES or
//  NO pill. NO is neutral, never danger: missing hardware is not a fault.
//

import SwiftUI

/// Badge / capability name / YES or NO. VoiceOver: "LiDAR depth: yes".
struct ORCapabilityRow: View {
    let name: String
    let systemImage: String
    let available: Bool

    @Environment(\.dynamicTypeSize) private var typeSize

    var body: some View {
        HStack(spacing: CKSpacing.md) {
            CKIconBadge(systemImage: systemImage)
            if typeSize.isAccessibilitySize {
                // The pill moves under the name so the name never hyphenates ("Hap-tics").
                VStack(alignment: .leading, spacing: CKSpacing.xs) {
                    nameText
                    pill
                }
                .frame(maxWidth: .infinity, alignment: .leading)
            } else {
                nameText
                Spacer(minLength: CKSpacing.sm)
                pill
            }
        }
        .frame(minHeight: 44)
        .accessibilityElement(children: .ignore)
        .accessibilityLabel("\(name): \(available ? "yes" : "no")")
    }

    private var nameText: some View {
        Text(name)
            .font(CKFont.body)
            .foregroundStyle(CKColor.textPrimary)
            .fixedSize(horizontal: false, vertical: true)
    }

    private var pill: some View {
        CKStatusPill(text: available ? "Yes" : "No", tone: available ? .trusted : .neutral)
    }
}

#Preview("Capability rows") {
    CKCard(title: "This phone", systemImage: "iphone") {
        ORCapabilityRow(name: "LiDAR depth", systemImage: "sensor.fill", available: true)
        CKRowDivider()
        ORCapabilityRow(name: "UWB", systemImage: "wave.3.right", available: false)
    }
    .padding(CKSpacing.gutter)
    .background(CKColor.background)
}
