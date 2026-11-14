// New for OpenRover: the laptop pairing link contract, version 1.
// openrover://pair?host=<host>&port=<port>

import Foundation
import Testing
@testable import RoverLogic

private func parse(_ string: String) -> PairingLink? {
    guard let url = URL(string: string) else { return nil }
    return PairingLink.parse(url)
}

private func link(host: String, port: String = "8765") -> PairingLink? {
    parse("openrover://pair?host=\(host)&port=\(port)")
}

@Suite("Pairing link")
struct PairingLinkTests {

    // MARK: Accepted

    @Test func acceptsIPv4AndPort() {
        #expect(parse("openrover://pair?host=10.0.0.5&port=8765") == PairingLink(host: "10.0.0.5", port: 8765))
    }

    @Test func acceptsQueryItemsInEitherOrder() {
        #expect(parse("openrover://pair?port=8765&host=10.0.0.5") == PairingLink(host: "10.0.0.5", port: 8765))
    }

    @Test func acceptsHostname() {
        #expect(link(host: "rover-laptop.local")?.host == "rover-laptop.local")
        #expect(link(host: "Laptop1")?.host == "Laptop1")
    }

    @Test func acceptsTrailingDotHostname() {
        #expect(link(host: "rover-laptop.local.")?.host == "rover-laptop.local.")
    }

    @Test func acceptsUppercaseSchemeAndHostComponent() {
        #expect(parse("OPENROVER://pair?host=10.0.0.5&port=8765") != nil)
        #expect(parse("OpenRover://PAIR?host=10.0.0.5&port=8765") != nil)
    }

    @Test func ignoresUnknownQueryItems() {
        #expect(parse("openrover://pair?v=1&host=10.0.0.5&name=x&port=8765") == PairingLink(host: "10.0.0.5", port: 8765))
    }

    @Test func acceptsPortBounds() {
        #expect(link(host: "10.0.0.5", port: "1")?.port == 1)
        #expect(link(host: "10.0.0.5", port: "65535")?.port == 65535)
    }

    @Test func acceptsHostOf253Characters() {
        let host = String(repeating: "a.", count: 126) + "a"
        #expect(host.count == 253)
        #expect(link(host: host)?.host == host)
    }

    @Test func acceptsIPv4Bounds() {
        #expect(link(host: "0.0.0.0") != nil)
        #expect(link(host: "255.255.255.255") != nil)
    }

    @Test func acceptsPercentEncodedAllowedCharacters() {
        #expect(link(host: "%31%30.0.0.5")?.host == "10.0.0.5")
    }

    // MARK: Rejected: shape of the link

    @Test func rejectsWrongScheme() {
        #expect(parse("https://pair?host=10.0.0.5&port=8765") == nil)
        #expect(parse("openrovers://pair?host=10.0.0.5&port=8765") == nil)
    }

    @Test func rejectsWrongHostComponent() {
        #expect(parse("openrover://pairing?host=10.0.0.5&port=8765") == nil)
        #expect(parse("openrover://?host=10.0.0.5&port=8765") == nil)
        #expect(parse("openrover:pair?host=10.0.0.5&port=8765") == nil)
        #expect(parse("openrover://p%61ir?host=10.0.0.5&port=8765") == nil)
    }

    @Test func rejectsUserInfo() {
        #expect(parse("openrover://user@pair?host=10.0.0.5&port=8765") == nil)
        #expect(parse("openrover://user:pw@pair?host=10.0.0.5&port=8765") == nil)
    }

    @Test func rejectsPortOnLinkHost() {
        #expect(parse("openrover://pair:80?host=10.0.0.5&port=8765") == nil)
    }

    @Test func rejectsPath() {
        #expect(parse("openrover://pair/x?host=10.0.0.5&port=8765") == nil)
        #expect(parse("openrover://pair/?host=10.0.0.5&port=8765") == nil)
    }

    @Test func rejectsFragment() {
        #expect(parse("openrover://pair?host=10.0.0.5&port=8765#x") == nil)
    }

    @Test func rejectsMissingItems() {
        #expect(parse("openrover://pair?host=10.0.0.5") == nil)
        #expect(parse("openrover://pair?port=8765") == nil)
        #expect(parse("openrover://pair") == nil)
        #expect(parse("openrover://pair?host&port=8765") == nil)
        #expect(parse("openrover://pair?HOST=10.0.0.5&port=8765") == nil)
    }

    @Test func rejectsDuplicateItems() {
        #expect(parse("openrover://pair?host=10.0.0.5&host=10.0.0.6&port=8765") == nil)
        #expect(parse("openrover://pair?host=10.0.0.5&port=8765&port=8765") == nil)
    }

    // MARK: Rejected: host value

    @Test func rejectsEmptyHost() {
        #expect(link(host: "") == nil)
    }

    @Test func rejectsHostOf254Characters() {
        let host = String(repeating: "a.", count: 126) + "ab"
        #expect(host.count == 254)
        #expect(link(host: host) == nil)
    }

    @Test func rejectsForbiddenHostCharactersAfterDecoding() {
        for encoded in ["10.0.0.5%2F", "10.0.0.5%2Fx", "evil%4010.0.0.5", "10.0.0.5%3A80", "10.0.0.5%25",
                        "10.0.0.5%2541", "10.0.0.5%20", "10.0.0%20.5", "10.0.0.5%00", "10.0.0.5%0A",
                        "laptop_1", "laptop+1"] {
            #expect(link(host: encoded) == nil, "accepted \(encoded)")
        }
    }

    @Test func rejectsLiteralSpaceInHost() {
        // On iOS 17 and macOS 14 Foundation percent-encodes the space rather than failing.
        #expect(parse("openrover://pair?host=10.0.0.5 &port=8765") == nil)
        #expect(parse("openrover://pair?host= 10.0.0.5&port=8765") == nil)
    }

    @Test func rejectsIPv6() {
        #expect(link(host: "%3A%3A1") == nil)
        #expect(link(host: "%5B%3A%3A1%5D") == nil)
        #expect(link(host: "fe80%3A%3A1") == nil)
    }

    @Test func rejectsEmptyLabels() {
        #expect(link(host: ".laptop") == nil)
        #expect(link(host: "laptop..local") == nil)
        #expect(link(host: ".") == nil)
    }

    @Test func rejectsAllNumericHostsThatAreNotADottedQuad() {
        for host in ["10.0.0", "10.0.0.5.6", "256.0.0.1", "10.0.0.1234", "1", "10.0.0.5."] {
            #expect(link(host: host) == nil, "accepted \(host)")
        }
    }

    // MARK: Rejected: port value

    @Test func rejectsPortsOutOfRange() {
        #expect(link(host: "10.0.0.5", port: "0") == nil)
        #expect(link(host: "10.0.0.5", port: "65536") == nil)
        #expect(link(host: "10.0.0.5", port: "99999999999999999999999") == nil)
    }

    @Test func rejectsMalformedPorts() {
        for port in ["-1", "-8765", "+8765", "abc", "87a5", "", "8765%20", "%208765", "87.65", "0x22"] {
            #expect(link(host: "10.0.0.5", port: port) == nil, "accepted \(port)")
        }
    }

    @Test func rejectsLiteralSpaceInPort() {
        #expect(parse("openrover://pair?host=10.0.0.5&port=8765 ") == nil)
        #expect(parse("openrover://pair?host=10.0.0.5&port= 8765") == nil)
    }

    @Test func rejectsNonASCIIDigitsInPort() {
        // Arabic-Indic digits are decimal digits to Unicode but not to the contract.
        #expect(link(host: "10.0.0.5", port: "%D9%A8%D9%A7%D9%A6%D9%A5") == nil)
    }
}
