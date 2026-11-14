"""Navigation core for BiteCount Auto: hotspot task list, route
ordering, arrival confirmation, and the spray handoff event.

Implements HOTSPOT-CONTRACT.md (build/pocketnav/HOTSPOT-CONTRACT.md)
exactly. That file is the interface between the map module (writes
hotspots.json), this module (navigates), and the dispatch module
(reads spray_events.jsonl). If this file and the contract disagree,
the contract wins and this file is wrong.

Pipeline reminder: LISTEN (phone hears pests) then LOCATE (map module
pins hotspots) then DISPATCH (this module drives to each hotspot) then
SPRAY ONLY THE SPOT then ORDER (treatment ordering). This module never
claims the hotspots are real pest locations (the map module owns the
evidence), never claims the robot sprayed anything (on stage there is
no chemical, no sprayer, and no spraying; the spray event is a logged
handoff), never claims phone accuracy transfers to the robot, and
never claims ARKit is its SLAM system (ARKit is Apple's VIO).

Safety rule, non-negotiable: the navigation module always writes
safety_clear false in spray events. Only the dispatch layer, after
confirming no person is in the treatment zone (the safety interlock),
may treat a zone as clear. Arriving at a spot is not permission to
spray it.

Frames:
- Local lists ("frame": "local") carry positions in metres plus a
  frame_origin string. The loader refuses a list whose frame_origin
  does not exactly match the operator-supplied working frame, rather
  than driving to wrong coordinates. The contract's frame_origin is
  a free-text description, so no numeric transform is possible from
  the contract alone; exact match or refuse is the honest reading.
- Geo lists ("frame": "geo") carry lat/lon. Conversion to the local
  working frame needs an ENU origin (lat, lon) supplied by the
  operator; without one the loader refuses the list instead of
  guessing. Conversion uses a spherical earth (R = 6,371,000 m),
  accurate to centimetres over field-scale distances.
- Staleness: a list older than 24 hours is refused unless the caller
  passes allow_stale=True as an explicit human override. The sample
  fallback uses that override and logs it loudly.

Route ordering: priority first (1 highest), greedy nearest neighbor
within equal priority from the current pose. Greedy is not optimal
and the README says so. Re-ordering happens only on a new list or a
completed hotspot, never mid-leg except to abort on a safety stop.

Arrival: the fused pose must enter the hotspot radius_m and stay
inside continuously for dwell_s (default 2.0 s). A hotspot the robot
cannot reach is logged UNREACHABLE with a reason and never silently
skipped. Reasons implemented: pose uncertainty larger than the radius
at confirmation time; all three sources quarantined at once for more
than unreachable_all_quarantined_s; run ended before arrival.
"""

from __future__ import annotations

import json
import math
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np

EARTH_RADIUS_M = 6_371_000.0
MAX_LIST_AGE_HOURS = 24.0

# Working frame of the KITTI stand-in used by run_nav.py. The sample
# hotspot file declares exactly this string, so the loader accepts it.
# For organizer robot runs the operator passes the organizer frame
# string with --frame-origin instead.
SAMPLE_FRAME_ORIGIN = (
    "KITTI odometry sequence 00 frame: origin at first pose, "
    "x right, y down, z forward, meters "
    "(SAMPLE stand-in only, not the organizer frame)"
)

# Default paths from the contract. Real list first, sample fallback.
DEFAULT_REAL_HOTSPOTS = (
    Path(__file__).resolve().parent.parent.parent.parent
    / "web"
    / "map3d"
    / "hotspots.json"
)
DEFAULT_SAMPLE_HOTSPOTS = (
    Path(__file__).resolve().parent.parent / "examples" / "sample_hotspots.json"
)
DEFAULT_SPRAY_EVENTS = (
    Path(__file__).resolve().parent.parent / "spray_events.jsonl"
)


class HotspotError(ValueError):
    """Raised when a hotspot list is refused. The message is the reason."""


def latlon_to_enu(
    lat: float, lon: float, origin_lat: float, origin_lon: float
) -> np.ndarray:
    """Convert lat/lon to local ENU metres about an origin.

    Returns [east, north, up] with up = 0. Spherical earth; the
    approximation error is centimetres over field-scale distances.
    """
    lat_r = math.radians(lat)
    lon_r = math.radians(lon)
    olat_r = math.radians(origin_lat)
    olon_r = math.radians(origin_lon)
    east = (lon_r - olon_r) * EARTH_RADIUS_M * math.cos(olat_r)
    north = (lat_r - olat_r) * EARTH_RADIUS_M
    return np.array([east, north, 0.0])


def enu_to_latlon(
    east: float, north: float, origin_lat: float, origin_lon: float
) -> tuple[float, float]:
    """Inverse of latlon_to_enu. Returns (lat, lon) in decimal degrees."""
    lat = origin_lat + math.degrees(north / EARTH_RADIUS_M)
    lon = origin_lon + math.degrees(
        east / (EARTH_RADIUS_M * math.cos(math.radians(origin_lat)))
    )
    return lat, lon


@dataclass
class Hotspot:
    hotspot_id: str
    position: np.ndarray  # (3,) local working frame, metres
    position_raw: dict  # position exactly as listed (for event copy)
    priority: int
    radius_m: float
    source: str
    evidence: str


@dataclass
class HotspotList:
    generated_at: datetime
    frame: str  # "local" or "geo"
    frame_origin: str | None
    hotspots: list[Hotspot]
    source_path: str
    is_sample: bool
    # Which schema the file followed: "pocketnav-contract" (the
    # pocketnav HOTSPOT-CONTRACT.md schema), "map3d-native" (the map
    # module's as-written schema, see load_map3d_hotspots), or
    # "sample" for the sample fallback.
    schema: str = "pocketnav-contract"
    # Hotspots present in the file but not navigated to, with reasons
    # (map3d-native only: level "clear" means no action).
    skipped: list[tuple[str, str]] = field(default_factory=list)
    # True when the file is demo data (map3d source "demo" or any
    # hotspot labeled DEMO). Demo data is never presented as real.
    is_demo: bool = False


# Map3d-native activity level to navigation priority. From the map
# module's contract: severe means treat now, treat means treat this
# spot, monitor means watch and recheck. Levels "clear" (no action)
# and "unknown" (no count) are never navigated to.
MAP3D_LEVEL_PRIORITY = {"severe": 1, "treat": 2, "monitor": 3}
MAP3D_SKIP_LEVELS = {"clear", "unknown"}


def _parse_time(value: str, where: str) -> datetime:
    try:
        dt = datetime.fromisoformat(value)
    except ValueError as exc:
        raise HotspotError(f"{where}: bad ISO 8601 timestamp: {value}") from exc
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt


def load_hotspot_list(
    path: str | Path,
    expected_frame_origin: str | None = None,
    geo_origin: tuple[float, float] | None = None,
    allow_stale: bool = False,
    now: datetime | None = None,
    is_sample: bool = False,
) -> HotspotList:
    """Load and validate one hotspot list, per the contract.

    Refuses (raises HotspotError) on: missing file, bad JSON, missing
    required fields, duplicate hotspot ids, mixed frames, a local
    frame_origin that does not match expected_frame_origin, a geo
    list without a supplied geo_origin, and a list older than 24
    hours unless allow_stale is set.
    """
    path = Path(path)
    if not path.exists():
        raise HotspotError(f"hotspot list not found: {path}")
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise HotspotError(f"{path}: invalid JSON: {exc}") from exc

    for key in ("generated_at", "frame", "hotspots"):
        if key not in raw:
            raise HotspotError(f"{path}: missing required field: {key}")
    generated_at = _parse_time(raw["generated_at"], f"{path}: generated_at")
    frame = raw["frame"]
    if frame not in ("local", "geo"):
        raise HotspotError(f"{path}: frame must be 'local' or 'geo', got {frame!r}")

    now = now or datetime.now(timezone.utc)
    age_h = (now - generated_at).total_seconds() / 3600.0
    if age_h > MAX_LIST_AGE_HOURS and not allow_stale:
        raise HotspotError(
            f"{path}: hotspot list is {age_h:.1f} h old (limit "
            f"{MAX_LIST_AGE_HOURS:.0f} h); refusing stale list"
        )

    frame_origin = raw.get("frame_origin")
    if frame == "local":
        if not frame_origin:
            raise HotspotError(
                f"{path}: frame_origin is required when frame is 'local'"
            )
        if expected_frame_origin is None:
            raise HotspotError(
                f"{path}: cannot verify local frame without an "
                "expected frame origin; refusing list"
            )
        if frame_origin != expected_frame_origin:
            raise HotspotError(
                f"{path}: frame mismatch: list frame_origin is "
                f"{frame_origin!r} but the working frame is "
                f"{expected_frame_origin!r}; refusing list rather than "
                "driving to wrong coordinates"
            )
    else:  # geo
        if geo_origin is None:
            raise HotspotError(
                f"{path}: geo list needs an ENU origin (lat, lon) to "
                "convert into the working frame; none supplied, refusing"
            )

    if not isinstance(raw["hotspots"], list) or not raw["hotspots"]:
        raise HotspotError(f"{path}: hotspot list is empty")

    hotspots: list[Hotspot] = []
    seen_ids: set[str] = set()
    for i, item in enumerate(raw["hotspots"]):
        where = f"{path}: hotspots[{i}]"
        for key in ("hotspot_id", "position", "priority", "radius_m",
                    "source", "evidence"):
            if key not in item:
                raise HotspotError(f"{where}: missing required field: {key}")
        hid = item["hotspot_id"]
        if hid in seen_ids:
            raise HotspotError(f"{path}: duplicate hotspot_id: {hid!r}")
        seen_ids.add(hid)
        pos = item["position"]
        if frame == "local":
            if not all(k in pos for k in ("x", "y", "z")):
                raise HotspotError(
                    f"{where}: local position needs x, y, z, got {pos}"
                )
            position = np.array([pos["x"], pos["y"], pos["z"]], dtype=float)
        else:
            if not all(k in pos for k in ("lat", "lon")):
                raise HotspotError(
                    f"{where}: geo position needs lat, lon, got {pos}"
                )
            position = latlon_to_enu(
                float(pos["lat"]), float(pos["lon"]),
                geo_origin[0], geo_origin[1],
            )
        radius = float(item["radius_m"])
        if radius <= 0:
            raise HotspotError(f"{where}: radius_m must be positive")
        hotspots.append(
            Hotspot(
                hotspot_id=hid,
                position=position,
                position_raw=dict(pos),
                priority=int(item["priority"]),
                radius_m=radius,
                source=str(item["source"]),
                evidence=str(item["evidence"]),
            )
        )
    return HotspotList(
        generated_at=generated_at,
        frame=frame,
        frame_origin=frame_origin,
        hotspots=hotspots,
        source_path=str(path),
        is_sample=is_sample,
    )


def load_map3d_hotspots(
    path: str | Path,
    expected_frame_origin: str | None = None,
    allow_stale: bool = False,
    now: datetime | None = None,
) -> HotspotList:
    """Load the map module's as-written schema (build/map3d/
    HOTSPOT-CONTRACT.md, version 1) and map it onto HotspotList.

    The map module's file differs from the pocketnav contract schema:
    camelCase keys (generatedAt, radiusM), hotspot `id` instead of
    `hotspot_id`, `local` ENU coordinates about a numeric `origin`,
    no priority field, and activity levels instead of an evidence
    string. This adapter is the integration point between the two
    contract copies. Field mapping, documented:
    - id -> hotspot_id; local {x, y, z} -> position (ENU metres
      about origin); radiusM -> radius_m. radiusM is the pin
      uncertainty radius, and the map contract says the robot has
      arrived when it is within radiusM of the target, so it is the
      arrival radius too.
    - priority from activity level: severe 1, treat 2, monitor 3.
    - level "clear" (no action) and "unknown" (no count) hotspots
      are NOT navigated to; they are recorded in HotspotList.skipped
      with a reason, never silently dropped.
    - evidence is built from the activity measurement (impulses per
      minute, 95 percent CI, raw count, duration, level, counter
      source and model version), so every hotspot still carries what
      was heard.
    - frame_origin is derived from the file origin:
      "ENU about lat <lat>, lon <lon> (<label>)". The same
      exact-match rule applies: if expected_frame_origin is given
      and differs, the list is refused.
    - version other than 1 is refused, per the map contract.
    - source "demo", or any hotspot labeled DEMO, sets is_demo.
    """
    path = Path(path)
    if not path.exists():
        raise HotspotError(f"hotspot list not found: {path}")
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise HotspotError(f"{path}: invalid JSON: {exc}") from exc

    if raw.get("version") != 1:
        raise HotspotError(
            f"{path}: unsupported map3d version: {raw.get('version')!r}"
        )
    if raw.get("frame") != "ENU":
        raise HotspotError(
            f"{path}: map3d frame must be 'ENU', got {raw.get('frame')!r}"
        )
    if "generatedAt" not in raw:
        raise HotspotError(f"{path}: missing required field: generatedAt")
    generated_at = _parse_time(raw["generatedAt"], f"{path}: generatedAt")
    now = now or datetime.now(timezone.utc)
    age_h = (now - generated_at).total_seconds() / 3600.0
    if age_h > MAX_LIST_AGE_HOURS and not allow_stale:
        raise HotspotError(
            f"{path}: hotspot list is {age_h:.1f} h old (limit "
            f"{MAX_LIST_AGE_HOURS:.0f} h); refusing stale list"
        )
    origin = raw.get("origin") or {}
    if "lat" not in origin or "lon" not in origin:
        raise HotspotError(f"{path}: missing required field: origin lat/lon")
    label = origin.get("label", "unnamed origin")
    frame_origin = (
        f"ENU about lat {origin['lat']}, lon {origin['lon']} ({label})"
    )
    if expected_frame_origin is not None and frame_origin != expected_frame_origin:
        raise HotspotError(
            f"{path}: frame mismatch: list frame is {frame_origin!r} but "
            f"the working frame is {expected_frame_origin!r}; refusing "
            "list rather than driving to wrong coordinates"
        )
    if not isinstance(raw.get("hotspots"), list) or not raw["hotspots"]:
        raise HotspotError(f"{path}: hotspot list is empty")

    hotspots: list[Hotspot] = []
    skipped: list[tuple[str, str]] = []
    seen_ids: set[str] = set()
    is_demo = raw.get("source") == "demo"
    for i, item in enumerate(raw["hotspots"]):
        where = f"{path}: hotspots[{i}]"
        for key in ("id", "local", "radiusM", "activity"):
            if key not in item:
                raise HotspotError(f"{where}: missing required field: {key}")
        hid = str(item["id"])
        if hid in seen_ids:
            raise HotspotError(f"{path}: duplicate hotspot id: {hid!r}")
        seen_ids.add(hid)
        if item.get("dataLabel") == "DEMO":
            is_demo = True
        activity = item["activity"] or {}
        level = str(activity.get("level", "unknown"))
        if level in MAP3D_SKIP_LEVELS:
            skipped.append((hid, f"level {level}: no action, not navigated to"))
            continue
        if level not in MAP3D_LEVEL_PRIORITY:
            raise HotspotError(f"{where}: unknown activity level: {level!r}")
        local = item["local"]
        if not all(k in local for k in ("x", "y", "z")):
            raise HotspotError(f"{where}: local needs x, y, z, got {local}")
        radius = float(item["radiusM"])
        if radius <= 0:
            raise HotspotError(f"{where}: radiusM must be positive")
        evidence = (
            f"feeding impulses {activity.get('impulsesPerMin')}/min "
            f"(95% CI {activity.get('ciLow')}-{activity.get('ciHigh')}, "
            f"n={activity.get('nImpulses')} impulses, "
            f"{activity.get('durationS')} s session, level {level}, "
            f"{activity.get('source')} {activity.get('modelVersion')})"
        )
        if item.get("label"):
            evidence = f"{item['label']}: " + evidence
        hotspots.append(
            Hotspot(
                hotspot_id=hid,
                position=np.array(
                    [local["x"], local["y"], local["z"]], dtype=float
                ),
                position_raw={"x": local["x"], "y": local["y"], "z": local["z"]},
                priority=MAP3D_LEVEL_PRIORITY[level],
                radius_m=radius,
                source="map3d",
                evidence=evidence,
            )
        )
    if not hotspots:
        raise HotspotError(
            f"{path}: no navigable hotspots "
            f"({len(skipped)} skipped: {skipped})"
        )
    return HotspotList(
        generated_at=generated_at,
        frame="local",
        frame_origin=frame_origin,
        hotspots=hotspots,
        source_path=str(path),
        is_sample=False,
        schema="map3d-native",
        skipped=skipped,
        is_demo=is_demo,
    )


def load_hotspots_with_fallback(
    real_path: str | Path | None = None,
    sample_path: str | Path | None = None,
    expected_frame_origin: str | None = None,
    geo_origin: tuple[float, float] | None = None,
) -> tuple[HotspotList, bool]:
    """Load the real map3d list, falling back to the sample file.

    Returns (hotspot_list, used_sample). When the real file exists it
    is tried first against the pocketnav contract schema, then
    against the map module's as-written schema (load_map3d_hotspots):
    the two contract copies disagree on field names, so the loader
    accepts either, and records which one in HotspotList.schema.
    When the real file exists but matches neither schema, both
    errors are reported and nothing is silently replaced by sample.
    When the real file is absent the sample is loaded with the
    staleness check waived by explicit operator override for
    testing, and the caller must log that SAMPLE data is in use.
    Sample data is never presented as measured hotspots.
    """
    real = Path(real_path) if real_path is not None else DEFAULT_REAL_HOTSPOTS
    sample = (
        Path(sample_path) if sample_path is not None else DEFAULT_SAMPLE_HOTSPOTS
    )
    if real.exists():
        errors: list[str] = []
        try:
            return (
                load_hotspot_list(
                    real,
                    expected_frame_origin=expected_frame_origin,
                    geo_origin=geo_origin,
                ),
                False,
            )
        except HotspotError as exc:
            errors.append(f"pocketnav-contract schema: {exc}")
        try:
            return (
                load_map3d_hotspots(
                    real,
                    expected_frame_origin=expected_frame_origin,
                ),
                False,
            )
        except HotspotError as exc:
            errors.append(f"map3d-native schema: {exc}")
        raise HotspotError(
            f"{real}: matches neither hotspot schema. "
            + " | ".join(errors)
        )
    return (
        load_hotspot_list(
            sample,
            expected_frame_origin=expected_frame_origin,
            geo_origin=geo_origin,
            allow_stale=True,
            is_sample=True,
        ),
        True,
    )


def order_route(
    hotspots: list[Hotspot], current_pose: np.ndarray
) -> list[Hotspot]:
    """Order the task list: priority first, greedy nearest neighbor
    within equal priority from the current pose.

    Greedy nearest neighbor is not optimal. It is the contract rule
    because it is simple, predictable, and fast; a travelling
    salesman solve is out of scope for this module.
    """
    remaining = list(hotspots)
    ordered: list[Hotspot] = []
    current = np.asarray(current_pose, dtype=float)
    while remaining:
        best_priority = min(h.priority for h in remaining)
        group = [h for h in remaining if h.priority == best_priority]
        while group:
            nxt = min(
                group, key=lambda h: float(np.linalg.norm(h.position - current))
            )
            ordered.append(nxt)
            group.remove(nxt)
            remaining.remove(nxt)
            current = nxt.position
    return ordered


@dataclass
class HotspotStatus:
    hotspot_id: str
    priority: int
    radius_m: float
    status: str  # "confirmed", "unreachable", "pending"
    arrival_t_s: float | None = None
    arrival_pose: np.ndarray | None = None
    pose_uncertainty_m: float | None = None
    reason: str = ""
    error_vs_gt_m: float | None = None  # filled by the runner, if GT exists


class Navigator:
    """Walks the ordered route, confirming arrivals with a dwell time.

    Feed it fused poses via step(). It returns spray events (one per
    confirmed arrival) and keeps a per-hotspot status log. Only the
    active (next) hotspot can confirm: the robot drives the route in
    order and never re-plans mid-leg.
    """

    def __init__(
        self,
        ordered_hotspots: list[Hotspot],
        dwell_s: float = 2.0,
        base_time: datetime | None = None,
        frame: str = "local",
        geo_origin: tuple[float, float] | None = None,
        unreachable_all_quarantined_s: float = 10.0,
    ):
        self.ordered = list(ordered_hotspots)
        self.dwell_s = dwell_s
        self.base_time = base_time or datetime.now(timezone.utc)
        self.frame = frame
        self.geo_origin = geo_origin
        self.unreachable_all_quarantined_s = unreachable_all_quarantined_s
        self.statuses: dict[str, HotspotStatus] = {
            h.hotspot_id: HotspotStatus(
                hotspot_id=h.hotspot_id,
                priority=h.priority,
                radius_m=h.radius_m,
                status="pending",
            )
            for h in self.ordered
        }
        self.active_idx = 0
        self._entry_t_s: float | None = None
        self._all_quarantined_since_s: float | None = None
        self.events: list[dict] = []

    @property
    def active(self) -> Hotspot | None:
        if self.active_idx < len(self.ordered):
            return self.ordered[self.active_idx]
        return None

    @property
    def done(self) -> bool:
        return self.active is None

    def _mark_unreachable(self, hotspot: Hotspot, reason: str) -> None:
        self.statuses[hotspot.hotspot_id].status = "unreachable"
        self.statuses[hotspot.hotspot_id].reason = reason
        self.active_idx += 1
        self._entry_t_s = None
        self._all_quarantined_since_s = None

    def _event_timestamp(self, t_s: float) -> str:
        return (self.base_time + timedelta(seconds=float(t_s))).isoformat()

    def _robot_pose_field(self, pose: np.ndarray) -> dict:
        if self.frame == "geo" and self.geo_origin is not None:
            lat, lon = enu_to_latlon(
                float(pose[0]), float(pose[1]),
                self.geo_origin[0], self.geo_origin[1],
            )
            return {"lat": round(lat, 7), "lon": round(lon, 7)}
        return {
            "x": round(float(pose[0]), 3),
            "y": round(float(pose[1]), 3),
            "z": round(float(pose[2]), 3),
        }

    def step(
        self,
        t_s: float,
        pose: np.ndarray,
        sigma_m: float,
        quarantined: set[str] | frozenset = frozenset(),
    ) -> list[dict]:
        """One navigation step. Returns spray events confirmed now
        (zero or one: at most one hotspot confirms per step)."""
        target = self.active
        if target is None:
            return []
        events: list[dict] = []

        # All-sources-dead: nothing can localize the robot.
        if {"gps", "vio", "lidar"} <= set(quarantined):
            if self._all_quarantined_since_s is None:
                self._all_quarantined_since_s = t_s
            elif (
                t_s - self._all_quarantined_since_s
                >= self.unreachable_all_quarantined_s
            ):
                self._mark_unreachable(
                    target,
                    f"all sources quarantined for more than "
                    f"{self.unreachable_all_quarantined_s:.0f} s",
                )
                return events
        else:
            self._all_quarantined_since_s = None

        dist = float(np.linalg.norm(np.asarray(pose, dtype=float) - target.position))
        if dist > target.radius_m:
            self._entry_t_s = None
            return events
        if self._entry_t_s is None:
            self._entry_t_s = t_s
            return events
        if t_s - self._entry_t_s < self.dwell_s:
            return events

        # Dwell complete. Confirm only if the pose is trustworthy:
        # dispatch must not spray when uncertainty exceeds the radius.
        if sigma_m > target.radius_m:
            self._mark_unreachable(
                target,
                f"pose_uncertainty_m {sigma_m:.2f} exceeds "
                f"radius_m {target.radius_m:.2f} at dwell completion",
            )
            return events

        status = self.statuses[target.hotspot_id]
        status.status = "confirmed"
        status.arrival_t_s = t_s
        status.arrival_pose = np.asarray(pose, dtype=float).copy()
        status.pose_uncertainty_m = float(sigma_m)
        event = {
            "event_type": "spray_here",
            "hotspot_id": target.hotspot_id,
            "timestamp": self._event_timestamp(t_s),
            "robot_pose": self._robot_pose_field(pose),
            "hotspot_position": dict(target.position_raw),
            "radius_m": target.radius_m,
            "priority": target.priority,
            "pose_uncertainty_m": round(float(sigma_m), 3),
            # Safety interlock: navigation always writes false. Only
            # the dispatch layer may clear a zone, after confirming no
            # person is in the treatment zone.
            "safety_clear": False,
        }
        self.events.append(event)
        events.append(event)
        self.active_idx += 1
        self._entry_t_s = None
        self._all_quarantined_since_s = None
        return events

    def finish(self, t_s: float) -> None:
        """End of run: anything still pending is UNREACHABLE with a
        reason. Nothing is ever silently skipped."""
        while self.active is not None:
            self._mark_unreachable(
                self.active,
                f"run ended at t={t_s:.1f} s before arrival",
            )

    def report(self) -> list[HotspotStatus]:
        return [self.statuses[h.hotspot_id] for h in self.ordered]


def write_spray_events(events: list[dict], path: str | Path) -> Path:
    """Write spray events as JSONL, one object per line, to the
    contract path (default build/pocketnav/spray_events.jsonl)."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        for event in events:
            fh.write(json.dumps(event) + "\n")
    return path
