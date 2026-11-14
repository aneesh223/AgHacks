//
//  ORSourceTile.swift
//  OpenRover
//
//  New for OpenRover (spec section 3.2, ORSourceTile). GPS, VIO and LiDAR health drawn in the
//  OpenCane lane-tile grammar: name over state word on the health fill. Minimal pass: the raw
//  number (GPS accuracy, VIO score, confident depth) is spoken, not drawn; Tools > Diagnostics
//  shows it. DEGRADED reads WEAK and QUARANTINED reads UNUSED, the plain meaning. Adapted from
//  OpenCane's `LaneTile` (aritroBh/OpenCane, commit fe86e10, ios/CaneKit/UI/LaneGridView.swift,
//  author Aritro Bhattacharjee; that repository predates this hackathon).
//

import SwiftUI

/// Health of one source as drawn. `noData` is the source that has not reported yet.
enum ORSourceState: Equatable {
    case ok, degraded, quarantined, noData

    /// OK, WEAK, UNUSED, NO DATA.
    var word: String {
        switch self {
        case .ok: "OK"
        case .degraded: "WEAK"
        case .quarantined: "UNUSED"
        case .noData: "NO DATA"
        }
    }

    var fill: Color {
        switch self {
        case .ok: CKColor.healthOK
        case .degraded: CKColor.healthDegraded
        case .quarantined: CKColor.healthQuarantined
        case .noData: CKColor.laneNoData
        }
    }

    /// `ink` on every coloured fill; `textSecondary` on the no-data fill.
    var foreground: Color { self == .noData ? CKColor.textSecondary : CKColor.ink }
}

/// One source as plain values.
struct ORSource: Identifiable, Equatable {
    /// "GPS", "VIO", "LiDAR".
    let name: String
    /// "±3.2 m", "0.95", "41%", or "--". Spoken detail only; not drawn.
    let value: String
    let state: ORSourceState
    /// True when a rehearsal fault forces this source dead.
    var simulated: Bool = false
    /// The number in words for VoiceOver ("plus or minus 3.2 meters").
    var spokenValue: String? = nil

    var id: String { name }

    /// "GPS ok, plus or minus 3.2 meters, simulated".
    var spoken: String {
        var s = "\(name) \(state.word.lowercased())"
        if state != .noData, let spokenValue { s += ", \(spokenValue)" }
        if simulated { s += ", simulated" }
        return s
    }
}

/// One tile. Hidden from VoiceOver: `ORSourceRow` reads the row as one sentence.
struct ORSourceTile: View {
    let source: ORSource
    /// Full-width row form used at accessibility text sizes.
    var stacked: Bool = false

    var body: some View {
        Group {
            if stacked { rowForm } else { tileForm }
        }
        .foregroundStyle(source.state.foreground)
        .background(source.state.fill, in: RoundedRectangle(cornerRadius: CKRadius.tile, style: .continuous))
        .accessibilityHidden(true)
    }

    private var nameText: some View {
        Text(source.name)
            .font(.caption.weight(.semibold))
            .foregroundStyle(source.state == .noData ? CKColor.textSecondary : CKColor.ink.opacity(0.85)) // 0.7 measured 4.0:1 on the red fill; 0.85 is 5.35:1
            .lineLimit(1)
            .minimumScaleFactor(0.8)
    }

    private var wordText: some View {
        Text(source.state.word)
            .font(.system(.headline, design: .rounded).weight(.bold))
            .lineLimit(1)
            .minimumScaleFactor(0.7)
    }

    private var tileForm: some View {
        VStack(spacing: 2) {
            nameText
            wordText
            if source.simulated { ORSimTag(onFill: source.state != .noData).padding(.top, 2) }
        }
        .padding(.horizontal, CKSpacing.sm)
        .padding(.vertical, CKSpacing.md)
        .frame(maxWidth: .infinity, maxHeight: .infinity)
    }

    private var rowForm: some View {
        HStack(alignment: .center, spacing: CKSpacing.md) {
            VStack(alignment: .leading, spacing: CKSpacing.xs) {
                Text(source.name).font(CKFont.label)
                if source.simulated { ORSimTag(onFill: source.state != .noData) }
            }
            Spacer(minLength: CKSpacing.sm)
            wordText
        }
        .padding(.horizontal, CKSpacing.lg)
        .padding(.vertical, CKSpacing.md)
        .frame(maxWidth: .infinity)
    }
}

/// The three source tiles: three across, stacked into full-width rows at accessibility sizes
/// (sources have no spatial order, so restacking loses nothing). One VoiceOver element.
struct ORSourceRow: View {
    let sources: [ORSource]

    @Environment(\.dynamicTypeSize) private var typeSize

    var body: some View {
        Group {
            if typeSize.isAccessibilitySize {
                VStack(spacing: CKSpacing.sm) {
                    ForEach(sources) { ORSourceTile(source: $0, stacked: true) }
                }
            } else {
                HStack(spacing: CKSpacing.sm) {
                    ForEach(sources) { ORSourceTile(source: $0) }
                }
                .fixedSize(horizontal: false, vertical: true)
            }
        }
        .accessibilityElement(children: .ignore)
        .accessibilityLabel("Sources")
        .accessibilityValue(sources.map(\.spoken).joined(separator: ". ") + ".")
        .accessibilityAddTraits(.updatesFrequently)
    }
}

#Preview("Source tiles") {
    let sources = [
        ORSource(name: "GPS", value: "±3.2 m", state: .ok, spokenValue: "plus or minus 3.2 meters"),
        ORSource(name: "VIO", value: "0.00", state: .quarantined, simulated: true, spokenValue: "score 0.00"),
        ORSource(name: "LiDAR", value: "41%", state: .degraded, spokenValue: "41 percent confident depth"),
    ]
    return VStack(spacing: CKSpacing.xl) {
        ORSourceRow(sources: sources)
        ORSourceRow(sources: [ORSource(name: "GPS", value: "--", state: .noData),
                              ORSource(name: "VIO", value: "--", state: .noData),
                              ORSource(name: "LiDAR", value: "--", state: .noData)])
        ORSourceRow(sources: sources).environment(\.dynamicTypeSize, .accessibility3)
    }
    .padding(CKSpacing.gutter)
    .background(CKColor.background)
}
