# Graph Report - final  (2026-11-14)

## Corpus Check
- cluster-only mode — file stats not available

## Summary
- 6485 nodes · 14488 edges · 287 communities (233 shown, 54 thin omitted)
- Extraction: 92% EXTRACTED · 8% INFERRED · 0% AMBIGUOUS · INFERRED: 1229 edges (avg confidence: 0.87)
- Token cost: 0 input · 0 output

## Graph Freshness
- Built from commit: `84469037`
- Run `git rev-parse HEAD` and compare to check if the graph is stale.
- Run `graphify update .` after code changes (no API cost).

## Community Hubs (Navigation)
- Community 0
- Community 1
- Community 2
- Community 3
- Community 4
- Community 5
- Community 6
- Community 7
- Community 8
- Community 9
- Community 10
- Community 11
- Community 12
- Community 13
- Community 14
- Community 15
- Community 16
- Community 17
- Community 18
- Community 19
- Community 20
- Community 21
- Community 22
- Community 23
- Community 24
- Community 25
- Community 26
- Community 27
- Community 28
- Community 29
- Community 30
- Community 32
- Community 33
- Community 34
- Community 35
- Community 36
- Community 37
- Community 38
- Community 40
- Community 41
- Community 42
- Community 43
- Community 44
- Community 45
- Community 46
- Community 47
- Community 48
- Community 49
- Community 50
- Community 51
- Community 52
- Community 53
- Community 54
- Community 55
- Community 56
- Community 57
- Community 58
- Community 59
- Community 60
- Community 61
- Community 62
- Community 63
- Community 64
- Community 65
- Community 66
- Community 67
- Community 68
- Community 70
- Community 71
- Community 73
- Community 74
- Community 75
- Community 76
- Community 77
- Community 78
- Community 80
- Community 81
- Community 82
- Community 83
- Community 84
- Community 85
- Community 86
- Community 87
- Community 88
- Community 89
- Community 90
- Community 91
- Community 92
- Community 93
- Community 94
- Community 95
- Community 96
- Community 97
- Community 98
- Community 99
- Community 100
- Community 101
- Community 102
- Community 103
- Community 104
- Community 105
- Community 106
- Community 107
- Community 108
- Community 109
- Community 110
- Community 111
- Community 112
- Community 113
- Community 114
- Community 115
- Community 116
- Community 117
- Community 118
- Community 119
- Community 120
- Community 121
- Community 122
- Community 123
- Community 124
- Community 125
- Community 126
- Community 127
- Community 128
- Community 129
- Community 130
- Community 131
- Community 132
- Community 133
- Community 134
- Community 135
- Community 136
- Community 137
- Community 138
- Community 139
- Community 140
- Community 141
- Community 142
- Community 143
- Community 144
- Community 145
- Community 146
- Community 147
- Community 148
- Community 149
- Community 150
- Community 151
- Community 152
- Community 153
- Community 154
- Community 155
- Community 156
- Community 157
- Community 158
- Community 159
- Community 160
- Community 161
- Community 162
- Community 163
- Community 164
- Community 166
- Community 167
- Community 168
- Community 169
- Community 170
- Community 171
- Community 172
- Community 173
- Community 174
- Community 175
- Community 176
- Community 177
- Community 178
- Community 179
- Community 180
- Community 181
- Community 182
- Community 183
- Community 184
- Community 187
- Community 188
- Community 189
- Community 190
- Community 191
- Community 192
- Community 193
- Community 194
- Community 201
- Community 202
- Community 203
- Community 204
- Community 205
- Community 211
- Community 212
- Community 213
- Community 214
- Community 215
- Community 216
- Community 217
- Community 218
- Community 219
- Community 220
- Community 221
- Community 222
- Community 223
- Community 224
- Community 225
- Community 226
- Community 227
- Community 228
- Community 229
- Community 230
- Community 231
- Community 232
- Community 233
- Community 234
- Community 235
- Community 236
- Community 237
- Community 238
- Community 239
- Community 240
- Community 241
- Community 242
- Community 243
- Community 244
- Community 245
- Community 246
- Community 247
- Community 248
- Community 249
- Community 250
- Community 251
- Community 252
- Community 253
- Community 254
- Community 255
- Community 256
- Community 257
- Community 258
- Community 259
- Community 260
- Community 261
- Community 262
- Community 263
- Community 264
- Community 265
- Community 266
- Community 267
- Community 268
- Community 269
- Community 270
- Community 271
- Community 272
- Community 273
- Community 274
- Community 275
- Community 276
- Community 278
- Community 279
- Community 280
- Community 281
- Community 282
- Community 283
- Community 284

## God Nodes (most connected - your core abstractions)
1. `CodingKeys` - 64 edges
2. `FakeClock` - 64 edges
3. `StateMachine` - 62 edges
4. `SimWorld` - 58 edges
5. `fresh_inputs()` - 46 edges
6. `FakeMega` - 45 edges
7. `DemoController` - 44 edges
8. `format_observation()` - 44 edges
9. `QACase` - 43 edges
10. `SynthesisConfig` - 41 edges

## Surprising Connections (you probably didn't know these)
- `End to end run on demo data, 28 of 28 checks pass` --references--> `Navigator`  [INFERRED]
  docs/INTEGRATION.md → python/pocketnav/pocketnav/navigation.py
- `D1. The map3d hotspot contract is the single source of truth` --references--> `load_map3d_hotspots()`  [INFERRED]
  docs/INTEGRATION.md → python/pocketnav/pocketnav/navigation.py
- `Open gaps, with owners` --references--> `load_map3d_hotspots()`  [INFERRED]
  docs/INTEGRATION.md → python/pocketnav/pocketnav/navigation.py
- `What each piece is` --references--> `synthesize_sensors()`  [INFERRED]
  web/sim/README.md → python/pocketnav/pocketnav/datasets.py
- `What each piece is` --references--> `run_trace()`  [INFERRED]
  web/sim/README.md → python/pocketnav/pocketnav/challenge1.py

## Import Cycles
- None detected.

## Communities (287 total, 54 thin omitted)

### Community 0 - "Community 0"
Cohesion: 0.09
Nodes (10): _clamp(), gps_score(), HealthMonitor, HealthState, lidar_score(), SourceHealth, vio_score(), TestHealthHold (+2 more)

### Community 1 - "Community 1"
Cohesion: 0.12
Nodes (21): Open gaps, with owners, build_order_cards(), build_tasks(), can_transition(), compute_order(), compute_savings(), cost_per_m2_usd(), tier_for_pressure() (+13 more)

### Community 2 - "Community 2"
Cohesion: 0.06
Nodes (77): analyzeJar(), classifyWingbeat(), getForecast(), postAudio(), postJson(), analyzeClip(), clearMap(), connectSource() (+69 more)

### Community 3 - "Community 3"
Cohesion: 0.04
Nodes (53): CodingKeys, accel, altM, appVersion, checkpointID, count, courseDeg, depthHealth (+45 more)

### Community 4 - "Community 4"
Cohesion: 0.15
Nodes (8): main(), to_model_matrix(), leave_one_team_out(), _make_gbm(), _make_ridge(), _metrics(), train_final_models(), write_metrics_markdown()

### Community 5 - "Community 5"
Cohesion: 0.10
Nodes (9): detect_beeps(), make_chirp(), simulate_two_way_ranging(), interval(), TestChirp, TestDetection, TestHoming, TestInputBounds (+1 more)

### Community 6 - "Community 6"
Cohesion: 0.15
Nodes (13): HealthMonitor, .quarantined, .simulatedDead, HealthState, degraded, ok, quarantined, SourceKind (+5 more)

### Community 7 - "Community 7"
Cohesion: 0.12
Nodes (11): _dms_to_deg(), iso(), load_sidecar(), log(), main(), make_web_photo(), parse_exif_datetime(), poisson_ci_95() (+3 more)

### Community 8 - "Community 8"
Cohesion: 0.10
Nodes (15): check_series(), estimate_yaw_offset(), load_gt(), load_odom_bag(), main(), odom_on_gt_grid(), parse_args(), rot2() (+7 more)

### Community 9 - "Community 9"
Cohesion: 0.14
Nodes (8): Models (DESIGN), main(), evaluate(), load_manifest(), main(), MelDataset, train_one_seed(), WingbeatCNN

### Community 10 - "Community 10"
Cohesion: 0.09
Nodes (14): Protocol A: one-phone echo (after a capture path exists), Rules for every recording, analyze(), bandpass(), binned_envelope(), count_file(), count_impulses(), detect() (+6 more)

### Community 11 - "Community 11"
Cohesion: 0.07
Nodes (20): calibrate_sigma(), sample_targets(), scenario_seed(), segment_sort_key(), validate_schedule(), _canonical(), existing_outputs(), fmt_rate() (+12 more)

### Community 12 - "Community 12"
Cohesion: 0.09
Nodes (13): _run_odometry_trace(), run_filter(), ComplementaryFilter, FilterConfig, TestFilterCovarianceIsotropic, TestFusion, apply_direction_fix(), apply_range_update() (+5 more)

### Community 13 - "Community 13"
Cohesion: 0.14
Nodes (7): alive(), free_port(), LauncherTests, Map3dServedTests, _up(), wait_for(), WingbeatE2EBlockedTests

### Community 14 - "Community 14"
Cohesion: 0.06
Nodes (35): main(), main(), odometry_healthy(), find_kitti_poses(), load_kitti_poses(), SensorStreams, SynthesisConfig, synthesize_sensors() (+27 more)

### Community 15 - "Community 15"
Cohesion: 0.18
Nodes (6): closed_by_server(), connect(), envelope(), frame(), frame_header(), ReceiverTrustTest

### Community 16 - "Community 16"
Cohesion: 0.10
Nodes (11): TestCost, TestGate, TestMockPath, TestParseFix, build_prompt(), call_vlm(), cost_usd(), encode_image_b64() (+3 more)

### Community 17 - "Community 17"
Cohesion: 0.12
Nodes (5): ARSessionManager, Capabilities, CheckpointDetection, FrameSample, UIKit

### Community 18 - "Community 18"
Cohesion: 0.12
Nodes (34): announce(), applyScenario(), buildTimeline(), currentSample(), FAULT_WORDS, faultLabel(), fetchJson(), fmtM() (+26 more)

### Community 19 - "Community 19"
Cohesion: 0.09
Nodes (15): LocalAssistantEngine, LocalAssistantState, LocalAssistantView, .body, LocalTokenizer, .bosToken, .eosToken, .unknownToken (+7 more)

### Community 20 - "Community 20"
Cohesion: 0.11
Nodes (15): append_log(), find_serial_port(), handle_line(), main(), make_handler(), do_GET(), _send_json(), _send_status_page() (+7 more)

### Community 21 - "Community 21"
Cohesion: 0.24
Nodes (7): load_ensemble(), load_model(), main(), build_parser(), _classify_in(), decode_to_wav(), main()

### Community 22 - "Community 22"
Cohesion: 0.04
Nodes (26): SimWorld, FakeTransport, open_transport(), hash_tree(), TestFrozen, Boom, raiser(), TestL1TickGuards (+18 more)

### Community 23 - "Community 23"
Cohesion: 0.13
Nodes (4): DemoController, .logFileURL, .role, LocalLogger

### Community 24 - "Community 24"
Cohesion: 0.09
Nodes (9): cases, els, FakeAudioContext, getElementById(), identify(), makeEl(), node(), settle() (+1 more)

### Community 25 - "Community 25"
Cohesion: 0.08
Nodes (33): _check_bearing(), _check_gate(), _check_health(), _check_pose(), _check_sonar(), Config, _fresh_time(), Output (+25 more)

### Community 26 - "Community 26"
Cohesion: 0.10
Nodes (10): auditTrace(), calibration(), count(), GEOMETRY_BUDGET, gpsOut(), HEAD_INDEX, MAX_LOCAL_M, MIN_ROW_SPACING_M (+2 more)

### Community 27 - "Community 27"
Cohesion: 0.08
Nodes (6): .runControls, LocationManager, MotionManager, ToolsOpenRows, CoreLocation, CoreMotion

### Community 28 - "Community 28"
Cohesion: 0.12
Nodes (9): run_with_models.sh script, WINGBEAT_SIDECAR_URL, local_lan_ip(), main(), make_self_signed_cert(), sidecar_alive(), main(), post_clip() (+1 more)

### Community 29 - "Community 29"
Cohesion: 0.13
Nodes (5): decide_gate(), TestDecideGate, TestGpsQuarantineRule, web/sim data: UIUC site and SYNTHETIC replays, What each piece is

### Community 30 - "Community 30"
Cohesion: 0.08
Nodes (12): CancellationCheck, require(), check(), RoverLogicInfo, ARKit, CoreHaptics, Foundation, NearbyInteraction (+4 more)

### Community 32 - "Community 32"
Cohesion: 0.11
Nodes (24): runs-on, steps, jobs, cpu-ml, repo, suites, name, on (+16 more)

### Community 33 - "Community 33"
Cohesion: 0.12
Nodes (24): aggregate_by_source(), atomic_write_bytes(), choose_threshold(), class_weights(), clip_prediction_rows(), clip_quality_reason(), cnn_scores(), create_new_out_dir() (+16 more)

### Community 34 - "Community 34"
Cohesion: 0.12
Nodes (7): Accelerate, OnDeviceAudioError, OnDeviceAudioFeatures, Parameters, OnDeviceAudioModel, OnDeviceAudioResult, CoreML

### Community 35 - "Community 35"
Cohesion: 0.14
Nodes (14): attribution_key(), _check_url(), fetch(), job(), fetch_tree(), git_blob_sha1(), http_get(), _is_int() (+6 more)

### Community 36 - "Community 36"
Cohesion: 0.08
Nodes (18): AudioBench, AudioBenchView, .body, CaptureError, .errorDescription, message, AudioBenchPolicy, AudioBenchSamples (+10 more)

### Community 37 - "Community 37"
Cohesion: 0.05
Nodes (27): _envelope_ok(), JsonlFileFeed, JsonlTail, _parse(), PhoneFeedBase, RecordFeed, ScriptedBearingFeed, ScriptedFeed (+19 more)

### Community 38 - "Community 38"
Cohesion: 0.05
Nodes (42): 0:00 to 0:20, ASK, Aritro, 0:20 to 0:50, DATA, the jars live, Phone 1 (16 Pro), 0:50 to 1:10, MODEL, the 3D map, laptop, 1:10 to 2:05, THE SCORED CORE, the gate and the eval, laptop, 1. The localization core: the integrity layer (the hero), 2:05 to 3:55, INSIGHT and DECISION, the queue, the drive, and judge picks the kill, 2. The decision gate: TREAT / HOLD / STOP (the scored core), 3:55 to 4:20, THE RECEIPT, the treatment ledger, teammate on the laptop (+34 more)

### Community 40 - "Community 40"
Cohesion: 0.09
Nodes (19): build_index(), collect_files(), is_skipped_dir(), main(), python_symbols_and_calls(), visit(), regex_symbols(), cmd_callees() (+11 more)

### Community 41 - "Community 41"
Cohesion: 0.05
Nodes (27): LaneBandMode, metric, rows, LaneGrid, LaneReading, .displayDistance, .displayNumber, .effectiveDistance (+19 more)

### Community 42 - "Community 42"
Cohesion: 0.12
Nodes (16): BiteCount Auto integration, Contract decisions, D1. The map3d hotspot contract is the single source of truth, D2. The caution ring is S_p at the operating speed, 1.70 m, D3. Dispatch is the task authority on the live path, D4. One frame origin for the whole system, D5. Treatment area is the pin uncertainty circle, D6. Inhibit transport for the weekend is HTTP POST (+8 more)

### Community 43 - "Community 43"
Cohesion: 0.12
Nodes (6): finite_numbers(), GroundTruthIsolationTests, load(), point_in_polygon(), ReplayTests, SiteTests

### Community 44 - "Community 44"
Cohesion: 0.07
Nodes (12): uwbDirectionToWorld(), UWBEDMStatus, UWBMeasurement, UWBQuality, degraded, high, unavailable, UWBQualityEstimator (+4 more)

### Community 45 - "Community 45"
Cohesion: 0.14
Nodes (7): body(), check(), HangingProtocol, hangingSession(), json(), next(), resp()

### Community 46 - "Community 46"
Cohesion: 0.06
Nodes (28): Data flow, with file paths and endpoints, enu_to_latlon(), Hotspot, HotspotError, HotspotList, HotspotStatus, latlon_to_enu(), load_hotspot_list() (+20 more)

### Community 47 - "Community 47"
Cohesion: 0.14
Nodes (12): adapt_file(), adapt_hotspot(), arrival_within_tolerance(), Check, e2e_run(), consume_outbox(), http_json(), level_tier_consistent() (+4 more)

### Community 48 - "Community 48"
Cohesion: 0.11
Nodes (12): lan_ip(), main(), make_handler(), do_GET(), do_POST(), _reject(), _send_json(), run_server() (+4 more)

### Community 49 - "Community 49"
Cohesion: 0.06
Nodes (34): A1. "Mankin showed in 2000 that you cannot tell species apart by feeding sound. Your whole idea is 26 years old and already disproven.", A2. "Bick already built this. She has a patent, a startup, and 27 species. What did two freshmen add?", A3. "Your phone cannot hear through soil. Soil attenuates sound at 600 dB per meter. Your whole pitch is physically impossible.", A4. "A crunch is a crunch. How do you know the impulses you count are insects and not the building settling, or the fan, or someone bumping the table?", A5. "Insects are not active all the time. Mankin said activity is highly variable. Your counter will read zero half the time even when the jar is infested.", A6. "Your wingbeat accuracy of 89 to 97 percent is from lab recordings. In a real greenhouse with fans running, what is your accuracy?", B1. "A-SPIDS already does your jar mode, with 100 percent detection and zero false alarms, published in 2026. You rebuilt it worse, on a phone.", B2. "HumBug already built a phone mosquito app in 2021. Your wingbeat mode is a five-year-old idea." (+26 more)

### Community 50 - "Community 50"
Cohesion: 0.16
Nodes (5): _Base, _run(), TestMalformedMetadata, TestSequence01Caveat, TestUnknownInputLabels

### Community 51 - "Community 51"
Cohesion: 0.12
Nodes (12): _client_frame(), _is_num(), _is_opt_bool(), lan_ip(), main(), PocketNavServer, run_server(), RunWriter (+4 more)

### Community 52 - "Community 52"
Cohesion: 0.29
Nodes (14): CheckpointRecord, DepthHealth, Envelope, EventRecord, GPSRecord, HealthRecord, IMURecord, MessageType (+6 more)

### Community 53 - "Community 53"
Cohesion: 0.06
Nodes (32): 0:00 to 0:25, ASK, Aritro, 0:25 to 1:00, DATA, the jars live, 16 Pro, 10. Where the numbers live (for the slides), 1:00 to 1:35, MODEL, the 3D map and the gate, laptop, 1:35 to 2:30, EVAL, the scored core, laptop, 1. Hour-by-hour schedule, Friday 10:30pm to Sunday 12:00pm, 2:30 to 3:30, LIVE PROOF, the cart drive and judge picks the kill, 2. Per-person checklists, in dependency order (+24 more)

### Community 54 - "Community 54"
Cohesion: 0.11
Nodes (26): Stream schema, canvasTex(), createScene(), addLabel(), applyPose(), awayTheta(), buildBuildings(), buildCourse() (+18 more)

### Community 55 - "Community 55"
Cohesion: 0.06
Nodes (16): FakeClock, FakeMega, SyntheticPhone, PingRaises, TrimsSpaces, decisions(), lines(), TestFakeMega (+8 more)

### Community 56 - "Community 56"
Cohesion: 0.18
Nodes (17): animate(), buildList(), buildScene(), copyWaypoint(), fallbackCopy(), el(), fmtTime(), latToTileY() (+9 more)

### Community 57 - "Community 57"
Cohesion: 0.15
Nodes (7): API names to verify on the first Xcode build, ARPreviewView, .cameraPreview, simd_float4x4, .translation, ARPreviewView, .cameraCard

### Community 58 - "Community 58"
Cohesion: 0.05
Nodes (26): main(), expectations(), main(), main(), ask(), feedback(), main(), rank() (+18 more)

### Community 59 - "Community 59"
Cohesion: 0.13
Nodes (10): buildTargets(), buildImagery(), self, updateInstruments(), esc(), originOf(), renderAttribution(), renderDataOnlySummary() (+2 more)

### Community 60 - "Community 60"
Cohesion: 0.07
Nodes (28): Battery and thermal, BiteCount Auto: three-phone distributed architecture, Build order NOW, Saturday, in priority order, Build order, Saturday, in priority order (SUPERSEDED, kept for history; current order is in the new sections above), Check first, Saturday, 30 minutes, Cut rule, Failure modes NOW, and the fallback, Failure modes per phone, and the fallback (SUPERSEDED, kept for history; current failure modes are in the new sections above) (+20 more)

### Community 61 - "Community 61"
Cohesion: 0.05
Nodes (30): generate_aruco(), generate_stdlib(), _is_asymmetric(), main(), make_pattern(), _png_chunk(), render_png(), _rotated() (+22 more)

### Community 62 - "Community 62"
Cohesion: 0.06
Nodes (38): excluded_pool(), later_pairs(), main(), run(), crop(), get_model(), answered_mask(), app_logits() (+30 more)

### Community 63 - "Community 63"
Cohesion: 0.06
Nodes (9): fixture_rows(), make_row(), ManifestChecks, ModelAndPolicyChecks, QualityGuardChecks, SyntheticTrainSmoke, tone(), WaveformAndFeatureChecks (+1 more)

### Community 64 - "Community 64"
Cohesion: 0.12
Nodes (23): active_task(), complete_task(), dispatch_task(), find_task(), fresh_state(), handle_arrival(), handle_nav_failure(), Handler (+15 more)

### Community 65 - "Community 65"
Cohesion: 0.13
Nodes (11): decide(), sha256_file(), checked_features(), export(), frontend_parameters(), operational_decision(), package_files(), validate() (+3 more)

### Community 66 - "Community 66"
Cohesion: 0.83
Nodes (3): say_miss(), say_ok(), setup.sh script

### Community 67 - "Community 67"
Cohesion: 0.07
Nodes (26): 10. UWB via NearbyInteraction, 11. NFC ground checkpoints via CoreNFC, 12. BLE beacons as landmarks, 13. Neural Engine plus CoreML on-device inference, 14. SoundAnalysis on-device sound classification, 15. Vision framework on-device ML, 16. Object Capture and photogrammetry on iOS, 17. WeatherKit sun position data for the sun compass (+18 more)

### Community 68 - "Community 68"
Cohesion: 0.13
Nodes (15): Bibliography, Completed local run, ESC-50: a useful immediate benchmark with restricted scope, Executive summary, Illinois crop relevance and the missing species labels, Illinois pest audio: evidence, local training, and limits, InsectSound1000: actual pest audio, specialized laboratory hardware, Introduction (+7 more)

### Community 70 - "Community 70"
Cohesion: 0.05
Nodes (14): EnergyTrigger, MicAudioSource, MicUnavailable, SyntheticAudioSource, TriggerEvent, SyntheticStream, FakeSoundDevice, MicFeeder (+6 more)

### Community 73 - "Community 73"
Cohesion: 0.11
Nodes (6): check(), HardwareSerial, baud, out, main(), Print

### Community 74 - "Community 74"
Cohesion: 0.05
Nodes (30): CartEvent, captureStarted, captureStopped, guidanceChanged, .kind, sourceQuarantined, sourceRecovered, CueKind (+22 more)

### Community 75 - "Community 75"
Cohesion: 0.09
Nodes (21): Arduino IDE setup (MacBook), Common ground, Confirmed inventory, Endpoints, ESP32-CAM radio and second eye, Files, FTDI programming steps, In-person checklist (Saturday) (+13 more)

### Community 76 - "Community 76"
Cohesion: 0.10
Nodes (20): 0:00 to 0:25, ASK, Aritro, 0:25 to 1:05, DATA, the jars live, Phone 1, 1:05 to 1:40, MODEL, the 3D map, laptop, 1:40 to 2:20, MODEL at scale, the South Farms sim, laptop, 2:20 to 3:20, INSIGHT and DECISION, the queue and the drive, 3:20 to 4:00, DECISION, the spray inhibit moment, the showstopper, 4:00 to 4:25, ORDER and the receipt, teammate on the laptop, 4:25 to 4:55, DEPLOYMENT and the honesty slide (+12 more)

### Community 77 - "Community 77"
Cohesion: 0.12
Nodes (15): CodingKeys, direction, distanceM, edmActive, edmLocalSupported, edmPeerSupported, edmRequested, horizontalAngle (+7 more)

### Community 78 - "Community 78"
Cohesion: 0.14
Nodes (13): author, description, name, path, author, description, name, path (+5 more)

### Community 80 - "Community 80"
Cohesion: 0.06
Nodes (11): record(), recordJSON(), require(), SourcesOnly, PairingLink, link(), loadPairingFixtures(), PairingContractTests (+3 more)

### Community 81 - "Community 81"
Cohesion: 0.10
Nodes (19): BiteCount claim check: every claim in the teammate explainer, verified or corrected, Claim 10: "The real version uses a small contact microphone clipped to the plant stem, a piezo disc that costs about 3 dollars, wired to the phone. The plant itself carries the vibration up from the roots.", Claim 11: "A researcher named Emily Bick at Wisconsin built the research version of this, a 120 dollar device, and it counts bites on the roots.", Claim 12: "Corn rootworm alone costs over 1 billion dollars a year.", Claim 13: "The same core hears mosquitoes, grain pests, and plant vibrations.", Claim 14: "A phone plus a 3 dollar sensor replaces lab equipment and calendar spraying.", Claim 15: "The decision card: spray this product here, skip that zone, save this much money, and here is how we know the last spray worked.", Claim 16: "We never claim the phone can name a soil pest species from its chewing sound, because the published research says it cannot." (+11 more)

### Community 82 - "Community 82"
Cohesion: 0.11
Nodes (18): Connecting to the phone, full chain, Expected signal quality, How it works, in one paragraph, How to identify the contacts on a solder-type TRRS plug, Mounting the disc on a plant stem, Must have (the basic build), Nice to have (the soldered build), Parts list (+10 more)

### Community 83 - "Community 83"
Cohesion: 0.16
Nodes (7): build_decision_card(), recommend_action(), render_card_text(), tomato_price_eur_kg(), treatment_cost_eur(), run_pest_scenario(), load_resid_std()

### Community 84 - "Community 84"
Cohesion: 0.12
Nodes (12): evidence, html, ids, root, source, Commands (repo root), here, irregular (+4 more)

### Community 85 - "Community 85"
Cohesion: 0.15
Nodes (5): ConnectionState, connected, connecting, disconnected, StreamClient

### Community 86 - "Community 86"
Cohesion: 0.06
Nodes (31): candidates(), main(), notice(), write_all(), write_logmel(), write_notice(), write_pcm(), write_pcm_abstain() (+23 more)

### Community 87 - "Community 87"
Cohesion: 0.06
Nodes (31): _band(), clip(), generate(), _logu(), write_split(), homing_trial(), main(), predict_wav() (+23 more)

### Community 88 - "Community 88"
Cohesion: 0.26
Nodes (10): feature_code_sha256(), infer_file(), logmel(), prepare_waveform(), prepared_features(), read_audio(), to_mono(), wave() (+2 more)

### Community 89 - "Community 89"
Cohesion: 0.30
Nodes (10): check(), expect_reject(), fresh(), post(), read(), snapshot(), test_accept_bounded(), test_http() (+2 more)

### Community 90 - "Community 90"
Cohesion: 0.12
Nodes (17): Files, Finding 1: the 95 percent interval is miscalibrated by 5x, Finding 2: the gate TREATed a target 55 m off, Finding 3: the naive gap is GPS weighting, not quarantine, Finding 4: silent corruption is not detected, Finding 5: the tolerance does most of the work, Finding 6: loop closures help during outage, not calibration, Finding 7: odometry alone treats nothing, correctly (+9 more)

### Community 91 - "Community 91"
Cohesion: 0.33
Nodes (12): api(), esc(), ledger, LEGACY_DETAIL_KEYS, post(), refresh(), render(), renderLedger() (+4 more)

### Community 92 - "Community 92"
Cohesion: 0.12
Nodes (15): Prior art the judges might name, Sources, The single strongest piggyback, Thread 10: The need testimony, pest economics and decision context, Thread 1: FRESH under-canopy navigation, the direct Challenge 1 lineage, Thread 2: TerraSentia at industrial scale, Thread 3: Camiletti, hotspot mapping plus the ROI decision, Thread 4: Driggs-Campbell, robot fleets and graceful degradation (+7 more)

### Community 93 - "Community 93"
Cohesion: 0.14
Nodes (10): Decision card design: spray this, skip that, save this much, Demo script beat (30 seconds), Dollar math, Inputs, Product logic (the honesty rule), Recommendation logic, Worked example (SYNTHETIC pest inputs), load_model() (+2 more)

### Community 94 - "Community 94"
Cohesion: 0.12
Nodes (15): Ask, 0:00 to 0:30, BiteCount Auto demo script, Automation Challenge 1, 4.5 minutes, Cast and props, Data, 0:30 to 1:00, Decision, 3:15 to 4:00, Deployment, 4:00 to 4:30, Failure plan: what can go wrong and the response, Friday night setup checklist (before hacking ends) (+7 more)

### Community 96 - "Community 96"
Cohesion: 0.13
Nodes (14): 1. CitrusFarm (PocketNav: robot localization), 2. AGHRI (PocketGuard: people tracking), Access route (Figshare API, no login), Conversion (convert_aghri.py), Conversion (convert_citrusfarm.py), Eval results: PocketGuard on AGHRI, Eval results: PocketNav on CitrusFarm seq 01, File inventory (+6 more)

### Community 97 - "Community 97"
Cohesion: 0.13
Nodes (14): 1. CitrusFarm (PocketNav: robot localization), 2. AGHRI (PocketGuard: people tracking), Access route (Figshare API, no login), Conversion (convert_aghri.py), Conversion (convert_citrusfarm.py), Eval results: PocketGuard on AGHRI, Eval results: PocketNav on CitrusFarm seq 01, File inventory (+6 more)

### Community 98 - "Community 98"
Cohesion: 0.13
Nodes (14): 0:00 to 0:25, ASK, Aritro, 0:25 to 1:10, DATA, the jars live, teammate holds the jars, 1:10 to 1:50, MODEL, the 3D map, Aritro on the laptop, 1:50 to 2:50, INSIGHT and DECISION, the queue and the drive, 2:50 to 3:50, DECISION, the spray inhibit moment, the showstopper, 3:50 to 4:20, ORDER, one tap, teammate on the laptop, 4:20 to 4:50, DEPLOYMENT and the honesty slide, 4:50 to 5:00, CLOSE (+6 more)

### Community 99 - "Community 99"
Cohesion: 0.13
Nodes (14): 10. The Plant 2 fit: honest assessment, 11. What the team actually adds (the honest novelty statement), 12. Full source list, 1. Mankin 2000: the founding paper, and the limit it set, 2. Soil attenuation: why the phone cannot hear underground, 3. Bick and the Insect Eavesdropper: the real version, and what it does and does not prove, 4. A-SPIDS and ASPID: the jar mode already exists, with a 37-hour dataset, 5. BugByte: the only public stored-product pest sound library, and it is tiny (+6 more)

### Community 100 - "Community 100"
Cohesion: 0.12
Nodes (17): Acoustic, noise, and simulation boundaries, Citrus greening economics (the story, citrus only), CitrusFarm eval (s15, noise model tuned to measured odometry error), Current localization evidence, Current team checkpoint and organizer clarification, Final local role and context followup, Forecaster (greenhouse yield, research context, cut from the demo build-out), Hardware and design numbers (+9 more)

### Community 102 - "Community 102"
Cohesion: 0.14
Nodes (13): Acoustic homing steering: STRETCH, Acoustic two-way ranging: BUILD (gated on Saturday test), Challenge 1 push: decisions and verdicts, Coordination with PHONE-SENSORS.md, Files in this push, Judge-picks-the-kill demo: BUILD, Magnetic fingerprinting: CUT, Saturday test schedule (merged) (+5 more)

### Community 103 - "Community 103"
Cohesion: 0.14
Nodes (13): Amazon (the most reliable path for bare piezo discs), Campus options (worth asking, all UNVERIFIED), Full cost summary, Guitar Center (preamp upgrade path, and a ready-made piezo pickup), Home Depot (backup for Menards), Lowes (backup), Other music stores (Saturday only, all close by 6 or 7pm), Stop 1: Best Buy (the one part with no substitute) (+5 more)

### Community 104 - "Community 104"
Cohesion: 0.14
Nodes (13): 3D map view (pins, error rings, detail panel), BiteCount app: Decide tab, BiteCount app: Listen tab, BiteCount app: Map tab, Design-before-code rule, Design tool note, Dispatch: Activity tab, Dispatch: Ledger tab (the output) (+5 more)

### Community 105 - "Community 105"
Cohesion: 0.20
Nodes (6): call(), check(), Dom, find_chrome(), free_port(), main()

### Community 106 - "Community 106"
Cohesion: 0.14
Nodes (14): AGENTS.md: start manual for AgHacks (BiteCount Auto), Branches, PRs, CI, Current scope and exit check, Immediate team handoffs and authoritative update, Local tools and review, Platform gates (never in CI), Read order, Repo map (+6 more)

### Community 107 - "Community 107"
Cohesion: 0.15
Nodes (12): BiteCount Auto: world sim plan, South Farms, Build steps, Saturday, in order, Cut rule, Data flow, Demo use, 40 seconds, inside the Model block, Scenarios, and the honest one, Scope decision: no ROS, no Gazebo, The place: South Farms, and the CornBox (+4 more)

### Community 108 - "Community 108"
Cohesion: 0.15
Nodes (12): 1. Flash the ESP32-CAM, 2. AP join, 3. Camera stream, 4. Mega Serial1 mirror and sonar link, 5. Sonar vs tape measure, 6. Moving cart, 7. Endurance, 8. Fallback check (+4 more)

### Community 109 - "Community 109"
Cohesion: 0.15
Nodes (12): BiteCount Auto: full context to get everything started, Hardware (confirmed), Open questions needing Aritro, Rules that do not bend, Saturday plan (from docs/BUILD-PLAN.md), The event, The final idea, The repo (+4 more)

### Community 110 - "Community 110"
Cohesion: 0.32
Nodes (6): excel_to_date(), load_agc2_weekly(), load_organizer_weekly(), _load_team_climate(), _load_weather(), _to_num()

### Community 111 - "Community 111"
Cohesion: 0.15
Nodes (8): Canonical feature schema, Identifiers and target, Model features (enter the yield model), Organizer-data column map (fill in at 9pm Friday), Pest features (do NOT enter the yield model), Swapping in organizer data at 9pm Friday, add_pest_features(), _window_agg()

### Community 112 - "Community 112"
Cohesion: 0.06
Nodes (13): MultiHeadAttentionPooling, ConcurrentSEBlock, InvertedResidual, InvertedResidualConfig, SqueezeExcitation, MN, mobilenet_v3(), _mobilenet_v3() (+5 more)

### Community 113 - "Community 113"
Cohesion: 0.15
Nodes (12): BiteCount web app, Files, Honesty rules enforced by the UI, iPhone mic: the HTTPS gotcha (read this first), Model status (Nov 13, 10pm CT), Option A: app plus wingbeat model (recommended), Option B: app server only (wingbeat falls back to stub), Option B: static only (no model endpoints, stubs only) (+4 more)

### Community 114 - "Community 114"
Cohesion: 0.15
Nodes (13): Data, Deadlines, Decisions log (newest first), Hardware (live proof, supplementary and not scored), Interfaces (fill in once agreed), Judging (100 pts), Open risks, Results (held-out sequences only) (+5 more)

### Community 115 - "Community 115"
Cohesion: 0.17
Nodes (11): File map, Health monitor, How to run, Kill tests, Phone handoff instructions, PocketNav iOS Demo App, Rates and limits, stated plainly, Read this first: what this is and is not (+3 more)

### Community 116 - "Community 116"
Cohesion: 0.17
Nodes (11): 1. Organizer data lands, 9pm, both people, 30 min, 2. Run each module swap, 9:30pm, split up, 60 min, 3. CUT: Measure the four SSM inputs (do not do this section), 4. First iOS builds, 10pm, Mac owner, 45 min, 5. Phone tests, 10:30pm, both phones, 30 min, 6. Print markers and tape the course, 11pm, 20 min, 7. Charge and pack, 11:30pm, 10 min, BiteCount Auto Friday night checklist (+3 more)

### Community 117 - "Community 117"
Cohesion: 0.17
Nodes (11): Piezo contact mic test protocol, Results log, Test 1: Wiring check (5 minutes), Test 2: Table tap test (10 minutes), Test 3: Stem tap test (10 minutes), Test 4: Scratch test (10 minutes), Test 5: Air-mic control (10 minutes), Test 6: No-insect control (10 minutes) (+3 more)

### Community 118 - "Community 118"
Cohesion: 0.17
Nodes (11): BiteCount Auto Setup and Verification Plan, Constraints, Execution and review, Planning evidence, Task: Agent onboarding, layout, and GitHub, Task: Demo integration and OpenPencil, Task: Import and baseline, Task: iOS and firmware (+3 more)

### Community 119 - "Community 119"
Cohesion: 0.17
Nodes (11): API, Confirmed inventory, Files, Mega sonar ranging node, Numbers and labels, Quick start, The Mac as bridge path, The story line for the pitch (+3 more)

### Community 120 - "Community 120"
Cohesion: 0.18
Nodes (10): BUILD.md: PocketNav iOS demo app, Connect both phones, Friday-night checklist, If the project file fails to open, Open in Xcode (exact steps), Prerequisites, Required capabilities, Start the laptop receiver (+2 more)

### Community 121 - "Community 121"
Cohesion: 0.18
Nodes (10): Add to the app, Generate, MARKERS.md: checkpoint markers, Optional: true ArUco markers, Place, Print, Stretch goal: true ArUco ID decoding, Troubleshooting (+2 more)

### Community 122 - "Community 122"
Cohesion: 0.18
Nodes (10): Codebase querying: Graphiti evaluation and the codeindex fallback, Example queries with real output, How agents query it, Setup (measured setup time: under 1 minute), Tests, The fallback: tools/codeindex/, The "GaffiFi" reading (UNCONFIRMED), Upgrade path to full Graphiti (later, not this weekend) (+2 more)

### Community 123 - "Community 123"
Cohesion: 0.18
Nodes (10): 3D prints, Arduino CLI (Mac only), iOS (Mac only), Local coding tools, Local tools: running AgHacks on a Mac, Map ingest, Servers (DESIGN ports), Setup (+2 more)

### Community 124 - "Community 124"
Cohesion: 0.18
Nodes (10): Bottom line, Discord, Recommendation for the team, Sources, Sponsors and sponsor-provided tools: Precision and Digital Agriculture Hackathon, Nov 13-15 2026, Sponsors, March 2026 edition (same event series, same organizers, same venue), Sponsors, November 2026 edition, Things that look like sponsor tools but are not for this event (+2 more)

### Community 125 - "Community 125"
Cohesion: 0.18
Nodes (10): API shape the fusion will consume, How the sonar range feeds the PocketNav integrity layer, Step 1: health monitoring only, Step 2: VIO corroborator, Step 3: one-dimensional range fix, The story line, The stretch: sonar as an integrity-layer source, What is implemented now (+2 more)

### Community 126 - "Community 126"
Cohesion: 0.17
Nodes (11): Critical path (for the wall), Current status, Cut rules with times, Done by noon Sunday: the definition, Friday Nov 13, 10:30pm to 12:00am (venue closes midnight), Historical Friday setup notes (superseded), PLAN.md: BiteCount Auto weekend plan (condensed), Roles (four people) (+3 more)

### Community 127 - "Community 127"
Cohesion: 0.18
Nodes (10): BiteCount greenhouse forecaster (Plant 2 anchor), Data (PROVED), Decision card, Files, Honesty limits (read before the pitch), Label legend (non-negotiable, used in every file), Method, Pest features: where they enter and where they do not (+2 more)

### Community 128 - "Community 128"
Cohesion: 0.18
Nodes (10): Failure modes, and what to do, File naming and log, Honesty notes for the slide, Jar recording protocol: mealworm feeding audio, Friday night, Phone setup (do this once, do not change it between jars), Recording sessions, Running the counter on the recordings, Shopping list (Friday night) (+2 more)

### Community 129 - "Community 129"
Cohesion: 0.18
Nodes (10): COMPUTED counts on BugByte Category A (real insect recordings), Do-not-pitch rules for this module, Files in this directory, Jar impulse counter: validation report, Pipeline and parameters, PROVED validation: synthetic impulses with known ground truth, Results table (mean over 5 seeds per cell), The edge artifact, found and fixed (PROVED) (+2 more)

### Community 130 - "Community 130"
Cohesion: 0.18
Nodes (10): 0. BiteCount Auto framing, 1. The problem: the error is wider than the robot, 2. VIO drift: what the phone actually does, 3. Integrity monitoring: the architecture we copy, 4. Degradation detection: what each kill looks like in the data, 5. The phone as a sensor node: honest numbers, 6. Prior art to name first, 7. What we claim and what we do not claim (+2 more)

### Community 131 - "Community 131"
Cohesion: 0.18
Nodes (10): BiteCount wingbeat species classifier, Classes (6 species), Context, Data provenance (PROVED, verifiable), Files, Honest limits (read before presenting), How to run, Method (+2 more)

### Community 132 - "Community 132"
Cohesion: 0.18
Nodes (9): 1. Hotspots in: map3d to dispatch, 2. Robot tasks out: dispatch to pocketnav, 3. Arrivals back: pocketnav to dispatch, 4. Spray inhibit: pocketguard to dispatch, 5. Task state machine, 6. Orders out: dispatch to the farmer, 7. Savings: targeted vs blanket, 8. Ledger (+1 more)

### Community 133 - "Community 133"
Cohesion: 0.18
Nodes (10): Activity levels and thresholds, Alignment limits (read before claiming precision), Coordinate frame: ENU, File, Hotspot JSON contract, BiteCount Auto, One hotspot, Optional fields, Required fields (+2 more)

### Community 134 - "Community 134"
Cohesion: 0.21
Nodes (6): load_wav_mono(), logmel_window(), mel_batch(), windows_from_audio(), main(), dominant_frequency()

### Community 135 - "Community 135"
Cohesion: 0.27
Nodes (5): AgHacks, Current modules, Data (in `data/`, gitignored, never committed), Mobile and hardware quickstart, Setup

### Community 136 - "Community 136"
Cohesion: 0.10
Nodes (15): Test matrix, impulse_burst(), make_background(), pink_noise(), synth_signal(), Alignment limits, honestly, BiteCount Auto 3D pest map (LOCATE module), Drop in new media (+7 more)

### Community 137 - "Community 137"
Cohesion: 0.20
Nodes (9): Failure modes and fixes, Step 1: capability check (5 min), Step 2: tape-measure distance (15 min), Step 3: direction at 8 headings (10 min), Step 4: obstruction (5 min), Step 5: camera covered (5 min), Step 6: EDM range outdoors (5 min, if time), UWB on-device test (+1 more)

### Community 138 - "Community 138"
Cohesion: 0.20
Nodes (9): BiteCount validation plan: what to measure, how, and what to report, Module 1: wingbeat classifier, Module 2: jar impulse counter, Module 3: stem clip (stretch goal, 2-hour time box), Module 4: greenhouse performance forecaster (Plant 2 core), Module 5: decision card and dollar math, Sunday morning validation run (checklist), The five rules (+1 more)

### Community 139 - "Community 139"
Cohesion: 0.20
Nodes (9): Failure modes, causes, and fixes, Mega sonar test protocol, Saturday, Setup, Test 1: static tape check (the calibration), Test 2: moving cart, Test 3: angle limits, Test 4: surface types, Test 5: max range (+1 more)

### Community 140 - "Community 140"
Cohesion: 0.20
Nodes (9): Contract reconciliation (read this before integrating), Directory map, Honesty rules (non-negotiable), PocketNav: BiteCount Auto DISPATCH module (Automation Challenge 1), Quick start, Still owed Friday night (from the demo script checklist), The 9pm organizer swap, Verified results (reproduced by the parent, not just reported) (+1 more)

### Community 141 - "Community 141"
Cohesion: 0.06
Nodes (34): ORStatRow, .body, .labelText, .valueText, CKTabBar, .body, CKRowDivider, .body (+26 more)

### Community 142 - "Community 142"
Cohesion: 0.18
Nodes (11): count_audio(), ingest(), make_video_poster(), check(), dms_rational(), local_dt(), main(), make_photo() (+3 more)

### Community 144 - "Community 144"
Cohesion: 0.06
Nodes (20): _bounded_int(), _check_depth(), encode_decision_reply(), encode_heartbeat(), encode_sonar(), _finite_float(), _mega_line(), MegaMessage (+12 more)

### Community 145 - "Community 145"
Cohesion: 0.22
Nodes (8): Acoustic ranging on-device test, Failure modes and fixes, Step 1: spectrum check (5 min), Step 2: tape-measure ranging (15 min), Step 3: multipath indoors vs outdoors (10 min), Step 4: homing trial (10 min), Step 5: interference check (5 min), What the numbers go to

### Community 146 - "Community 146"
Cohesion: 0.22
Nodes (8): Failure plan, Judge-picks-the-kill demo, Rehearsal, Rules, The kill menu (print six cards), Timing (90 seconds), Verbatim script lines, Why this format

### Community 147 - "Community 147"
Cohesion: 0.22
Nodes (8): Estimate method, Files, Hardware to gather (before printing starts), Per-part settings, time, and filament, Pre-print checklist (run on each printer before its first job), PRINT-LIST: BiteCount Auto, 3D prints for Saturday build day, Priority order (what to print first and why), Three-printer schedule (fastest finish)

### Community 148 - "Community 148"
Cohesion: 0.22
Nodes (8): BiteCount Auto dispatch, Demo script (Sunday, 3 minutes), Files, Honesty rules enforced here, Run it, Verified prices (PROVED, retrieved 2026-11-13), What is still owed, What it does

### Community 149 - "Community 149"
Cohesion: 0.25
Nodes (11): checkCourse(), checkOrigin(), DECISIONS, inLocal(), isPt(), polyOk(), reasonText(), resolveLoad() (+3 more)

### Community 150 - "Community 150"
Cohesion: 0.10
Nodes (18): ContentView, .gpsSummary, .healthBars, .honestyFooter, .killToggles, .listenPage, .logSection, .roleControls (+10 more)

### Community 151 - "Community 151"
Cohesion: 0.07
Nodes (22): fake_harness(), load_vectors(), main(), run_check(), serial_harness(), MonotonicClock, NullFeed, DemoGateFeed (+14 more)

### Community 152 - "Community 152"
Cohesion: 0.07
Nodes (16): main(), extra_flags(), main(), checked_answer(), composed(), _composed(), _facts(), model_input() (+8 more)

### Community 153 - "Community 153"
Cohesion: 0.25
Nodes (9): faultPhase(), isNum(), niceScale(), recoveryInfo(), rowCenters(), stepClock(), steps(), targetStateAt() (+1 more)

### Community 154 - "Community 154"
Cohesion: 0.25
Nodes (7): BiteCount Auto, one page pitch, The five hardest judge questions, The honest limits, The numbers, with labels, The one-liner, What it is, Why it wins

### Community 155 - "Community 155"
Cohesion: 0.25
Nodes (7): Honest assessment: what the piezo contact mic can and cannot hear, How to talk about this sensor on stage, The physics in one paragraph, The research lineage to cite, What is UNVERIFIED for our specific build, What it CAN hear, What it CANNOT hear

### Community 156 - "Community 156"
Cohesion: 0.25
Nodes (7): BiteCount Auto: the story, How it works (the loop), The one-liner, The pitch (60 seconds), What we never claim, Why it wins, Why this helps farmers (the numbers)

### Community 157 - "Community 157"
Cohesion: 0.25
Nodes (7): Before / after attribution (what changed between rows), Challenge 1 scored core: TREAT / HOLD / STOP gate evaluation, Current headline (local replay, Fri Nov 13, 2026), Current limitations, Fault outcomes (quarantine mode, detection latency), Headline table (quarantine mode, baseline scenario), Main finding: conservative refusal, not targeting success

### Community 158 - "Community 158"
Cohesion: 0.25
Nodes (7): 0. Source of truth and reconciliation note, 1. Hotspot list: web/map3d/hotspots.json, 2. Route ordering (navigation module, internal), 3. Arrival confirmation (navigation module), 4. Spray handoff event: python/pocketnav/spray_events.jsonl, 5. What the navigation module never claims, Hotspot contract: map module to navigation module to dispatch module

### Community 159 - "Community 159"
Cohesion: 0.22
Nodes (8): Audio calibration and physical test protocol, Comfort and safety, Current state of each piece, iOS audio session facts we rely on (and what they do not give), Protocol B: two-phone peer ranging (after ChirpHoming is built), Roles (DESIGN), Synthetic dry run (runnable now, proves only the plumbing), Three different things called "acoustic ranging"

### Community 160 - "Community 160"
Cohesion: 0.25
Nodes (7): Cost, Pitch line (if the eval fails or the network blocks it), Pitch line (if the eval passes), Saturday eval protocol (20 min), VLM place recognition evaluation, What it is, Why it is only a stretch

### Community 161 - "Community 161"
Cohesion: 0.25
Nodes (8): App pipeline and QA, BiteCount Auto working checklist, Final evidence, Localization core, Mobile and hardware, Setup and collaboration, User-requested audio and echolocation, User-requested UIUC simulation

### Community 162 - "Community 162"
Cohesion: 0.29
Nodes (6): BiteCount honesty slide: exact text for the deck, PROVED vs COMPUTED: definitions for the whole pitch, The honesty slide (one slide, shown for 30 seconds, read aloud), The numbers table (validation slide), The one-line honesty statement for the pitch, What we do not claim (the do-not-pitch list, for the team's reference)

### Community 163 - "Community 163"
Cohesion: 0.29
Nodes (6): Labels used in these files, Piezo contact mic module: BiteCount stem clip, Shopping priority, Friday night, The one-sentence honest pitch, Time budget and cut rule, What is in this folder

### Community 164 - "Community 164"
Cohesion: 0.29
Nodes (5): Created in the repo (not ported), Left out, Notes, Ported files, Unresolved doc path references

### Community 166 - "Community 166"
Cohesion: 0.29
Nodes (6): 1. Wingbeat model (wingbeat agent) - LIVE, 2. Jar model (jar agent), 3. Forecaster (forecaster agent, optional), How the app calls the models, Model integration checklist, Shared notes

### Community 167 - "Community 167"
Cohesion: 0.08
Nodes (22): ORRoleChoice, .body, .tiles, RunGPSPill, .body, RunLaptopPill, .body, .pill (+14 more)

### Community 168 - "Community 168"
Cohesion: 0.33
Nodes (5): Challenge 1 push, Contents, Rules, Run the tests, Saturday order

### Community 169 - "Community 169"
Cohesion: 0.33
Nodes (6): Active additions and missing inputs, Critical performance limits, Current observed checks, Local setup and verification status, Phone staging, Reproducible local environment

### Community 170 - "Community 170"
Cohesion: 0.33
Nodes (5): Arduino and ESP32-CAM, Hardware and phone handoff, Phones, Report back, Start here

### Community 171 - "Community 171"
Cohesion: 0.14
Nodes (19): build_replays(), build_site(), building_height(), course_positions(), dumps(), engine_run(), engine_setup(), engine_trace() (+11 more)

### Community 172 - "Community 172"
Cohesion: 0.33
Nodes (5): CUT from the entry: dispatch Orders and Savings UI, Integration bridge: rewired to this repo, Layout, Ports, server/

### Community 173 - "Community 173"
Cohesion: 0.05
Nodes (30): calibration_coverage(), detection_latency(), drop_loop_closures(), false_quarantines(), _first_onset(), horizontal_error(), onset_cause(), quarantine_onsets() (+22 more)

### Community 174 - "Community 174"
Cohesion: 0.29
Nodes (3): classify(), CleanupTests, tone_wav()

### Community 175 - "Community 175"
Cohesion: 0.40
Nodes (4): Adversarial review, Checklist, How it was verified, What this changes

### Community 176 - "Community 176"
Cohesion: 0.40
Nodes (4): After merge, Gate 1: adversarial review by a second agent, Gate 2: QA suite green, Review checklist

### Community 177 - "Community 177"
Cohesion: 0.40
Nodes (4): Current reality, Immediate division of work, Run and query, Software handoff

### Community 179 - "Community 179"
Cohesion: 0.07
Nodes (17): _expect(), Harness, Result, run_all(), run_host_vectors(), run_parser_vectors(), run_scenario(), _set_hold() (+9 more)

### Community 181 - "Community 181"
Cohesion: 0.08
Nodes (5): BadAnswers, GoodAnswers, RedTeamHoles, ReviewHoles, run()

### Community 182 - "Community 182"
Cohesion: 0.08
Nodes (25): apply_dedup_and_people(), build(), esc50(), inat(), insectset32(), insectset66(), librispeech(), person_name() (+17 more)

### Community 183 - "Community 183"
Cohesion: 0.08
Nodes (20): convert_sequence(), load_occlusions(), main(), occlusion_at(), assert_disjoint(), assign_observer_splits(), drop_exact_duplicates(), esc50_rows() (+12 more)

### Community 187 - "Community 187"
Cohesion: 0.12
Nodes (13): Configuration, DepthReadiness, DepthReadinessState, interrupted, off, ready, stale, timedOut (+5 more)

### Community 188 - "Community 188"
Cohesion: 0.06
Nodes (30): TileLevel, clear, far, near, noData, urgent, .word, NoDepthReason (+22 more)

### Community 189 - "Community 189"
Cohesion: 0.06
Nodes (26): calibrate(), _calibration_problem(), _count(), EchoConfig, _envelope(), estimate_range(), _event_delay(), _fit() (+18 more)

### Community 193 - "Community 193"
Cohesion: 0.36
Nodes (4): main(), make_placeholder(), latlon_to_enu(), level_for_rate()

### Community 201 - "Community 201"
Cohesion: 0.25
Nodes (6): load_model(), load_wingbeat_cnn_class(), main(), read_logistic_json(), _require_under(), _strict_json_load()

### Community 202 - "Community 202"
Cohesion: 0.07
Nodes (29): ORCapabilityRow, .body, .nameText, .pill, .body, .locked, .body, .body (+21 more)

### Community 203 - "Community 203"
Cohesion: 0.13
Nodes (9): PhoneFileFeed, pose(), TempDir, TestPhoneFileFeed, CountingParse, TestL3TruncateRegrow, TestM1BoundedPoll, nested() (+1 more)

### Community 204 - "Community 204"
Cohesion: 0.12
Nodes (10): _ascii_lower(), format_observation(), _name(), _pct(), _reason(), _shown(), Named, NotNamed (+2 more)

### Community 205 - "Community 205"
Cohesion: 0.04
Nodes (22): _add(), load_bridge(), load_gate(), encode_host(), ProtocolError, HostScheduler, Runner, Inputs (+14 more)

### Community 211 - "Community 211"
Cohesion: 0.10
Nodes (14): LaneGeometry, .pitchDownDeg, LaneMath, Sample, blind, rejected, valid, Box (+6 more)

### Community 212 - "Community 212"
Cohesion: 0.08
Nodes (14): build(), main(), main(), num(), input_error(), is_formatted_observation(), _line_ok(), name_ok() (+6 more)

### Community 213 - "Community 213"
Cohesion: 0.07
Nodes (22): PestSoundFileTag, .body, PairingCoordinator, PairingPromptView, .body, .page, .title, ORPage (+14 more)

### Community 214 - "Community 214"
Cohesion: 0.13
Nodes (10): Lane, center, left, .name, right, LaneConfig, distances(), LaneMathTests (+2 more)

### Community 215 - "Community 215"
Cohesion: 0.16
Nodes (11): calibrate_consistency(), ConsistencyConfig, ConsistencyMonitor, replay_consistency(), calibrated_cfg(), flag_events(), line_streams(), mask() (+3 more)

### Community 216 - "Community 216"
Cohesion: 0.07
Nodes (22): .idle, .stopButton, .laneText, .nameText, ListenActionLabel, .body, .shareRow, CKBigButton (+14 more)

### Community 217 - "Community 217"
Cohesion: 0.06
Nodes (25): Prompt, confirm, .id, invalid, ORLaneGrid, .body, ORLaneTile, .body (+17 more)

### Community 218 - "Community 218"
Cohesion: 0.12
Nodes (16): build(), _close(), _confident(), _context(), main(), _make(), _pool(), _ranked() (+8 more)

### Community 219 - "Community 219"
Cohesion: 0.17
Nodes (6): CueDecider, CartStatusCueTests, center(), CueDeciderTests, reading(), report()

### Community 220 - "Community 220"
Cohesion: 0.12
Nodes (17): GuidanceLevel, go, slow, stop, TimeoutReason, depthMissing, depthUnsteady, trackingLimitedDepthLive (+9 more)

### Community 221 - "Community 221"
Cohesion: 0.08
Nodes (19): ORClassRow, .body, .spoken, ORMeter, .body, ORGuidance, .fill, go (+11 more)

### Community 222 - "Community 222"
Cohesion: 0.09
Nodes (5): missing_invariants(), main(), RoverLLMOptimizer, RoverTrialRunner, Invariants

### Community 223 - "Community 223"
Cohesion: 0.09
Nodes (22): ORHapticTest, clear, near, stop, NoLidarCard, .body, .uwbValue, SenseContent (+14 more)

### Community 224 - "Community 224"
Cohesion: 0.12
Nodes (12): band_limit(), gain_db(), mix_at_snr(), mix_without_clipping(), phone_bandwidth(), power(), synthetic_wind(), time_shift() (+4 more)

### Community 225 - "Community 225"
Cohesion: 0.18
Nodes (3): ListenTests, .explain, .inputs

### Community 226 - "Community 226"
Cohesion: 0.17
Nodes (10): CuePatterns, HapticEvent, HapticPattern, .totalDuration, Kind, continuous, transient, c() (+2 more)

### Community 227 - "Community 227"
Cohesion: 0.14
Nodes (5): DepthCopy, .confidentFraction, DepthLanes, .cameraHeightCm, Stats

### Community 228 - "Community 228"
Cohesion: 0.17
Nodes (6): Base, TestMegaSilent, _accept(), TestNoBearing, TestSensorDeath, TestSoundToApproach

### Community 229 - "Community 229"
Cohesion: 0.17
Nodes (3): ObservationCheck, AssistantContext, AssistantObservation

### Community 230 - "Community 230"
Cohesion: 0.15
Nodes (15): _formatter_line(), honest(), main(), _num(), redteam(), split(), _clauses(), _mentions() (+7 more)

### Community 231 - "Community 231"
Cohesion: 0.19
Nodes (9): distances(), LaneGeometryTests, lanes(), Surface, box, hangingSign, person, wall (+1 more)

### Community 232 - "Community 232"
Cohesion: 0.16
Nodes (4): QACase, .startButton, .stopButton, .variant

### Community 233 - "Community 233"
Cohesion: 0.21
Nodes (13): Accept, PairingFixtures, check(), Fixture, listedNames(), LogmelFixture, observation(), PcmFixture (+5 more)

### Community 234 - "Community 234"
Cohesion: 0.13
Nodes (18): ORSource, .id, .spoken, ORSourceRow, .body, ORSourceState, degraded, .fill (+10 more)

### Community 235 - "Community 235"
Cohesion: 0.16
Nodes (4): ORCaptureBar, .recLabel, .recording, ORSplitRow

### Community 237 - "Community 237"
Cohesion: 0.16
Nodes (5): Coordinator, LaptopScannerSheet, .body, QRScanner, VisionKit

### Community 238 - "Community 238"
Cohesion: 0.25
Nodes (9): Abstain, Calibration, ClassEntry, CoreMLSpec, PestSoundClassifier, .modelVersion, PestSoundLabels, PestSoundPrediction (+1 more)

### Community 239 - "Community 239"
Cohesion: 0.13
Nodes (4): load(), oracle_host_ok(), TestDocsAndDashes, TestVectorFile

### Community 240 - "Community 240"
Cohesion: 0.11
Nodes (3): ExportedArtifactsTest, fake_labels(), ReferencePipelineTest

### Community 241 - "Community 241"
Cohesion: 0.18
Nodes (4): Chirp, ChirpRanging, detectBeeps(), rangeFromIntervals()

### Community 242 - "Community 242"
Cohesion: 0.18
Nodes (11): aligned_corr(), band_energy(), band_matrix(), confirmed(), _features(), find(), frame_overlap_s(), secondary_pairs() (+3 more)

### Community 243 - "Community 243"
Cohesion: 0.21
Nodes (4): PairingTests, .host, .port, .use

### Community 244 - "Community 244"
Cohesion: 0.15
Nodes (3): BootstrapGroupingTest, ContentDuplicateTest, ShortExcerptTest

### Community 245 - "Community 245"
Cohesion: 0.34
Nodes (5): Band, PestSoundError, PestSoundFrontend, PestSoundInputSpec, Resample

### Community 246 - "Community 246"
Cohesion: 0.23
Nodes (3): ToolsTests, .host, .port

### Community 247 - "Community 247"
Cohesion: 0.20
Nodes (3): CVFilter, main(), simulate_cv()

### Community 248 - "Community 248"
Cohesion: 0.14
Nodes (13): author, description, name, path, author, description, name, path (+5 more)

### Community 249 - "Community 249"
Cohesion: 0.24
Nodes (5): ORFlowLayout, Row, Layout, row, tile

### Community 252 - "Community 252"
Cohesion: 0.18
Nodes (5): SenseTests, .decrement, .hapticsToggle, .increment, .stepperValueElement

### Community 253 - "Community 253"
Cohesion: 0.22
Nodes (4): ORAudioResult, .displayedClasses, .isConfident, .reasonWords

### Community 254 - "Community 254"
Cohesion: 0.26
Nodes (7): main(), write(), build(), _ctx(), main(), _ranked(), _res()

### Community 255 - "Community 255"
Cohesion: 0.15
Nodes (10): split_rows(), Attribution, Commands (from the repo root), Data (fetch), Decision policy (DESIGN), Features (DESIGN), pest_audio: broad insect acoustic presence screen, Retained evidence (+2 more)

### Community 256 - "Community 256"
Cohesion: 0.33
Nodes (10): api_get(), candidates(), clean(), count_rodents(), download(), insectset66_obs(), main(), out_dir() (+2 more)

### Community 257 - "Community 257"
Cohesion: 0.27
Nodes (10): _cache_path(), cache_provenance(), canonical_json(), features_for_rows(), load_feature_cache(), manifest_rows_sha256(), sha256_bytes(), _versions() (+2 more)

### Community 258 - "Community 258"
Cohesion: 0.21
Nodes (3): esc50_class(), insect_class(), TaxonomyTest

### Community 259 - "Community 259"
Cohesion: 0.23
Nodes (5): train(), ExportSelection, make_data_dir(), run_main(), fake_train()

### Community 260 - "Community 260"
Cohesion: 0.31
Nodes (3): RunTests, .anchor, .brain

### Community 261 - "Community 261"
Cohesion: 0.22
Nodes (5): ffprobe_json(), parse_ffprobe_time(), parse_iso6709_location(), read_audio_time(), read_video()

### Community 264 - "Community 264"
Cohesion: 0.22
Nodes (4): { chromium }, fixture, map3d, require

### Community 271 - "Community 271"
Cohesion: 0.33
Nodes (7): clampTime(), findSegment(), headingAt(), headingEN(), lerpPt(), sampleAt(), seekClock()

### Community 278 - "Community 278"
Cohesion: 0.83
Nodes (3): restore(), run(), run_matrix.sh script

### Community 281 - "Community 281"
Cohesion: 1.00
Nodes (3): capture_set(), screenshots.sh script, shot()

## Knowledge Gaps
- **299 isolated node(s):** `.gpsSummary`, `.honestyFooter`, `.listenPage`, `.logSection`, `.roleControls` (+294 more)
  These have ≤1 connection - possible missing edges or undocumented components. (Counts symbols only; 2469 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **54 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `os` connect `Community 61` to `Community 40`, `Community 13`, `Community 142`, `Community 19`, `Community 20`?**
  _High betweenness centrality (0.282) - this node is a cross-community bridge._
- **What connects `.gpsSummary`, `.honestyFooter`, `.listenPage` to the rest of the system?**
  _299 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Should `Community 0` be split into smaller, more focused modules?**
  _Cohesion score 0.08603145235892692 - nodes in this community are weakly interconnected._
- **Why does `main()` connect `Community 40` to `Community 152`, `Community 58`, `Community 61`?**
  _High betweenness centrality (0.174) - this node is a cross-community bridge._
- **Should `Community 1` be split into smaller, more focused modules?**
  _Cohesion score 0.11553030303030302 - nodes in this community are weakly interconnected._
- **Why does `Foundation` connect `Community 30` to `Community 6`, `Community 17`, `Community 19`, `Community 23`, `Community 27`, `Community 34`, `Community 36`, `Community 41`, `Community 44`, `Community 45`, `Community 180`, `Community 52`, `Community 187`, `Community 188`, `Community 74`, `Community 80`, `Community 211`, `Community 85`, `Community 220`, `Community 226`, `Community 229`, `Community 231`, `Community 233`, `Community 238`, `Community 241`, `Community 245`, `Community 253`?**
  _High betweenness centrality (0.168) - this node is a cross-community bridge._
- **Should `Community 2` be split into smaller, more focused modules?**
  _Cohesion score 0.062434691745036575 - nodes in this community are weakly interconnected._