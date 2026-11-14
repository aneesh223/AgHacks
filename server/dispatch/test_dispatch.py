#!/usr/bin/env python3
"""Unit tests for dispatch_core.py. Run: python3 test_dispatch.py

No network, no server, no robot. Every number asserted here is a
COMPUTED value from the PROVED prices in products.json.
"""

import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import dispatch_core as core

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


def approx(a, b, tol=1e-6):
    return abs(a - b) <= tol


PRODUCTS, _META = core.load_products()
with open(os.path.join(HERE, "hotspots.example.json")) as f:
    EXAMPLE = json.load(f)


def test_products_load():
    check("catalog has 7 products", len(PRODUCTS) == 7,
          "got %d" % len(PRODUCTS))
    check("encarsia price is the forecaster price",
          PRODUCTS["encarsia_5000"]["price_usd"] == 48.95)
    check("every product has a supplier URL",
          all(p["url"].startswith("https://") for p in PRODUCTS.values()))
    check("every product has a rate label",
          all(p.get("rate_label") for p in PRODUCTS.values()))


def test_cost_per_m2():
    cpm = core.cost_per_m2_usd(PRODUCTS["encarsia_5000"])
    check("encarsia cost per m2 is $0.0734",
          approx(cpm, 48.95 / 5000 * 7.5), "got %.6f" % cpm)
    check("encarsia cost per m2 within 5 percent of forecaster $0.076",
          abs(cpm - 0.076) / 0.076 < 0.05, "got %.4f" % cpm)
    pyganic = core.cost_per_m2_usd(PRODUCTS["pyganic_qt"])
    check("pyganic cost per m2 is $0.0513",
          approx(pyganic, 211.95 / 946 * 0.229, 1e-4),
          "got %.6f" % pyganic)


def test_compute_order():
    order = core.compute_order(PRODUCTS["encarsia_5000"], 12.0)
    check("encarsia 12 m2 needs 90 pupae", order["units_needed"] == 90.0,
          "got %s" % order["units_needed"])
    check("encarsia 12 m2 needs 1 pack", order["packs"] == 1)
    check("encarsia 12 m2 total is $48.95", order["total_usd"] == 48.95)
    check("encarsia 12 m2 leftover is 4910 pupae",
          order["leftover_units"] == 4910.0)
    check("order status is QUOTE, never purchased",
          order["status"] == "QUOTE")
    big = core.compute_order(PRODUCTS["encarsia_5000"], 1000.0)
    check("encarsia 1000 m2 needs 7500 pupae",
          big["units_needed"] == 7500.0)
    check("encarsia 1000 m2 rounds UP to 2 packs", big["packs"] == 2)
    check("encarsia 1000 m2 total is $97.90", big["total_usd"] == 97.90)
    traps = core.compute_order(PRODUCTS["traps_25"], 8.0)
    check("traps 8 m2 needs 1 pack (min 1)", traps["packs"] == 1)
    check("traps 8 m2 needs 0.8 traps", traps["units_needed"] == 0.8)


def test_tiers():
    check("0.82 is TREAT NOW",
          core.tier_for_pressure(0.82) == "TREAT NOW")
    check("0.55 is TREAT SOON",
          core.tier_for_pressure(0.55) == "TREAT SOON")
    check("0.70 boundary is TREAT NOW",
          core.tier_for_pressure(0.70) == "TREAT NOW")
    check("0.29 is MONITOR", core.tier_for_pressure(0.29) == "MONITOR")


def test_build_tasks():
    tasks = core.build_tasks(EXAMPLE["hotspots"], PRODUCTS)
    check("demo hotspots produce 3 tasks", len(tasks) == 3,
          "got %d" % len(tasks))
    check("highest pressure is priority 1",
          tasks[0]["hotspot_id"] == "hs-01" and tasks[0]["priority"] == 1)
    check("priorities are 1, 2, 3 in pressure order",
          [t["priority"] for t in tasks] == [1, 2, 3])
    check("whitefly hotspot is a treat task with encarsia",
          tasks[0]["action"] == "treat"
          and tasks[0]["product_id"] == "encarsia_5000")
    check("no-species hotspot is an inspect task, no product",
          tasks[1]["action"] == "inspect"
          and tasks[1]["product_id"] is None)
    check("all tasks start queued",
          all(t["status"] == "queued" for t in tasks))
    check("goal tolerance is 0.5 m",
          tasks[0]["goal"]["tolerance_m"] == 0.5)
    monitor_only = [dict(h, pressure_index=0.1)
                    for h in EXAMPLE["hotspots"]]
    check("MONITOR hotspots produce no tasks",
          core.build_tasks(monitor_only, PRODUCTS) == [])


def test_transitions():
    tasks = core.build_tasks(EXAMPLE["hotspots"], PRODUCTS)
    t = tasks[0]
    check("queued can go en_route", core.can_transition(t, "en_route"))
    check("queued cannot go straight to done",
          not core.can_transition(t, "done"))
    core.transition(t, "en_route")
    core.transition(t, "spraying")
    check("en_route to spraying works", t["status"] == "spraying")
    try:
        core.transition(t, "queued")
        check("spraying to queued is rejected", False, "no error raised")
    except ValueError:
        check("spraying to queued is rejected", True)
    core.transition(t, "blocked", reason="nav failure")
    check("blocked records the reason",
          t["blocked_reason"] == "nav failure")
    core.transition(t, "queued")
    check("blocked to queued retry works and clears the reason",
          t["status"] == "queued" and t["blocked_reason"] is None)


def test_finalize_activity():
    tasks = core.build_tasks(EXAMPLE["hotspots"], PRODUCTS)
    t = tasks[0]
    t["activity_seconds"] = t["activity_planned_seconds"] / 2.0
    core.finalize_activity(t, PRODUCTS)
    check("half time covers half the area",
          approx(t["area_covered_m2"], 6.0), "got %s" % t["area_covered_m2"])
    check("half area uses half the pupae",
          approx(t["product_used"]["units"], 45.0),
          "got %s" % t["product_used"]["units"])
    check("product used label shows the math",
          "6.00 m2 covered" in t["product_used"]["label"])
    inspect = tasks[1]
    inspect["activity_seconds"] = inspect["activity_planned_seconds"]
    core.finalize_activity(inspect, PRODUCTS)
    check("inspect task uses no product",
          inspect["product_used"] is None)


def test_savings():
    s = core.compute_savings(500.0, 40.0, PRODUCTS["encarsia_5000"])
    check("blanket cost is $36.71", s["blanket_cost_usd"] == 36.71,
          "got %s" % s["blanket_cost_usd"])
    check("targeted cost is $2.94", s["targeted_cost_usd"] == 2.94,
          "got %s" % s["targeted_cost_usd"])
    check("saved is $33.78", s["saved_usd"] == 33.78,
          "got %s" % s["saved_usd"])
    check("saved pct is 92.0", s["saved_pct"] == 92.0,
          "got %s" % s["saved_pct"])
    check("skipped area is 460 m2", s["skipped_area_m2"] == 460.0)
    check("formula strings are present",
          "500.0 m2" in s["blanket_formula"]
          and "40.0 m2" in s["targeted_formula"])
    check("forecaster cross-check is present for encarsia",
          "Forecaster module" in s["cross_check"])
    with_overhead = core.compute_savings(500.0, 40.0,
                                          PRODUCTS["encarsia_5000"],
                                          overhead_usd=5.0)
    check("overhead reduces the saving by exactly $5",
          with_overhead["saved_usd"] == 28.78,
          "got %s" % with_overhead["saved_usd"])


def test_order_cards():
    tasks = core.build_tasks(EXAMPLE["hotspots"], PRODUCTS)
    cards = core.build_order_cards(tasks, PRODUCTS)
    ids = [c["product_id"] for c in cards]
    check("cards cover encarsia, traps, botanigard",
          ids == ["encarsia_5000", "traps_25", "botanigard_qt"],
          "got %s" % ids)
    enc = cards[0]
    check("encarsia card sums both whitefly hotspots (32 m2)",
          enc["area_m2"] == 32.0, "got %s" % enc["area_m2"])
    check("encarsia card needs 240 pupae, 1 pack",
          enc["units_needed"] == 240.0 and enc["packs"] == 1)
    check("traps card carries the no-species flag",
          "No species identified" in cards[1]["flag"])
    check("botanigard card is flagged OPTION ONLY",
          cards[2]["flag"].startswith("OPTION ONLY"))
    check("every card is a QUOTE",
          all(c["status"] == "QUOTE" for c in cards))


def test_hotspot_validation():
    good = dict(EXAMPLE["hotspots"][0])
    check("valid hotspot passes",
          core.validate_hotspot(good) is True)
    bad = dict(good, pressure_index=1.5)
    try:
        core.validate_hotspot(bad)
        check("pressure above 1 is rejected", False, "no error raised")
    except ValueError:
        check("pressure above 1 is rejected", True)
    bad2 = dict(good)
    del bad2["x_m"]
    try:
        core.validate_hotspot(bad2)
        check("missing field is rejected", False, "no error raised")
    except ValueError:
        check("missing field is rejected", True)


if __name__ == "__main__":
    test_products_load()
    test_cost_per_m2()
    test_compute_order()
    test_tiers()
    test_build_tasks()
    test_transitions()
    test_finalize_activity()
    test_savings()
    test_order_cards()
    test_hotspot_validation()
    print("---")
    print("%d passed, %d failed" % (PASS, FAIL))
    sys.exit(1 if FAIL else 0)
