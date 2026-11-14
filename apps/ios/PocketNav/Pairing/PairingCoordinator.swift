//
//  PairingCoordinator.swift
//  OpenRover
//
//  New for OpenRover. Takes a laptop pairing link from the system Camera app (`onOpenURL`) or the
//  in-app scanner and holds it until the operator confirms. A link can redirect the sensor stream
//  to another machine, so nothing is applied without "Use this laptop", and never while recording.
//

import Foundation
import RoverLogic

final class PairingCoordinator: ObservableObject {
    /// What the root sheet shows; nil when nothing is pending.
    enum Prompt: Identifiable {
        case confirm(PairingLink)
        case invalid

        var id: String {
            switch self {
            case .confirm(let link): "confirm \(link.host) \(link.port)"
            case .invalid: "invalid"
            }
        }
    }

    @Published var prompt: Prompt?

    /// Parses `url` and holds the result for confirmation. Applies nothing.
    func receive(_ url: URL) {
        prompt = PairingLink.parse(url).map(Prompt.confirm) ?? .invalid
    }

    /// Sets the laptop address and port, unless capture is running.
    func confirm(_ link: PairingLink, on controller: DemoController) {
        guard !controller.isRecording else { return }
        controller.serverHost = link.host
        controller.serverPort = String(link.port)
        prompt = nil
    }

    func cancel() {
        prompt = nil
    }
}
