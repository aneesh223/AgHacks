// New for OpenRover (clarity pass, docs/design/MINIMAL-PASS.md section 6). The words the four tabs
// share. One quantity has one name and one state has one word wherever it shows, so Run, Sense,
// Listen and Tools cannot drift apart. Words only: nothing here changes what a number means, a
// threshold, or any health, guidance, stream, audio or assistant logic.

import Foundation

/// The names of the two big numbers. Two quantities, two names with no word in common.
public enum QuantityName {
    /// Run: the COMPUTED one-sigma heuristic, in metres.
    public static let positionUncertainty = "Position uncertainty"
    /// Sense: the LiDAR distance of the nearest lane, in metres.
    public static let nearestObstacle = "Nearest obstacle"
}

/// The colour meaning of a status word. The app maps it to a pill tone.
public enum StatusTone: Sendable, Equatable {
    case good, neutral, caution
}

/// UWB ranging as the tabs word it, built from `UWBRangingManager.state`.
public enum UWBStatus: Sendable, Equatable, CaseIterable {
    case idle, noRelay, waitingForPeer, waitingForDistance, ranging, paused, unsupported, lost

    /// Anything the table does not know (peer ended, peer lost, session invalidated) reads as lost.
    public init(state: String) {
        switch state {
        case "idle", "stopped": self = .idle
        case "no relay host", "relay unreachable": self = .noRelay
        case "posting token", "waiting for peer token": self = .waitingForPeer
        case "session running, waiting for distance", "resumed, waiting for distance": self = .waitingForDistance
        case "ranging": self = .ranging
        case "suspended": self = .paused
        case "unsupported: no UWB ranging": self = .unsupported
        default: self = .lost
        }
    }

    public var word: String {
        switch self {
        case .idle: return "Idle"
        case .noRelay: return "No relay"
        case .waitingForPeer, .waitingForDistance: return "Waiting"
        case .ranging: return "Ranging"
        case .paused: return "Paused"
        case .unsupported: return "No UWB"
        case .lost: return "Lost"
        }
    }

    public var tone: StatusTone {
        switch self {
        case .ranging: return .good
        case .idle, .unsupported: return .neutral
        case .noRelay, .waitingForPeer, .waitingForDistance, .paused, .lost: return .caution
        }
    }

    /// Run shows UWB only once a peer phone has answered. Before that (no relay, no second phone)
    /// there is nothing to act on from Run; Tools and Sense still say it.
    public var showsOnRun: Bool {
        switch self {
        case .waitingForDistance, .ranging, .paused, .lost: return true
        case .idle, .noRelay, .waitingForPeer, .unsupported: return false
        }
    }
}

/// The one line under the Sense number: the reason, then what to do. Nil when the number and the
/// tiles say it all.
public enum SenseInstruction {
    public static func line(readiness: DepthReadinessState, advisory: ObstacleAdvisory) -> String? {
        switch readiness {
        case .off, .unsupported: return nil
        case .warmingUp, .timedOut: return "Move the cart slowly."
        case .stale: return "Hold steady."
        case .interrupted: return "Resumes on its own."
        case .ready: break
        }
        switch advisory {
        case .obstacleAhead(_, _, let level):
            switch level {
            case .near: return "Obstacle near. Slow down."
            case .urgent: return "Too close. Stop the cart."
            default: return nil
            }
        case .pathBlocked(let d):
            return TileLevel.level(distance: d, hasData: true) == .urgent
                ? "Path blocked. Stop the cart." : "Path blocked. Slow down."
        case .noDepth(.untrusted):
            return "Turn slower."
        case .noDepth(.trackingLimited):
            return "Tracking limited. Hold steady."
        case .pathClear, .noDepth:
            return nil
        }
    }
}

/// Words about the local assistant shared by Listen and Tools.
public enum AssistantWords {
    /// Under a disabled assistant button while a capture records. It says when, it gives no order.
    public static let availableAfterCapture = "Available after the capture stops."
}

/// Words on the Listen tab.
public enum ListenWords {
    /// The page's own stop button. The words recording and capture belong to the capture bar.
    public static func stopTitle(chirp: Bool) -> String {
        chirp ? "Stop chirp" : "Stop listening"
    }
}

/// The laptop link as Run and Tools word it: one table, so both tabs say the same thing.
public enum LaptopLinkStatus: Sendable, Equatable, CaseIterable {
    /// The raw values of the app's `StreamClient.ConnectionState`.
    public enum Link: String, Sendable, CaseIterable {
        case disconnected, connecting, connected
    }

    case localLog, set, connecting, connected, off

    /// No address: local log. An address and no capture: set (the link opens with the capture).
    public init(host: String, recording: Bool, link: Link) {
        if host.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty {
            self = .localLog
        } else if !recording {
            self = .set
        } else {
            switch link {
            case .connected: self = .connected
            case .connecting: self = .connecting
            case .disconnected: self = .off
            }
        }
    }

    /// The Run pill.
    public var runText: String {
        switch self {
        case .localLog: return "Local log"
        case .set: return "Laptop set"
        case .connecting: return "Laptop connecting"
        case .connected: return "Laptop connected"
        case .off: return "Laptop off"
        }
    }

    /// The pill on the Tools card, which is titled Laptop.
    public var toolsWord: String {
        switch self {
        case .localLog: return "Local log"
        case .set: return "Set"
        case .connecting: return "Connecting"
        case .connected: return "Connected"
        case .off: return "Off"
        }
    }

    /// VoiceOver label on both tabs.
    public var spoken: String {
        self == .localLog ? "Local log only, no laptop set" : runText
    }

    public var tone: StatusTone {
        switch self {
        case .connected: return .good
        case .connecting: return .caution
        case .localLog, .set, .off: return .neutral
        }
    }
}
