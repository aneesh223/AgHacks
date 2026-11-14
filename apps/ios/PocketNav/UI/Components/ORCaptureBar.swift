//
//  ORCaptureBar.swift
//  OpenRover
//
//  New for OpenRover (spec section 3.2, ORCaptureBar). The persistent capture control: Start
//  capture on Run when idle, Stop capture on every tab while recording, in one fixed slot above
//  the tab bar. Presentational only: the shell passes values and the two actions.
//
//  Test contract: exactly one `startCapture` or `stopCapture` identifier is on screen, and it
//  lives here. Button titles "Start capture" and "Stop capture" are UI test keys.
//

import SwiftUI

/// The capture strip pinned above `CKTabBar` with `.safeAreaInset(edge: .bottom)`.
struct ORCaptureBar: View {
    /// Recording draws the RECORDING label and Stop capture; idle draws Start capture.
    let isRecording: Bool
    /// Start of the run; nil omits the elapsed time and shows the record count only.
    var startedAt: Date? = nil
    /// Records written so far in this run.
    var records: Int = 0
    /// The controller's message when the last start failed; drawn above Start capture.
    var startFailure: String? = nil
    /// Start capture tapped.
    let onStart: () -> Void
    /// Stop capture tapped.
    let onStop: () -> Void

    @Environment(\.dynamicTypeSize) private var typeSize
    @Environment(\.colorSchemeContrast) private var contrast

    var body: some View {
        Group {
            if isRecording { recording } else { idle }
        }
        .padding(.horizontal, CKSpacing.gutter)
        .padding(.vertical, CKSpacing.md)
        .frame(maxWidth: .infinity)
        .background(CKColor.surface)
        .overlay(alignment: .top) {
            Rectangle()
                .fill(CKColor.border)
                .frame(height: CKMetrics.border(for: contrast))
                .accessibilityHidden(true)
        }
        // Chrome caps its text at the first accessibility size: at AX5 the stacked bar took more
        // than half the screen and left no room for the page it controls.
        .dynamicTypeSize(...DynamicTypeSize.accessibility1)
        .accessibilityElement(children: .contain)
        .accessibilityLabel("Capture")
    }

    // MARK: Idle

    private var idle: some View {
        VStack(alignment: .leading, spacing: CKSpacing.sm) {
            if let startFailure {
                HStack(alignment: .firstTextBaseline, spacing: CKSpacing.sm) {
                    Image(systemName: "exclamationmark.triangle")
                        .accessibilityHidden(true)
                    Text(startFailure)
                        .fixedSize(horizontal: false, vertical: true)
                }
                .font(CKFont.secondary)
                .foregroundStyle(CKColor.textPrimary)
                .accessibilityElement(children: .combine)
            }
            CKBigButton(title: "Start capture", systemImage: "record.circle", role: .primary,
                        hint: "Starts a capture and opens a new log", action: onStart)
                .accessibilityIdentifier("startCapture")
        }
    }

    // MARK: Recording

    private var stopButton: some View {
        CKBigButton(title: "Stop capture", systemImage: "stop.fill", role: .destructive,
                    hint: "Ends the capture and closes the log", action: onStop)
            .accessibilityIdentifier("stopCapture")
    }

    @ViewBuilder private var recording: some View {
        if typeSize.isAccessibilitySize {
            VStack(alignment: .leading, spacing: CKSpacing.md) {
                recLabel
                stopButton
            }
        } else {
            ORSplitRow(trailingFraction: 0.55, spacing: CKSpacing.md) {
                recLabel
                stopButton
            }
        }
    }

    /// RECORDING pill over the elapsed time (`ORRecLabel` in the spec). The record count is spoken,
    /// not drawn (minimal pass: Tools > Log shows it).
    private var recLabel: some View {
        VStack(alignment: .leading, spacing: CKSpacing.xs) {
            // No symbol: in the 45 percent column it pushed the word to its 0.8 scale floor, which
            // the accessibility audit reported as clipped text. The red fill and word carry it.
            CKStatusPill(text: "Recording", tone: .danger)
            if let startedAt {
                TimelineView(.periodic(from: startedAt, by: 1)) { context in
                    counts(elapsed: max(0, Int(context.date.timeIntervalSince(startedAt))))
                }
            } else {
                counts(elapsed: nil)
            }
        }
        .frame(maxWidth: .infinity, alignment: .leading)
    }

    private func counts(elapsed: Int?) -> some View {
        Text(elapsed.map(Self.clock) ?? "\(records) records")
            .font(CKFont.stat)
            .monospacedDigit()
            .foregroundStyle(CKColor.textPrimary)
            .accessibilityElement(children: .ignore)
        .accessibilityLabel(Self.spoken(elapsed: elapsed, records: records))
        .accessibilityAddTraits(.updatesFrequently)
    }


    /// `mm:ss`, or `h:mm:ss` past an hour.
    static func clock(_ seconds: Int) -> String {
        let h = seconds / 3600, m = (seconds % 3600) / 60, s = seconds % 60
        return h > 0 ? String(format: "%d:%02d:%02d", h, m, s) : String(format: "%02d:%02d", m, s)
    }

    /// "Recording, 2 minutes 14 seconds, 1204 records".
    static func spoken(elapsed: Int?, records: Int) -> String {
        var parts = ["Recording"]
        if let elapsed {
            let m = elapsed / 60, s = elapsed % 60
            parts.append(m > 0 ? "\(m) minutes \(s) seconds" : "\(s) seconds")
        }
        parts.append("\(records) records")
        return parts.joined(separator: ", ")
    }
}

/// Two children side by side: the trailing one takes `trailingFraction` of the width, the leading
/// one the rest. Both take the taller child's height.
struct ORSplitRow: Layout {
    var trailingFraction: CGFloat
    var spacing: CGFloat

    private func widths(_ total: CGFloat) -> (CGFloat, CGFloat) {
        let trailing = (total * trailingFraction).rounded()
        return (max(0, total - trailing - spacing), trailing)
    }

    func sizeThatFits(proposal: ProposedViewSize, subviews: Subviews, cache: inout ()) -> CGSize {
        guard subviews.count == 2 else { return .zero }
        let total = proposal.width ?? 360
        let (l, t) = widths(total)
        let h = max(subviews[0].sizeThatFits(.init(width: l, height: nil)).height,
                    subviews[1].sizeThatFits(.init(width: t, height: nil)).height)
        return CGSize(width: total, height: h)
    }

    func placeSubviews(in bounds: CGRect, proposal: ProposedViewSize, subviews: Subviews, cache: inout ()) {
        guard subviews.count == 2 else { return }
        let (l, t) = widths(bounds.width)
        subviews[0].place(at: CGPoint(x: bounds.minX, y: bounds.midY), anchor: .leading,
                          proposal: .init(width: l, height: nil))
        subviews[1].place(at: CGPoint(x: bounds.maxX, y: bounds.midY), anchor: .trailing,
                          proposal: .init(width: t, height: bounds.height))
    }
}

#Preview("Capture bar") {
    VStack(spacing: 0) {
        Spacer()
        ORCaptureBar(isRecording: false, startFailure: "Could not create the log file in Documents.",
                     onStart: {}, onStop: {})
        ORCaptureBar(isRecording: false, onStart: {}, onStop: {})
        ORCaptureBar(isRecording: true, startedAt: Date().addingTimeInterval(-134), records: 1204,
                     onStart: {}, onStop: {})
    }
    .background(CKColor.background)
}
