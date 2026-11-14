#!/usr/bin/env python3
"""Generate the BiteCount Auto demo dataset.

Writes demo/hotspots-demo.json (the pristine demo copy) and
hotspots.json (the live file the map reads), plus placeholder photos
in photos/. Every number here is invented for the demo and every
hotspot carries "dataLabel": "DEMO". Run ingest.py to replace this
file with real measurements.

Usage:
  python3 demo/generate_demo.py

No em dashes anywhere in this file, by team rule.
"""

import json
import random
import sys
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
MAP3D = HERE.parent
sys.path.insert(0, str(MAP3D))
from ingest import latlon_to_enu, level_for_rate, DEFAULT_ORIGIN  # noqa: E402

ORIGIN_LABEL = "DEMO arbitrary ENU frame, not venue coordinates"

# Demo points around the demo frame origin. Offsets in degrees, roughly 100 to 150 m
# across. Rates are invented; the point is to show all four levels plus
# one wingbeat species ID and one surveyed-only point.
DEMO_POINTS = [
    {"label": "North edge, near the fence", "dlat": 0.00040, "dlon": -0.00030,
     "rate": 34.2, "n": 86, "dur": 151.0, "species": None},
    {"label": "East row, by the bins", "dlat": 0.00010, "dlon": 0.00050,
     "rate": 21.7, "n": 54, "dur": 149.0, "species": None},
    {"label": "South corner, damp patch", "dlat": -0.00050, "dlon": 0.00020,
     "rate": 9.3, "n": 23, "dur": 148.0, "species": None},
    {"label": "West lot, dry ground", "dlat": -0.00020, "dlon": -0.00060,
     "rate": 2.1, "n": 5, "dur": 143.0, "species": None},
    {"label": "North row, mosquito trap", "dlat": 0.00070, "dlon": 0.00010,
     "rate": 18.9, "n": 47, "dur": 149.0,
     "species": {"scientific": "Aedes aegypti", "common": "yellow fever mosquito",
                 "confidence": 0.91, "model": "wingbeat-v1"}},
    {"label": "Center plot, by the door", "dlat": 0.00000, "dlon": -0.00010,
     "rate": 6.8, "n": 17, "dur": 150.0, "species": None},
]

SURVEYED_POINTS = [
    {"label": "IMG_DEMO_101.jpg", "dlat": 0.00030, "dlon": 0.00070},
    {"label": "IMG_DEMO_102.jpg", "dlat": -0.00070, "dlon": -0.00020},
]


def make_placeholder(path, title, subtitle, color):
    """A clearly fake demo photo: flat color, noise dots, big DEMO text."""
    from PIL import Image, ImageDraw
    rng = random.Random(hash(title) & 0xFFFF)
    img = Image.new("RGB", (800, 600), color)
    draw = ImageDraw.Draw(img)
    for _ in range(400):
        x = rng.randint(0, 800)
        y = rng.randint(0, 600)
        r = rng.randint(2, 9)
        shade = tuple(max(0, min(255, c + rng.randint(-30, 30))) for c in color)
        draw.ellipse([x - r, y - r, x + r, y + r], fill=shade)
    draw.rectangle([0, 0, 800, 90], fill=(0, 0, 0))
    draw.text((20, 15), "DEMO PHOTO", fill=(255, 220, 0))
    draw.text((20, 40), title, fill=(255, 255, 255))
    draw.text((20, 560), subtitle, fill=(255, 255, 255))
    img.save(path, "JPEG", quality=85)


def main():
    photos_dir = MAP3D / "photos"
    photos_dir.mkdir(parents=True, exist_ok=True)

    hotspots = []
    base_minute = 19 * 60 + 5  # 19:05 local, Friday evening
    for i, p in enumerate(DEMO_POINTS, 1):
        lat = DEFAULT_ORIGIN[0] + p["dlat"]
        lon = DEFAULT_ORIGIN[1] + p["dlon"]
        east, north = latlon_to_enu(lat, lon, DEFAULT_ORIGIN[0], DEFAULT_ORIGIN[1])
        rate = p["rate"]
        minutes = p["dur"] / 60.0
        # Normal approximation to the Poisson interval for the demo file.
        # Real runs use the exact interval in ingest.py.
        se = (p["n"] ** 0.5) / minutes
        photo_name = f"demo-HS-{i:03d}.jpg"
        make_placeholder(
            photos_dir / photo_name,
            f"Demo site HS-{i:03d}: {p['label']}",
            "Placeholder image. Real photos replace this after the survey.",
            (60, 120, 60) if rate < 15 else (140, 100, 40),
        )
        hh = (base_minute + (i - 1) * 12) // 60
        mm = (base_minute + (i - 1) * 12) % 60
        ts = f"2026-11-13T{hh:02d}:{mm:02d}:10-06:00"
        hotspots.append({
            "id": f"HS-{i:03d}",
            "label": p["label"],
            "lat": round(lat, 6),
            "lon": round(lon, 6),
            "local": {"x": round(east, 2), "y": round(north, 2), "z": 0.0},
            "radiusM": 5.0,
            "locationSource": "photo_exif_gps",
            "activity": {
                "impulsesPerMin": rate,
                "ciLow": round(max(0.0, rate - 1.96 * se), 1),
                "ciHigh": round(rate + 1.96 * se, 1),
                "nImpulses": p["n"],
                "durationS": p["dur"],
                "level": level_for_rate(rate),
                "source": "jar_counter",
                "modelVersion": "jar-v1",
            },
            "species": p["species"],
            "timestamp": ts,
            "photo": "photos/" + photo_name,
            "photoTimestamp": ts,
            "pairing": {"audioFile": "incoming/DEMO-session-%03d.m4a" % i,
                        "photoFile": "incoming/DEMO-IMG-%03d.jpg" % i,
                        "timeGapS": 37},
            "dataLabel": "DEMO",
        })

    surveyed = []
    for j, p in enumerate(SURVEYED_POINTS, 1):
        lat = DEFAULT_ORIGIN[0] + p["dlat"]
        lon = DEFAULT_ORIGIN[1] + p["dlon"]
        east, north = latlon_to_enu(lat, lon, DEFAULT_ORIGIN[0], DEFAULT_ORIGIN[1])
        photo_name = f"demo-survey-{j}.jpg"
        make_placeholder(photos_dir / photo_name, "Demo surveyed photo " + p["label"],
                         "Surveyed, no audio session here.", (90, 90, 110))
        surveyed.append({
            "label": p["label"],
            "kind": "photo",
            "lat": round(lat, 6),
            "lon": round(lon, 6),
            "local": {"x": round(east, 2), "y": round(north, 2), "z": 0.0},
            "radiusM": 5.0,
            "timestamp": "2026-11-13T20:05:00-06:00",
            "photo": "photos/" + photo_name,
            "dataLabel": "DEMO",
        })

    data = {
        "version": 1,
        "generatedAt": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        "source": "demo",
        "origin": {"lat": DEFAULT_ORIGIN[0], "lon": DEFAULT_ORIGIN[1],
                   "label": ORIGIN_LABEL},
        "frame": "ENU",
        "hotspots": hotspots,
        "surveyed": surveyed,
        "unlocated": [{
            "file": "incoming/DEMO-late-session.m4a",
            "timestamp": "2026-11-13T20:40:00-06:00",
            "reason": "no photo or video within 600 s (nearest gap: 1840 s)",
        }],
    }

    with open(HERE / "hotspots-demo.json", "w", encoding="utf-8") as fh:
        json.dump(data, fh, indent=2)
    with open(MAP3D / "hotspots.json", "w", encoding="utf-8") as fh:
        json.dump(data, fh, indent=2)
    print(f"[demo] wrote {len(hotspots)} demo hotspots, "
          f"{len(surveyed)} surveyed, 1 unlocated")
    print("[demo] live file: build/map3d/hotspots.json (source: demo)")


if __name__ == "__main__":
    main()
