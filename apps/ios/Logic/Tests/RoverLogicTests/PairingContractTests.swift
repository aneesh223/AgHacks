// New for OpenRover: the phone half of the pairing contract check. The same SYNTHETIC fixture
// file is read by the laptop's Python test (apps/ios/test_pairing_qr.py), so the code the laptop
// prints and the link the phone accepts cannot drift apart.

import Foundation
import Testing
@testable import RoverLogic

private struct PairingFixtures: Decodable {
    struct Accept: Decodable { let host: String; let port: Int; let url: String }
    let accept: [Accept]
    let reject_hosts: [String]
    let reject_ports: [String]
}

private func loadPairingFixtures() throws -> PairingFixtures {
    // .../apps/ios/Logic/Tests/RoverLogicTests/<this file> -> .../apps/ios
    let ios = URL(fileURLWithPath: #filePath)
        .deletingLastPathComponent().deletingLastPathComponent()
        .deletingLastPathComponent().deletingLastPathComponent()
    let data = try Data(contentsOf: ios.appendingPathComponent("pairing-checks/contract-fixtures.json"))
    return try JSONDecoder().decode(PairingFixtures.self, from: data)
}

/// A link carrying exactly these query values, percent-encoded the way a scanner hands it over.
private func link(host: String, port: String) -> URL? {
    var parts = URLComponents()
    parts.scheme = "openrover"
    parts.host = "pair"
    parts.queryItems = [URLQueryItem(name: "host", value: host), URLQueryItem(name: "port", value: port)]
    return parts.url
}

@Suite("Pairing contract shared with the laptop")
struct PairingContractTests {

    @Test func everyLinkTheLaptopEmitsParsesToTheSameHostAndPort() throws {
        let fixtures = try loadPairingFixtures()
        #expect(!fixtures.accept.isEmpty)
        for entry in fixtures.accept {
            let url = try #require(URL(string: entry.url), "fixture url \(entry.url)")
            #expect(PairingLink.parse(url) == PairingLink(host: entry.host, port: entry.port),
                    "accept \(entry.url)")
        }
    }

    @Test func everyHostTheLaptopRefusesIsRefusedByThePhone() throws {
        let fixtures = try loadPairingFixtures()
        #expect(!fixtures.reject_hosts.isEmpty)
        for host in fixtures.reject_hosts {
            if let url = link(host: host, port: "8765") {
                #expect(PairingLink.parse(url) == nil, "reject host \(host)")
            }
        }
    }

    @Test func everyPortTheLaptopRefusesIsRefusedByThePhone() throws {
        let fixtures = try loadPairingFixtures()
        #expect(!fixtures.reject_ports.isEmpty)
        for port in fixtures.reject_ports {
            if let url = link(host: "10.0.0.5", port: port) {
                #expect(PairingLink.parse(url) == nil, "reject port \(port)")
            }
        }
    }
}
