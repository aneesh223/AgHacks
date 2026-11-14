// New for OpenRover: direct runtime hardware checks for the Tools "This phone" card.
import ARKit
import CoreHaptics
import NearbyInteraction
import RoverLogic

/// What this phone can do, read from the system at runtime. The suggested role is a hint only;
/// the operator always chooses the role on Run.
struct PhoneHardware {
    let sceneDepth: Bool
    let sceneMesh: Bool
    let uwb: Bool
    let haptics: Bool

    #if targetEnvironment(simulator)
    static let isSimulator = true
    #else
    static let isSimulator = false
    #endif

    static func current() -> PhoneHardware {
        PhoneHardware(
            sceneDepth: ARWorldTrackingConfiguration.supportsFrameSemantics(.sceneDepth),
            sceneMesh: ARWorldTrackingConfiguration.supportsSceneReconstruction(.mesh),
            // The simulator answers yes for UWB though it has no radio; report what it has.
            uwb: Self.isSimulator ? false : NISession.deviceCapabilities.supportsPreciseDistanceMeasurement,
            haptics: CHHapticEngine.capabilitiesForHardware().supportsHaptics)
    }

    /// Suggested role, reason and notes from the RoverLogic device-profile policy.
    var profile: DeviceProfile {
        var system = utsname()
        uname(&system)
        let model = withUnsafeBytes(of: &system.machine) { String(decoding: $0.prefix(while: { $0 != 0 }), as: UTF8.self) }
        return DeviceProfile(capabilities: RoverLogic.DeviceCapabilities(
            sceneDepthSupported: sceneDepth, uwbSupported: uwb, hapticsSupported: haptics, modelIdentifier: model))
    }
}
