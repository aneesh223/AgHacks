#!/usr/bin/env python3
"""Arrival trust-boundary regression for dispatch_server.handle_arrival.
Run: python3 test_arrival_bounds.py

Software arrival plumbing only. An accepted arrival is not a TREAT
decision and not a localization gate result. Every state, ledger, and
outbox path is redirected into a test-owned temp dir; the real
state.json, ledger.jsonl, and outbox/ are never touched.
"""

import copy
import json
import math
import os
import sys
import tempfile
import threading
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import dispatch_core as core
import dispatch_server as ds

PASS = 0
FAIL = 0


def check(name, cond, detail=""):
    global PASS, FAIL
    if cond:
        PASS += 1
        print("PASS %s" % name)
    else:
        FAIL += 1
        print("FAIL %s %s" % (name, detail))


def fresh():
    """Test-owned paths and fresh state, then one task en_route via the
    real rebuild_tasks and dispatch_task. Returns the en_route task."""
    tmp = tempfile.mkdtemp(prefix="dispatch-arrival-test-")
    ds.STATE_FILE = os.path.join(tmp, "state.json")
    ds.LEDGER_FILE = os.path.join(tmp, "ledger.jsonl")
    ds.OUTBOX_DIR = os.path.join(tmp, "outbox")
    ds.STATE = ds.fresh_state()
    ds.LEDGER = []
    hotspots, meta = core.load_hotspots(ds.EXAMPLE_HOTSPOTS)
    tasks = ds.rebuild_tasks(hotspots, "test DEMO DATA",
                             meta.get("total_area_m2", 500.0))
    return ds.dispatch_task(tasks[0])


def read(path):
    with open(path, "rb") as f:
        return f.read()


def snapshot():
    return (copy.deepcopy(ds.STATE), copy.deepcopy(ds.LEDGER),
            read(ds.STATE_FILE), read(ds.LEDGER_FILE))


def expect_reject(name, position, unc, mutate_goal=None):
    task = fresh()
    if mutate_goal:
        mutate_goal(task["goal"])
    before = snapshot()
    try:
        ds.handle_arrival(task["task_id"], position, unc, "test")
        raised = None
    except ValueError as exc:
        raised = str(exc)
    check("reject %s: ValueError" % name, raised is not None,
          "accepted; task status %s" % task["status"])
    check("reject %s: state, ledger, files unchanged" % name,
          snapshot() == before,
          "status %s, robot %s" % (task["status"], ds.STATE["robot"]))


def test_rejections():
    g = fresh()["goal"]
    gx, gy = g["x_m"], g["y_m"]
    at_goal = {"x_m": gx, "y_m": gy}
    expect_reject("far arrival 5 m off goal",
                  {"x_m": gx + 5.0, "y_m": gy}, 0.12)
    expect_reject("distance plus uncertainty over tolerance",
                  {"x_m": gx + 0.4, "y_m": gy}, 0.12)
    expect_reject("exact goal but uncertainty over tolerance",
                  at_goal, 0.6)
    expect_reject("missing uncertainty (None)", at_goal, None)
    expect_reject("NaN uncertainty", at_goal, float("nan"))
    expect_reject("inf uncertainty", at_goal, float("inf"))
    expect_reject("negative uncertainty", at_goal, -0.1)
    expect_reject("bool uncertainty", at_goal, False)
    expect_reject("string uncertainty", at_goal, "0.12")
    expect_reject("position None", None, 0.12)
    expect_reject("position list", [gx, gy], 0.12)
    expect_reject("position missing y_m", {"x_m": gx}, 0.12)
    expect_reject("position x_m None", {"x_m": None, "y_m": gy}, 0.12)
    expect_reject("position x_m NaN", {"x_m": float("nan"), "y_m": gy},
                  0.12)
    expect_reject("position y_m bool", {"x_m": gx, "y_m": True}, 0.12)
    expect_reject("position x_m string", {"x_m": str(gx), "y_m": gy},
                  0.12)
    expect_reject("goal tolerance NaN", at_goal, 0.0,
                  lambda goal: goal.update(tolerance_m=float("nan")))
    expect_reject("goal tolerance zero", at_goal, 0.0,
                  lambda goal: goal.update(tolerance_m=0.0))
    expect_reject("goal x_m bool", {"x_m": 1, "y_m": gy}, 0.0,
                  lambda goal: goal.update(x_m=True))


def test_accept_bounded():
    task = fresh()
    g = task["goal"]
    check("emitted goal tolerance is DESIGN 0.5 m",
          g["tolerance_m"] == core.GOAL_TOLERANCE_M == 0.5)
    pos = {"x_m": g["x_m"] + 0.3, "y_m": g["y_m"]}
    ds.handle_arrival(task["task_id"], pos, 0.12, "test")
    check("bounded arrival (0.3 m + 0.12 m <= 0.5 m) accepted",
          task["status"] == "spraying" and
          task["activity_started_at"] is not None,
          "status %s" % task["status"])
    check("accepted arrival records the uncertainty",
          task["pose_uncertainty_m"] == 0.12)
    check("accepted arrival logs robot_arrived",
          any(e["event"] == "robot_arrived" for e in ds.LEDGER))


def test_inhibit_pause_preserved():
    task = fresh()
    ds.set_inhibit(True, reason="test", source="test")
    g = task["goal"]
    ds.handle_arrival(task["task_id"], {"x_m": g["x_m"], "y_m": g["y_m"]},
                      0.12, "test")
    check("arrival under inhibit starts paused",
          task["status"] == "spraying" and task["activity_paused"] is True
          and task["activity_started_at"] is None)


def test_sim_driver_still_arrives():
    task = fresh()
    for _ in range(200):
        ds.sim_tick(1.0)
        if task["status"] != "en_route":
            break
    check("SIMULATED driver arrives at exact goal with 0.12 m",
          task["status"] == "spraying" and
          task["pose_uncertainty_m"] == 0.12,
          "status %s" % task["status"])


def post(base, path, body):
    req = urllib.request.Request(
        base + path, data=json.dumps(body).encode("utf-8"),
        headers={"Content-Type": "application/json"}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=5) as resp:
            return resp.status, json.loads(resp.read())
    except urllib.error.HTTPError as exc:
        return exc.code, json.loads(exc.read())


def test_http():
    task = fresh()
    g = task["goal"]
    server = ThreadingHTTPServer(("127.0.0.1", 0), ds.Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    base = "http://127.0.0.1:%d" % server.server_address[1]
    try:
        before = snapshot()
        status, body = post(base, "/api/nav/arrival", {
            "task_id": task["task_id"],
            "position": {"x_m": g["x_m"] + 5.0, "y_m": g["y_m"]},
            "pose_uncertainty_m": 0.12, "nav_source": "test"})
        check("HTTP far arrival returns 400", status == 400,
              "got %s %s" % (status, body))
        check("HTTP far arrival leaves state unchanged",
              snapshot() == before)
        status, body = post(base, "/api/nav/arrival", {
            "task_id": task["task_id"],
            "position": {"x_m": g["x_m"], "y_m": g["y_m"]},
            "nav_source": "test"})
        check("HTTP missing uncertainty returns 400 naming it",
              status == 400 and "pose_uncertainty_m" in body.get("error", ""),
              "got %s %s" % (status, body))
        check("HTTP missing uncertainty leaves state unchanged",
              snapshot() == before)
        status, body = post(base, "/api/nav/arrival", {
            "task_id": task["task_id"],
            "position": {"x_m": g["x_m"], "y_m": g["y_m"]},
            "pose_uncertainty_m": 0.12, "nav_source": "test"})
        check("HTTP bounded arrival returns 200 spraying",
              status == 200 and body["task"]["status"] == "spraying",
              "got %s %s" % (status, body))
    finally:
        server.shutdown()
        server.server_close()


if __name__ == "__main__":
    real = [os.path.join(HERE, n) for n in ("state.json", "ledger.jsonl")]
    real_before = [read(p) if os.path.exists(p) else None for p in real]
    test_rejections()
    test_accept_bounded()
    test_inhibit_pause_preserved()
    test_sim_driver_still_arrives()
    test_http()
    real_after = [read(p) if os.path.exists(p) else None for p in real]
    check("real state.json and ledger.jsonl untouched",
          real_before == real_after)
    print("---")
    print("%d passed, %d failed" % (PASS, FAIL))
    sys.exit(1 if FAIL else 0)
