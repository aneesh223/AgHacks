// swift-tools-version: 6.0
// RoverLogic: pure Swift, Foundation only decision logic for OpenRover.
// No ARKit, UIKit or CoreHaptics here, so `swift test` runs on a Mac.
import PackageDescription

let package = Package(
    name: "RoverLogic",
    platforms: [.iOS(.v17), .macOS(.v14)],
    products: [
        .library(name: "RoverLogic", targets: ["RoverLogic"]),
    ],
    targets: [
        .target(name: "RoverLogic", swiftSettings: [.swiftLanguageMode(.v6)]),
        .testTarget(
            name: "RoverLogicTests",
            dependencies: ["RoverLogic"],
            swiftSettings: [.swiftLanguageMode(.v6)]
        ),
    ]
)
