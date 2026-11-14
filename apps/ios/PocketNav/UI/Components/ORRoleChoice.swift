//
//  ORRoleChoice.swift
//  OpenRover
//
//  New for OpenRover (spec section 3.2, ORRoleChoice). Brain or Anchor as two tile buttons. The
//  operator always chooses: a hardware match only adds the subtitle "Suggested". Minimal pass:
//  no other subtitle (the hint says which phone is which), and the role symbol stays on the
//  selected tile; selection is the accent fill plus the selected trait.
//
//  Test contract: the button labels are exactly "Brain" and "Anchor".
//

import SwiftUI

/// Two `CKBigButton` tiles side by side (stacked at accessibility sizes), equal height.
struct ORRoleChoice: View {
    /// The current role.
    let selected: UWBRole
    /// The role the hardware suggests (LiDAR present: Brain; absent: Anchor). Never auto-applied.
    var suggested: UWBRole? = nil
    /// True while recording: both tiles dim to 40 percent and ignore taps.
    var locked: Bool = false
    /// Called with the tapped role; the owner writes it to the controller.
    let onSelect: (UWBRole) -> Void

    @Environment(\.dynamicTypeSize) private var typeSize

    var body: some View {
        Group {
            if typeSize.isAccessibilitySize {
                VStack(spacing: CKSpacing.lg) { tiles }
            } else {
                HStack(spacing: CKSpacing.lg) { tiles }
                    .fixedSize(horizontal: false, vertical: true)
            }
        }
        .disabled(locked)
    }

    @ViewBuilder private var tiles: some View {
        tile(.brain)
        tile(.anchor)
    }

    private func tile(_ role: UWBRole) -> some View {
        let isSelected = role == selected
        return CKBigButton(
            title: Self.title(role),
            // When one tile says "Suggested", the other reserves the same line (a no-break space)
            // so both icons and titles sit at the same height. VoiceOver reads the title only.
            subtitle: suggested == nil ? nil : (role == suggested ? "Suggested" : "\u{00A0}"),
            systemImage: Self.symbol(role),
            role: isSelected ? .primary : .secondary,
            layout: .tile,
            hint: locked ? "Locked during capture" : Self.hint(role),
            value: isSelected ? "selected" : nil
        ) {
            onSelect(role)
        }
        .accessibilityAddTraits(isSelected ? .isSelected : [])
        .accessibilityIdentifier(role == .brain ? "roleBrain" : "roleAnchor")
    }

    static func title(_ role: UWBRole) -> String { role == .brain ? "Brain" : "Anchor" }
    static func symbol(_ role: UWBRole) -> String { role == .brain ? "cart.fill" : "mappin.and.ellipse" }
    static func hint(_ role: UWBRole) -> String {
        role == .brain ? "Sets this phone as the cart phone" : "Sets this phone as the fixed phone"
    }
}

extension CKStatusPill {
    /// LOCKED, neutral, with a lock: beside a card title while recording (role, laptop fields).
    static var locked: CKStatusPill {
        CKStatusPill(text: "Locked", tone: .neutral, systemImage: "lock.fill")
    }

    /// The role as a locked pill, standing in for the role card while recording.
    static func lockedRole(_ role: UWBRole) -> CKStatusPill {
        CKStatusPill(text: ORRoleChoice.title(role), tone: .neutral, systemImage: "lock.fill",
                     spoken: "Role \(ORRoleChoice.title(role)), locked during capture")
    }
}

#Preview("Role choice") {
    @Previewable @State var role = UWBRole.brain
    VStack(spacing: CKSpacing.xl) {
        CKCard(title: "This phone", systemImage: "iphone") {
            ORRoleChoice(selected: role, suggested: .brain) { role = $0 }
        }
        CKCard(title: "This phone", systemImage: "iphone") {
            ORRoleChoice(selected: role, locked: true) { role = $0 }
        } accessory: {
            CKStatusPill.locked
        }
    }
    .padding(CKSpacing.gutter)
    .background(CKColor.background)
}
