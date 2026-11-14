# Hotspot contract: map module to navigation module to dispatch module

BiteCount Auto pipeline: LISTEN (phone hears pests, server/app and python/jar) then LOCATE (hotspots pinned on a 3D map, web/map3d) then DISPATCH (this module, python/pocketnav: the robot navigates to each hotspot) then SPRAY ONLY THE SPOT then ORDER (treatment ordering, server/dispatch).

This file is the contract between the three modules. If you change it, tell the other modules.

## 0. Source of truth and reconciliation note

The authoritative hotspot contract is web/map3d/HOTSPOT-CONTRACT.md, and web/map3d/hotspots.json is the single source of truth for hotspot data. That contract appeared after this file was first written, and the two files disagree on field names and on one meaning. This section records the reconciliation. The navigation loader (python/pocketnav/pocketnav/navigation.py, function load_map3d_hotspots) accepts the map3d schema and maps it to the navigation schema as follows:

- id (map3d) maps to hotspot_id. Note map3d ids are stable only within one run, so key on id within a run, not across runs.
- local.x, local.y, local.z (map3d, ENU metres about the file origin) are the waypoint coordinates. The robot frame origin MUST be the same point as the hotspots.json origin, or a transform must be applied before navigating. If the origins differ and nobody transforms, the robot drives to the wrong spot. This is the single most likely integration bug; check it first on Sunday morning.
- activity.level (map3d) maps to priority: severe is 1, treat is 2, monitor is 3. Level clear is NOT navigated (no action needed) and level unknown is NOT navigated (no measurement). Skipped hotspots are recorded with the reason, never silently dropped.
- radiusM (map3d) is the pin position uncertainty radius in metres, NOT a treatment radius. The robot confirms arrival when its fused pose is within radiusM of the target, because the pin itself is only that accurate. The spray event copies this value as radius_m with the same meaning.
- activity (map3d) is the evidence: impulsesPerMin with a 95 percent Poisson interval, nImpulses, durationS, level, source, modelVersion. The navigation module builds its evidence string from this object. A hotspot with no activity measurement is not a hotspot.
- dataLabel REAL or DEMO, and top-level source ingest or demo, are carried through and logged. Demo hotspots are never presented as real measurements.
- surveyed and unlocated lists in the map3d file are never navigated to.

The schema in section 1 below is the navigation module's internal form. The loader accepts both forms and records which one it read. If the map3d contract changes, update the adapter, not the rest of the navigation code.

## 1. Hotspot list: web/map3d/hotspots.json

Written by the map module. Read by the navigation module. One JSON object with a list of hotspots.

```json
{
  "generated_at": "2026-11-14T10:00:00-06:00",
  "frame": "local",
  "frame_origin": "greenhouse northwest corner, x east, y north, z up, meters",
  "hotspots": [
    {
      "hotspot_id": "hs-001",
      "position": {"x": 12.5, "y": 3.0, "z": 0.0},
      "priority": 1,
      "radius_m": 1.5,
      "source": "map3d",
      "evidence": "feeding impulses 82/min, jar mode, 10 min session"
    },
    {
      "hotspot_id": "hs-002",
      "position": {"lat": 40.1103, "lon": -88.2355},
      "priority": 2,
      "radius_m": 2.0,
      "source": "map3d",
      "evidence": "wingbeat detections, 14 in 24 h"
    }
  ]
}
```

Field rules:
- hotspot_id: string, unique, stable across regenerations. Required.
- position: either local XYZ (x, y, z floats in meters) or lat/lon (lat, lon floats in decimal degrees). The top-level frame field says which: "local" or "geo". A file must use one frame for all hotspots. Required.
- frame_origin: string describing the local frame origin and axes. Required when frame is "local". The navigation module must transform local coordinates into its own working frame using this origin; if the frames do not match, the navigation module logs an error and refuses the list rather than driving to wrong coordinates.
- priority: integer, 1 is highest. Required. The navigation module visits priority 1 first.
- radius_m: float, meters. This is the pin position uncertainty radius copied from the map3d radiusM field, NOT a treatment radius. The robot confirms arrival when its fused pose enters this radius and stays inside for the dwell time, because the pin itself is only that accurate. Required.
- source: string naming the producing module, e.g. "map3d". Required.
- evidence: string, human-readable, saying what listening evidence created this hotspot. Required, because a hotspot with no evidence is not a decision, it is a guess.
- generated_at: ISO 8601 timestamp of when the list was written. Required. The navigation module logs it and refuses a list older than 24 hours unless a human overrides it, because pest activity moves.

If web/map3d/hotspots.json does not exist yet, the navigation module falls back to a sample file in python/pocketnav/examples/sample_hotspots.json and logs that it is using SAMPLE data. Sample data is never presented as measured hotspots.

## 2. Route ordering (navigation module, internal)

Order the task list by priority (1 first). Within equal priority, visit the nearest next hotspot from the current pose (greedy nearest neighbor). Greedy is not optimal and the README says so. Re-ordering happens only when a new hotspot list arrives or a hotspot is completed; the robot never re-plans mid-leg except to abort on a safety stop.

## 3. Arrival confirmation (navigation module)

The robot confirms arrival at a hotspot when its fused pose enters the hotspot radius_m and stays inside for a dwell time (default 2 seconds, configurable). Each confirmation is logged with timestamp, hotspot id, fused pose, and position error versus the hotspot center when ground truth is available. If the robot cannot reach a hotspot (pose uncertainty larger than the radius, or a sensor fault that cannot be quarantined around), it logs the hotspot as UNREACHABLE with the reason and moves to the next one. It never silently skips a hotspot.

## 4. Spray handoff event: python/pocketnav/spray_events.jsonl

Written by the navigation module, one JSON object per line, read by the dispatch module. One event per confirmed arrival.

```json
{"event_type": "spray_here", "hotspot_id": "hs-001", "timestamp": "2026-11-14T10:04:12-06:00", "robot_pose": {"x": 12.4, "y": 3.1, "z": 0.0}, "hotspot_position": {"x": 12.5, "y": 3.0, "z": 0.0}, "radius_m": 1.5, "priority": 1, "pose_uncertainty_m": 0.08, "safety_clear": false}
```

Field rules:
- event_type: always "spray_here". Required.
- hotspot_id: the hotspot just reached. Required.
- timestamp: ISO 8601, when arrival was confirmed. Required.
- robot_pose: fused pose at confirmation, same frame as the hotspot list. Required.
- hotspot_position: the hotspot center, copied from the list. Required.
- radius_m, priority: copied from the list. Required.
- pose_uncertainty_m: the fused position uncertainty (1 sigma) at confirmation. Required. Dispatch must not spray if this exceeds radius_m, because the robot does not know it is inside the spot.
- safety_clear: boolean. The navigation module always writes false. Only the dispatch layer, after confirming no person is in the treatment zone (the safety interlock), may treat the zone as clear. Navigation never asserts that a zone is safe to spray. This is the rule that keeps the spray handoff honest: arriving at a spot is not permission to spray it.

## 5. What the navigation module never claims

- It never claims the hotspots are real pest locations. The map module owns that evidence, and the evidence field must say what was heard.
- It never claims the robot sprayed anything. On stage there is no chemical, no sprayer, and no spraying. The spray event is a logged handoff, and the demo says so out loud.
- It never claims phone accuracy transfers to the robot. The phone cart run and the organizer robot log run report separate ATE numbers.
- It never claims ARKit is its SLAM system. ARKit is Apple's VIO. The team's contribution is the fusion layer, the health monitor, the route ordering, and the evaluation harness.
