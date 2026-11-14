//
//  PairingPromptView.swift
//  OpenRover
//
//  New for OpenRover. The confirmation sheet for a laptop pairing link, presented from the app
//  root so it appears on any tab. Shows exactly the address and port that will be used.
//

import RoverLogic
import SwiftUI

struct PairingPromptView: View {
    @ObservedObject var pairing: PairingCoordinator
    @ObservedObject var controller: DemoController
    let prompt: PairingCoordinator.Prompt

    @Environment(\.dynamicTypeSize) private var typeSize

    var body: some View {
        page
            // Half height fits the prompt; at accessibility sizes it needs the full height.
            .presentationDetents(typeSize.isAccessibilitySize ? [.large] : [.medium, .large])
    }

    private var page: some View {
        ORPage {
            CKCard(title: title, systemImage: "qrcode") {
                switch prompt {
                case .confirm(let link):
                    // One line when it fits; otherwise the host, then "port N" on its own line,
                    // never a break inside "host, port".
                    ViewThatFits(in: .horizontal) {
                        Text(verbatim: "\(link.host), port \(link.port)").lineLimit(1)
                        VStack(alignment: .leading, spacing: CKSpacing.xs) {
                            Text(verbatim: link.host)
                            Text(verbatim: "port \(link.port)")
                        }
                        .fixedSize(horizontal: false, vertical: true)
                    }
                    .font(CKFont.instruction).foregroundStyle(CKColor.textPrimary)
                    .accessibilityElement(children: .ignore)
                    .accessibilityLabel("\(link.host), port \(link.port)")
                    Text("Use only your team's code.")
                        .font(CKFont.qualifier).foregroundStyle(CKColor.textSecondary)
                        .fixedSize(horizontal: false, vertical: true)
                    if controller.isRecording {
                        ORNotice(systemImage: "lock.fill", text: "Stop capture first.")
                            .accessibilityLabel("Stop capture to change the laptop.")
                    } else {
                        CKBigButton(title: "Use this laptop", systemImage: "laptopcomputer",
                                    hint: "Sets the laptop address and port") {
                            pairing.confirm(link, on: controller)
                        }
                        .accessibilityIdentifier("usePairedLaptop")
                    }
                    CKBigButton(title: "Cancel", systemImage: "xmark", role: .secondary,
                                hint: "Keeps the current laptop") { pairing.cancel() }
                case .invalid:
                    CKBigButton(title: "Close", systemImage: "xmark", role: .secondary,
                                hint: "Keeps the current laptop") { pairing.cancel() }
                }
            }
        }
    }

    private var title: String {
        if case .invalid = prompt { return "Not an OpenRover code" }
        return "Laptop code"
    }
}
