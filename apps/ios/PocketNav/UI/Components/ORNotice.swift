//
//  ORNotice.swift
//  OpenRover
//
//  New for OpenRover (spec section 3.2, ORNotice). One plain sentence in a card: the no-LiDAR
//  explanation and empty states. No tint, no coloured side stripe.
//

import SwiftUI

/// Icon badge plus a `body` sentence in `textPrimary`. One VoiceOver element (the sentence).
struct ORNotice: View {
    var systemImage: String = "info.circle"
    let text: String

    var body: some View {
        HStack(alignment: .top, spacing: CKSpacing.md) {
            CKIconBadge(systemImage: systemImage)
            Text(text)
                .font(CKFont.body)
                .foregroundStyle(CKColor.textPrimary)
                .fixedSize(horizontal: false, vertical: true)
                .frame(maxWidth: .infinity, alignment: .leading)
                .padding(.top, 4)
        }
        .accessibilityElement(children: .combine)
    }
}

#Preview("Notice") {
    CKCard(title: "Last result") {
        ORNotice(text: "No capture yet.")
    }
    .padding(CKSpacing.gutter)
    .background(CKColor.background)
}
