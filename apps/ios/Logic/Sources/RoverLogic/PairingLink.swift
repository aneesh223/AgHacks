// New for OpenRover: the laptop pairing link, contract version 1.
//
//   openrover://pair?host=<host>&port=<port>
//
// <host> is an IPv4 dotted quad or a hostname of letters, digits, hyphens and dots, at most 253
// characters (no IPv6). <port> is decimal 1 to 65535. Unknown query items are ignored; anything
// else is rejected. The scheme and the "pair" component compare without case, as URL schemes and
// hosts do. Choices the contract leaves open, fixed here: a hostname may end in one dot but has no
// other empty label; a host made only of digits and dots must be a dotted quad with parts 0 to 255.

import Foundation

public struct PairingLink: Equatable, Sendable {
    public let host: String
    public let port: Int

    public init(host: String, port: Int) {
        self.host = host
        self.port = port
    }

    /// The link's host and port, or nil when the URL breaks any rule of the contract.
    public static func parse(_ url: URL) -> PairingLink? {
        guard let parts = URLComponents(url: url, resolvingAgainstBaseURL: false),
              parts.scheme?.lowercased() == "openrover",
              parts.percentEncodedHost?.lowercased() == "pair",
              parts.percentEncodedUser == nil, parts.percentEncodedPassword == nil,
              parts.port == nil, parts.percentEncodedPath.isEmpty, parts.fragment == nil,
              let items = parts.queryItems else { return nil }
        let hosts = items.filter { $0.name == "host" }
        let ports = items.filter { $0.name == "port" }
        guard hosts.count == 1, ports.count == 1,
              let host = hosts[0].value, isValidHost(host),
              let portText = ports[0].value, let port = parsePort(portText) else { return nil }
        return PairingLink(host: host, port: port)
    }

    private static func isValidHost(_ host: String) -> Bool {
        guard (1...253).contains(host.count),
              host.unicodeScalars.allSatisfy({ $0.isASCII && (isAlphanumeric($0) || $0 == "-" || $0 == ".") })
        else { return false }
        var labels = host.split(separator: ".", omittingEmptySubsequences: false)
        if labels.count > 1, labels.last == "" { labels.removeLast() }
        guard labels.allSatisfy({ !$0.isEmpty }) else { return false }
        let numeric = host.unicodeScalars.allSatisfy { ("0"..."9").contains($0) || $0 == "." }
        guard numeric else { return true }
        return labels.count == 4 && !host.hasSuffix(".")
            && labels.allSatisfy { $0.count <= 3 && Int($0)! <= 255 }
    }

    private static func parsePort(_ text: String) -> Int? {
        guard !text.isEmpty, text.count <= 5,
              text.unicodeScalars.allSatisfy({ ("0"..."9").contains($0) }),
              let port = Int(text), (1...65535).contains(port) else { return nil }
        return port
    }

    private static func isAlphanumeric(_ scalar: Unicode.Scalar) -> Bool {
        ("a"..."z").contains(scalar) || ("A"..."Z").contains(scalar) || ("0"..."9").contains(scalar)
    }
}
