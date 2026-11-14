//
//  ORStatRow.swift
//  OpenRover
//
//  New for OpenRover (spec section 3.2, ORStatRow). A label and its value on one row; the value
//  drops under the label at accessibility text sizes. Not tappable.
//

import SwiftUI

/// "Tracking ... normal". Separate rows with `CKRowDivider`. VoiceOver: "Tracking: normal".
struct ORStatRow: View {
    let label: String
    let value: String

    @Environment(\.dynamicTypeSize) private var typeSize

    var body: some View {
        Group {
            if typeSize.isAccessibilitySize {
                VStack(alignment: .leading, spacing: 2) {
                    labelText
                    valueText.multilineTextAlignment(.leading)
                }
                .frame(maxWidth: .infinity, alignment: .leading)
            } else {
                HStack(alignment: .firstTextBaseline, spacing: CKSpacing.md) {
                    labelText
                    Spacer(minLength: CKSpacing.sm)
                    valueText.multilineTextAlignment(.trailing)
                }
            }
        }
        .frame(minHeight: 44)
        .accessibilityElement(children: .ignore)
        .accessibilityLabel("\(label): \(value)")
    }

    private var labelText: some View {
        Text(label)
            .font(CKFont.body)
            .foregroundStyle(CKColor.textSecondary)
            .fixedSize(horizontal: false, vertical: true)
    }

    private var valueText: some View {
        Text(value)
            .font(CKFont.stat)
            .foregroundStyle(CKColor.textPrimary)
            .fixedSize(horizontal: false, vertical: true)
    }
}

#Preview("Stat rows") {
    CKCard(title: "This run") {
        ORStatRow(label: "Path length", value: "12.4 m")
        CKRowDivider()
        ORStatRow(label: "Tracking", value: "limited, low texture")
        CKRowDivider()
        ORStatRow(label: "Checkpoints", value: "None yet")
    }
    .padding(CKSpacing.gutter)
    .background(CKColor.background)
}
