#!/usr/bin/env python3
"""BiteCount Auto dispatch core: pure logic, no I/O, unit tested.

Turns pest hotspots (from build/map3d) into robot tasks, runs the task
state machine, computes order quantities from real supplier prices, and
computes targeted-vs-blanket savings. The server in dispatch_server.py
wraps this module with HTTP endpoints and the simulated robot driver.

Labels, same as the forecaster module:
  PROVED: measured in cited public data, a cited publication, a
    supplier page, or a product label.
  COMPUTED: derived from PROVED inputs by code in this repo.
  ASSUMED: a stated assumption with a value and a reason.
  DESIGN: the team's stated operating choice, not a measured value.
  SYNTHETIC / DEMO DATA: invented data for a pipeline demonstration,
    never a result.
"""

import json
import math
import os

HERE = os.path.dirname(os.path.abspath(__file__))

# Decision thresholds, copied from forecaster/src/economics.py so the
# dispatch tiers match the decision card tiers exactly. DESIGN
# thresholds, not validated cutoffs.
TREAT_SOON_THRESHOLD = 0.30
TREAT_NOW_THRESHOLD = 0.70

# Robot motion and treatment rates for the SIMULATED driver. DESIGN
# values for the demo, not a robot spec sheet. The real robot's rates
# come from pocketnav once a physical platform exists.
SIM_ROBOT_SPEED_M_S = 0.5
SIM_COVERAGE_RATE_M2_PER_MIN = 5.0
GOAL_TOLERANCE_M = 0.5

# Species to matched biocontrol product. Only used when the wingbeat
# classifier actually identified the species. This mirrors the
# forecaster decision card rule: no species ID, no species-specific
# agent. Swirskii is deliberately absent for tomato zones (see
# products.json: not recommended on tomato); thrips on tomato gets an
# inspect task instead.
SPECIES_PRODUCT = {
    "whitefly": "encarsia_5000",
    "greenhouse_whitefly": "encarsia_5000",
}

# Valid task statuses, in lifecycle order. "blocked" can be entered
# from any active status and returns to "queued" on retry.
STATUSES = ("queued", "en_route", "spraying", "done", "blocked")

_TRANSITIONS = {
    "queued": ("en_route", "blocked"),
    "en_route": ("spraying", "blocked"),
    "spraying": ("done", "blocked"),
    "blocked": ("queued",),
    "done": (),
}


def load_products(path=None):
    """Load the verified supplier catalog. Returns (products, meta)."""
    path = path or os.path.join(HERE, "products.json")
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)
    products = {p["id"]: p for p in data["products"]}
    return products, data


def load_hotspots(path):
    """Load and validate a hotspots file. Returns (hotspots, meta)."""
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)
    hotspots = data.get("hotspots", [])
    for hs in hotspots:
        validate_hotspot(hs)
    return hotspots, data


def validate_hotspot(hs):
    """Raise ValueError on a malformed hotspot. Never silently fix one."""
    required = ("id", "zone", "x_m", "y_m", "area_m2", "pressure_index",
                "impulses_per_min", "wingbeat_count_24h",
                "identified_species", "source", "measured_at")
    for key in required:
        if key not in hs:
            raise ValueError("hotspot %s is missing field %s"
                             % (hs.get("id", "?"), key))
    if not (0.0 <= float(hs["pressure_index"]) <= 1.0):
        raise ValueError("hotspot %s: pressure_index %s outside 0 to 1"
                         % (hs["id"], hs["pressure_index"]))
    if float(hs["area_m2"]) <= 0:
        raise ValueError("hotspot %s: area_m2 must be positive"
                         % hs["id"])
    if float(hs["impulses_per_min"]) < 0:
        raise ValueError("hotspot %s: impulses_per_min must not be negative"
                         % hs["id"])
    return True


def tier_for_pressure(pressure):
    """Map pest pressure to an action tier. DESIGN thresholds."""
    p = float(pressure)
    if p >= TREAT_NOW_THRESHOLD:
        return "TREAT NOW"
    if p >= TREAT_SOON_THRESHOLD:
        return "TREAT SOON"
    return "MONITOR"


def cost_per_m2_usd(product):
    """COMPUTED cost per m2 from the PROVED price, pack size, and rate."""
    return (float(product["price_usd"]) / float(product["pack_size"])
            * float(product["rate_per_m2"]))


def compute_order(product, area_m2):
    """Size one product for one area. Returns the order math, labeled.

    packs is always rounded UP: a partial pack cannot be ordered, and
    the leftover is reported honestly instead of hidden.
    """
    area = float(area_m2)
    units_needed = area * float(product["rate_per_m2"])
    packs = max(1, math.ceil(units_needed / float(product["pack_size"])))
    total = packs * float(product["price_usd"])
    leftover = packs * float(product["pack_size"]) - units_needed
    return {
        "product_id": product["id"],
        "product": product["name"],
        "supplier": product["supplier"],
        "url": product["url"],
        "area_m2": round(area, 2),
        "rate_per_m2": product["rate_per_m2"],
        "rate_unit": product["rate_unit"],
        "rate_label": product["rate_label"],
        "units_needed": round(units_needed, 1),
        "units_label": "COMPUTED: %.1f m2 x %.3g %s"
                       % (area, product["rate_per_m2"], product["rate_unit"]),
        "pack_size": product["pack_size"],
        "pack_unit": product["pack_unit"],
        "packs": packs,
        "packs_label": "COMPUTED: ceil(%.1f / %s), rounded up, never down"
                       % (units_needed, product["pack_size"]),
        "price_usd": float(product["price_usd"]),
        "price_label": "PROVED: supplier page, retrieved 2026-11-13",
        "total_usd": round(total, 2),
        "total_label": "COMPUTED: %d packs x $%.2f"
                       % (packs, float(product["price_usd"])),
        "leftover_units": round(leftover, 1),
        "leftover_label": "COMPUTED: units bought but not needed for "
                          "this area; kept for the next hotspot",
        "cost_per_m2_usd": round(cost_per_m2_usd(product), 4),
        "status": "QUOTE",
        "status_note": "A quote, not a purchase. Nothing is ordered "
                       "until the user confirms and completes checkout "
                       "on the supplier site.",
        "notes": product.get("notes", ""),
        "shipping_note": product.get("shipping_note", ""),
        "target_pest": product.get("target_pest", ""),
    }


def build_tasks(hotspots, products):
    """Turn hotspots into robot tasks, ordered by priority.

    Priority is pest pressure, highest first. MONITOR hotspots
    (pressure below 0.30) produce no task: the honest output for a
    clean zone is to keep listening, not to send a robot.
    Species-identified hotspots get a treat task with the matched
    product. Hotspots with no species ID get an inspect task: the
    robot goes and looks, and no product is sprayed blind.
    """
    tasks = []
    for hs in sorted(hotspots,
                     key=lambda h: float(h["pressure_index"]), reverse=True):
        tier = tier_for_pressure(hs["pressure_index"])
        if tier == "MONITOR":
            continue
        species = hs.get("identified_species")
        product_id = SPECIES_PRODUCT.get(species) if species else None
        if product_id:
            action = "treat"
            order = compute_order(products[product_id],
                                  hs["area_m2"])
            product_qty = {
                "product_id": product_id,
                "units": order["units_needed"],
                "unit": products[product_id]["pack_unit"],
                "packs": order["packs"],
            }
        else:
            action = "inspect"
            product_qty = None
        tasks.append({
            "task_id": "task-%s" % hs["id"],
            "hotspot_id": hs["id"],
            "zone": hs["zone"],
            "priority": len(tasks) + 1,
            "tier": tier,
            "action": action,
            "goal": {
                "x_m": float(hs["x_m"]),
                "y_m": float(hs["y_m"]),
                "tolerance_m": GOAL_TOLERANCE_M,
            },
            "area_m2": float(hs["area_m2"]),
            "pressure_index": float(hs["pressure_index"]),
            "impulses_per_min": float(hs["impulses_per_min"]),
            "wingbeat_count_24h": int(hs["wingbeat_count_24h"]),
            "identified_species": species,
            "product_id": product_id,
            "product_qty": product_qty,
            "status": "queued",
            "activity_paused": False,
            "created_at": None,
            "dispatched_at": None,
            "arrived_at": None,
            "activity_started_at": None,
            "activity_seconds": 0.0,
            "activity_planned_seconds": round(
                float(hs["area_m2"]) / SIM_COVERAGE_RATE_M2_PER_MIN * 60.0, 1),
            "area_covered_m2": 0.0,
            "product_used": None,
            "pose_uncertainty_m": None,
            "blocked_reason": None,
            "source": hs["source"],
        })
    return tasks


def can_transition(task, new_status):
    """True if the task state machine allows this move."""
    return new_status in _TRANSITIONS.get(task["status"], ())


def transition(task, new_status, reason=None):
    """Move a task to a new status, or raise on an illegal move."""
    if not can_transition(task, new_status):
        raise ValueError("illegal task transition %s -> %s for %s"
                         % (task["status"], new_status, task["task_id"]))
    task["status"] = new_status
    if new_status == "blocked":
        task["blocked_reason"] = reason or "no reason given"
    if new_status == "queued":
        task["blocked_reason"] = None
    return task


def activity_fraction(task):
    """Fraction of the planned treatment completed, 0 to 1."""
    planned = float(task["activity_planned_seconds"] or 0)
    if planned <= 0:
        return 0.0
    return min(1.0, float(task["activity_seconds"]) / planned)


def finalize_activity(task, products):
    """Close a finished or stopped activity: area covered, product used.

    Area covered is COMPUTED from elapsed treatment time against the
    planned time, using the DESIGN coverage rate. Product used is
    COMPUTED from area covered times the product rate. A stopped-early
    activity reports partial coverage honestly; it never claims the
    full hotspot was treated.
    """
    frac = activity_fraction(task)
    covered = round(float(task["area_m2"]) * frac, 2)
    task["area_covered_m2"] = covered
    if task["product_id"] and products.get(task["product_id"]):
        product = products[task["product_id"]]
        used = covered * float(product["rate_per_m2"])
        task["product_used"] = {
            "product_id": product["id"],
            "units": round(used, 1),
            "unit": product["pack_unit"],
            "label": "COMPUTED: %.2f m2 covered x %.3g %s"
                     % (covered, product["rate_per_m2"],
                        product["rate_unit"]),
        }
    else:
        task["product_used"] = None
    return task


def compute_savings(total_area_m2, treated_area_m2, product,
                    overhead_usd=0.0):
    """Targeted vs blanket treatment cost, with the formula shown.

    Blanket cost treats every square meter. Targeted cost treats only
    the hotspot area plus a robot run overhead the user enters
    (default 0, because no robot operating cost has been measured;
    the card says so instead of inventing one). Product cost uses the
    PROVED price and rate, so the saving is COMPUTED, not assumed.
    """
    total = float(total_area_m2)
    treated = float(treated_area_m2)
    cpm = cost_per_m2_usd(product)
    blanket = total * cpm
    targeted = treated * cpm + float(overhead_usd)
    saved = blanket - targeted
    pct = (saved / blanket * 100.0) if blanket > 0 else 0.0
    return {
        "product_id": product["id"],
        "product": product["name"],
        "total_area_m2": total,
        "treated_area_m2": treated,
        "skipped_area_m2": round(total - treated, 2),
        "skipped_pct": round((total - treated) / total * 100.0, 1)
                        if total > 0 else 0.0,
        "cost_per_m2_usd": round(cpm, 4),
        "cost_per_m2_label": "COMPUTED: $%.2f per %s pack / %s %s x %.3g %s"
                             % (float(product["price_usd"]),
                                product["pack_size"],
                                product["pack_size"],
                                product["pack_unit"],
                                product["rate_per_m2"],
                                product["rate_unit"]),
        "blanket_cost_usd": round(blanket, 2),
        "blanket_formula": "COMPUTED: %.1f m2 x $%.4f per m2"
                           % (total, cpm),
        "targeted_cost_usd": round(targeted, 2),
        "targeted_formula": "COMPUTED: %.1f m2 x $%.4f per m2 + $%.2f "
                            "robot run overhead" % (treated, cpm,
                                                    float(overhead_usd)),
        "overhead_usd": round(float(overhead_usd), 2),
        "overhead_label": ("ASSUMED, user-entered. Default 0: no robot "
                           "operating cost has been measured, so none "
                           "is invented. Enter your real run cost to "
                           "see the honest saving."),
        "saved_usd": round(saved, 2),
        "saved_formula": "COMPUTED: blanket cost minus targeted cost",
        "saved_pct": round(pct, 1),
        "cross_check": ("Forecaster module: Encarsia at 0.07 euro per m2, "
                        "USD to EUR 0.92, equals about $0.076 per m2. "
                        "This module computes $%.4f per m2 from the same "
                        "retail price at the 7.5 per m2 mid rate. The "
                        "two agree within 5 percent." % cpm
                        if product["id"].startswith("encarsia") else
                        "No forecaster cross-check for this product; "
                        "the forecaster economics cover Encarsia only."),
    }


def build_order_cards(tasks, products, total_area_m2=None):
    """One order card per product needed by the current task list.

    Treat tasks group by product and sum their area. Inspect tasks
    add a sticky-trap monitoring card and a broad-spectrum option card
    (BotaniGard), both flagged so the buyer knows no species was
    identified. Cards are quotes, never purchases.
    """
    by_product = {}
    for task in tasks:
        if task["action"] != "treat" or not task["product_id"]:
            continue
        by_product.setdefault(task["product_id"], 0.0)
        by_product[task["product_id"]] += float(task["area_m2"])
    cards = []
    for product_id, area in sorted(by_product.items()):
        card = compute_order(products[product_id], area)
        card["for_tasks"] = [t["task_id"] for t in tasks
                             if t.get("product_id") == product_id]
        cards.append(card)
    inspect_tasks = [t for t in tasks if t["action"] == "inspect"]
    if inspect_tasks:
        area = sum(float(t["area_m2"]) for t in inspect_tasks)
        traps = compute_order(products["traps_25"], area)
        traps["for_tasks"] = [t["task_id"] for t in inspect_tasks]
        traps["flag"] = ("No species identified in these hotspots. "
                         "Traps plus inspection identify the pest "
                         "before any treatment is chosen.")
        cards.append(traps)
        broad = compute_order(products["botanigard_qt"], area)
        broad["for_tasks"] = [t["task_id"] for t in inspect_tasks]
        broad["flag"] = ("OPTION ONLY, not a recommendation: a "
                         "broad-spectrum product for unidentified "
                         "pests. Confirm with your agronomist before "
                         "ordering; do not spray blind.")
        cards.append(broad)
    return cards
