#!/usr/bin/env python3
"""End-to-end test: wingbeat species ID through the app server HTTP path.

Posts each of the 12 held-out demo clips (python/wingbeat/demo_clips_10s/)
to POST /api/wingbeat on a running app server and scores the answers
against the species in each filename. This tests the whole chain (app
server forward, sidecar decode, ensemble inference), not infer.py alone.

Also tests: a webm-encoded clip (the format browsers send), an empty
body, and garbage bytes, all of which must return honest nulls, never
a crash or a guessed species.

Usage: start the stack first (bash server/app/run_with_models.sh), then:
  .venv/bin/python server/app/test_wingbeat_e2e.py [--base http://127.0.0.1:8000]

If any of the 12 held-out clips listed in
python/wingbeat/demo_clip_results_ensemble.json is missing, the run
prints BLOCKED and exits 2 before posting anything. A blocked run is
not an evaluation and produces no accuracy number.

Exit code 0 when no wrong species is returned. Uncertain (null) results
are NOT failures: the endpoint is designed to return null below 0.50
confidence rather than guess.
"""

import argparse
import json
import re
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
WINGBEAT_DIR = HERE.parent.parent / "python" / "wingbeat"
CLIPS_DIR = WINGBEAT_DIR / "demo_clips_10s"
EXPECTED_LIST = WINGBEAT_DIR / "demo_clip_results_ensemble.json"

TRUTH = {
    "ae_aegypti": "Aedes aegypti",
    "an_arabiensis": "Anopheles arabiensis",
    "an_funestus_ss": "Anopheles funestus",
    "an_gambiae_ss": "Anopheles gambiae",
    "culex_pipiens_complex": "Culex pipiens complex",
    "culex_quinquefasciatus": "Culex quinquefasciatus",
}


def truth_from_name(name):
    key = re.sub(r"_\d+_10s\.wav$", "", name)
    return TRUTH[key]


def post_clip(base, data, content_type):
    req = urllib.request.Request(
        base + "/api/wingbeat", data=data, method="POST",
        headers={"Content-Type": content_type},
    )
    started = time.monotonic()
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            payload = json.loads(resp.read())
    except urllib.error.HTTPError as exc:
        return None, int((time.monotonic() - started) * 1000), "HTTP %d" % exc.code
    except Exception as exc:  # noqa: BLE001
        return None, int((time.monotonic() - started) * 1000), str(exc)
    return payload, int((time.monotonic() - started) * 1000), None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="http://127.0.0.1:8000")
    ap.add_argument("--clips-dir", type=Path, default=CLIPS_DIR)
    args = ap.parse_args()
    clips_dir = args.clips_dir

    with open(EXPECTED_LIST, encoding="utf-8") as fh:
        expected = sorted(Path(r["file"]).name for r in json.load(fh))
    missing = [n for n in expected if not (clips_dir / n).is_file()]
    if missing:
        print("BLOCKED: %d of %d held-out demo clips missing from %s "
              "(first: %s). No clips were posted and no accuracy is "
              "reported." % (len(missing), len(expected), clips_dir,
                             missing[0]))
        return 2
    clips = [clips_dir / n for n in expected]
    print("WINGBEAT END-TO-END TEST, %d held-out demo clips, via %s/api/wingbeat"
          % (len(clips), args.base))
    print("%-42s %-28s %-28s %-6s %-9s %s" % (
        "clip", "truth", "endpoint says", "conf", "e2e ms", "verdict"))
    correct = uncertain = wrong = stub_fallbacks = 0
    latencies = []
    for clip in clips:
        truth = truth_from_name(clip.name)
        payload, ms, err = post_clip(args.base, clip.read_bytes(), "audio/wav")
        latencies.append(ms)
        if err or payload is None:
            print("%-42s %-28s ERROR %s" % (clip.name, truth, err))
            wrong += 1
            continue
        if payload.get("source") != "model":
            # A stub fallback here means the sidecar was down or timed
            # out: the model never saw the clip. That is a wiring
            # failure, not an "uncertain" result, so count it apart.
            print("%-42s %-28s STUB FALLBACK (source=%s)" % (
                clip.name, truth, payload.get("source")))
            stub_fallbacks += 1
            continue
        species = payload.get("species")
        conf = payload.get("confidence")
        conf_s = ("%.2f" % conf) if conf is not None else "-"
        if species is None:
            verdict = "UNCERTAIN (null)"
            uncertain += 1
        elif species == truth:
            verdict = "CORRECT"
            correct += 1
        else:
            verdict = "WRONG"
            wrong += 1
        print("%-42s %-28s %-28s %-6s %-9d %s" % (
            clip.name, truth, species or "(null)", conf_s, ms, verdict))

    print()
    print("SUMMARY (n=%d): %d identified correctly, %d uncertain (null, no guess), "
          "%d wrong species" % (len(clips), correct, uncertain, wrong))
    if latencies:
        print("END-TO-END LATENCY: median %d ms, max %d ms (client timeout is 15000 ms)"
              % (sorted(latencies)[len(latencies) // 2], max(latencies)))

    # Extra checks: webm browser audio, empty body, garbage bytes.
    print()
    print("EXTRA CHECKS")
    webm_ok = False
    with tempfile.TemporaryDirectory() as tmp:
        webm = Path(tmp) / "clip.webm"
        proc = subprocess.run(
            ["ffmpeg", "-y", "-v", "error", "-i",
             str(clips_dir / "an_gambiae_ss_218978_10s.wav"),
             "-c:a", "libopus", str(webm)],
            capture_output=True)
        if proc.returncode == 0 and webm.exists():
            payload, ms, err = post_clip(args.base, webm.read_bytes(), "audio/webm")
            species = payload.get("species") if payload else None
            webm_ok = species == "Anopheles gambiae"
            print("webm (browser format) an_gambiae_ss clip: species=%s conf=%s "
                  "e2e_ms=%d -> %s" % (
                      species, payload.get("confidence") if payload else None,
                      ms, "PASS" if webm_ok else "FAIL"))
        else:
            print("webm check skipped: ffmpeg opus encode failed")
    payload, ms, err = post_clip(args.base, b"", "audio/wav")
    empty_ok = payload is not None and payload.get("species") is None
    print("empty body: species=%s -> %s" % (
        payload.get("species") if payload else "ERROR", "PASS" if empty_ok else "FAIL"))
    payload, ms, err = post_clip(args.base, b"this is not audio at all" * 100,
                                 "audio/wav")
    garbage_ok = payload is not None and payload.get("species") is None
    print("garbage bytes: species=%s -> %s" % (
        payload.get("species") if payload else "ERROR", "PASS" if garbage_ok else "FAIL"))

    if stub_fallbacks:
        print("\nFAIL: %d clips hit the stub fallback; the sidecar was "
              "down or too slow." % stub_fallbacks)
        return 1
    if wrong:
        print("\nFAIL: %d wrong species returned." % wrong)
        return 1
    if not webm_ok:
        print("\nFAIL: webm browser-audio check failed.")
        return 1
    if not (empty_ok and garbage_ok):
        print("\nFAIL: bad-input check failed.")
        return 1
    print("\nPASS: no wrong species, browser audio works, bad input returns nulls.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
