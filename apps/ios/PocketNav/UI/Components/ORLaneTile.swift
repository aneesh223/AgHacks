//
//  ORLaneTile.swift
//  OpenRover
//
//  New for OpenRover (spec section 3.2, ORLaneTile). One obstacle lane: position word / distance /
//  level word on the lane-ladder fill. Adapted from OpenCane's `LaneTile` (aritroBh/OpenCane,
//  commit fe86e10, ios/CaneKit/UI/LaneGridView.swift, author Aritro Bhattacharjee; that repository
//  predates this hackathon). Changed: the level and the distance text come in as values
//  (RoverLogic `TileLevel` and `LaneReading.displayDistance`), so the view decides nothing; each
//  tile is its own VoiceOver element; a full-width row form for accessibility text sizes.
//  Never tappable, never animated.
//

import RoverLogic
import SwiftUI

extension TileLevel {
    /// Lane-ladder fill (spec section 2.4).
    var fill: Color {
        switch self {
        case .clear: CKColor.laneClear
        case .far: CKColor.laneFar
        case .near: CKColor.laneNear
        case .urgent: CKColor.laneUrgent
        case .noData: CKColor.laneNoData
        }
    }

    /// `ink` on every coloured fill; `textSecondary` on the no-data fill.
    var foreground: Color { self == .noData ? CKColor.textSecondary : CKColor.ink }
}

/// One lane as plain values.
struct ORLaneValue: Identifiable, Equatable {
    /// "Left", "Center", "Right".
    let lane: String
    /// `LaneReading.displayDistance`: "1.3 m", "<0.6 m" (held, too close to measure), "clear" or "--".
    let distance: String
    let level: TileLevel
    /// `LaneReading.spokenDistance`; nil derives it from `distance` (previews).
    var spokenDistance: String? = nil

    var id: String { lane }

    /// "far, 2.4 meters" / "stop, closer than 0.6 meters, too close to measure" / "clear" / "no data".
    var spokenValue: String {
        let word = level.word.lowercased()
        guard level != .noData, distance != "clear", distance != "--" else { return word }
        return "\(word), \(spokenDistance ?? distance.replacingOccurrences(of: " m", with: " meters"))"
    }
}

/// One tile. VoiceOver: one element, "Left lane", value "far, 2.4 meters".
struct ORLaneTile: View {
    let value: ORLaneValue
    /// Full-width row form used at accessibility text sizes.
    var stacked: Bool = false

    var body: some View {
        Group {
            if stacked { rowForm } else { tileForm }
        }
        .foregroundStyle(value.level.foreground)
        .background(value.level.fill, in: RoundedRectangle(cornerRadius: CKRadius.tile, style: .continuous))
        .accessibilityElement(children: .ignore)
        .accessibilityLabel("\(value.lane) lane")
        .accessibilityValue(value.spokenValue)
        .accessibilityAddTraits(.updatesFrequently)
    }

    private var laneText: some View {
        Text(value.lane)
            .font(CKFont.tileName)
            .foregroundStyle(value.level == .noData ? CKColor.textSecondary : CKColor.ink.opacity(0.85)) // 0.7 measured 4.0:1 on the red fill; 0.85 is 5.35:1
            .lineLimit(1)
            .minimumScaleFactor(0.8)
    }

    private var distanceText: some View {
        Text(value.distance)
            .font(CKFont.tile)
            .lineLimit(1)
            .minimumScaleFactor(0.5)
    }

    /// The level word. The three across tile draws it in `tileWord`, the size of the state word
    /// on Run's source tiles; the full-width row keeps the small word, which fits beside the lane
    /// name at the largest text sizes.
    private func wordText(_ font: Font) -> some View {
        Text(value.level.word)
            .font(font)
            .lineLimit(1)
            .minimumScaleFactor(0.7)
    }

    private var tileForm: some View {
        VStack(spacing: 2) {
            laneText
            distanceText
            wordText(CKFont.tileWord)
        }
        .padding(.horizontal, CKSpacing.xs)
        .padding(.vertical, CKSpacing.md)
        .frame(maxWidth: .infinity, maxHeight: .infinity)
    }

    private var rowForm: some View {
        HStack(alignment: .center, spacing: CKSpacing.md) {
            Text(value.lane)
                .font(CKFont.label)
                .lineLimit(1)
                .minimumScaleFactor(0.6)
                .layoutPriority(1)
            Spacer(minLength: CKSpacing.sm)
            VStack(alignment: .trailing, spacing: 2) {
                distanceText
                wordText(.caption2.weight(.bold))
            }
        }
        .padding(.horizontal, CKSpacing.lg)
        .padding(.vertical, CKSpacing.md)
        .frame(maxWidth: .infinity)
    }
}

#Preview("Lane tiles") {
    HStack(spacing: CKSpacing.sm) {
        ORLaneTile(value: ORLaneValue(lane: "Left", distance: "2.4 m", level: .far))
        ORLaneTile(value: ORLaneValue(lane: "Center", distance: "0.6 m", level: .urgent))
        ORLaneTile(value: ORLaneValue(lane: "Right", distance: "--", level: .noData))
    }
    .fixedSize(horizontal: false, vertical: true)
    .padding(CKSpacing.gutter)
    .background(CKColor.background)
}
