// PocketNavApp.swift
// PocketNav iOS demo app
//
// App entry point. Creates one DemoController for the run and hands it
// to ContentView. The controller owns the AR session, GPS, IMU, health
// monitor, streamer, and local logger.
//
// HONESTY NOTE: ARKit is Apple's VIO. This app configures Apple's
// tracker and reads its output; the team's contribution is the fusion
// layer, the health monitor, and the evaluation harness. Phone LiDAR
// range is 5 m; phone GPS is 0.5-1.8 m in open sky, far worse than
// RTK; phone accuracy does not transfer to a robot.

import SwiftUI

@main
struct PocketNavApp: App {
    @StateObject private var controller = DemoController()
    // One audio bench for the whole app, so Listen and the Sense tab share it.
    @StateObject private var audioBench = AudioBench()
    // Laptop pairing links from the Camera app or the Tools scanner; confirmed on a root sheet.
    @StateObject private var pairing = PairingCoordinator()

    init() {
        #if targetEnvironment(simulator)
        // `--reset-laptop`: UI tests start from a blank laptop without typing into the fields.
        // Runs before the controller reads its stored address. Not compiled for devices.
        if ProcessInfo.processInfo.arguments.contains("--reset-laptop") {
            UserDefaults.standard.removeObject(forKey: "pocketnav.server_host")
            UserDefaults.standard.removeObject(forKey: "pocketnav.server_port")
        }
        #endif
    }

    var body: some Scene {
        WindowGroup {
            ContentView()
                .environmentObject(controller)
                .environmentObject(audioBench)
                .environmentObject(pairing)
                .onOpenURL { pairing.receive($0) }
                .sheet(item: $pairing.prompt) { prompt in
                    PairingPromptView(pairing: pairing, controller: controller, prompt: prompt)
                }
        }
    }
}
