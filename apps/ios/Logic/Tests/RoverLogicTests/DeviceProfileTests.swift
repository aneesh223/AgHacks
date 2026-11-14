// New for OpenRover. Pins DeviceProfile.swift: capability checks decide features and the
// suggested role; the model identifier only names the device.

import Testing
@testable import RoverLogic

@Suite("Device profile")
struct DeviceProfileTests {

    private let pro = DeviceCapabilities(sceneDepthSupported: true, uwbSupported: true,
                                         hapticsSupported: true, modelIdentifier: "iPhone17,1")
    private let plain = DeviceCapabilities(sceneDepthSupported: false, uwbSupported: true,
                                           hapticsSupported: true, modelIdentifier: "iPhone18,3")

    @Test func lidarPhoneIsSuggestedAsBrain() {
        let p = DeviceProfile(capabilities: pro)
        #expect(p.suggestedRole == .brain)
        #expect(p.features == FeatureAvailability(obstacleLanes: true, obstacleHaptics: true,
                                                  statusHaptics: true, uwbRanging: true))
        #expect(p.deviceName == "iPhone 16 Pro")
        #expect(p.roleReason == "This phone has scene depth (LiDAR), so it can run the obstacle lanes. Suggested role: Brain.")
        #expect(p.notes.isEmpty)
    }

    @Test func phoneWithoutDepthIsSuggestedAsAnchor() {
        let p = DeviceProfile(capabilities: plain)
        #expect(p.suggestedRole == .anchor)
        #expect(!p.features.obstacleLanes && !p.features.obstacleHaptics)
        #expect(p.features.statusHaptics && p.features.uwbRanging)
        #expect(p.deviceName == "iPhone 17")
        #expect(p.roleReason == "This phone has no scene depth (LiDAR), so it cannot run the obstacle lanes. Suggested role: Anchor.")
    }

    /// Capability checks are authoritative: a Pro identifier without scene depth is an Anchor.
    @Test func identifierNeverOverridesCapabilities() {
        let p = DeviceProfile(capabilities: DeviceCapabilities(sceneDepthSupported: false, uwbSupported: true,
                                                               hapticsSupported: true, modelIdentifier: "iPhone17,1"))
        #expect(p.suggestedRole == .anchor && !p.features.obstacleLanes)
        #expect(p.deviceName == "iPhone 16 Pro")
    }

    @Test func missingCapabilitiesProduceNotes() {
        let p = DeviceProfile(capabilities: DeviceCapabilities(sceneDepthSupported: true, uwbSupported: false,
                                                               hapticsSupported: false, modelIdentifier: nil))
        #expect(p.suggestedRole == .brain)
        #expect(p.features == FeatureAvailability(obstacleLanes: true, obstacleHaptics: false,
                                                  statusHaptics: false, uwbRanging: false))
        #expect(p.notes == ["UWB is not supported, so this phone cannot range to the other phone.",
                            "Haptics are not supported, so cues are shown on screen only."])
        #expect(p.deviceName == "This iPhone")
    }

    @Test func roleIsOnlyASuggestion() {
        #expect(DeviceProfile.choiceNote == "Suggestion only. The operator chooses the role.")
        #expect(DeviceRole.brain.title == "Brain" && DeviceRole.anchor.title == "Anchor")
        #expect(DeviceRole.allCases == [.brain, .anchor])
    }

    @Test func friendlyNames() {
        #expect(DeviceModelNames.friendlyName(for: "iPhone17,2") == "iPhone 16 Pro Max")
        #expect(DeviceModelNames.friendlyName(for: "arm64") == "Simulator")
        #expect(DeviceModelNames.friendlyName(for: "x86_64") == "Simulator")
        #expect(DeviceModelNames.friendlyName(for: "iPhone99,9") == nil)
        #expect(DeviceModelNames.friendlyName(for: nil) == nil)
        #expect(DeviceProfile(capabilities: DeviceCapabilities(sceneDepthSupported: false, uwbSupported: false,
                                                               hapticsSupported: false, modelIdentifier: "iPhone99,9")).deviceName
                == "iPhone99,9")
    }
}
