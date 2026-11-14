// UWB regression check. Plain Swift, no test framework, runs on the Mac.
// It covers the pure UWB logic only: staleness, unavailable readings,
// relay token validation, peer token restart, run ids, and stream
// encoding. It proves nothing about
// real ranging; device ranging stays UNTESTED until UWB-TEST.md runs.
//
// Run from the repo root:
//   swiftc -o /private/tmp/uwb-checks apps/ios/PocketNav/Models.swift \
//     apps/ios/uwb/UWBModels.swift apps/ios/uwb/checks/main.swift \
//     && /private/tmp/uwb-checks

import Foundation
import simd

var failures = 0
func check(_ ok: Bool, _ name: String) {
    print((ok ? "PASS " : "FAIL ") + name)
    if !ok { failures += 1 }
}

func json(_ value: some Encodable) -> [String: Any] {
    let data = try! JSONEncoder().encode(value)
    return try! JSONSerialization.jsonObject(with: data) as! [String: Any]
}

// 1. Quality estimator judges staleness against the current time.
do {
    let est = UWBQualityEstimator()
    for i in 0..<8 { est.add(tMono: Double(i) * 0.1, distance: 3.0) }
    check(est.estimate(now: 0.7) == .high, "estimator: 8 fresh samples are high")
    check(est.estimate(now: 3.0) == .unavailable, "estimator: samples older than 2 s are unavailable")
    let few = UWBQualityEstimator()
    for i in 0..<3 { few.add(tMono: Double(i) * 0.1, distance: 3.0) }
    check(few.estimate(now: 0.2) == .degraded, "estimator: 3 fresh samples are degraded")
    let far = UWBQualityEstimator()
    for i in 0..<8 { far.add(tMono: Double(i) * 0.1, distance: 60.0) }
    check(far.estimate(now: 0.7) == .unavailable, "estimator: beyond 50 m is unavailable")
    check(UWBQualityEstimator().estimate(now: 0) == .unavailable, "estimator: empty is unavailable")
}

// 2. Stale detector emits one unavailable reading per gap, including
//    a session that never produced a distance.
do {
    var stale = UWBStaleDetector()
    check(!stale.shouldEmitUnavailable(now: 10), "stale: not armed, no emit")
    stale.arm(at: 0)
    check(!stale.shouldEmitUnavailable(now: 1.0), "stale: within 2 s, no emit")
    check(stale.shouldEmitUnavailable(now: 2.5), "stale: armed session with no distance emits after 2 s")
    check(!stale.shouldEmitUnavailable(now: 3.0), "stale: emits once per gap")
    stale.noteDistance(at: 4.0)
    check(!stale.shouldEmitUnavailable(now: 5.0), "stale: fresh distance, no emit")
    check(stale.shouldEmitUnavailable(now: 6.5), "stale: emits after a new 2 s gap")
    stale.disarm()
    check(!stale.shouldEmitUnavailable(now: 100), "stale: disarmed, no emit")
}

// 3. Readings never fabricate distance, direction, or quality.
let edmUnknownPeer = UWBEDMStatus(localSupported: true, peerSupported: nil, requested: false)
do {
    let m = UWBMeasurement.reading(
        tMono: 1, peerId: "anchor", distanceM: nil, direction: nil,
        horizontalAngle: nil, estimatorQuality: .high, edm: edmUnknownPeer)
    check(m.distanceM == nil && m.direction == nil && m.horizontalAngle == nil,
          "reading: nil inputs stay nil")
    check(m.quality == .unavailable, "reading: no distance means quality unavailable")
    let bad = UWBMeasurement.reading(
        tMono: 1, peerId: "anchor", distanceM: .nan,
        direction: SIMD3<Float>(.nan, 0, 1), horizontalAngle: .infinity,
        estimatorQuality: .high, edm: edmUnknownPeer)
    check(bad.distanceM == nil && bad.direction == nil && bad.horizontalAngle == nil,
          "reading: non-finite values become nil, never a number")
    check(bad.quality == .unavailable, "reading: non-finite distance is unavailable")
    let neg = UWBMeasurement.reading(
        tMono: 1, peerId: "anchor", distanceM: -0.5, direction: nil,
        horizontalAngle: nil, estimatorQuality: .high, edm: edmUnknownPeer)
    check(neg.distanceM == nil, "reading: negative distance becomes nil")
    let ok = UWBMeasurement.reading(
        tMono: 1, peerId: "anchor", distanceM: 2.5,
        direction: SIMD3<Float>(0, 0, -1), horizontalAngle: 0.1,
        estimatorQuality: .degraded, edm: edmUnknownPeer)
    check(ok.distanceM == 2.5 && ok.direction == SIMD3<Float>(0, 0, -1)
          && ok.horizontalAngle == 0.1 && ok.quality == .degraded,
          "reading: finite values pass through unchanged")
}

// 4. Stream record: envelope plus explicit nulls; EDM capability is
//    separate from activation, and activation is never claimed.
do {
    let m = UWBMeasurement.reading(
        tMono: 12.5, peerId: "anchor", distanceM: nil, direction: nil,
        horizontalAngle: nil, estimatorQuality: .high,
        edm: UWBEDMStatus(localSupported: true, peerSupported: true, requested: true))
    let rec = UWBRecord(measurement: m, t: 1793000000, seq: 7, runID: "run-x")
    let d = json(rec)
    check(MessageType.uwb == "uwb", "record: MessageType.uwb is uwb")
    check(d["type"] as? String == "uwb" && d["seq"] as? Int == 7
          && d["run_id"] as? String == "run-x" && d["t_mono"] as? Double == 12.5
          && d["t"] as? Double == 1793000000,
          "record: envelope fields t, t_mono, seq, type, run_id")
    check(d["distance_m"] is NSNull, "record: nil distance encodes as null")
    check(d["direction"] is NSNull, "record: nil direction encodes as null")
    check(d["horizontal_angle"] is NSNull, "record: nil horizontal angle encodes as null")
    check(d["quality"] as? String == "unavailable", "record: quality unavailable")
    check(d["edm_local_supported"] as? Bool == true
          && d["edm_peer_supported"] as? Bool == true
          && d["edm_requested"] as? Bool == true,
          "record: EDM capability and request fields")
    check(d["edm_active"] is NSNull, "record: EDM activation unknown encodes as null")
    check(d["edm_peer_supported"] != nil, "record: peer capability key present")

    let unk = json(UWBRecord(
        measurement: UWBMeasurement.reading(
            tMono: 1, peerId: "anchor", distanceM: 3, direction: SIMD3<Float>(0, 0, -1),
            horizontalAngle: nil, estimatorQuality: .high, edm: edmUnknownPeer),
        t: 1, seq: 0, runID: "r"))
    check(unk["edm_peer_supported"] is NSNull, "record: unknown peer capability encodes as null")
    check((unk["distance_m"] as? Double) == 3.0, "record: distance encodes as a number")
    check((unk["direction"] as? [Double]) == [0, 0, -1], "record: direction encodes as [x, y, z]")
}

// 5. Existing record encoding is unchanged (compatibility guard).
do {
    let gps = GPSRecord(t: 1, tMono: 2, seq: 3, type: MessageType.gps, runID: "r",
                        lat: 40.1, lon: -88.2, altM: 220, hAccM: 1.2, vAccM: 2,
                        speedMps: nil, courseDeg: nil, valid: true)
    let keys = Set(json(gps).keys)
    check(keys == ["t", "t_mono", "seq", "type", "run_id", "lat", "lon", "alt_m",
                   "h_acc_m", "v_acc_m", "valid"],
          "compat: GPS record keys unchanged, nil optionals still omitted")
}

// 6. Relay trust boundary: only a well-formed token for the expected peer.
do {
    func body(_ obj: [String: Any]) -> Data { try! JSONSerialization.data(withJSONObject: obj) }
    let tok = Data(repeating: 7, count: 64).base64EncodedString()
    check(UWBRelay.peerTokenData(from: body(["device_id": "anchor", "token_b64": tok]),
                                 statusCode: 200, expectedPeer: "anchor") == Data(repeating: 7, count: 64),
          "relay: valid token accepted")
    check(UWBRelay.peerTokenData(from: body(["device_id": "brain", "token_b64": tok]),
                                 statusCode: 200, expectedPeer: "anchor") == nil,
          "relay: token for a different device rejected")
    check(UWBRelay.peerTokenData(from: body(["token_b64": tok]),
                                 statusCode: 200, expectedPeer: "anchor") == nil,
          "relay: missing device_id rejected")
    check(UWBRelay.peerTokenData(from: body(["device_id": "anchor", "token_b64": tok]),
                                 statusCode: 404, expectedPeer: "anchor") == nil,
          "relay: non-200 rejected")
    check(UWBRelay.peerTokenData(from: body(["device_id": "anchor", "token_b64": "!!notbase64"]),
                                 statusCode: 200, expectedPeer: "anchor") == nil,
          "relay: bad base64 rejected")
    check(UWBRelay.peerTokenData(from: body(["device_id": "anchor", "token_b64": ""]),
                                 statusCode: 200, expectedPeer: "anchor") == nil,
          "relay: empty token rejected")
    let huge = Data(repeating: 1, count: UWBRelay.maxTokenBytes + 1).base64EncodedString()
    check(UWBRelay.peerTokenData(from: body(["device_id": "anchor", "token_b64": huge]),
                                 statusCode: 200, expectedPeer: "anchor") == nil,
          "relay: oversize token rejected")
    check(UWBRelay.peerTokenData(from: Data("not json".utf8),
                                 statusCode: 200, expectedPeer: "anchor") == nil,
          "relay: non-JSON rejected")
}

// 7. Relay request lifecycle: stopping one start generation must not
// cancel the next generation's requests. UWBRangingManager needs
// NearbyInteraction and ARKit, which do not build on the Mac, so this
// checks the URLSession behavior the manager relies on, not the manager.
// The protocol below never answers, so a task ends only if cancelled.
final class HangingProtocol: URLProtocol {
    override class func canInit(with request: URLRequest) -> Bool { true }
    override class func canonicalRequest(for request: URLRequest) -> URLRequest { request }
    override func startLoading() {}
    override func stopLoading() {}
}
do {
    func hangingSession() -> URLSession {
        let config = URLSessionConfiguration.ephemeral
        config.protocolClasses = [HangingProtocol.self]
        return URLSession(configuration: config)
    }
    let url = URL(string: "http://127.0.0.1:9/uwb/token")!
    // stop() invalidates the generation's own session; start() makes a
    // fresh one. Only the old generation's work may end.
    let old = hangingSession()
    let oldTask = old.dataTask(with: url)
    oldTask.resume()
    old.invalidateAndCancel()
    let fresh = hangingSession()
    let freshTask = fresh.dataTask(with: url)
    freshTask.resume()
    Thread.sleep(forTimeInterval: 0.5)
    check(oldTask.state != .running, "lifecycle: stop cancels the old generation's request")
    check(freshTask.state == .running, "lifecycle: stop does not cancel the next generation's request")
    fresh.invalidateAndCancel()
}

// 8. Peer token restart: the manager keeps polling while active and
// reconfigures only when the valid peer token changes. This is the
// transition UWBRangingManager.fetchPeerToken calls; the manager
// itself needs NearbyInteraction and is not run here.
do {
    func body(_ obj: [String: Any]) -> Data { try! JSONSerialization.data(withJSONObject: obj) }
    let old = Data(repeating: 1, count: 64)
    let new = Data(repeating: 2, count: 64)
    func resp(_ tok: Data) -> Data { body(["device_id": "anchor", "token_b64": tok.base64EncodedString()]) }
    func next(_ d: Data, _ last: Data?) -> Data? {
        UWBRelay.tokenToConfigure(from: d, statusCode: 200, expectedPeer: "anchor", lastAccepted: last)
    }
    check(next(resp(old), nil) == old, "restart: first valid peer token configures")
    check(next(resp(old), old) == nil, "restart: unchanged peer token does not reset the session")
    check(next(resp(new), old) == new, "restart: changed peer token reconfigures")
    check(next(Data("not json".utf8), new) == nil
          && next(body(["device_id": "anchor", "token_b64": "!!"]), new) == nil
          && UWBRelay.tokenToConfigure(from: resp(old), statusCode: 404,
                                       expectedPeer: "anchor", lastAccepted: new) == nil,
          "restart: malformed or non-200 response never reconfigures")
    check(next(resp(new), new) == nil, "restart: a rejected response leaves the accepted token in place")
    // stop() clears lastAccepted, so a new run configures even when the
    // peer did not restart and still serves the same token.
    check(next(resp(new), nil) == new, "restart: new run accepts the current peer token again")
}

// 9. Run ids: two phones, or a quick Stop and Start, in the same second
// must not share a run id (receiver file name and per-run seq), and
// every id must fit receiver.py RUN_ID_RE.
do {
    let ids = (0..<50).map { _ in RunIdentity.makeRunID() }
    check(Set(ids).count == ids.count, "run id: same-second generation gives distinct ids")
    let allow = try! NSRegularExpression(pattern: "^[A-Za-z0-9][A-Za-z0-9_.-]{0,127}$")
    check(ids.allSatisfy { allow.firstMatch(in: $0, range: NSRange($0.startIndex..., in: $0)) != nil },
          "run id: fits the receiver file name allowlist")
    check(ids.allSatisfy { $0.hasPrefix("pocketnav-") }, "run id: keeps the pocketnav- prefix")
}

// 10. Role selection: pure enum with brain/anchor identity and titles.
do {
    check(UWBRole.allCases.count == 2, "role: exactly two cases")
    check(UWBRole.brain.rawValue == "brain" && UWBRole.anchor.rawValue == "anchor",
          "role: exact raw values")
    check(UWBRole.brain.title == "Brain (cart)" && UWBRole.anchor.title == "Anchor (fixed)",
          "role: exact titles")
    check(UWBRole.brain.deviceId != UWBRole.anchor.deviceId,
          "role: distinct device ids")
    check(UWBRole.brain.deviceId == "brain" && UWBRole.brain.peerId == "anchor"
          && UWBRole.anchor.deviceId == "anchor" && UWBRole.anchor.peerId == "brain"
          && UWBRole.brain.deviceId == UWBRole.anchor.peerId
          && UWBRole.anchor.deviceId == UWBRole.brain.peerId,
          "role: complementary peer ids")
    check(UWBRole(rawValue: "brain") == .brain
          && UWBRole(rawValue: "anchor") == .anchor
          && UWBRole(rawValue: "invalid") == nil,
          "role: round-trip raw decoding")
}

print(failures == 0 ? "UWB CHECKS PASS" : "UWB CHECKS FAIL: \(failures)")
exit(failures == 0 ? 0 : 1)
