#!/usr/bin/env python3
"""BiteCount Auto map ingestion: media in, hotspots.json out.

Aritro drops campus photos, videos, and audio sessions into
build/map3d/incoming/. This script:

  1. Reads GPS and timestamps from photo EXIF (JPEG, PNG, HEIC)
     and video metadata (MOV, MP4).
  2. Runs the jar impulse counter (python/jar/jar_counter.py) on each
     audio session to get a real impulses-per-minute measurement.
  3. Pairs each audio session to the nearest photo or video by
     timestamp, within a time window (default 600 s). The photo GPS
     becomes the hotspot location. The pairing gap is recorded.
  4. Converts lat/lon to local ENU metres around the map origin.
  5. Writes hotspots.json per HOTSPOT-CONTRACT.md, plus web sized
     photo copies in photos/ and a run report in ingest-report.json.

Honesty rules enforced here:
  - No GPS, no pin. Sessions that cannot be located go in
    "unlocated" with a reason, never on the map with a guessed spot.
  - Feeding sounds never produce a species. "species" is null unless
    a sidecar JSON or a wingbeat result supplies it.
  - No count, no hotspot. A session the counter cannot run on is
    unlocated with reason "no count available", unless a sidecar
    JSON supplies an activity value (labeled source "sidecar").
  - Demo data is never mixed into an ingest run. Run
    demo/generate_demo.py separately for the demo file.

Usage:
  python3 ingest.py                       # defaults, incoming/ -> hotspots.json
  python3 ingest.py --no-count            # skip the jar counter (sidecar values only)
  python3 ingest.py --origin 40.11038,-88.235456   # default: arbitrary DEMO frame, not the venue
  python3 ingest.py --origin LAT,LON --origin-label TEXT   # real label only after site survey
  python3 ingest.py --pair-window 900     # pairing window in seconds
  python3 ingest.py --incoming DIR --out hotspots.json

Sidecar JSON: a file named <audio-stem>.json next to an audio file
may supply: label, notes, species {scientific, common, confidence,
model}, activity {impulsesPerMin, ciLow, ciHigh, nImpulses,
durationS}, radiusM, lat, lon (manual location, locationSource
becomes "sidecar"). Sidecar values are labeled as such in the output.

No em dashes anywhere in this file, by team rule.
"""

import argparse
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime, timezone, timedelta
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent.parent
JAR_DIR = REPO / "python" / "jar"
INCOMING = HERE / "incoming"
PHOTOS = HERE / "photos"
DEFAULT_ORIGIN = (40.11038, -88.235456)  # configured frame only, NOT a verified venue point
DEFAULT_ORIGIN_LABEL = "Configured ENU frame origin, unverified: confirm by site survey"
PAIR_WINDOW_S = 600.0
DEFAULT_RADIUS_M = 5.0
PHOTO_MAX_DIM = 1280

IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".heic", ".heif"}
VIDEO_EXTS = {".mov", ".mp4", ".m4v"}
AUDIO_EXTS = {".wav", ".m4a", ".mp3", ".aac", ".caf", ".webm", ".ogg", ".flac"}

# Activity thresholds, shared with the app decision card. DESIGN values,
# chosen by the team, not measured dose response curves.
LEVELS = [
    ("clear", 0.0, 5.0),
    ("monitor", 5.0, 15.0),
    ("treat", 15.0, 30.0),
    ("severe", 30.0, float("inf")),
]

try:
    from zoneinfo import ZoneInfo
    LOCAL_TZ = ZoneInfo("America/Chicago")
except Exception:
    LOCAL_TZ = timezone(timedelta(hours=-6))  # CST fallback

try:
    import pillow_heif  # noqa: F401
    pillow_heif.register_heif_opener()
    HEIC_OK = True
except Exception:
    HEIC_OK = False

try:
    from PIL import Image
    from PIL.ExifTags import GPSTAGS
    PIL_OK = True
except Exception:
    PIL_OK = False


def log(msg):
    print("[ingest] " + msg, flush=True)


# ------------------------------------------------------------------ geo math

def latlon_to_enu(lat, lon, origin_lat, origin_lon):
    """Equirectangular lat/lon to local ENU metres around an origin.

    Accurate to centimetres over a campus sized area (under 1 km).
    Returns (east_m, north_m). Do not use for areas over a few km.
    """
    r_earth = 6371000.0
    dlat = math.radians(lat - origin_lat)
    dlon = math.radians(lon - origin_lon)
    east = r_earth * dlon * math.cos(math.radians(origin_lat))
    north = r_earth * dlat
    return east, north


def level_for_rate(rate):
    for name, lo, hi in LEVELS:
        if lo <= rate < hi:
            return name
    return "unknown"


def poisson_ci_95(count, minutes):
    """Exact 95 percent Poisson interval for a rate per minute.

    Uses the Garwood chi-square construction. Returns (low, high)
    in impulses per minute. Falls back to a normal approximation if
    scipy is unavailable.
    """
    if minutes <= 0:
        return None, None
    try:
        from scipy.stats import chi2
        low = 0.0 if count == 0 else 0.5 * chi2.ppf(0.025, 2 * count)
        high = 0.5 * chi2.ppf(0.975, 2 * count + 2)
    except Exception:
        low = max(0.0, count - 1.96 * math.sqrt(count))
        high = count + 1.96 * math.sqrt(count)
    return round(low / minutes, 1), round(high / minutes, 1)


# ------------------------------------------------------------------ metadata

def _rational_to_float(v):
    try:
        return float(v)
    except Exception:
        return None


def _dms_to_deg(dms, ref):
    vals = [_rational_to_float(v) for v in dms]
    if any(v is None for v in vals):
        return None
    deg = vals[0] + vals[1] / 60.0 + vals[2] / 3600.0
    if ref in ("S", "W"):
        deg = -deg
    return deg


def parse_exif_datetime(s):
    """EXIF 'YYYY:MM:DD HH:MM:SS' is naive local time. Assume Chicago."""
    if not s:
        return None
    try:
        dt = datetime.strptime(str(s).strip(), "%Y:%m:%d %H:%M:%S")
        return dt.replace(tzinfo=LOCAL_TZ)
    except ValueError:
        return None


def read_photo(path):
    """Return dict with lat, lon, timestamp, dop, or None values."""
    out = {"lat": None, "lon": None, "timestamp": None, "dop": None}
    if not PIL_OK:
        return out
    try:
        with Image.open(path) as img:
            exif = img.getexif()
            if not exif:
                return out
            dt = exif.get(36867) or exif.get(306)  # DateTimeOriginal, DateTime
            out["timestamp"] = parse_exif_datetime(dt)
            gps_ifd = exif.get_ifd(34853) if hasattr(exif, "get_ifd") else {}
            gps = {GPSTAGS.get(k, k): v for k, v in gps_ifd.items()}
            if "GPSLatitude" in gps and "GPSLongitude" in gps:
                out["lat"] = _dms_to_deg(gps["GPSLatitude"], gps.get("GPSLatitudeRef", "N"))
                out["lon"] = _dms_to_deg(gps["GPSLongitude"], gps.get("GPSLongitudeRef", "E"))
            if "GPSDOP" in gps:
                out["dop"] = _rational_to_float(gps["GPSDOP"])
    except Exception as exc:
        log(f"WARN: could not read EXIF from {path.name}: {exc}")
    return out


def ffprobe_json(path):
    """ffprobe metadata as a dict, or None if ffprobe is missing/fails."""
    if not shutil.which("ffprobe"):
        return None
    try:
        res = subprocess.run(
            ["ffprobe", "-v", "quiet", "-print_format", "json",
             "-show_format", "-show_streams", str(path)],
            capture_output=True, text=True, timeout=60,
        )
        if res.returncode != 0:
            return None
        return json.loads(res.stdout)
    except Exception:
        return None


def parse_iso6709_location(s):
    """Parse iPhone location metadata like '+40.1103-088.2354/'."""
    if not s:
        return None, None
    m = re.match(r"([+-]\d+(?:\.\d+))([+-]\d+(?:\.\d+))", str(s).strip())
    if not m:
        return None, None
    return float(m.group(1)), float(m.group(2))


def parse_ffprobe_time(s):
    """ffprobe creation_time is UTC ISO, e.g. 2026-11-13T19:41:33.000000Z."""
    if not s:
        return None
    try:
        return datetime.fromisoformat(str(s).replace("Z", "+00:00"))
    except ValueError:
        return None


def read_video(path):
    """Return dict with lat, lon, timestamp from video metadata."""
    out = {"lat": None, "lon": None, "timestamp": None}
    probe = ffprobe_json(path)
    if probe:
        tags = probe.get("format", {}).get("tags", {}) or {}
        out["timestamp"] = parse_ffprobe_time(tags.get("creation_time"))
        lat, lon = parse_iso6709_location(tags.get("location"))
        if lat is not None:
            out["lat"], out["lon"] = lat, lon
        if out["timestamp"] is None or out["lat"] is None:
            for stream in probe.get("streams", []) or []:
                stags = stream.get("tags", {}) or {}
                if out["timestamp"] is None:
                    out["timestamp"] = parse_ffprobe_time(stags.get("creation_time"))
                if out["lat"] is None:
                    lat, lon = parse_iso6709_location(stags.get("location"))
                    if lat is not None:
                        out["lat"], out["lon"] = lat, lon
    if out["timestamp"] is None:
        out["timestamp"] = datetime.fromtimestamp(path.stat().st_mtime, tz=LOCAL_TZ)
    return out


def read_audio_time(path):
    """Audio session time: embedded creation_time, else file mtime."""
    probe = ffprobe_json(path)
    if probe:
        tags = probe.get("format", {}).get("tags", {}) or {}
        ts = parse_ffprobe_time(tags.get("creation_time"))
        if ts is not None:
            return ts
    return datetime.fromtimestamp(path.stat().st_mtime, tz=LOCAL_TZ)


# ------------------------------------------------------------------ web copies

def make_web_photo(src, dest):
    """Downscale an image to a web sized JPEG in photos/.

    Skips work when the copy is newer than the source. HEIC input is
    converted (Safari can show HEIC, most other browsers cannot).
    Returns the web path relative to map3d/, or None on failure.
    """
    if not PIL_OK:
        return None
    if dest.exists() and dest.stat().st_mtime >= src.stat().st_mtime:
        return "photos/" + dest.name
    try:
        with Image.open(src) as img:
            img = img.convert("RGB")
            img.thumbnail((PHOTO_MAX_DIM, PHOTO_MAX_DIM))
            dest.parent.mkdir(parents=True, exist_ok=True)
            img.save(dest, "JPEG", quality=85)
        return "photos/" + dest.name
    except Exception as exc:
        log(f"WARN: could not make web copy of {src.name}: {exc}")
        return None


def make_video_poster(src, dest):
    """Extract a poster frame 1 s into a video. Returns web path or None."""
    if not shutil.which("ffmpeg"):
        return None
    if dest.exists() and dest.stat().st_mtime >= src.stat().st_mtime:
        return "photos/" + dest.name
    try:
        dest.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(
            ["ffmpeg", "-y", "-v", "error", "-ss", "1", "-i", str(src),
             "-vframes", "1", "-vf", f"scale={PHOTO_MAX_DIM}:-1", str(dest)],
            check=True, timeout=120,
        )
        return "photos/" + dest.name
    except Exception as exc:
        log(f"WARN: could not make poster for {src.name}: {exc}")
        return None


# ------------------------------------------------------------------ counting

def count_audio(path):
    """Run the jar impulse counter on an audio file.

    Converts to 48 kHz mono WAV with ffmpeg, then calls
    jar_counter.count_file. Returns an activity dict, or None with a
    reason string in the second element.
    """
    if not shutil.which("ffmpeg"):
        return None, "ffmpeg not found, cannot decode audio"
    sys.path.insert(0, str(JAR_DIR))
    try:
        import jar_counter
    except Exception as exc:
        return None, f"jar counter import failed: {exc}"
    tmpdir = Path(tempfile.mkdtemp(prefix="bitecount-ingest-"))
    wav = tmpdir / "session.wav"
    try:
        subprocess.run(
            ["ffmpeg", "-y", "-v", "error", "-i", str(path),
             "-ar", "48000", "-ac", "1", str(wav)],
            check=True, timeout=300,
        )
        res = jar_counter.count_file(str(wav))
    except Exception as exc:
        shutil.rmtree(tmpdir, ignore_errors=True)
        return None, f"audio decode or count failed: {exc}"
    shutil.rmtree(tmpdir, ignore_errors=True)
    minutes = res["analysis_duration_s"] / 60.0
    ci_low, ci_high = poisson_ci_95(res["n_impulses"], minutes)
    return {
        "impulsesPerMin": round(res["impulses_per_min"], 1),
        "ciLow": ci_low,
        "ciHigh": ci_high,
        "nImpulses": int(res["n_impulses"]),
        "durationS": round(float(res["analysis_duration_s"]), 1),
        "level": level_for_rate(res["impulses_per_min"]),
        "source": "jar_counter",
        "modelVersion": "jar-v1",
    }, None


# ------------------------------------------------------------------ ingest

def load_sidecar(audio_path):
    """Optional <stem>.json next to an audio file. Returns dict or {}."""
    side = audio_path.with_suffix(".json")
    if not side.exists():
        return {}
    try:
        with open(side, encoding="utf-8") as fh:
            return json.load(fh)
    except Exception as exc:
        log(f"WARN: bad sidecar {side.name}: {exc}")
        return {}


def radius_from_dop(dop):
    """Honest position error estimate from EXIF GPS DOP.

    Phone GPS outdoors is typically 3 to 5 m. DOP scales the guess,
    clamped to 3 to 15 m. This is an estimate, not a measurement.
    """
    if dop is None:
        return DEFAULT_RADIUS_M
    return round(min(15.0, max(3.0, 2.5 * dop)), 1)


def iso(dt):
    return dt.isoformat() if dt else None


def ingest(incoming, origin, origin_label, pair_window_s, do_count):
    files = sorted(p for p in incoming.iterdir() if p.is_file())
    photos, videos, audios = [], [], []
    for p in files:
        ext = p.suffix.lower()
        if ext in IMAGE_EXTS:
            photos.append(p)
        elif ext in VIDEO_EXTS:
            videos.append(p)
        elif ext in AUDIO_EXTS:
            audios.append(p)
        elif ext == ".json":
            pass  # sidecar, handled with its audio file
        else:
            log(f"SKIP: unsupported file {p.name}")

    report = {"photos": 0, "videos": 0, "audios": 0, "hotspots": 0,
              "surveyed": 0, "unlocated": 0, "warnings": []}

    # --- photos and videos: locations and web copies ----------------
    anchors = []  # every located photo/video, usable as a pairing anchor
    for p in photos:
        meta = read_photo(p)
        web = make_web_photo(p, PHOTOS / (p.stem + ".jpg"))
        if meta["lat"] is None:
            report["warnings"].append(f"{p.name}: no GPS in EXIF, cannot anchor")
            continue
        if meta["timestamp"] is None:
            meta["timestamp"] = datetime.fromtimestamp(
                p.stat().st_mtime, tz=LOCAL_TZ)
            report["warnings"].append(f"{p.name}: no EXIF time, used file mtime")
        anchors.append({"file": p, "kind": "photo", "lat": meta["lat"],
                        "lon": meta["lon"], "timestamp": meta["timestamp"],
                        "dop": meta["dop"], "web": web,
                        "locationSource": "photo_exif_gps"})
        report["photos"] += 1

    for p in videos:
        meta = read_video(p)
        poster = make_video_poster(p, PHOTOS / (p.stem + "-poster.jpg"))
        if meta["lat"] is None:
            report["warnings"].append(f"{p.name}: no GPS in video metadata")
            continue
        anchors.append({"file": p, "kind": "video", "lat": meta["lat"],
                        "lon": meta["lon"], "timestamp": meta["timestamp"],
                        "dop": None, "web": poster,
                        "locationSource": "video_gps"})
        report["videos"] += 1

    anchors.sort(key=lambda a: a["timestamp"])
    used_anchors = set()

    # --- audio sessions ---------------------------------------------
    hotspots, unlocated = [], []
    for p in audios:
        report["audios"] += 1
        ts = read_audio_time(p)
        side = load_sidecar(p)

        # Activity: sidecar wins if present, else run the counter.
        activity = None
        if "activity" in side:
            a = side["activity"]
            rate = float(a["impulsesPerMin"])
            activity = {
                "impulsesPerMin": round(rate, 1),
                "ciLow": a.get("ciLow"),
                "ciHigh": a.get("ciHigh"),
                "nImpulses": a.get("nImpulses"),
                "durationS": a.get("durationS"),
                "level": level_for_rate(rate),
                "source": "sidecar",
                "modelVersion": a.get("modelVersion", "sidecar"),
            }
        elif do_count:
            activity, err = count_audio(p)
            if err:
                report["warnings"].append(f"{p.name}: {err}")
        if activity is None:
            unlocated.append({
                "file": "incoming/" + p.name,
                "timestamp": iso(ts),
                "reason": "no count available (counter skipped or failed, no sidecar value)",
            })
            report["unlocated"] += 1
            continue

        # Species: only from a sidecar. Feeding sounds never name one.
        species = side.get("species")

        # Location: sidecar lat/lon wins, else nearest anchor by time.
        lat = lon = None
        location_source = None
        pairing = None
        photo_web = None
        video_rel = None
        photo_ts = None
        radius = side.get("radiusM")
        if "lat" in side and "lon" in side:
            lat, lon = float(side["lat"]), float(side["lon"])
            location_source = "sidecar"
            if radius is None:
                radius = DEFAULT_RADIUS_M
        else:
            best, best_gap = None, None
            for a in anchors:
                gap = abs((ts - a["timestamp"]).total_seconds())
                if best_gap is None or gap < best_gap:
                    best, best_gap = a, gap
            if best is None or best_gap > pair_window_s:
                unlocated.append({
                    "file": "incoming/" + p.name,
                    "timestamp": iso(ts),
                    "activity": activity,
                    "reason": ("no photo or video within "
                               f"{pair_window_s:.0f} s "
                               f"(nearest gap: {best_gap:.0f} s)"
                               if best is not None else
                               "no located photos or videos in incoming/"),
                })
                report["unlocated"] += 1
                continue
            lat, lon = best["lat"], best["lon"]
            location_source = best["locationSource"]
            pairing = {"audioFile": "incoming/" + p.name,
                       "photoFile": "incoming/" + best["file"].name,
                       "timeGapS": round(best_gap)}
            photo_ts = iso(best["timestamp"])
            used_anchors.add(best["file"].name)
            if best["kind"] == "photo":
                photo_web = best["web"]
            else:
                video_rel = "incoming/" + best["file"].name
                photo_web = best["web"]  # poster frame
            if radius is None:
                radius = radius_from_dop(best["dop"])

        east, north = latlon_to_enu(lat, lon, origin[0], origin[1])
        hs = {
            "id": "HS-TMP",
            "label": side.get("label", ""),
            "lat": round(lat, 6),
            "lon": round(lon, 6),
            "local": {"x": round(east, 2), "y": round(north, 2), "z": 0.0},
            "radiusM": radius,
            "locationSource": location_source,
            "activity": activity,
            "species": species,
            "timestamp": iso(ts),
            "photo": photo_web,
            "photoTimestamp": photo_ts,
            "pairing": pairing,
            "dataLabel": "REAL",
        }
        if video_rel:
            hs["video"] = video_rel
        if side.get("notes"):
            hs["notes"] = side["notes"]
        hotspots.append(hs)
        report["hotspots"] += 1

    # IDs in timestamp order, so HS-001 is the earliest session.
    hotspots.sort(key=lambda h: h["timestamp"])
    for i, hs in enumerate(hotspots, 1):
        hs["id"] = f"HS-{i:03d}"

    # --- surveyed: located photos/videos with no audio nearby -------
    surveyed = []
    for a in anchors:
        if a["file"].name in used_anchors:
            continue
        east, north = latlon_to_enu(a["lat"], a["lon"], origin[0], origin[1])
        entry = {
            "label": a["file"].name,
            "kind": a["kind"],
            "lat": round(a["lat"], 6),
            "lon": round(a["lon"], 6),
            "local": {"x": round(east, 2), "y": round(north, 2), "z": 0.0},
            "radiusM": radius_from_dop(a["dop"]),
            "timestamp": iso(a["timestamp"]),
            "photo": a["web"],
            "dataLabel": "REAL",
        }
        if a["kind"] == "video":
            entry["video"] = "incoming/" + a["file"].name
        surveyed.append(entry)
        report["surveyed"] += 1

    out = {
        "version": 1,
        "generatedAt": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        "source": "ingest",
        "origin": {"lat": origin[0], "lon": origin[1], "label": origin_label},
        "frame": "ENU",
        "hotspots": hotspots,
        "surveyed": surveyed,
        "unlocated": unlocated,
    }
    return out, report


def main(argv=None):
    ap = argparse.ArgumentParser(description="BiteCount Auto map ingestion")
    ap.add_argument("--incoming", type=Path, default=INCOMING)
    ap.add_argument("--out", type=Path, default=HERE / "hotspots.json")
    ap.add_argument("--origin", default=None,
                    help="LAT,LON for the local frame origin")
    ap.add_argument("--origin-label", default=DEFAULT_ORIGIN_LABEL)
    ap.add_argument("--pair-window", type=float, default=PAIR_WINDOW_S,
                    help="max seconds between audio session and photo (default 600)")
    ap.add_argument("--no-count", action="store_true",
                    help="skip the jar counter; sidecar activity values only")
    args = ap.parse_args(argv)

    origin = DEFAULT_ORIGIN
    if args.origin:
        lat_s, lon_s = args.origin.split(",")
        origin = (float(lat_s), float(lon_s))

    if not PIL_OK:
        log("WARN: Pillow not installed, photo EXIF and web copies disabled")
    if not HEIC_OK:
        log("WARN: pillow-heif not installed, HEIC photos will be skipped. "
            "Install with: pip install pillow-heif")
    if not args.incoming.exists():
        log(f"incoming/ not found at {args.incoming}, creating it")
        args.incoming.mkdir(parents=True, exist_ok=True)
    PHOTOS.mkdir(parents=True, exist_ok=True)

    data, report = ingest(args.incoming, origin, args.origin_label,
                          args.pair_window, not args.no_count)
    with open(args.out, "w", encoding="utf-8") as fh:
        json.dump(data, fh, indent=2)
    with open(HERE / "ingest-report.json", "w", encoding="utf-8") as fh:
        json.dump(report, fh, indent=2)

    log(f"photos with GPS: {report['photos']}, videos with GPS: {report['videos']}, "
        f"audio sessions: {report['audios']}")
    log(f"hotspots: {report['hotspots']}, surveyed: {report['surveyed']}, "
        f"unlocated: {report['unlocated']}")
    for w in report["warnings"]:
        log("WARN: " + w)
    log(f"wrote {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
