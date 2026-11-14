#!/usr/bin/env python3
"""BiteCount Auto dispatch server: task queue, activity ledger, orders.

Serves the dispatch web UI and the JSON API that pocketnav (robot
navigation) and pocketguard (people safety) talk to. Standard library
only, nothing to install.

Usage:
  python3 dispatch_server.py                 # HTTP on port 8001
  python3 dispatch_server.py --port 8001     # explicit port
  python3 dispatch_server.py --demo          # preload the DEMO hotspots

State lives in state.json in this directory and the activity ledger in
ledger.jsonl (one JSON event per line). Both survive a server restart.

API (full contracts in DISPATCH-CONTRACT.md):
  GET  /api/state            full state: tasks, robot, inhibit, orders
  POST /api/hotspots/load    {path} or {hotspots: [...]} -> rebuild tasks
  POST /api/tasks/<id>/dispatch   send the next task to the robot
  POST /api/tasks/<id>/stop       stop the active activity early
  POST /api/tasks/<id>/retry      requeue a blocked task
  POST /api/nav/arrival      pocketnav arrival confirmation
  POST /api/nav/failure      pocketnav failure report -> task blocked
  POST /api/safety/inhibit   pocketguard spray inhibit on/off
  GET  /api/safety/state     current inhibit state (for nav polling)
  GET  /api/orders           order cards for the current tasks
  POST /api/orders/<product>/confirm   user-confirmed quote (not a buy)
  GET  /api/savings?product=...&overhead=...   targeted vs blanket math
  GET  /api/ledger           activity ledger, JSON or ?format=csv
  POST /api/sim/speed        {factor} demo speed multiplier, SIMULATED

The simulated robot driver: when no real pocketnav process is
connected, the built-in driver moves a virtual robot from the depot to
each dispatched goal at the DESIGN speed and reports arrivals itself.
Every state snapshot labels the driver as SIMULATED or LIVE so the
stage demo never passes a simulation off as a real robot run.
"""

import argparse
import csv
import io
import json
import math
import os
import sys
import threading
import time
from datetime import datetime, timezone
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import dispatch_core as core

STATE_FILE = os.path.join(HERE, "state.json")
LEDGER_FILE = os.path.join(HERE, "ledger.jsonl")
OUTBOX_DIR = os.path.join(HERE, "outbox")
MAP3D_HOTSPOTS = os.path.join(HERE, "..", "map3d", "hotspots.json")
EXAMPLE_HOTSPOTS = os.path.join(HERE, "hotspots.example.json")

PRODUCTS, _CATALOG_META = core.load_products()

LOCK = threading.RLock()


def now_iso():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def fresh_state():
    return {
        "hotspots": [],
        "hotspots_source": "none loaded",
        "total_area_m2": 500.0,
        "tasks": [],
        "robot": {
            "driver": "SIMULATED",
            "position": {"x_m": 0.0, "y_m": 0.0},
            "active_task_id": None,
            "moving": False,
        },
        "inhibit": {
            "inhibited": False,
            "reason": None,
            "person_id": None,
            "separation_m": None,
            "source": None,
            "since": None,
        },
        "sim_speed": 1.0,
        "confirmed_quotes": {},
        "overhead_usd": 0.0,
        "savings_product_id": "encarsia_5000",
        "updated_at": now_iso(),
    }


STATE = fresh_state()
LEDGER = []


def load_state_from_disk():
    global STATE, LEDGER
    if os.path.exists(STATE_FILE):
        try:
            with open(STATE_FILE, "r", encoding="utf-8") as f:
                STATE = json.load(f)
        except (ValueError, OSError):
            STATE = fresh_state()
    if os.path.exists(LEDGER_FILE):
        LEDGER = []
        with open(LEDGER_FILE, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line:
                    try:
                        LEDGER.append(json.loads(line))
                    except ValueError:
                        pass


def save_state():
    STATE["updated_at"] = now_iso()
    tmp = STATE_FILE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(STATE, f, indent=2)
    os.replace(tmp, STATE_FILE)


def log_event(event, task_id=None, detail=None):
    """Append one ledger event, in memory and on disk."""
    entry = {"ts": now_iso(), "event": event}
    if task_id:
        entry["task_id"] = task_id
    if detail:
        entry["detail"] = detail
    LEDGER.append(entry)
    with open(LEDGER_FILE, "a", encoding="utf-8") as f:
        f.write(json.dumps(entry) + "\n")
    return entry


def find_task(task_id):
    for task in STATE["tasks"]:
        if task["task_id"] == task_id:
            return task
    return None


def active_task():
    for task in STATE["tasks"]:
        if task["status"] in ("en_route", "spraying"):
            return task
    return None


def write_outbox(task):
    """Write the robot task file pocketnav consumes."""
    os.makedirs(OUTBOX_DIR, exist_ok=True)
    payload = {
        "task_id": task["task_id"],
        "hotspot_id": task["hotspot_id"],
        "zone": task["zone"],
        "priority": task["priority"],
        "tier": task["tier"],
        "action": task["action"],
        "goal": task["goal"],
        "area_m2": task["area_m2"],
        "product_id": task["product_id"],
        "product_qty": task["product_qty"],
        "dispatched_at": task["dispatched_at"],
        "source": task["source"],
        "contract_version": "dispatch-contract-1",
    }
    path = os.path.join(OUTBOX_DIR, "task_%s.json" % task["task_id"])
    with open(path, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2)
    return path


def rebuild_tasks(hotspots, source_label, total_area_m2):
    """Replace the task list from a hotspot list. Active tasks survive."""
    if active_task():
        raise ValueError("a task is active; stop it before reloading "
                         "hotspots")
    new_tasks = core.build_tasks(hotspots, PRODUCTS)
    for task in new_tasks:
        task["created_at"] = now_iso()
    STATE["hotspots"] = hotspots
    STATE["hotspots_source"] = source_label
    STATE["total_area_m2"] = float(total_area_m2)
    STATE["tasks"] = new_tasks
    STATE["confirmed_quotes"] = {}
    log_event("tasks_rebuilt", detail={
        "source": source_label,
        "hotspots": len(hotspots),
        "tasks": len(new_tasks),
        "treat": sum(1 for t in new_tasks if t["action"] == "treat"),
        "inspect": sum(1 for t in new_tasks if t["action"] == "inspect"),
    })
    save_state()
    return new_tasks


def dispatch_task(task):
    """Send one queued task to the robot. One active task at a time."""
    if active_task():
        raise ValueError("task %s is already active; one robot, one task"
                         % active_task()["task_id"])
    core.transition(task, "en_route")
    task["dispatched_at"] = now_iso()
    STATE["robot"]["active_task_id"] = task["task_id"]
    STATE["robot"]["moving"] = True
    outbox_path = write_outbox(task)
    log_event("task_dispatched", task["task_id"], {
        "goal": task["goal"],
        "action": task["action"],
        "product_id": task["product_id"],
        "outbox": os.path.basename(outbox_path),
    })
    save_state()
    return task


def _finite_number(value, name):
    """A real finite JSON number. bool, str, None, NaN, inf rejected."""
    if isinstance(value, bool) or not isinstance(value, (int, float)) \
            or not math.isfinite(value):
        raise ValueError("%s must be a finite number, got %r"
                         % (name, value))
    return float(value)


def check_arrival_bound(goal, position, pose_uncertainty_m):
    """Arrival trust boundary. Raises ValueError, mutating nothing,
    unless distance(position, goal) + pose_uncertainty_m is within the
    emitted goal.tolerance_m. Software arrival plumbing only: passing
    this is not a localization gate result and not a TREAT decision."""
    if not isinstance(goal, dict):
        raise ValueError("task goal is not an object: %r" % (goal,))
    gx = _finite_number(goal.get("x_m"), "goal.x_m")
    gy = _finite_number(goal.get("y_m"), "goal.y_m")
    tol = _finite_number(goal.get("tolerance_m"), "goal.tolerance_m")
    if tol <= 0:
        raise ValueError("goal.tolerance_m must be positive, got %r" % tol)
    if not isinstance(position, dict):
        raise ValueError("position must be an object with x_m and y_m, "
                         "got %r" % (position,))
    px = _finite_number(position.get("x_m"), "position.x_m")
    py = _finite_number(position.get("y_m"), "position.y_m")
    unc = _finite_number(pose_uncertainty_m, "pose_uncertainty_m")
    if unc < 0:
        raise ValueError("pose_uncertainty_m must be >= 0, got %r" % unc)
    dist = math.hypot(px - gx, py - gy)
    if dist + unc > tol:
        raise ValueError(
            "arrival rejected: distance %.3f m + pose_uncertainty_m %.3f m "
            "= %.3f m exceeds goal tolerance_m %.3f m"
            % (dist, unc, dist + unc, tol))
    return {"x_m": px, "y_m": py}, unc


def handle_arrival(task_id, position, pose_uncertainty_m, nav_source):
    """Pocketnav says the robot arrived. Start the activity, unless
    the safety inhibit is on: then the robot waits at the goal.
    The arrival is validated against the emitted goal before any
    state or ledger mutation; see check_arrival_bound."""
    task = find_task(task_id)
    if task is None:
        raise ValueError("unknown task_id: %s" % task_id)
    if task["status"] != "en_route":
        raise ValueError("task %s is %s, not en_route; arrival ignored"
                         % (task_id, task["status"]))
    position, pose_uncertainty_m = check_arrival_bound(
        task["goal"], position, pose_uncertainty_m)
    task["arrived_at"] = now_iso()
    task["pose_uncertainty_m"] = pose_uncertainty_m
    STATE["robot"]["position"] = position
    STATE["robot"]["moving"] = False
    core.transition(task, "spraying")
    log_event("robot_arrived", task_id, {
        "position": position,
        "pose_uncertainty_m": pose_uncertainty_m,
        "nav_source": nav_source,
    })
    if STATE["inhibit"]["inhibited"]:
        task["activity_paused"] = True
        log_event("activity_paused", task_id, {
            "reason": "spray inhibit active on arrival",
            "inhibit": STATE["inhibit"],
        })
    else:
        task["activity_started_at"] = now_iso()
        log_event("activity_started", task_id, {
            "kind": "release" if task["product_id"] and
                    PRODUCTS[task["product_id"]]["kind"] ==
                    "biocontrol_release" else task["action"],
            "planned_seconds": task["activity_planned_seconds"],
        })
    save_state()
    return task


def handle_nav_failure(task_id, reason):
    task = find_task(task_id)
    if task is None:
        raise ValueError("unknown task_id: %s" % task_id)
    if task["status"] not in ("en_route", "spraying"):
        raise ValueError("task %s is %s; failure report ignored"
                         % (task_id, task["status"]))
    if task["status"] == "spraying":
        core.finalize_activity(task, PRODUCTS)
    core.transition(task, "blocked", reason=reason)
    STATE["robot"]["active_task_id"] = None
    STATE["robot"]["moving"] = False
    log_event("task_blocked", task_id, {"reason": reason})
    save_state()
    return task


def set_inhibit(inhibited, reason=None, person_id=None,
                separation_m=None, source=None):
    """The safety interlock. While inhibited, no spraying happens.

    An active activity pauses (its clock stops) and resumes when the
    inhibit clears. A robot en route also stops moving while inhibited:
    the driver checks this flag every tick, and a live pocketnav
    process must poll GET /api/safety/state before moving.
    """
    was = STATE["inhibit"]["inhibited"]
    STATE["inhibit"] = {
        "inhibited": bool(inhibited),
        "reason": reason,
        "person_id": person_id,
        "separation_m": separation_m,
        "source": source,
        "since": now_iso() if inhibited else None,
    }
    task = active_task()
    if inhibited and not was:
        log_event("spray_inhibit_on", task["task_id"] if task else None, {
            "reason": reason, "person_id": person_id,
            "separation_m": separation_m, "source": source,
        })
        if task and task["status"] == "spraying" \
                and not task["activity_paused"]:
            task["activity_paused"] = True
            log_event("activity_paused", task["task_id"], {
                "reason": reason or "spray inhibit",
                "activity_seconds_so_far": round(task["activity_seconds"], 1),
            })
    if not inhibited and was:
        log_event("spray_inhibit_off", task["task_id"] if task else None, {
            "source": source,
        })
        if task and task["status"] == "spraying" \
                and task["activity_paused"]:
            task["activity_paused"] = False
            if task["activity_started_at"] is None:
                task["activity_started_at"] = now_iso()
            log_event("activity_resumed", task["task_id"], {
                "activity_seconds_so_far": round(task["activity_seconds"], 1),
            })
    save_state()
    return STATE["inhibit"]


def stop_task(task, reason="stopped by operator"):
    """Stop the active activity early. Partial coverage is reported
    honestly; the task is done, not silently completed."""
    if task["status"] not in ("en_route", "spraying"):
        raise ValueError("task %s is %s; nothing to stop"
                         % (task["task_id"], task["status"]))
    if task["status"] == "spraying":
        core.finalize_activity(task, PRODUCTS)
        log_event("activity_stopped", task["task_id"], {
            "reason": reason,
            "area_covered_m2": task["area_covered_m2"],
            "area_planned_m2": task["area_m2"],
            "product_used": task["product_used"],
        })
    core.transition(task, "done")
    STATE["robot"]["active_task_id"] = None
    STATE["robot"]["moving"] = False
    log_event("task_done", task["task_id"], {"stopped_early": True,
                                             "reason": reason})
    save_state()
    return task


def complete_task(task):
    """The activity ran its full planned time. Mark done."""
    core.finalize_activity(task, PRODUCTS)
    log_event("activity_completed", task["task_id"], {
        "area_covered_m2": task["area_covered_m2"],
        "product_used": task["product_used"],
    })
    core.transition(task, "done")
    STATE["robot"]["active_task_id"] = None
    STATE["robot"]["moving"] = False
    log_event("task_done", task["task_id"], {"stopped_early": False})
    save_state()
    return task


def order_cards():
    cards = core.build_order_cards(STATE["tasks"], PRODUCTS)
    for card in cards:
        confirmed = STATE["confirmed_quotes"].get(card["product_id"])
        if confirmed:
            card["status"] = "CONFIRMED BY USER"
            card["confirmed_at"] = confirmed
            card["status_note"] = ("The user confirmed this quote and "
                                   "opened the supplier checkout. The "
                                   "purchase is completed on the supplier "
                                   "site, not here; this module never "
                                   "claims a purchase happened.")
    return cards


def savings():
    product = PRODUCTS.get(STATE["savings_product_id"],
                           PRODUCTS["encarsia_5000"])
    treated = sum(float(t["area_m2"]) for t in STATE["tasks"]
                  if t["action"] == "treat")
    return core.compute_savings(STATE["total_area_m2"], treated, product,
                                overhead_usd=STATE["overhead_usd"])


def state_snapshot():
    return {
        "hotspots_source": STATE["hotspots_source"],
        "hotspots": STATE["hotspots"],
        "total_area_m2": STATE["total_area_m2"],
        "tasks": STATE["tasks"],
        "robot": STATE["robot"],
        "inhibit": STATE["inhibit"],
        "sim_speed": STATE["sim_speed"],
        "orders": order_cards(),
        "savings": savings(),
        "ledger_events": len(LEDGER),
        "updated_at": STATE["updated_at"],
    }


# --- Simulated robot driver -------------------------------------------

def sim_tick(dt):
    """Advance the virtual robot by dt seconds of simulated time."""
    with LOCK:
        if STATE["inhibit"]["inhibited"]:
            return
        task = active_task()
        if task is None:
            return
        robot = STATE["robot"]
        if task["status"] == "en_route":
            goal = task["goal"]
            pos = robot["position"]
            dx = goal["x_m"] - pos["x_m"]
            dy = goal["y_m"] - pos["y_m"]
            dist = math.hypot(dx, dy)
            step = core.SIM_ROBOT_SPEED_M_S * dt
            if dist <= max(step, goal["tolerance_m"]):
                robot["position"] = {"x_m": goal["x_m"],
                                     "y_m": goal["y_m"]}
                handle_arrival(task["task_id"], robot["position"],
                               pose_uncertainty_m=0.12,
                               nav_source="SIMULATED pocketnav")
            else:
                robot["position"] = {
                    "x_m": round(pos["x_m"] + dx / dist * step, 3),
                    "y_m": round(pos["y_m"] + dy / dist * step, 3),
                }
                save_state()
        elif task["status"] == "spraying" and not task["activity_paused"]:
            task["activity_seconds"] = round(task["activity_seconds"] + dt, 1)
            if task["activity_seconds"] >= task["activity_planned_seconds"]:
                task["activity_seconds"] = task["activity_planned_seconds"]
                complete_task(task)
            else:
                save_state()


def sim_loop():
    last = time.time()
    while True:
        time.sleep(0.5)
        now = time.time()
        real_dt = now - last
        last = now
        with LOCK:
            factor = float(STATE.get("sim_speed", 1.0))
        sim_tick(real_dt * factor)


# --- HTTP layer -------------------------------------------------------

class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=HERE, **kwargs)

    def log_message(self, fmt, *args):
        sys.stderr.write("[dispatch] %s\n" % (fmt % args))

    def _send_json(self, payload, status=200):
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _read_json(self):
        length = int(self.headers.get("Content-Length") or 0)
        if not length:
            return {}
        raw = self.rfile.read(length)
        try:
            return json.loads(raw.decode("utf-8"))
        except ValueError:
            return {"_parse_error": True}

    def do_GET(self):
        parsed = urlparse(self.path)
        path = parsed.path
        query = parse_qs(parsed.query)
        with LOCK:
            if path == "/api/state":
                self._send_json(state_snapshot())
                return
            if path == "/api/safety/state":
                self._send_json(STATE["inhibit"])
                return
            if path == "/api/orders":
                self._send_json({"orders": order_cards()})
                return
            if path == "/api/savings":
                product_id = query.get("product", [None])[0]
                if product_id and product_id in PRODUCTS:
                    STATE["savings_product_id"] = product_id
                if "overhead" in query:
                    try:
                        STATE["overhead_usd"] = float(query["overhead"][0])
                    except ValueError:
                        pass
                save_state()
                self._send_json(savings())
                return
            if path == "/api/ledger":
                if query.get("format", ["json"])[0] == "csv":
                    buf = io.StringIO()
                    writer = csv.writer(buf)
                    writer.writerow(["ts", "event", "task_id", "detail"])
                    for entry in LEDGER:
                        writer.writerow([
                            entry.get("ts", ""),
                            entry.get("event", ""),
                            entry.get("task_id", ""),
                            json.dumps(entry.get("detail", "")),
                        ])
                    body = buf.getvalue().encode("utf-8")
                    self.send_response(200)
                    self.send_header("Content-Type", "text/csv")
                    self.send_header(
                        "Content-Disposition",
                        "attachment; filename=dispatch-ledger.csv")
                    self.send_header("Content-Length", str(len(body)))
                    self.end_headers()
                    self.wfile.write(body)
                    return
                self._send_json({"ledger": LEDGER})
                return
            if path == "/api/products":
                self._send_json({"products": list(PRODUCTS.values())})
                return
        if path == "/":
            self.path = "/dispatch.html"
        super().do_GET()

    def do_POST(self):
        parsed = urlparse(self.path)
        path = parsed.path
        body = self._read_json()
        if body.get("_parse_error"):
            self._send_json({"error": "request body is not valid JSON"},
                            status=400)
            return
        with LOCK:
            try:
                if path == "/api/hotspots/load":
                    hotspots = None
                    source_label = None
                    total_area = 500.0
                    if "hotspots" in body:
                        hotspots = body["hotspots"]
                        source_label = body.get("source", "posted JSON")
                        total_area = body.get("total_area_m2", 500.0)
                    else:
                        load_path = body.get("path") or MAP3D_HOTSPOTS
                        if not os.path.exists(load_path):
                            load_path = EXAMPLE_HOTSPOTS
                        hotspots, meta = core.load_hotspots(load_path)
                        source_label = meta.get(
                            "source_label", "file: " + load_path)
                        total_area = meta.get("total_area_m2", 500.0)
                    for hs in hotspots:
                        core.validate_hotspot(hs)
                    tasks = rebuild_tasks(hotspots, source_label, total_area)
                    self._send_json({"ok": True, "source": source_label,
                                     "tasks": tasks})
                    return
                if path == "/api/safety/inhibit":
                    result = set_inhibit(
                        body.get("inhibit", False),
                        reason=body.get("reason"),
                        person_id=body.get("person_id"),
                        separation_m=body.get("separation_m"),
                        source=body.get("source", "api"))
                    self._send_json({"ok": True, "inhibit": result})
                    return
                if path == "/api/nav/arrival":
                    task = handle_arrival(
                        body["task_id"],
                        body.get("position", {"x_m": None, "y_m": None}),
                        body.get("pose_uncertainty_m"),
                        body.get("nav_source", "pocketnav"))
                    self._send_json({"ok": True, "task": task})
                    return
                if path == "/api/nav/failure":
                    task = handle_nav_failure(body["task_id"],
                                              body.get("reason",
                                                       "no reason given"))
                    self._send_json({"ok": True, "task": task})
                    return
                if path == "/api/sim/speed":
                    factor = float(body.get("factor", 1.0))
                    if factor <= 0 or factor > 100:
                        raise ValueError("sim speed factor must be 1 to 100")
                    STATE["sim_speed"] = factor
                    log_event("sim_speed_changed",
                              detail={"factor": factor})
                    save_state()
                    self._send_json({"ok": True, "sim_speed": factor})
                    return
                if path.startswith("/api/tasks/") and path.endswith("/dispatch"):
                    task_id = path.split("/")[3]
                    task = find_task(task_id)
                    if task is None:
                        raise ValueError("unknown task_id: %s" % task_id)
                    dispatch_task(task)
                    self._send_json({"ok": True, "task": task})
                    return
                if path.startswith("/api/tasks/") and path.endswith("/stop"):
                    task_id = path.split("/")[3]
                    task = find_task(task_id)
                    if task is None:
                        raise ValueError("unknown task_id: %s" % task_id)
                    stop_task(task, reason=body.get("reason",
                                                    "stopped by operator"))
                    self._send_json({"ok": True, "task": task})
                    return
                if path.startswith("/api/tasks/") and path.endswith("/retry"):
                    task_id = path.split("/")[3]
                    task = find_task(task_id)
                    if task is None:
                        raise ValueError("unknown task_id: %s" % task_id)
                    core.transition(task, "queued")
                    log_event("task_retried", task_id)
                    save_state()
                    self._send_json({"ok": True, "task": task})
                    return
                if path.startswith("/api/orders/") and path.endswith("/confirm"):
                    product_id = path.split("/")[3]
                    if product_id not in PRODUCTS:
                        raise ValueError("unknown product_id: %s" % product_id)
                    STATE["confirmed_quotes"][product_id] = now_iso()
                    cards = order_cards()
                    card = [c for c in cards
                            if c["product_id"] == product_id]
                    log_event("quote_confirmed", detail={
                        "product_id": product_id,
                        "total_usd": card[0]["total_usd"] if card else None,
                        "note": "User confirmed the quote and opened the "
                                "supplier checkout. No purchase is claimed.",
                    })
                    save_state()
                    self._send_json({"ok": True, "card": card[0] if card
                                     else None})
                    return
            except (ValueError, KeyError) as exc:
                self._send_json({"error": str(exc)}, status=400)
                return
        self._send_json({"error": "unknown endpoint: " + path}, status=404)


def main():
    parser = argparse.ArgumentParser(description="BiteCount Auto dispatch")
    parser.add_argument("--port", type=int, default=8001)
    parser.add_argument("--host", default="0.0.0.0")
    parser.add_argument("--demo", action="store_true",
                        help="preload the DEMO hotspots on start")
    parser.add_argument("--fresh", action="store_true",
                        help="ignore saved state.json and start empty")
    args = parser.parse_args()

    if not args.fresh:
        load_state_from_disk()
    if args.demo:
        with LOCK:
            hotspots, meta = core.load_hotspots(EXAMPLE_HOTSPOTS)
            try:
                rebuild_tasks(hotspots,
                              meta.get("source_label", "DEMO DATA"),
                              meta.get("total_area_m2", 500.0))
            except ValueError as exc:
                print("demo preload skipped: %s" % exc)

    thread = threading.Thread(target=sim_loop, daemon=True)
    thread.start()

    server = ThreadingHTTPServer((args.host, args.port), Handler)
    print("BiteCount dispatch running at http://%s:%d/" % (args.host,
                                                          args.port))
    print("UI: open /dispatch.html. API: /api/state.")
    print("Robot driver is SIMULATED until a live pocketnav process "
          "connects; see DISPATCH-CONTRACT.md.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopping.")


if __name__ == "__main__":
    main()
