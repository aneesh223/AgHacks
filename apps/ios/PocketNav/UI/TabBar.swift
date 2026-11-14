//
//  TabBar.swift
//  OpenRover
//
//  Ported from OpenCane (aritroBh/OpenCane, commit fe86e10, ios/CaneKit/UI/TabBar.swift,
//  author Aritro Bhattacharjee; that repository predates this hackathon).
//  Changed for OpenRover: the four tabs are Run, Sense, Listen and Tools (symbols and hints from
//  docs/design/OPENROVER-DESIGN-SPEC.md section 4.1); the bar caps its Dynamic Type at xxxLarge
//  so captions never truncate, and each tab offers the Large Content Viewer.
//
//  The bar is a row of equal-width buttons with a sliding accent capsule behind the
//  selected symbol. Tab titles are VoiceOver labels and UI test keys.
//

import SwiftUI

/// The four pages of the phone app. Raw value is the left to right order.
enum RootTab: Int, CaseIterable, Identifiable, Hashable {
    /// Role, capture and position uncertainty.
    case run
    /// LiDAR obstacle lanes and haptic cues.
    case sense
    /// Audio capture and the on-device sound classifier.
    case listen
    /// Connection, assistant, logs and diagnostics.
    case tools

    var id: Int { rawValue }

    /// VoiceOver label and UI test key. Do not rename without the tests.
    var title: String {
        switch self {
        case .run: "Run"
        case .sense: "Sense"
        case .listen: "Listen"
        case .tools: "Tools"
        }
    }

    /// SF Symbol drawn in the tab. Hidden from VoiceOver (the word is `title`).
    var systemImage: String {
        switch self {
        case .run: "cart.fill"
        case .sense: "rectangle.split.3x1.fill"
        case .listen: "waveform"
        case .tools: "wrench.and.screwdriver.fill"
        }
    }

    /// VoiceOver hint: what this page is for, in one sentence.
    var hint: String {
        switch self {
        case .run: "Choose the role and record a capture"
        case .sense: "Obstacle lanes ahead of the cart"
        case .listen: "Record sound and see the classifier result"
        case .tools: "Laptop, log, assistant and diagnostics"
        }
    }
}

/// Bottom bar of symbol plus caption word, with a sliding accent capsule behind the selected symbol.
///
/// Implements docs/design.md section 4 (tab switch) and section 6 (four pages). The capsule uses `matchedGeometryEffect`
/// so it travels between icons on a short spring; Reduce Motion skips the travel and the icon scale.
struct CKTabBar: View {
    /// Pill travel animation. Same landing time as the page fade (`ContentView.pageFade`)
    /// so capsule and page arrive together; the old 0.32 s spring was still travelling after
    /// the page had landed, which read as lag.
    private static func pillTravel() -> Animation {
        .spring(duration: 0.16, bounce: 0.08)
    }
    /// Width of the selected capsule (chrome only; the 60 pt hit area is wider).
    private static let pillWidth: CGFloat = 56
    /// Height of the selected capsule. Deliberately under `CKMetrics.touchTarget`: this is the
    /// drawn pill, not the tappable area, so the bar (pill + caption) stays a standard height.
    private static let pillHeight: CGFloat = 32

    /// The currently visible page; written on tap.
    @Binding var selection: RootTab
    /// Shared namespace for the sliding capsule.
    @Namespace private var pillNS
    /// Instant swap when the user asked for less motion.
    @Environment(\.accessibilityReduceMotion) private var reduceMotion
    /// Increase Contrast thickens the bar's top hairline.
    @Environment(\.colorSchemeContrast) private var contrast

    /// One row of equal-width tab buttons on the card surface with a top hairline; one VoiceOver
    /// container "OpenRover tabs"; a `.selection` haptic on every change of `selection` (the only
    /// app-owned haptic besides the big-button press).
    ///
    /// UI audit 2026-09-13: the surface now runs down under the home indicator
    /// (`ignoresSafeArea(edges: .bottom)`), so there is no ivory strip below the bar on Face ID
    /// phones and the bar still sits clear of the indicator; on a Home-button phone (no bottom
    /// inset) the `xs` padding keeps it off the edge. Four equal columns fit every iPhone width.
    var body: some View {
        HStack(spacing: 0) {
            ForEach(RootTab.allCases) { tab in
                tabButton(tab)
            }
        }
        .padding(.horizontal, CKSpacing.sm)
        .padding(.top, CKSpacing.xs)
        .padding(.bottom, CKSpacing.xs)
        .background(CKColor.surface.ignoresSafeArea(edges: .bottom))
        .overlay(alignment: .top) {
            Rectangle()
                .fill(CKColor.border)
                .frame(height: CKMetrics.border(for: contrast))
                .accessibilityHidden(true)
        }
        // The bar caps its own text so all four captions fit on one line at every size; at
        // larger sizes a long press shows the Large Content Viewer, as system tab bars do.
        .dynamicTypeSize(...DynamicTypeSize.xxxLarge)
        .accessibilityElement(children: .contain)
        .accessibilityLabel("OpenRover tabs")
        .sensoryFeedback(.selection, trigger: selection)
    }

    /// One tab: symbol over its caption word (`title`, also the VoiceOver label).
    ///
    /// Layout: a fixed `pill` box holds the symbol and the selected capsule, so the bar keeps a
    /// compact standard height. A `Capsule` is a flexible shape , drawn as a sibling in a `ZStack`
    /// it accepts the whole proposed height and the bar grows to fill the screen, so it goes in
    /// `.background` of a fixed frame instead. The 60 pt hit area (design.md section 3) sits outside it.
    /// - Parameter tab: which page this control selects.
    private func tabButton(_ tab: RootTab) -> some View {
        let selected = selection == tab
        return Button {
            guard selection != tab else { return }
            if reduceMotion {
                selection = tab
            } else {
                withAnimation(Self.pillTravel()) { selection = tab }
            }
        } label: {
            // UI audit 2026-09-13: a short visible word under each symbol (the icon-only bar made
            // sighted helpers guess which grid icon was which). The word is `tab.title`, the same
            // string VoiceOver reads, so what is seen and what is heard never differ.
            VStack(spacing: 2) {
                Image(systemName: tab.systemImage)
                    .font(.system(size: 19, weight: .semibold))
                    .foregroundStyle(selected ? CKColor.onAccent : CKColor.textSecondary)
                    .scaleEffect(selected && !reduceMotion ? 1.06 : 1)
                    .frame(width: Self.pillWidth, height: Self.pillHeight)
                    .background {
                        if selected {
                            Capsule()
                                .fill(CKColor.accent)
                                .matchedGeometryEffect(id: "tab-pill", in: pillNS)
                        }
                    }
                Text(tab.title)
                    .font(.caption.weight(selected ? .bold : .semibold))
                    .foregroundStyle(selected ? CKColor.textPrimary : CKColor.textSecondary)
                    .lineLimit(1)
                    .minimumScaleFactor(0.8)
                    .accessibilityHidden(true)
            }
            .frame(maxWidth: .infinity, minHeight: CKMetrics.touchTarget)
            .contentShape(Rectangle())
        }
        .buttonStyle(.plain)
        .accessibilityShowsLargeContentViewer {
            Label(tab.title, systemImage: tab.systemImage)
        }
        // test contract: the label is exactly `tab.title`.
        .accessibilityLabel(tab.title)
        .accessibilityHint(tab.hint)
        .accessibilityAddTraits(selected ? [.isButton, .isSelected] : .isButton)
    }
}

#Preview("Tab bar") {
    @Previewable @State var tab = RootTab.run
    VStack {
        Spacer()
        CKTabBar(selection: $tab)
    }
    .background(CKColor.background)
}
