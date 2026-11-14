#!/usr/bin/env python3
"""End to end test for ingest.py on synthetic media.

Builds a fake incoming/ directory:
  - IMG_A.jpg: GPS EXIF at the venue, 19:41:33 local
  - IMG_B.jpg: GPS EXIF 80 m north, 20:05 local, no audio nearby
  - IMG_NOGPS.jpg: no EXIF at all, must warn and never anchor
  - session_a.wav: SYNTHETIC infested jar audio, generated here with
    python/jar/jar_counter.py synth_signal (60 s, 120 impulses/min,
    seed 0), mtime 19:42:10, must pair to IMG_A
  - session_b.m4a: same audio as m4a (ffmpeg decode path), mtime
    19:43:00, must also pair to IMG_A, with a sidecar JSON giving it
    a species and a label
  - session_far.wav: SYNTHETIC control audio (no impulses), mtime
    22:30, must land unlocated

All media and the photos/ web copies live in a test-owned temp dir;
the source tree (web/map3d/photos, hotspots.json) is never written.
The audio is SYNTHETIC, never a measurement.

Asserts the contract: pairing gaps, ENU maths, species null for
feeding-only sessions, schema keys, and no invented coordinates.

Run: python3 tests/test_ingest.py
No em dashes anywhere in this file, by team rule.
"""

import json
import math
import os
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
MAP3D = HERE.parent
REPO = MAP3D.parent.parent
sys.path.insert(0, str(MAP3D))
sys.path.insert(0, str(REPO / "python" / "jar"))

import ingest as ingest_mod  # noqa: E402
from ingest import ingest, DEFAULT_ORIGIN  # noqa: E402
import jar_counter  # noqa: E402

CHICAGO_OFFSET = "-06:00"


def dms_rational(deg_float):
    """Decimal degrees to a DMS tuple of (num, den) rationals."""
    from PIL.TiffImagePlugin import IFDRational
    d = int(abs(deg_float))
    m_float = (abs(deg_float) - d) * 60
    m = int(m_float)
    s = (m_float - m) * 60
    return (IFDRational(d, 1), IFDRational(m, 1), IFDRational(int(round(s * 100)), 100))


def make_photo(path, lat, lon, dt_str):
    from PIL import Image
    img = Image.new("RGB", (200, 150), (40, 110, 50))
    exif = Image.Exif()
    exif[36867] = dt_str
    # Plain dict, not Image.Exif: Pillow 13 tobytes() only accepts a dict
    # for a nested IFD, an Exif instance makes it chase a file offset.
    gps = {
        1: "N" if lat >= 0 else "S",
        2: dms_rational(lat),
        3: "E" if lon >= 0 else "W",
        4: dms_rational(lon),
        11: 1.5,  # DOP
    }
    exif[34853] = gps
    img.save(path, "JPEG", exif=exif)


def set_mtime(path, dt_local):
    ts = dt_local.timestamp()
    os.utime(path, (ts, ts))


def local_dt(hour, minute, second=0):
    from zoneinfo import ZoneInfo
    return datetime(2026, 11, 13, hour, minute, second,
                    tzinfo=ZoneInfo("America/Chicago"))


def write_synth_wav(path, rate_per_min):
    """SYNTHETIC jar audio from the jar counter's own generator."""
    from scipy.io import wavfile
    x, _ = jar_counter.synth_signal(duration_s=60.0, rate_per_min=rate_per_min,
                                    seed=0)
    pcm = np.clip(x * 32767.0, -32768, 32767).astype(np.int16)
    wavfile.write(str(path), jar_counter.TARGET_SR, pcm)


def tree_snapshot(path):
    return sorted((p.name, p.stat().st_size, p.stat().st_mtime_ns)
                  for p in path.iterdir()) if path.exists() else []


def check(cond, msg):
    if not cond:
        raise AssertionError("FAIL: " + msg)
    print("  ok: " + msg)


def main():
    # ingest.py must find the jar counter on its own, not via this
    # test's sys.path entry.
    check(ingest_mod.JAR_DIR.resolve() == (REPO / "python" / "jar").resolve()
          and (ingest_mod.JAR_DIR / "jar_counter.py").exists(),
          "ingest JAR_DIR resolves to python/jar")

    tmp = Path(tempfile.mkdtemp(prefix="bitecount-map3d-test-"))
    incoming = tmp / "incoming"
    incoming.mkdir()
    out_json = tmp / "hotspots.json"
    # Web copies go to a test-owned photos/ dir, never the source tree.
    src_photos_before = tree_snapshot(MAP3D / "photos")
    ingest_mod.PHOTOS = tmp / "photos"

    lat_a, lon_a = DEFAULT_ORIGIN
    make_photo(incoming / "IMG_A.jpg", lat_a, lon_a, "2026:11:13 19:41:33")
    make_photo(incoming / "IMG_B.jpg", lat_a + 0.00072, lon_a, "2026:11:13 20:05:00")
    from PIL import Image
    Image.new("RGB", (100, 100), (10, 10, 10)).save(incoming / "IMG_NOGPS.jpg", "JPEG")

    synth = tmp / "synth"
    synth.mkdir()
    infested = synth / "synth_infested_120min.wav"
    control = synth / "synth_control.wav"
    write_synth_wav(infested, 120.0)
    write_synth_wav(control, 0.0)
    shutil.copy(infested, incoming / "session_a.wav")
    set_mtime(incoming / "session_a.wav", local_dt(19, 42, 10))
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(infested),
                    "-c:a", "aac", "-b:a", "128k", str(incoming / "session_b.m4a")],
                   check=True)
    set_mtime(incoming / "session_b.m4a", local_dt(19, 43, 0))
    with open(incoming / "session_b.json", "w", encoding="utf-8") as fh:
        json.dump({"label": "Trap line, east edge",
                   "species": {"scientific": "Aedes aegypti",
                               "common": "yellow fever mosquito",
                               "confidence": 0.91,
                               "model": "wingbeat-v1"}}, fh)
    shutil.copy(control, incoming / "session_far.wav")
    set_mtime(incoming / "session_far.wav", local_dt(22, 30, 0))

    data, report = ingest(incoming, DEFAULT_ORIGIN, "Test origin", 600.0, True)
    with open(out_json, "w", encoding="utf-8") as fh:
        json.dump(data, fh, indent=2)

    print("report:", {k: report[k] for k in
                      ("photos", "videos", "audios", "hotspots", "surveyed", "unlocated")})
    check(report["photos"] == 2, "2 photos with GPS anchored (no-GPS photo skipped)")
    check(report["audios"] == 3, "3 audio sessions read")
    check(report["hotspots"] == 2, "2 hotspots created")
    check(report["surveyed"] == 1, "IMG_B is surveyed (no audio nearby)")
    check(report["unlocated"] == 1, "far session is unlocated")

    hs = {h["pairing"]["audioFile"]: h for h in data["hotspots"]
          if h.get("pairing")}
    check("incoming/session_a.wav" in hs, "session_a paired")
    check("incoming/session_b.m4a" in hs, "session_b (m4a decode path) paired")

    a = hs["incoming/session_a.wav"]
    check(a["pairing"]["timeGapS"] == 37, "session_a gap is 37 s")
    check(a["species"] is None, "feeding-only session has species null (never invented)")
    check(a["activity"]["source"] == "jar_counter", "session_a counted by jar counter")
    check(a["activity"]["impulsesPerMin"] > 50,
          f"infested clip counts high ({a['activity']['impulsesPerMin']}/min)")
    check(a["activity"]["level"] == "severe", "infested clip is severe level")
    check(abs(a["local"]["x"]) < 0.1 and abs(a["local"]["y"]) < 0.1,
          "hotspot at origin has local coords near zero")
    check(a["dataLabel"] == "REAL", "ingested hotspot labeled REAL")
    check(a["photo"] and a["photo"].startswith("photos/"),
          "photo points at a web copy in photos/")
    check((tmp / a["photo"]).exists(), "web photo copy exists in the test photos/ dir")
    check(tree_snapshot(MAP3D / "photos") == src_photos_before,
          "source tree photos/ untouched")

    b = hs["incoming/session_b.m4a"]
    check(b["species"] is not None and b["species"]["scientific"] == "Aedes aegypti",
          "sidecar species carried through")
    check(b["label"] == "Trap line, east edge", "sidecar label carried through")
    check(b["pairing"]["timeGapS"] == 87, "session_b gap is 87 s")

    # ENU maths: IMG_B is 0.00072 deg north of origin, about 80.0 m.
    s = data["surveyed"][0]
    check(abs(s["local"]["y"] - 80.0) < 0.5,
          f"surveyed ENU north is ~80 m (got {s['local']['y']})")
    check(abs(s["local"]["x"]) < 0.5, "surveyed ENU east is ~0 m")

    u = data["unlocated"][0]
    check("session_far" in u["file"], "unlocated entry is the far session")
    check("600 s" in u["reason"], "unlocated reason names the pairing window")

    # Contract schema: every required key present on every hotspot.
    required = {"id", "lat", "lon", "local", "radiusM", "locationSource",
                "activity", "species", "timestamp", "photo", "pairing", "dataLabel"}
    for h in data["hotspots"]:
        missing = required - set(h.keys())
        check(not missing, f"{h['id']} has all required fields (missing {missing})")
        check(set(h["local"].keys()) == {"x", "y", "z"}, "local has x, y, z")
        check(h["activity"]["ciLow"] <= h["activity"]["impulsesPerMin"] <=
              h["activity"]["ciHigh"], "CI brackets the rate")
    check(data["version"] == 1 and data["frame"] == "ENU", "top level version and frame")
    check(data["source"] == "ingest", "source is ingest")

    # No em dashes in the generated JSON.
    raw = out_json.read_text(encoding="utf-8")
    check("\u2014" not in raw and "\u2013" not in raw, "no em or en dashes in output")

    print(f"\nAll ingest tests passed. Temp dir kept at {tmp}")


if __name__ == "__main__":
    main()
