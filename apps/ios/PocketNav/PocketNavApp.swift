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

    var body: some Scene {
        WindowGroup {
            ContentView()
                .environmentObject(controller)
        }
    }
}
