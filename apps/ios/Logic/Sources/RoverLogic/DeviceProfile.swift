// New for OpenRover. Device capability policy: which features this phone can run and which
// role (Brain or Anchor) to suggest. The suggestion never assigns the role; the operator chooses.
// Runtime capability checks are authoritative. The model identifier only gives a friendly name.

import Foundation

/// Runtime capabilities, read by the glue from the frameworks:
/// sceneDepth: `ARWorldTrackingConfiguration.supportsFrameSemantics(.sceneDepth)`;
/// uwb: `NISession.deviceCapabilities.supportsPreciseDistanceMeasurement`;
/// haptics: `CHHapticEngine.capabilitiesForHardware().supportsHaptics`;
/// modelIdentifier: `utsname.machine` (for example "iPhone17,1"), optional.
public struct DeviceCapabilities: Sendable, Equatable {
    public var sceneDepthSupported: Bool
    public var uwbSupported: Bool
    public var hapticsSupported: Bool
    public var modelIdentifier: String?

    public init(sceneDepthSupported: Bool, uwbSupported: Bool, hapticsSupported: Bool, modelIdentifier: String? = nil) {
        self.sceneDepthSupported = sceneDepthSupported
        self.uwbSupported = uwbSupported
        self.hapticsSupported = hapticsSupported
        self.modelIdentifier = modelIdentifier
    }
}

/// The two phone roles on the cart system.
public enum DeviceRole: String, Sendable, Equatable, CaseIterable {
    /// On the cart: LiDAR obstacle lanes, UWB, haptics.
    case brain
    /// Fixed: UWB and chirp emitter, no LiDAR needed.
    case anchor

    public var title: String {
        switch self {
        case .brain: return "Brain"
        case .anchor: return "Anchor"
        }
    }
}

/// Which features the capabilities allow.
public struct FeatureAvailability: Sendable, Equatable {
    /// LiDAR lane math: needs scene depth.
    public var obstacleLanes: Bool
    /// Obstacle haptic cues: needs scene depth and haptics.
    public var obstacleHaptics: Bool
    /// Status haptic cues (quarantine, guidance, capture): needs haptics.
    public var statusHaptics: Bool
    /// UWB ranging to the other phone: needs UWB.
    public var uwbRanging: Bool

    public init(obstacleLanes: Bool, obstacleHaptics: Bool, statusHaptics: Bool, uwbRanging: Bool) {
        self.obstacleLanes = obstacleLanes
        self.obstacleHaptics = obstacleHaptics
        self.statusHaptics = statusHaptics
        self.uwbRanging = uwbRanging
    }
}

/// The policy result for one phone.
public struct DeviceProfile: Sendable, Equatable {
    /// Shown next to the suggestion everywhere it appears.
    public static let choiceNote = "Suggestion only. The operator chooses the role."

    public let capabilities: DeviceCapabilities
    public let features: FeatureAvailability
    /// Brain when scene depth is available, else Anchor. A suggestion, never an assignment.
    public let suggestedRole: DeviceRole
    /// One sentence on why the role is suggested.
    public let roleReason: String
    /// Short notes on missing capabilities (empty when everything is supported).
    public let notes: [String]
    /// Friendly model name, the raw identifier when unknown, or "This iPhone" without one.
    public let deviceName: String

    public init(capabilities c: DeviceCapabilities) {
        capabilities = c
        features = FeatureAvailability(obstacleLanes: c.sceneDepthSupported,
                                       obstacleHaptics: c.sceneDepthSupported && c.hapticsSupported,
                                       statusHaptics: c.hapticsSupported,
                                       uwbRanging: c.uwbSupported)
        if c.sceneDepthSupported {
            suggestedRole = .brain
            roleReason = "This phone has scene depth (LiDAR), so it can run the obstacle lanes. Suggested role: Brain."
        } else {
            suggestedRole = .anchor
            roleReason = "This phone has no scene depth (LiDAR), so it cannot run the obstacle lanes. Suggested role: Anchor."
        }
        var notes: [String] = []
        if !c.uwbSupported { notes.append("UWB is not supported, so this phone cannot range to the other phone.") }
        if !c.hapticsSupported { notes.append("Haptics are not supported, so cues are shown on screen only.") }
        self.notes = notes
        deviceName = DeviceModelNames.friendlyName(for: c.modelIdentifier) ?? c.modelIdentifier ?? "This iPhone"
    }
}

/// Model identifier to marketing name, for display only.
public enum DeviceModelNames {
    /// ASSUMED: identifier to name pairs from public device lists, not verified on hardware by
    /// this team. Never used for a capability decision.
    static let names: [String: String] = [
        "iPhone17,1": "iPhone 16 Pro",
        "iPhone17,2": "iPhone 16 Pro Max",
        "iPhone17,3": "iPhone 16",
        "iPhone17,4": "iPhone 16 Plus",
        "iPhone18,1": "iPhone 17 Pro",
        "iPhone18,2": "iPhone 17 Pro Max",
        "iPhone18,3": "iPhone 17",
        "arm64": "Simulator",
        "x86_64": "Simulator",
    ]

    /// The friendly name, or nil when unknown or absent.
    public static func friendlyName(for identifier: String?) -> String? {
        identifier.flatMap { names[$0] }
    }
}
