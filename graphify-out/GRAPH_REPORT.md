# Graph Report - Agriculture hackathon  (2026-11-13)

## Corpus Check
- cluster-only mode - file stats not available

## Summary
- 1713 nodes · 4152 edges · 78 communities (54 shown, 24 thin omitted)
- Extraction: 94% EXTRACTED · 6% INFERRED · 0% AMBIGUOUS · INFERRED: 235 edges (avg confidence: 0.88)
- Token cost: 65,448 input · 1,130 output

## Graph Freshness
- Built from commit: `9b97e8f0`
- Run `git rev-parse HEAD` and compare to check if the graph is stale.
- Run `graphify update .` after code changes (no API cost).

## Community Hubs (Navigation)
- Odometry Health Monitoring
- Spray Dispatch Planning
- Web App API Client
- UWB Ranging Models
- Forecast Baseline Decision Cards
- Sensor Record Coding Keys
- iOS Sensor Health Monitor
- Demo Dataset Generation
- CitrusFarm Odometry Conversion
- iOS App Main View
- Jar Acoustic Impulse Counter
- Challenge 1 Gate Evaluation
- Complementary Filter Core
- Launcher Process Tests
- Navigation Sensitivity Evaluation
- VLM Place Recognition Tests
- Fusion and Range Filtering
- AR Session Management
- Acoustic Ranging Homing
- Wingbeat Model Training
- Arduino Serial Bridge
- Wingbeat Species Inference
- Fault Degradation Injection
- iOS Demo Controller
- Filter Trace Metrics
- Dataset Fetching Utilities
- Route Navigator
- Location and Motion Managers
- Wingbeat Data Prep Sidecar
- Decision Gate Tests
- iOS Swift Sources
- iOS Data Models
- Gate Application Logic
- End-to-End Ingest Tests
- Chirp Acoustic Homing
- Synthetic Sensor Trajectories
- Sidecar Cleanup Tests
- 3D Map Visualization
- KITTI Hotspot Navigation
- Integration Bridge E2E
- Code Index Tests
- AGHRI Dataset Conversion
- Hotspot Navigation Core
- Checkpoint Marker Generation
- Trajectory Error Metrics
- PocketNav Laptop Receiver
- Route Ordering and ENU
- Hotspot List Validation
- UWB Token Relay
- Code Index Queries
- Code Index Builder
- WebSocket Connection Handler
- Dispatch Dashboard UI
- Wingbeat Audio Features
- UWB Range Update Filter
- Gate Decision Scoring
- Wingbeat Sidecar HTTP Handler
- iOS Local Run Logger
- Token Relay HTTP Handlers
- Map3D Hotspot Adapter Tests
- Run Control Lifecycle
- JSONL Run Writer
- UWB Health Scoring
- UWB Token Store
- Navigation End-to-End Tests
- SIMD Transform Helpers
- Environment Setup Script
- UWB Record Validation
- Quaternion JSON Encoding
- End-to-End Test Script
- Index Build Script

## God Nodes (most connected - your core abstractions)
1. `CodingKeys` - 64 edges
2. `SynthesisConfig` - 37 edges
3. `ComplementaryFilter` - 35 edges
4. `run_filter()` - 34 edges
5. `FilterConfig` - 32 edges
6. `HealthMonitor` - 30 edges
7. `ARSessionManager` - 30 edges
8. `DemoController` - 29 edges
9. `synthesize_sensors()` - 29 edges
10. `UWBRangingManager` - 27 edges

## Surprising Connections (you probably didn't know these)
- `replay_drive()` --uses--> `Hotspot`  [INFERRED]
  server/integration-bridge/bridge.py → python/pocketnav/pocketnav/navigation.py
- `main()` --calls--> `load_organizer_csv()`  [INFERRED]
  datasets/aghri/eval_aghri.py → python/pocketnav/pocketnav/organizer.py
- `replay_drive()` --uses--> `Navigator`  [INFERRED]
  server/integration-bridge/bridge.py → python/pocketnav/pocketnav/navigation.py
- `main()` --calls--> `summarize()`  [INFERRED]
  datasets/citrusfarm/sensitivity.py → python/pocketnav/pocketnav/evaluate.py
- `run_filter()` --uses--> `ConsistencyConfig`  [INFERRED]
  python/pocketnav/pocketnav/evaluate.py → python/pocketnav/pocketnav/consistency.py

## Import Cycles
- None detected.

## Communities (78 total, 24 thin omitted)

### Community 0 - "Odometry Health Monitoring"
Cohesion: 0.06
Nodes (22): calibrate_consistency(), ConsistencyConfig, ConsistencyMonitor, odometry_healthy(), replay_consistency(), _clamp(), gps_score(), HealthConfig (+14 more)

### Community 1 - "Spray Dispatch Planning"
Cohesion: 0.06
Nodes (47): activity_fraction(), build_order_cards(), build_tasks(), can_transition(), compute_order(), compute_savings(), cost_per_m2_usd(), finalize_activity() (+39 more)

### Community 2 - "Web App API Client"
Cohesion: 0.06
Nodes (70): analyzeJar(), classifyWingbeat(), getForecast(), postAudio(), postJson(), analyzeClip(), clearMap(), connectSource() (+62 more)

### Community 3 - "UWB Ranging Models"
Cohesion: 0.05
Nodes (27): CodingKeys, direction, distanceM, edmActive, edmLocalSupported, edmPeerSupported, edmRequested, horizontalAngle (+19 more)

### Community 4 - "Forecast Baseline Decision Cards"
Cohesion: 0.06
Nodes (26): main(), build_decision_card(), recommend_action(), render_card_text(), tomato_price_eur_kg(), treatment_cost_eur(), add_pest_features(), to_model_matrix() (+18 more)

### Community 5 - "Sensor Record Coding Keys"
Cohesion: 0.04
Nodes (53): CodingKeys, accel, altM, appVersion, checkpointID, count, courseDeg, depthHealth (+45 more)

### Community 6 - "iOS Sensor Health Monitor"
Cohesion: 0.08
Nodes (18): HealthMonitor, .quarantined, .simulatedDead, HealthState, degraded, ok, quarantined, SourceKind (+10 more)

### Community 7 - "Demo Dataset Generation"
Cohesion: 0.08
Nodes (23): main(), make_placeholder(), count_audio(), _dms_to_deg(), ffprobe_json(), ingest(), iso(), latlon_to_enu() (+15 more)

### Community 8 - "CitrusFarm Odometry Conversion"
Cohesion: 0.10
Nodes (15): check_series(), estimate_yaw_offset(), load_gt(), load_odom_bag(), main(), odom_on_gt_grid(), parse_args(), rot2() (+7 more)

### Community 9 - "iOS App Main View"
Cohesion: 0.07
Nodes (20): ARPreviewView, ContentView, .body, .cameraPreview, .gpsSummary, .header, .healthBars, .honestyFooter (+12 more)

### Community 10 - "Jar Acoustic Impulse Counter"
Cohesion: 0.08
Nodes (17): analyze(), bandpass(), binned_envelope(), count_file(), count_impulses(), detect(), evaluate(), impulse_burst() (+9 more)

### Community 11 - "Challenge 1 Gate Evaluation"
Cohesion: 0.11
Nodes (14): calibrate_sigma(), calibration_coverage(), drop_loop_closures(), run_scenario(), sample_targets(), segment_of(), segment_sort_key(), Target (+6 more)

### Community 12 - "Complementary Filter Core"
Cohesion: 0.16
Nodes (7): _run_odometry_trace(), run_filter(), ComplementaryFilter, FilterConfig, TestFilterCovarianceIsotropic, TestFusion, TestDirectionFix

### Community 13 - "Launcher Process Tests"
Cohesion: 0.11
Nodes (8): alive(), free_port(), LauncherTests, Map3dServedTests, PortDefaultTests, _up(), wait_for(), WingbeatE2EBlockedTests

### Community 14 - "Navigation Sensitivity Evaluation"
Cohesion: 0.12
Nodes (13): main(), SensorStreams, run_all(), RunResult, summarize(), export_example(), _interp_to_grid(), load_organizer_csv() (+5 more)

### Community 15 - "VLM Place Recognition Tests"
Cohesion: 0.10
Nodes (12): TestCost, TestGate, TestMockPath, TestParseFix, build_prompt(), call_vlm(), cost_usd(), encode_image_b64() (+4 more)

### Community 16 - "Fusion and Range Filtering"
Cohesion: 0.12
Nodes (7): CVFilter, main(), simulate_cv(), apply_direction_fix(), main(), simulate_dead_drive(), TestSimulations

### Community 17 - "AR Session Management"
Cohesion: 0.13
Nodes (4): ARSessionManager, Capabilities, CheckpointDetection, FrameSample

### Community 18 - "Acoustic Ranging Homing"
Cohesion: 0.11
Nodes (10): detect_beeps(), homing_trial(), main(), make_chirp(), simulate_two_way_ranging(), interval(), TestChirp, TestDetection (+2 more)

### Community 19 - "Wingbeat Model Training"
Cohesion: 0.09
Nodes (6): evaluate(), load_manifest(), main(), MelDataset, train_one_seed(), WingbeatCNN

### Community 20 - "Arduino Serial Bridge"
Cohesion: 0.11
Nodes (14): append_log(), find_serial_port(), handle_line(), main(), make_handler(), do_GET(), _send_json(), _send_status_page() (+6 more)

### Community 21 - "Wingbeat Species Inference"
Cohesion: 0.12
Nodes (11): load_ensemble(), load_model(), main(), predict_wav(), build_parser(), _classify_in(), decode_to_wav(), dominant_frequency() (+3 more)

### Community 22 - "Fault Degradation Injection"
Cohesion: 0.19
Nodes (7): DegradationWindow, inject_degradation(), Scenario, run_experiment(), TestFaultInjection, TestDegradation, TestEndToEnd

### Community 24 - "Filter Trace Metrics"
Cohesion: 0.11
Nodes (8): detection_latency(), horizontal_error(), run_trace(), Trace, err95_m(), TestDetectionLatency, TestErr95, TestIntervalMultiplier

### Community 25 - "Dataset Fetching Utilities"
Cohesion: 0.15
Nodes (10): _png_chunk(), write_png_gray(), fetch_entry(), fetch_range(), fetch_range_fresh(), get_central_directory(), main(), NoRedirect (+2 more)

### Community 26 - "Route Navigator"
Cohesion: 0.22
Nodes (4): Navigator, _hotspot(), TestNavigator, replay_drive()

### Community 28 - "Wingbeat Data Prep Sidecar"
Cohesion: 0.12
Nodes (6): main(), run_with_models.sh script, WINGBEAT_SIDECAR_URL, local_lan_ip(), main(), make_self_signed_cert()

### Community 29 - "Decision Gate Tests"
Cohesion: 0.16
Nodes (3): decide_gate(), TestDecideGate, TestGpsQuarantineRule

### Community 30 - "iOS Swift Sources"
Cohesion: 0.13
Nodes (9): body(), check(), json(), CoreLocation, CoreMotion, Foundation, NearbyInteraction, simd (+1 more)

### Community 31 - "iOS Data Models"
Cohesion: 0.31
Nodes (12): CheckpointRecord, DepthHealth, Envelope, EventRecord, GPSRecord, HealthRecord, IMURecord, MessageType (+4 more)

### Community 32 - "Gate Application Logic"
Cohesion: 0.21
Nodes (5): apply_gate(), GateConfig, TestApplyGate, TestApplyGateGpsIdentity, TestToleranceVariant

### Community 33 - "End-to-End Ingest Tests"
Cohesion: 0.18
Nodes (11): main(), post_clip(), truth_from_name(), check(), dms_rational(), local_dt(), main(), make_photo() (+3 more)

### Community 34 - "Chirp Acoustic Homing"
Cohesion: 0.17
Nodes (5): Chirp, ChirpRanging, detectBeeps(), rangeFromIntervals(), AVFoundation

### Community 35 - "Synthetic Sensor Trajectories"
Cohesion: 0.21
Nodes (7): SynthesisConfig, synthesize_sensors(), synthetic_trajectory(), TestCalibrationAndTargets, TestOdometryTrace, TestDatasets, TestOrganizerRoundtrip

### Community 36 - "Sidecar Cleanup Tests"
Cohesion: 0.19
Nodes (4): classify(), CleanupTests, PortDefaultTests, tone_wav()

### Community 37 - "3D Map Visualization"
Cohesion: 0.19
Nodes (16): animate(), buildList(), buildScene(), copyWaypoint(), fallbackCopy(), fmtTime(), latToTileY(), loadOsmGround() (+8 more)

### Community 38 - "KITTI Hotspot Navigation"
Cohesion: 0.18
Nodes (7): main(), find_kitti_poses(), load_kitti_poses(), main(), print_report(), run_nav_once(), write_nav_outputs()

### Community 39 - "Integration Bridge E2E"
Cohesion: 0.18
Nodes (8): adapt_file(), adapt_hotspot(), Check, e2e_run(), http_json(), level_tier_consistent(), main(), slugify_species()

### Community 41 - "AGHRI Dataset Conversion"
Cohesion: 0.18
Nodes (5): convert_sequence(), load_occlusions(), main(), occlusion_at(), main()

### Community 42 - "Hotspot Navigation Core"
Cohesion: 0.20
Nodes (7): Hotspot, HotspotList, HotspotStatus, load_hotspots_with_fallback(), load_map3d_hotspots(), _parse_time(), write_spray_events()

### Community 43 - "Checkpoint Marker Generation"
Cohesion: 0.23
Nodes (9): generate_aruco(), generate_stdlib(), _is_asymmetric(), main(), make_pattern(), render_png(), _rotated(), write_html() (+1 more)

### Community 44 - "Trajectory Error Metrics"
Cohesion: 0.17
Nodes (4): HealthState, ate_metrics(), rpe_metrics(), TestMetrics

### Community 45 - "PocketNav Laptop Receiver"
Cohesion: 0.25
Nodes (7): _client_frame(), lan_ip(), main(), PocketNavServer, run_server(), selftest(), status_loop()

### Community 46 - "Route Ordering and ENU"
Cohesion: 0.19
Nodes (4): enu_to_latlon(), latlon_to_enu(), order_route(), TestRouteOrdering

### Community 47 - "Hotspot List Validation"
Cohesion: 0.30
Nodes (5): HotspotError, load_hotspot_list(), _hs_dict(), TestLoader, _write_list()

### Community 48 - "UWB Token Relay"
Cohesion: 0.20
Nodes (5): lan_ip(), main(), run_server(), selftest(), ThreadingServer

### Community 49 - "Code Index Queries"
Cohesion: 0.31
Nodes (11): cmd_callees(), cmd_callers(), cmd_def(), cmd_docs(), cmd_file(), cmd_search(), cmd_stats(), fmt_loc() (+3 more)

### Community 50 - "Code Index Builder"
Cohesion: 0.23
Nodes (7): build_index(), collect_files(), is_skipped_dir(), main(), python_symbols_and_calls(), visit(), regex_symbols()

### Community 52 - "Dispatch Dashboard UI"
Cohesion: 0.41
Nodes (11): api(), esc(), ledger, money(), post(), refresh(), render(), renderLedger() (+3 more)

### Community 53 - "Wingbeat Audio Features"
Cohesion: 0.24
Nodes (4): load_wav_mono(), logmel_window(), mel_batch(), windows_from_audio()

### Community 55 - "Gate Decision Scoring"
Cohesion: 0.31
Nodes (3): score_decisions(), GateDecision, TestScoreDecisions

### Community 58 - "Token Relay HTTP Handlers"
Cohesion: 0.33
Nodes (6): make_handler(), do_GET(), do_POST(), _reject(), _send_json(), validate_token_post()

### Community 59 - "Map3D Hotspot Adapter Tests"
Cohesion: 0.58
Nodes (3): _map3d_doc(), _map3d_hs(), TestMap3dAdapter

### Community 66 - "Environment Setup Script"
Cohesion: 0.83
Nodes (3): say_miss(), say_ok(), setup.sh script

## Knowledge Gaps
- **93 isolated node(s):** `.logFileURL`, `WINGBEAT_SIDECAR_URL`, `direction`, `distanceM`, `edmActive` (+88 more)
  These have ≤1 connection - possible missing edges. (Counts symbols only; 560 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **24 thin communities (<3 nodes) omitted from report** - run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `HealthMonitor` connect `Odometry Health Monitoring` to `Complementary Filter Core`, `Fault Degradation Injection`, `Navigation Sensitivity Evaluation`, `Trajectory Error Metrics`?**
  _High betweenness centrality (0.039) - this node is a cross-community bridge._
- **What connects `.logFileURL`, `WINGBEAT_SIDECAR_URL`, `direction` to the rest of the system?**
  _93 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Should `Odometry Health Monitoring` be split into smaller, more focused modules?**
  _Cohesion score 0.05880665519219736 - nodes in this community are weakly interconnected._
- **Why does `apply_range_update()` connect `UWB Range Update Filter` to `Fusion and Range Filtering`, `Complementary Filter Core`?**
  _High betweenness centrality (0.014) - this node is a cross-community bridge._
- **Should `Spray Dispatch Planning` be split into smaller, more focused modules?**
  _Cohesion score 0.05570611261668172 - nodes in this community are weakly interconnected._
- **Why does `uwb_health_score()` connect `UWB Health Scoring` to `Fusion and Range Filtering`?**
  _High betweenness centrality (0.014) - this node is a cross-community bridge._
- **Should `Web App API Client` be split into smaller, more focused modules?**
  _Cohesion score 0.06450617283950617 - nodes in this community are weakly interconnected._