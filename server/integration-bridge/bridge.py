#!/usr/bin/env python3
"""BiteCount Auto integration bridge.

Glue between the Automation modules. It does not replace any of
them; it translates between their contracts and drives the end to end
flow so the team can verify the pipeline on DEMO hotspot data.

Subcommands:
  adapt   map3d hotspots.json -> dispatch schema JSON
  e2e     full run against a live dispatch server: load hotspots
          (queue), dispatch a task, replay the pocketnav Navigator to
          the outbox goal, post the arrival back, pause and resume the
          activity through the dispatch inhibit API with a SYNTHETIC
          inhibit input, finish the activity, and check the treatment
          ledger. Orders and savings are CUT from the entry and are
          not exercised here.

This is a software replay on DEMO data with SYNTHETIC poses and
SYNTHETIC inhibit inputs. It is not a live filter run and not a
hardware result.

The dispatch module was written before map3d existed, so its hotspot
schema differs from the map3d contract. This file is the adapter.
Every mapping below is a DESIGN decision, documented in
docs/INTEGRATION.md. Nothing here invents a measurement.

Adapter mappings (map3d -> dispatch):
  x_m, y_m        local.x, local.y (ENU metres about the map3d origin).
                  The robot depot is the map3d origin (0, 0). This is
                  the frame decision D4 in INTEGRATION.md.
  zone            hotspot label, or "site" when there is none.
  area_m2         pi * radiusM^2. DESIGN: the treatment area is the
                  pin uncertainty circle, because the pest could be
                  anywhere inside it. radiusM is a position error,
                  not a spray radius; treating the whole circle is
                  the honest consequence of a 5 m GPS pin.
  pressure_index  min(1, impulsesPerMin / 40). DESIGN: aligns the
                  map3d level thresholds with the dispatch tiers.
                  5/min -> 0.125 MONITOR, 15/min -> 0.375 TREAT SOON,
                  30/min -> 0.75 TREAT NOW.
  impulses_per_min  activity.impulsesPerMin, unchanged.
  wingbeat_count_24h  0. The map3d schema carries no wingbeat count;
                  zero means "no wingbeat count recorded", not "no
                  insects flew".
  identified_species  species common name, slugified, when a species
                  object exists; null otherwise. Only whitefly names
                  match a product in dispatch; anything else becomes
                  an inspect task, which is the honest output.
  source          "LIVE MEASUREMENT" when dataLabel is REAL,
                  "DEMO DATA" when it is DEMO.
  measured_at     hotspot timestamp, unchanged.
  radius_m        extra field, radiusM copied through: the map3d pin
                  position error radius. Dispatch ignores it, and the
                  nav replay keeps it as metadata only; arrival is
                  judged against the outbox goal.tolerance_m.
  total_area_m2   COMPUTED bounding box of all hotspot and surveyed
                  local coordinates, plus a 10 m margin each side.

Nav replay: the bridge feeds the real pocketnav Navigator a
SYNTHETIC straight line drive from the robot position to the outbox
goal at the DESIGN speed of 0.5 m/s, 10 Hz, sigma 0.12 m, dwell 2 s.
For each task the goal x, y and the arrival tolerance come from the
outbox file dispatch emitted (a missing or invalid file fails the
run), and the arrival distance plus the pose uncertainty must fit
inside that tolerance. Three quantities stay separate: the map3d pin
radius (metadata), the dispatch arrival tolerance (judged here), and
the localization gate err95 threshold (not evaluated here). An
arrival is not gate authorization. The Navigator code is real; the pose stream is synthetic and labeled
as such in the arrival POST (nav_source). The full filter evaluation
on KITTI ground truth lives in pocketnav run_nav.py, not here.

Inhibit replay: PocketGuard is CUT from the entry, so no person
detector runs here. The bridge posts a SYNTHETIC inhibit on, then a
SYNTHETIC inhibit off, straight to the dispatch /api/safety/inhibit
API, with the source field labeled SYNTHETIC. This exercises the
dispatch pause and resume path only; it says nothing about any
detector.

No em dashes in this file, by team rule.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import subprocess
import sys
import time
import urllib.request
import urllib.error
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
REPO = HERE.parent.parent
MAP3D_HOTSPOTS = REPO / "web" / "map3d" / "hotspots.json"
DISPATCH_DIR = REPO / "server" / "dispatch"
POCKETNAV_PY = REPO / "python" / "pocketnav"

sys.path.insert(0, str(DISPATCH_DIR))
sys.path.insert(0, str(POCKETNAV_PY))

import dispatch_core  # noqa: E402

from pocketnav.gate import GateConfig  # noqa: E402
from pocketnav.navigation import (  # noqa: E402
    Hotspot,
    Navigator,
)

PRESSURE_SCALE = 40.0  # impulses/min that maps to pressure 1.0, DESIGN
TOTAL_AREA_MARGIN_M = 10.0  # margin around the surveyed box, DESIGN
DRIVE_SPEED_M_S = 0.5  # DESIGN, matches the dispatch sim driver
DRIVE_HZ = 10.0
DRIVE_SIGMA_M = 0.12  # DESIGN, matches the dispatch sim driver value
DWELL_S = 2.0  # contract dwell time


# --- adapter ----------------------------------------------------------

def slugify_species(common: str) -> str:
    name = common.strip().lower().replace(" ", "_")
    if "greenhouse_whitefly" in name:
        return "greenhouse_whitefly"
    if "whitefly" in name:
        return "whitefly"
    return name


def adapt_hotspot(hs: dict) -> dict:
    activity = hs.get("activity") or {}
    ipm = float(activity.get("impulsesPerMin", 0.0))
    radius_m = float(hs["radiusM"])
    species = hs.get("species")
    return {
        "id": hs["id"],
        "zone": hs.get("label") or "site",
        "x_m": round(float(hs["local"]["x"]), 3),
        "y_m": round(float(hs["local"]["y"]), 3),
        "area_m2": round(math.pi * radius_m * radius_m, 2),
        "pressure_index": round(min(1.0, ipm / PRESSURE_SCALE), 4),
        "impulses_per_min": ipm,
        "wingbeat_count_24h": 0,
        "identified_species": (
            slugify_species(species["common"]) if species else None
        ),
        "source": ("LIVE MEASUREMENT" if hs.get("dataLabel") == "REAL"
                   else "DEMO DATA"),
        "measured_at": hs["timestamp"],
        "radius_m": radius_m,
        "map3d_level": activity.get("level", "unknown"),
    }


def adapt_file(map3d_path: Path):
    """Return (adapted hotspots, total_area_m2, mapping rows)."""
    with open(map3d_path, "r", encoding="utf-8") as f:
        data = json.load(f)
    hotspots = [adapt_hotspot(hs) for hs in data["hotspots"]]
    for hs in hotspots:
        dispatch_core.validate_hotspot(hs)
    xs = [h["local"]["x"] for h in data["hotspots"]]
    ys = [h["local"]["y"] for h in data["hotspots"]]
    for pt in data.get("surveyed", []):
        xs.append(pt["local"]["x"])
        ys.append(pt["local"]["y"])
    width = max(xs) - min(xs) + 2 * TOTAL_AREA_MARGIN_M
    height = max(ys) - min(ys) + 2 * TOTAL_AREA_MARGIN_M
    total_area = round(width * height, 2)
    rows = []
    for raw, ad in zip(data["hotspots"], hotspots):
        tier = dispatch_core.tier_for_pressure(ad["pressure_index"])
        rows.append({
            "id": ad["id"],
            "level": ad["map3d_level"],
            "impulses_per_min": ad["impulses_per_min"],
            "pressure_index": ad["pressure_index"],
            "tier": tier,
            "task": "yes" if tier != "MONITOR" else "no",
            "area_m2": ad["area_m2"],
            "species": ad["identified_species"],
        })
    return hotspots, total_area, rows


def level_tier_consistent(rows) -> list:
    """Check the map3d level and the dispatch tier agree on every row.

    severe must be TREAT NOW, treat must be TREAT SOON, monitor and
    clear must be MONITOR. Returns a list of mismatches (empty is good).
    """
    want = {"severe": "TREAT NOW", "treat": "TREAT SOON",
            "monitor": "MONITOR", "clear": "MONITOR", "unknown": "MONITOR"}
    bad = []
    for row in rows:
        if want.get(row["level"]) != row["tier"]:
            bad.append("%s: level %s maps to tier %s, expected %s"
                       % (row["id"], row["level"], row["tier"],
                          want.get(row["level"])))
    return bad


# --- HTTP helper ------------------------------------------------------

def http_json(method, url, payload=None, timeout=10):
    body = json.dumps(payload).encode("utf-8") if payload is not None else None
    req = urllib.request.Request(url, data=body, method=method)
    if body is not None:
        req.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        raw = exc.read().decode("utf-8")
        try:
            return exc.code, json.loads(raw)
        except ValueError:
            return exc.code, {"error": raw}


# --- nav replay -------------------------------------------------------

def read_outbox_goal(dispatch_dir, task_id, out_dir):
    """Read the outbox file dispatch emitted for task_id and return its
    goal (x_m, y_m, tolerance_m). Raises ValueError when the file is
    missing or the goal is invalid. A copy of the consumed file goes to
    out_dir/outbox so the run output records what was driven to."""
    path = Path(dispatch_dir) / "outbox" / ("task_%s.json" % task_id)
    if not path.exists():
        raise ValueError("outbox file missing: %s" % path)
    raw = path.read_text(encoding="utf-8")
    try:
        data = json.loads(raw)
        goal = data["goal"]
        vals = [float(goal[k]) for k in ("x_m", "y_m", "tolerance_m")]
    except (ValueError, KeyError, TypeError) as exc:
        raise ValueError("outbox file invalid: %s (%r)" % (path, exc))
    if data.get("task_id") != task_id:
        raise ValueError("outbox file %s has task_id %r"
                         % (path, data.get("task_id")))
    if not all(math.isfinite(v) for v in vals) or vals[2] <= 0:
        raise ValueError("outbox goal invalid: %s %s" % (path, goal))
    copy_dir = Path(out_dir) / "outbox"
    copy_dir.mkdir(parents=True, exist_ok=True)
    (copy_dir / path.name).write_text(raw, encoding="utf-8")
    return {"x_m": vals[0], "y_m": vals[1], "tolerance_m": vals[2]}


def arrival_within_tolerance(ev, goal):
    """Arrival distance to the outbox goal plus the reported pose
    uncertainty must not exceed the emitted goal tolerance_m.
    Returns (ok, detail)."""
    err = math.hypot(ev["robot_pose"]["x"] - goal["x_m"],
                     ev["robot_pose"]["y"] - goal["y_m"])
    total = err + ev["pose_uncertainty_m"]
    return (total <= goal["tolerance_m"],
            "distance %.3f m + uncertainty %.3f m = %.3f m vs emitted "
            "tolerance %.3f m" % (err, ev["pose_uncertainty_m"], total,
                                  goal["tolerance_m"]))


def replay_drive(start, goal, tolerance_m, pin_radius_m, hotspot_id,
                 priority, dwell_s=DWELL_S):
    """Drive the real Navigator from start to goal on a SYNTHETIC
    straight line pose stream. The Navigator arrival radius is the
    dispatch outbox tolerance_m; the map3d pin radius is copied onto
    each event as radius_m, metadata only. Returns (events, n_steps,
    drive_s)."""
    hotspot = Hotspot(
        hotspot_id=hotspot_id,
        position=np.array([goal[0], goal[1], 0.0]),
        position_raw={"x": goal[0], "y": goal[1], "z": 0.0},
        priority=priority,
        radius_m=tolerance_m,
        source="map3d",
        evidence="bridge replay: SYNTHETIC drive to the outbox goal",
    )
    nav = Navigator([hotspot], dwell_s=dwell_s)
    start = np.array([start[0], start[1], 0.0], dtype=float)
    goal_v = np.array([goal[0], goal[1], 0.0], dtype=float)
    dist = float(np.linalg.norm(goal_v - start))
    dt = 1.0 / DRIVE_HZ
    direction = (goal_v - start) / dist if dist > 0 else np.zeros(3)
    t = 0.0
    steps = 0
    events = []
    pose = start.copy()
    while True:
        events += nav.step(t, pose, DRIVE_SIGMA_M, frozenset())
        steps += 1
        if nav.done:
            break
        remaining = float(np.linalg.norm(goal_v - pose))
        step_len = DRIVE_SPEED_M_S * dt
        if remaining > step_len:
            pose = pose + direction * step_len
        else:
            pose = goal_v.copy()
        t += dt
        if t > 3600:
            raise RuntimeError("replay drive timed out for %s" % hotspot_id)
    nav.finish(t)
    for ev in events:
        ev["arrival_tolerance_m"] = tolerance_m
        ev["radius_m"] = pin_radius_m
    return events, steps, t


# --- e2e --------------------------------------------------------------

class Check:
    def __init__(self):
        self.results = []

    def record(self, name, ok, detail=""):
        self.results.append({"check": name, "pass": bool(ok),
                             "detail": detail})
        print(("PASS " if ok else "FAIL ") + name
              + (" | " + detail if detail else ""))

    def failed(self):
        return [r for r in self.results if not r["pass"]]


def e2e_run(base_url, dispatch_dir, map3d_path, out_dir):
    check = Check()
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    # 1. Adapt map3d hotspots and load them into dispatch.
    hotspots, total_area, rows = adapt_file(map3d_path)
    adapted_path = out_dir / "hotspots-dispatch.json"
    with open(adapted_path, "w", encoding="utf-8") as f:
        json.dump({"hotspots": hotspots, "total_area_m2": total_area,
                   "source_label": "map3d hotspots.json via bridge adapter",
                   "adapted_from": str(map3d_path)}, f, indent=2)
    print("adapted %d hotspots, total_area_m2 %.2f, wrote %s"
          % (len(hotspots), total_area, adapted_path))
    for row in rows:
        print("  %s level=%s ipm=%s pressure=%s tier=%s task=%s species=%s"
              % (row["id"], row["level"], row["impulses_per_min"],
                 row["pressure_index"], row["tier"], row["task"],
                 row["species"]))
    mismatches = level_tier_consistent(rows)
    check.record("level-to-tier mapping consistent everywhere",
                 not mismatches, "; ".join(mismatches) or "6/6 rows agree")

    status, resp = http_json(
        "POST", base_url + "/api/hotspots/load",
        {"hotspots": hotspots, "total_area_m2": total_area,
         "source": "map3d hotspots.json via bridge adapter"})
    check.record("dispatch loads adapted map3d hotspots",
                 status == 200 and "tasks" in resp,
                 "HTTP %s, %s tasks" % (status, len(resp.get("tasks", []))))
    if status != 200:
        print("load failed: %s" % resp)
        return check
    tasks = resp["tasks"]
    expect_order = ["task-HS-001", "task-HS-002", "task-HS-005"]
    got_order = [t["task_id"] for t in tasks]
    check.record("task order is pressure first",
                 got_order == expect_order,
                 "got %s" % got_order)
    check.record("all demo tasks are inspect (no whitefly identified)",
                 all(t["action"] == "inspect" for t in tasks),
                 "%d inspect, %d treat"
                 % (sum(1 for t in tasks if t["action"] == "inspect"),
                    sum(1 for t in tasks if t["action"] == "treat")))
    check.record("HS-001 tier is TREAT NOW",
                 tasks[0]["tier"] == "TREAT NOW",
                 "tier=%s pressure=%s"
                 % (tasks[0]["tier"], tasks[0]["pressure_index"]))

    # The map3d pin radius (radiusM) is kept as metadata only. Arrival
    # is judged against the dispatch outbox goal.tolerance_m. Neither
    # is the localization gate err95 threshold, which this run does
    # not evaluate.
    radius_by_id = {h["id"]: h["radius_m"] for h in hotspots}
    goal_by_id = {h["id"]: (h["x_m"], h["y_m"]) for h in hotspots}
    outbox_goals = {}

    def consume_outbox(task, n):
        try:
            goal = read_outbox_goal(dispatch_dir, task["task_id"], out_dir)
        except ValueError as exc:
            check.record("outbox task %d file consumed" % n, False,
                         str(exc))
            return None
        check.record("outbox task %d file consumed" % n, True,
                     "goal=%s" % goal)
        want = goal_by_id[task["hotspot_id"]]
        check.record("outbox goal %d matches map3d ENU coordinates" % n,
                     abs(goal["x_m"] - want[0]) < 0.01
                     and abs(goal["y_m"] - want[1]) < 0.01,
                     "goal=%s" % goal)
        print("NOTE: %s arrival tolerance %.2f m (dispatch outbox goal); "
              "map3d pin radiusM %.1f m is metadata only; localization "
              "gate err95 threshold %.1f m is not evaluated here. An "
              "arrival is not gate authorization."
              % (task["task_id"], goal["tolerance_m"],
                 radius_by_id[task["hotspot_id"]],
                 GateConfig().tolerance_m))
        outbox_goals[task["task_id"]] = goal
        return goal

    # 2. Dispatch task 1, read the outbox file.
    task1 = tasks[0]
    status, resp = http_json(
        "POST", base_url + "/api/tasks/%s/dispatch" % task1["task_id"])
    check.record("dispatch task 1 (HS-001)",
                 status == 200 and resp.get("task", {}).get("status")
                 == "en_route", "HTTP %s" % status)
    goal1 = consume_outbox(task1, 1)
    if goal1 is None:
        return check

    # 3. PocketNav replay to the outbox goal.
    events, steps, drive_s = replay_drive(
        (0.0, 0.0), (goal1["x_m"], goal1["y_m"]), goal1["tolerance_m"],
        radius_by_id["HS-001"], "HS-001", 1)
    check.record("pocketnav Navigator confirms arrival (HS-001)",
                 len(events) == 1,
                 "%d events, %d steps, %.1f s simulated drive"
                 % (len(events), steps, drive_s))
    if events:
        check.record("arrival 1 within emitted outbox tolerance",
                     *arrival_within_tolerance(events[0], goal1))
    spray_path = out_dir / "spray_events_e2e.jsonl"
    with open(spray_path, "w", encoding="utf-8") as f:
        for ev in events:
            f.write(json.dumps(ev) + "\n")
    if events:
        check.record("spray event carries safety_clear false",
                     events[0]["safety_clear"] is False,
                     "pose_uncertainty_m=%s"
                     % events[0]["pose_uncertainty_m"])
        print("  spray event: %s" % json.dumps(events[0]))

    # 4. Arrival back to dispatch.
    ev = events[0]
    status, resp = http_json(
        "POST", base_url + "/api/nav/arrival",
        {"task_id": task1["task_id"],
         "position": {"x_m": ev["robot_pose"]["x"],
                      "y_m": ev["robot_pose"]["y"]},
         "pose_uncertainty_m": ev["pose_uncertainty_m"],
         "nav_source": "pocketnav Navigator, SYNTHETIC drive replay"})
    check.record("arrival POST moves task to spraying",
                 status == 200 and resp.get("task", {}).get("status")
                 == "spraying", "HTTP %s" % status)

    # 5. Inhibit pause and resume via the dispatch API, SYNTHETIC input.
    print("NOTE: inhibit on/off below is SYNTHETIC input posted directly "
          "to dispatch; no detector runs.")
    status, resp = http_json(
        "POST", base_url + "/api/safety/inhibit",
        {"inhibit": True,
         "reason": "person_in_zone: SYNTHETIC e2e input",
         "person_id": "synthetic-1",
         "separation_m": 1.4,
         "source": "SYNTHETIC e2e inhibit input"})
    check.record("inhibit POST pauses the activity",
                 status == 200 and resp.get("inhibit", {}).get("inhibited")
                 is True, "HTTP %s" % status)
    _, state = http_json("GET", base_url + "/api/state")
    t1 = [t for t in state["tasks"] if t["task_id"] == task1["task_id"]][0]
    check.record("task shows activity_paused true",
                 t1["activity_paused"] is True,
                 "activity_seconds=%.1f" % t1["activity_seconds"])
    paused_seconds = t1["activity_seconds"]
    time.sleep(2.0)
    _, state = http_json("GET", base_url + "/api/state")
    t1 = [t for t in state["tasks"] if t["task_id"] == task1["task_id"]][0]
    check.record("activity clock frozen while inhibited",
                 t1["activity_seconds"] == paused_seconds,
                 "%.1f s before and after a 2 s wait"
                 % t1["activity_seconds"])

    status, resp = http_json(
        "POST", base_url + "/api/safety/inhibit",
        {"inhibit": False, "reason": "zone clear: SYNTHETIC e2e input",
         "person_id": None, "separation_m": 4.2,
         "source": "SYNTHETIC e2e inhibit input"})
    check.record("inhibit clear POST resumes the activity",
                 status == 200 and resp.get("inhibit", {}).get("inhibited")
                 is False, "HTTP %s" % status)
    _, state = http_json("GET", base_url + "/api/state")
    t1 = [t for t in state["tasks"] if t["task_id"] == task1["task_id"]][0]
    check.record("task shows activity_paused false",
                 t1["activity_paused"] is False, "")
    resumed_seconds = t1["activity_seconds"]
    time.sleep(2.0)
    _, state = http_json("GET", base_url + "/api/state")
    t1 = [t for t in state["tasks"] if t["task_id"] == task1["task_id"]][0]
    check.record("activity clock advances after resume",
                 t1["activity_seconds"] > resumed_seconds,
                 "%.1f s -> %.1f s over a 2 s wait"
                 % (resumed_seconds, t1["activity_seconds"]))

    # 6. Finish task 1 at 100x sim speed.
    http_json("POST", base_url + "/api/sim/speed", {"factor": 100})
    done = False
    for _ in range(30):
        time.sleep(1.0)
        _, state = http_json("GET", base_url + "/api/state")
        t1 = [t for t in state["tasks"]
              if t["task_id"] == task1["task_id"]][0]
        if t1["status"] == "done":
            done = True
            break
    check.record("task 1 completes at 100x sim speed", done,
                 "status=%s" % t1["status"])
    if done:
        check.record("task 1 covers its full planned area",
                     abs(t1["area_covered_m2"] - t1["area_m2"]) < 0.01,
                     "covered %.2f of %.2f m2"
                     % (t1["area_covered_m2"], t1["area_m2"]))
        check.record("inspect task uses no product",
                     t1["product_used"] is None, "")

    # 7. Task 2: dispatch, replay from HS-001, arrival, stop early.
    http_json("POST", base_url + "/api/sim/speed", {"factor": 1})
    task2 = tasks[1]
    status, resp = http_json(
        "POST", base_url + "/api/tasks/%s/dispatch" % task2["task_id"])
    check.record("dispatch task 2 (HS-002) after task 1 done",
                 status == 200 and resp.get("task", {}).get("status")
                 == "en_route", "HTTP %s" % status)
    goal2 = consume_outbox(task2, 2)
    if goal2 is None:
        return check
    events2, steps2, drive_s2 = replay_drive(
        (goal1["x_m"], goal1["y_m"]), (goal2["x_m"], goal2["y_m"]),
        goal2["tolerance_m"], radius_by_id["HS-002"], "HS-002", 2)
    check.record("pocketnav Navigator confirms arrival (HS-002)",
                 len(events2) == 1,
                 "%d steps, %.1f s simulated drive"
                 % (steps2, drive_s2))
    if events2:
        check.record("arrival 2 within emitted outbox tolerance",
                     *arrival_within_tolerance(events2[0], goal2))
    with open(spray_path, "a", encoding="utf-8") as f:
        for ev2 in events2:
            f.write(json.dumps(ev2) + "\n")
    ev2 = events2[0]
    status, resp = http_json(
        "POST", base_url + "/api/nav/arrival",
        {"task_id": task2["task_id"],
         "position": {"x_m": ev2["robot_pose"]["x"],
                      "y_m": ev2["robot_pose"]["y"]},
         "pose_uncertainty_m": ev2["pose_uncertainty_m"],
         "nav_source": "pocketnav Navigator, SYNTHETIC drive replay"})
    check.record("arrival POST moves task 2 to spraying",
                 status == 200 and resp.get("task", {}).get("status")
                 == "spraying", "HTTP %s" % status)
    http_json("POST", base_url + "/api/sim/speed", {"factor": 10})
    time.sleep(2.0)
    status, resp = http_json(
        "POST", base_url + "/api/tasks/%s/stop" % task2["task_id"],
        {"reason": "e2e test: stopped early on purpose"})
    t2 = resp.get("task", {})
    partial_ok = (status == 200 and t2.get("status") == "done"
                  and 0 < t2.get("area_covered_m2", 0)
                  < t2.get("area_m2", 0))
    check.record("stop early reports honest partial coverage",
                 partial_ok,
                 "covered %.2f of %.2f m2"
                 % (t2.get("area_covered_m2", -1),
                    t2.get("area_m2", -1)))

    # 8. Treatment ledger. Orders and savings are CUT, not checked.
    _, ledger = http_json("GET", base_url + "/api/ledger")
    events_seen = [e["event"] for e in ledger.get("ledger", [])]
    need = ["tasks_rebuilt", "task_dispatched", "robot_arrived",
            "activity_started", "spray_inhibit_on", "activity_paused",
            "spray_inhibit_off", "activity_resumed",
            "activity_completed", "task_done", "activity_stopped"]
    missing = [e for e in need if e not in events_seen]
    check.record("ledger holds the full audit trail",
                 not missing,
                 "%d events, missing=%s" % (len(events_seen), missing))

    report = {
        "checks": check.results,
        "n_pass": sum(1 for r in check.results if r["pass"]),
        "n_fail": len(check.failed()),
        "adapted_hotspots": adapted_path.name,
        "total_area_m2": total_area,
        "mapping_rows": rows,
        "outbox_goals_consumed": outbox_goals,
        "map3d_pin_radius_m_metadata": {
            h["id"]: h["radius_m"] for h in hotspots},
        "localization_gate_err95_threshold_m": {
            "value": GateConfig().tolerance_m, "label": "DESIGN",
            "evaluated_here": False},
        "note": "Arrival is judged against the dispatch outbox "
                "goal.tolerance_m. It is not gate authorization.",
    }
    with open(out_dir / "e2e-report.json", "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2)
    print("checks: %d pass, %d fail"
          % (report["n_pass"], report["n_fail"]))
    return check


def main():
    parser = argparse.ArgumentParser(description="BiteCount Auto bridge")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_adapt = sub.add_parser("adapt", help="adapt map3d hotspots to dispatch")
    p_adapt.add_argument("--map3d", type=Path, default=MAP3D_HOTSPOTS)
    p_adapt.add_argument("--out", type=Path, required=True)

    p_e2e = sub.add_parser("e2e", help="end to end run vs a live server")
    p_e2e.add_argument("--dispatch-url", default="http://127.0.0.1:18001")
    p_e2e.add_argument("--dispatch-dir", type=Path, required=True,
                       help="dispatch directory the server runs from, "
                       "for reading outbox files")
    p_e2e.add_argument("--map3d", type=Path, default=MAP3D_HOTSPOTS)
    p_e2e.add_argument("--out-dir", type=Path, required=True,
                       help="scratch dir for the run outputs; no "
                       "default, so tracked files are never overwritten")

    args = parser.parse_args()
    if args.cmd == "adapt":
        hotspots, total_area, rows = adapt_file(args.map3d)
        with open(args.out, "w", encoding="utf-8") as f:
            json.dump({"hotspots": hotspots, "total_area_m2": total_area,
                       "source_label": "map3d hotspots.json via bridge "
                                       "adapter",
                       "adapted_from": str(args.map3d)}, f, indent=2)
        print("wrote %s: %d hotspots, total_area_m2 %.2f"
              % (args.out, len(hotspots), total_area))
        for row in rows:
            print("  %s level=%s ipm=%s pressure=%s tier=%s task=%s"
                  % (row["id"], row["level"], row["impulses_per_min"],
                     row["pressure_index"], row["tier"], row["task"]))
        bad = level_tier_consistent(rows)
        if bad:
            print("MISMATCH: %s" % "; ".join(bad))
            return 1
        print("level-to-tier mapping consistent on all rows")
        return 0

    check = e2e_run(args.dispatch_url, args.dispatch_dir, args.map3d,
                    args.out_dir)
    return 1 if check.failed() else 0


if __name__ == "__main__":
    raise SystemExit(main())
