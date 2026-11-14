//
//  ORLayout.swift
//  OpenRover
//
//  New for OpenRover. Page scaffolding shared by every tab: `ORPage` (the scroll view with the
//  spec's card spacing and gutter; adapted from OpenCane's `pageScroll` in
//  ios/CaneKit/UI/ContentView.swift, aritroBh/OpenCane commit fe86e10, author Aritro
//  Bhattacharjee; that repository predates this hackathon) and `ORFlowLayout` (pills that wrap).
//

import SwiftUI

/// The body of one tab: cards in a `VStack` with `xl` spacing and `gutter` padding on the
/// `background` ground. Pages return this; the shell owns the navigation stack and bars.
struct ORPage<Content: View>: View {
    @ViewBuilder let content: () -> Content

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: CKSpacing.xl) {
                content()
            }
            .padding(CKSpacing.gutter)
            .frame(maxWidth: .infinity, alignment: .leading)
        }
        .scrollDismissesKeyboard(.interactively)
        .background(CKColor.background)
    }
}

/// Lays children out left to right and wraps to a new line when the next one does not fit.
/// Used for pill rows, which must wrap at large text instead of truncating.
struct ORFlowLayout: Layout {
    var spacing: CGFloat = CKSpacing.sm
    var lineSpacing: CGFloat = CKSpacing.sm

    func sizeThatFits(proposal: ProposedViewSize, subviews: Subviews, cache: inout ()) -> CGSize {
        let rows = arrange(width: proposal.width ?? .infinity, subviews: subviews)
        let height = rows.map(\.height).reduce(0, +) + lineSpacing * CGFloat(max(0, rows.count - 1))
        let width = rows.map(\.width).max() ?? 0
        return CGSize(width: proposal.width ?? width, height: height)
    }

    func placeSubviews(in bounds: CGRect, proposal: ProposedViewSize, subviews: Subviews, cache: inout ()) {
        var y = bounds.minY
        for row in arrange(width: bounds.width, subviews: subviews) {
            var x = bounds.minX
            for (index, size) in zip(row.indices, row.sizes) {
                subviews[index].place(at: CGPoint(x: x, y: y + (row.height - size.height) / 2),
                                      proposal: ProposedViewSize(width: size.width, height: size.height))
                x += size.width + spacing
            }
            y += row.height + lineSpacing
        }
    }

    private struct Row {
        var indices: [Int] = []
        var sizes: [CGSize] = []
        var width: CGFloat = 0
        var height: CGFloat = 0
    }

    private func arrange(width: CGFloat, subviews: Subviews) -> [Row] {
        var rows: [Row] = []
        var row = Row()
        for index in subviews.indices {
            var size = subviews[index].sizeThatFits(.unspecified)
            size.width = min(size.width, width)
            let needed = row.indices.isEmpty ? size.width : row.width + spacing + size.width
            if needed > width, !row.indices.isEmpty {
                rows.append(row)
                row = Row()
            }
            row.width = row.indices.isEmpty ? size.width : row.width + spacing + size.width
            row.indices.append(index)
            row.sizes.append(size)
            row.height = max(row.height, size.height)
        }
        if !row.indices.isEmpty { rows.append(row) }
        return rows
    }
}

#Preview("Page and flow") {
    ORPage {
        ORFlowLayout {
            CKStatusPill(text: "LiDAR ready", tone: .trusted)
            CKStatusPill(text: "GPS ±3 m", tone: .trusted)
            CKStatusPill(text: "Local log", tone: .neutral)
            ORSimTag()
        }
        CKCard(title: "Laptop", systemImage: "laptopcomputer") {
            ORStatRow(label: "Address", value: "Not set")
        }
    }
}
