//
//  ORLaneGrid.swift
//  OpenRover
//
//  New for OpenRover (spec section 3.2, ORLaneGrid). Three `ORLaneTile`s (left, center, right)
//  in one row. The caller's card holds the readiness pill, SIMULATED tag and honesty line.
//  Adapted from OpenCane's `LaneGridView` (aritroBh/OpenCane, commit fe86e10,
//  ios/CaneKit/UI/LaneGridView.swift, author Aritro Bhattacharjee; that repository predates this
//  hackathon). Changed: one row of three lanes, not a head and torso grid; at accessibility text
//  sizes the tiles become full-width rows in left, center, right order (each names its lane, so
//  the order survives).
//

import RoverLogic
import SwiftUI

/// The three lanes as one row, drawn inside the Sense card (no card of its own since the minimal
/// pass: the tiles name their lanes, so an "Obstacles" title restated them). VoiceOver: an
/// "Obstacle lanes" container with one element per tile.
struct ORLaneGrid: View {
    /// Left, center, right, in that order.
    let lanes: [ORLaneValue]

    @Environment(\.dynamicTypeSize) private var typeSize

    var body: some View {
        Group {
            if typeSize.isAccessibilitySize {
                VStack(spacing: CKSpacing.sm) {
                    ForEach(lanes) { ORLaneTile(value: $0, stacked: true) }
                }
            } else {
                HStack(spacing: CKSpacing.sm) {
                    ForEach(lanes) { ORLaneTile(value: $0) }
                }
                .fixedSize(horizontal: false, vertical: true)
            }
        }
        .accessibilityElement(children: .contain)
        .accessibilityLabel("Obstacle lanes")
    }
}

#Preview("Lane grid") {
    let lanes = [ORLaneValue(lane: "Left", distance: "2.4 m", level: .far),
                 ORLaneValue(lane: "Center", distance: "1.1 m", level: .near),
                 ORLaneValue(lane: "Right", distance: "--", level: .noData)]
    return VStack(spacing: CKSpacing.xl) {
        CKCard { ORLaneGrid(lanes: lanes) }
        CKCard { ORLaneGrid(lanes: lanes) }
            .environment(\.dynamicTypeSize, .accessibility3)
    }
    .padding(CKSpacing.gutter)
    .background(CKColor.background)
}
