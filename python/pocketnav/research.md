# PocketNav research notes: VIO drift, integrity monitoring, degradation detection

Precision and Digital Agriculture Hackathon, Automation Challenge 1. Read this before writing a line of pitch. Every number below carries its source. Labels: PROVED means measured in a cited paper or by our own run; COMPUTED means derived from stated assumptions with the math shown; SYNTHETIC means generated data, never presented as measurement.

## 0. BiteCount Auto framing

This module is the DISPATCH stage of a unified entry: LISTEN (phone hears pests, server/app and python/jar) then LOCATE (hotspots pinned on a 3D map, web/map3d) then DISPATCH (this module: the robot navigates to each hotspot) then SPRAY ONLY THE SPOT then ORDER (treatment ordering, server/dispatch). The localization research below is unchanged by the framing: the robot still has to reach the right spot under canopy with degraded sensing. What the framing adds is a reason to arrive: each hotspot is a treatment decision with evidence, a priority, and a radius, and the navigation module's job is to get the robot inside that radius and confirm it. The hotspot contract lives in HOTSPOT-CONTRACT.md. The safety rule that shapes the whole handoff: navigation never asserts a zone is safe to spray. Every spray event carries safety_clear false, and only the dispatch layer clears a zone after the safety interlock confirms no person is in it.

## 1. The problem: the error is wider than the robot

Under a crop canopy, GNSS fails. Higuti et al. 2019 (Journal of Field Robotics 36(3):547-567, Chowdhary group, UIUC) measured over 0.4 m error in GNSS signal with a high-end receiver costing over $7,000, under corn and sorghum canopy. The cause is multipath and signal attenuation. The robot they built for, TerraSentia, is 0.31 m wide. The GPS error is wider than the robot. That is the whole Ask slide in one comparison.

The same paper showed the way out: a 2D Hokuyo UTM-30LX LiDAR as the single perception source, with outlier rejection for plants in adjacent rows, low-hanging leaves, and weeds. The robot logged more than 6 km of autonomous runs in straight rows in production corn and sorghum. PROVED: LiDAR row following works under canopy where GNSS does not.

CropNav (Gasparino et al., arXiv Nov 2024, Chowdhary group) is the direct ancestor of PocketNav's architecture. It is a hybrid system that autonomously switches between sensing modalities: LiDAR row following inside the crop, GNSS waypoints outside it, with automatic failure detection and recovery. Reported improvement: about 750 m per intervention over GNSS-based navigation and 500 m over row following alone. The design lesson for us: switching is the product, and switching is hard to execute at scale. Our integrity layer is a small, honest version of the same idea: monitor every source, quarantine the dead ones, reintegrate them only on sustained good evidence.

LeCropFollow (Tommaselli et al., IEEE Robotics and Automation Letters, accepted June 2026, Chowdhary group) adds the failure-mode data: approximately half of autonomy failures in under-canopy robots stem from unstructured features such as plantation gaps, where row references vanish and geometric projection becomes ill-posed. Their learned latent planner cut semantic failures 2.4x versus keypoint methods in late-stage corn. The lesson for our demo: the hard case is not a clean row, it is a gap, a turn, a texture-poor stretch. Our kill tests should include a texture-poor stretch, not just clean driving.

CropFollow++ (UIUC) sets the geometry: crop rows about 0.75 m apart, RTK-GPS degraded by multipath, LiDAR noisy from clutter. Our taped stage course uses 0.75 m row spacing to match.

## 2. VIO drift: what the phone actually does

ARKit is the best phone VIO available, and it is still not survey-grade. The numbers, with both the good news and the counter-evidence:

PROVED, MobileEgo Anywhere (arXiv 2605.05945, 2026): ARKit pose validated against a 30-camera Vicon motion capture system. Absolute Trajectory Error RMSE 9.1 to 15.0 cm over trajectories of 40 to 107 m. Relative ATE below 1 percent for 9 of 10 sequences. Translational Relative Pose Error below 5 cm. Long-term drift below 1 cm in most environments, 1.5 cm end-of-session in a whole-house traversal. Method note we copy: they measured drift by revisiting an ArUco marker at midpoint and end. Our stage ground truth uses exactly this method: printed ArUco checkpoints plus a tape measure, no motion capture needed.

PROVED, Kim et al. 2022 (Sensors 22(24)): ARKit was the most stable and accurate of four commercial VIO systems benchmarked (ARKit, ARCore, RealSense T265, ZED 2), with relative pose error drift about 0.02 m per second.

Counter-evidence, which the team must know before a researcher asks. Scargill et al. 2022 measured decimeter-scale drift of virtual objects on flagship phones after ordinary user actions. A September 2026 Research Square preprint (600 controlled runs, iPhone 14 Pro Max among three phones) found enabling the depth API did NOT reduce anchor drift in any tested condition, and in 11 of 12 cells the effect pointed toward larger error, including on the LiDAR device. Texture mattered far more than depth: 21 percent of runs in a bare room ended more than 0.5 m from origin, versus 3 percent in a textured room. An Apple Developer Forums post reports a reproducible world-tracking drift regression on LiDAR devices running iOS 26.4 and later, with no API workaround. That last one is a single unverified report, but the team must test their exact device and iOS version Friday night and know whether their phone drifts.

Practical reading: ARKit gives centimeter-level pose over seconds and short paths, decimeter-level over a room-scale walk, and meter-level drift over long sessions. It is at its worst exactly where farms are hardest: texture-poor, repetitive, outdoor scenes. That is the honest demo framing, and it is also why the degradation story is a real research problem rather than a solved one.

ARKit is a black box: no access to raw VIO internals, no covariance output, no public API to disable the LiDAR contribution to VIO. The team reads pose and depth, but cannot tune the filter. Say this on slide one. Our contribution is the fusion layer above ARKit, the health monitor, the degradation handling, and the evaluation harness, never the VIO itself.

Piggyback Camera (arXiv 2507.04910, July 2025) is the closest phone-as-robot-sensor prior art: an iPhone 14 Pro rigidly mounted on a commercial robot vacuum, neural inertial navigation, 0.83 m relative pose error and 0.97 m object mapping error over 100 items in a 70 m2 retail store. Name it before the researcher does. Our answer: Piggyback used IMU-only neural navigation, while PocketNav uses full ARKit VIO plus LiDAR, which the Vicon data puts at 9 to 15 cm, and we measure our own error on stage against a marked course.

## 3. Integrity monitoring: the architecture we copy

The concept comes from aviation GNSS, where it is called RAIM (Receiver Autonomous Integrity Monitoring): cross-check redundant measurements for consistency, flag the outlier, and compute a protection level, a bound on the position error that holds with a stated probability. The robotics version is innovation-based fault detection and isolation (FDI): each measurement's innovation (the difference between the measurement and the filter's prediction) is tested against its expected covariance, and measurements that fail the test are rejected or down-weighted.

The best current reference architecture is a 2026 Sensors paper (Sensors 2026, 26, 5702, doi 10.3390/s26185702): risk-aware fault-tolerant multisensor fusion for autonomous navigation in confined waters. Its pipeline is exactly ours, scaled up: asynchronous time alignment, sensor-quality assessment, innovation-based fault detection and isolation, covariance adaptation, active-set reconfiguration, protection-level monitoring, and risk-dependent allocation of authority. Evaluated over a five-day campaign, 40 runs, 480 synchronized evaluation epochs, 16 controlled single-sensor or combined degradation events. Nominal horizontal-position RMSE 0.043 m. Mean fault detection latency 3.17 s, controlled recovery latency 6.34 s. Horizontal protection-level coverage 99.3 percent for single-fault epochs. We cite it as the architecture reference and we do NOT claim its numbers; our numbers come from our own runs, reported per run with n stated.

Our integrity layer implements the same four mechanisms at hackathon scale:
1. Health signals per source: GPS horizontal accuracy radius (CoreLocation), VIO tracking state (ARKit), LiDAR depth confidence fraction (sceneDepth confidence map).
2. Innovation testing: each measurement is checked against the filter prediction before fusion; a failed test inflates that source's covariance.
3. Quarantine: a source that fails sustained tests is excluded from fusion entirely. Reintegration requires sustained good evidence (2 seconds of healthy samples), never a single good sample.
4. Protection level: the fused pose carries an uncertainty ellipse that widens honestly when a source dies. The go, slow, or stop recommendation is driven by that uncertainty, not by a timer.

Design rule: the filter must never silently trust a dead sensor, and must never silently drop a live one. Every quarantine and reintegration is logged with a timestamp and a reason, and the log is shown on the dashboard.

## 4. Degradation detection: what each kill looks like in the data

GPS denial (cloth canopy on stage): CoreLocation horizontalAccuracy balloons from about 1 to 3 m to 10 m plus, or fixes stop arriving. Detection: accuracy radius above threshold, or fix age above threshold. Response: quarantine GPS, VIO carries the pose, the global anchor is lost and the dashboard says so. Recovery: GPS reintegrates only after sustained sub-threshold accuracy.

Camera blackout (hand over the lens, the dust storm): ARKit tracking state drops from normal to limited or not available, feature count collapses. Detection: tracking state plus a frame-to-frame feature or brightness proxy. Response: VIO covariance inflates, then VIO is quarantined if the blackout persists; IMU dead reckoning plus LiDAR mesh carry the pose for a short window, and the uncertainty ellipse widens honestly. This is the kill where the ellipse is the story: the system does not pretend it knows where it is.

LiDAR dropout (blank white wall, the texture-poor row): sceneDepth confidence map collapses to low across most pixels, or the depth map returns no valid returns. Detection: fraction of medium and high confidence pixels below threshold. Response: LiDAR quarantined, fusion leans on VIO plus GPS, depth health bar drops from computed data. Note the honest caveat: ARKit sceneDepth is partly inferred by Apple's own model, fused with monocular depth, not pure measurement. Depth confidence is qualitative only (low, medium, high, with no centimeter error attached). We report the confidence fraction as a health signal, never as a precision claim.

The GPS kill under the table is the only physically real degradation in the demo, and it should be led with. The software toggles in the app are a rehearsal harness, labeled SIMULATED in the UI, never presented as a broken sensor.

## 5. The phone as a sensor node: honest numbers

- LiDAR: direct time-of-flight, 940 nm, up to 5 m range (Apple official figure). Depth map 256x192 at up to 60 Hz. Peer-reviewed accuracy (Luetzenburg, Kroon and Bjork, Scientific Reports 2021, iPhone 12 Pro): about plus or minus 1 cm on objects over 10 cm, 1 to 2 cm on surfaces at 0.3 to 3 m, about plus or minus 10 cm at building scale. Fails on glass, mirrors, polished metal, very dark surfaces, transparent surfaces, liquids. Direct sunlight floods the IR detector and shortens usable range. iPhone 17 Pro accuracy is assumed similar or better, not proven: Apple redesigned the module from iPhone 15 Pro onward and published no equivalent detail. Verify on stage with a ruler, not a spec sheet.
- GPS: iPhone 14 Pro and later Pro models have precision dual-frequency GPS (L1 plus L5). Measured against a centimeter-accurate RTK reference, typically within 0.5 to 0.7 m side-to-side, within 1.4 to 1.8 m 90 percent of the time (Oran Dynamics testing, 2026). Apple does NOT expose raw GNSS data to apps: no carrier phase, no per-satellite data, no RTK corrections on iOS. CoreLocation provides a processed fix plus an estimated accuracy radius. Phone GPS is a coarse global anchor, never a row-following sensor. It starts about 100x worse than the $7,000 RTK antenna that already fails under canopy.
- IMU: CoreMotion maximum sample rate is 100 Hz for accelerometer, gyroscope, and magnetometer on iPhone. The 800 Hz accelerometer exists only on Apple Watch during a HealthKit workout, not on iPhone. Do not claim 800 Hz.
- Battery and thermal: continuous LiDAR plus camera plus Neural Engine realistically gives 2 to 4 hours. ARKit plus LiDAR plus streaming heats the phone. Run the demo in short bursts, cool the phone before the demo, keep a hot spare charged.
- Speed envelope: a 5 m LiDAR on a tractor at 10 km/h sees 1.8 seconds ahead. The phone is a near-field sensor for slow robots (TerraSentia moves under 1 m/s) and for stationary monitoring, never for a fast tractor. State the speed envelope on stage or lose credibility.

## 6. Prior art to name first

- Higuti et al. 2019, under-canopy LiDAR navigation, 0.4 m RTK error, 6 km autonomous runs.
- CropNav, Gasparino et al. 2024, hybrid modality switching, 750 m per intervention.
- LeCropFollow, Tommaselli et al. 2026, latent planning, 2.4x fewer semantic failures.
- CropFollow++, UIUC, vision keypoints, 0.75 m rows.
- MobileEgo Anywhere 2026, ARKit vs Vicon, ATE 9 to 15 cm, ArUco revisit method.
- Piggyback Camera 2025, iPhone on a robot vacuum, 0.83 m error.
- RoboPocket, CoRL 2026, phone as robot policy interface with SLAM stability feedback.
- Sensors 2026, 26, 5702, risk-aware fault-tolerant fusion, the architecture reference.
- Scargill et al. 2022 and the September 2026 Research Square preprint, the counter-evidence on anchor drift and the depth API.

## 7. What we claim and what we do not claim

Claim: the same fusion and integrity code runs on organizer robot logs offline and on a live phone, and survives a killed sensor on both. The health monitor, the quarantine logic, the evaluation harness, and the measured ATE numbers are ours.

Do not claim: a new SLAM system; ARKit as our VIO; phone accuracy transferring to the robot; safety certification, ISO compliance, or collision prevention; real-time performance on recorded data; ATE numbers without ground truth; phone LiDAR working in direct sun; multi-phone sync as hardware-synced; GPS working under canopy; the 800 Hz IMU; a TOPS figure for the A19 Pro (Apple publishes none).

## Sources

- Higuti et al. 2019, J Field Robotics 36(3):547-567, doi 10.1002/rob.21852. Preprint: https://terra-mepp.illinois.edu/sites/terra-mepp.illinois.edu/files/2021-06/JFR_under_canopy_lidar_preprint.pdf
- CropNav, Gasparino et al. 2024, arXiv. Summary: https://aitopics.org/tag/chowdhary
- LeCropFollow, Tommaselli et al., IEEE RA-L, accepted June 2026. Preprint: https://paperz.arrangedbits.com/api/papers/f720428a-46e6-4ce9-a1af-3399c666c18b/pdf
- MobileEgo Anywhere, ARKit vs Vicon: https://arxiv.org/html/2605.05945
- Piggyback Camera: https://arxiv.org/pdf/2507.04910
- RoboPocket, CoRL 2026: https://arxiv.org/pdf/2603.05504
- Risk-aware fault-tolerant fusion, Sensors 2026, 26, 5702, doi 10.3390/s26185702: https://mdpi-res.com/d_attachment/sensors/sensors-26-05702/article_deploy/sensors-26-05702-v2.pdf?version=1789035583
- Depth API and anchor drift preprint, Sept 2026, doi 10.21203/rs.3.rs-10991704/v1: https://assets-eu.researchsquare.com/files/rs-10991704/v1_covered_022b8cff-b44c-4f18-b8c9-64048c7773e0.pdf
- iPhone LiDAR accuracy review: https://trinixways.com/blog/iphone-lidar-accuracy-2026
- Kim et al. 2022, Sensors 22(24), doi 10.3390/s22249873
- Luetzenburg, Kroon and Bjork, Scientific Reports 2021 (iPhone 12 Pro LiDAR accuracy)
- Dual-frequency iPhone GPS accuracy vs RTK: https://tractorgps.com/how-it-works/accuracy/
