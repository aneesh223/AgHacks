// SensorManagers.swift
// PocketNav iOS demo app
//
// CoreLocation GPS and CoreMotion IMU sampling.
//
// GPS: CoreLocation fixes with horizontalAccuracy as the measurement
// uncertainty. Phone GPS is 0.5-1.8 m in open sky and far worse than
// RTK; the app reports the accuracy radius honestly and never smooths
// it away. A fix with negative horizontalAccuracy is invalid and is
// flagged, not silently dropped.
//
// IMU: CoreMotion device motion. NOTE: iPhone caps device motion
// updates at 100 Hz in practice, so deviceMotionUpdateInterval is set
// to 0.01 s and no faster rate is requested. Asking for more does
// nothing. The local log records every sample; the stream decimates
// to 20 Hz (see ARSessionManager / ContentView wiring).

import CoreLocation
import CoreMotion
import Foundation

// MARK: - GPS (CoreLocation)

final class LocationManager: NSObject, ObservableObject, CLLocationManagerDelegate {

    @Published private(set) var lastFix: CLLocation?
    @Published private(set) var authorizationStatus: CLAuthorizationStatus = .notDetermined
    @Published private(set) var isRunning = false

    /// Called on every location update (typically 1 Hz).
    var onFix: ((CLLocation) -> Void)?

    private let manager = CLLocationManager()

    override init() {
        super.init()
        manager.delegate = self
        // Best accuracy: the fusion layer wants the tightest fix iOS can
        // give, plus the honest accuracy radius. Battery cost is fine
        // for a 5-minute stage demo.
        manager.desiredAccuracy = kCLLocationAccuracyBest
        manager.distanceFilter = kCLDistanceFilterNone
        manager.activityType = .otherNavigation
        manager.pausesLocationUpdatesAutomatically = false
        authorizationStatus = manager.authorizationStatus
    }

    func requestPermission() {
        manager.requestWhenInUseAuthorization()
    }

    func start() {
        guard CLLocationManager.locationServicesEnabled() else { return }
        manager.startUpdatingLocation()
        isRunning = true
    }

    func stop() {
        manager.stopUpdatingLocation()
        isRunning = false
    }

    // MARK: CLLocationManagerDelegate

    func locationManager(_ manager: CLLocationManager, didUpdateLocations locations: [CLLocation]) {
        guard let fix = locations.last else { return }
        // Drop stale cached fixes older than 10 s: a cached fix from
        // before the run started would fake a good GPS anchor.
        guard abs(fix.timestamp.timeIntervalSinceNow) < 10 else { return }
        DispatchQueue.main.async { self.lastFix = fix }
        onFix?(fix)
    }

    func locationManager(_ manager: CLLocationManager, didFailWithError error: Error) {
        // Location errors are common indoors (denied, unavailable).
        // The health monitor treats missing GPS as degraded GPS, so
        // there is nothing to do here except not crash.
    }

    func locationManagerDidChangeAuthorization(_ manager: CLLocationManager) {
        DispatchQueue.main.async {
            self.authorizationStatus = manager.authorizationStatus
        }
    }
}

// MARK: - IMU (CoreMotion)

final class MotionManager: ObservableObject {

    @Published private(set) var isAvailable = false
    @Published private(set) var isRunning = false
    @Published private(set) var sampleCount: Int = 0

    /// Called on every device-motion sample (up to 100 Hz) on the
    /// motion queue, not the main queue. Keep the handler cheap: it
    /// logs and decimates, it never touches the UI directly.
    var onSample: ((CMDeviceMotion) -> Void)?

    /// IMU sample rate requested from CoreMotion, in Hz.
    /// 100 Hz is the practical iPhone cap for device motion.
    static let requestedHz: Double = 100.0

    private let manager = CMMotionManager()
    private let motionQueue: OperationQueue = {
        let q = OperationQueue()
        q.name = "com.pocketnav.motion"
        q.maxConcurrentOperationCount = 1
        q.qualityOfService = .userInitiated
        return q
    }()

    init() {
        isAvailable = manager.isDeviceMotionAvailable
    }

    func start() {
        guard manager.isDeviceMotionAvailable, !manager.isDeviceMotionActive else { return }
        // 0.01 s = 100 Hz, the practical iPhone cap for device motion.
        manager.deviceMotionUpdateInterval = 1.0 / Self.requestedHz
        manager.startDeviceMotionUpdates(
            using: .xArbitraryZVertical,
            to: motionQueue
        ) { [weak self] motion, error in
            guard let self, let motion, error == nil else { return }
            self.onSample?(motion)
            // Throttle the published counter so the UI is not redrawn
            // 100 times a second; update it every 25 samples.
            let count = self.sampleCount + 1
            if count % 25 == 0 {
                DispatchQueue.main.async { self.sampleCount = count }
            } else {
                self.sampleCount = count
            }
        }
        DispatchQueue.main.async { self.isRunning = true }
    }

    func stop() {
        manager.stopDeviceMotionUpdates()
        DispatchQueue.main.async { self.isRunning = false }
    }
}
