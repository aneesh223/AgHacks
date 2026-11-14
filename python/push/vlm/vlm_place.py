#!/usr/bin/env python3
"""VLM semantic place recognition, coarse position fix.

When metric localization has failed (pose uncertainty ballooned past
the threshold), the laptop sends one camera frame to a vision
language model and asks which known landmark the robot is looking at.
The answer maps to a coarse position fix with a LARGE sigma, fused
through the filter's absolute-update path. It is a recovery fix, not
a navigation input: it answers "which field am I in", never "which
row am I in", because farm rows look identical to a VLM and any model
that claims row-level recognition from one frame is guessing.

Design rules, enforced in code:
  - The VLM only ever picks from the team's fixed landmark list. A
    landmark name outside the list produces NO fix, never an invented
    coordinate. Unknown means unknown.
  - The fix sigma is 15 m (DESIGN), no matter how confident the model
    sounds. Confidence gates whether the fix is used at all (below
    0.6, no fix); it never shrinks the sigma.
  - At most one call per 30 s, and only when pose sigma exceeds 10 m.
    The VLM is a slow loop (about 1 s per call) and must never sit
    in the real-time path.
  - The API key comes from the OPENAI_API_KEY environment variable,
    never from a file in this repo and never hardcoded.
  - Mock mode runs the whole path with no key and no network, so the
    demo never depends on venue Wi-Fi. A mock fix is labeled MOCK.

Pricing used for cost accounting (checked Sep 2026, verify live):
GPT-4o input $2.50 per 1M tokens, output $10.00 per 1M tokens. One
image at detail low costs 85 input tokens. One call is about
$0.001 to $0.002. GPT-4o-mini is deliberately NOT the default: it
spends 32x more tokens per image than GPT-4o at default settings
(25,522 vs 786 on the same 1024x768 image, measured Sep 2026) and
costs more per image despite the cheaper per-token rate. If the
team switches to mini, detail low is mandatory.

Usage:
  python3 vlm_place.py --mock photo.jpg
  python3 vlm_place.py --image photo.jpg   (needs OPENAI_API_KEY)
  python3 vlm_place.py --mock photo.jpg --pose-sigma 12 --last-call 0

Labels: MOCK means a canned response, never a model call. DESIGN
means the team's stated operating choice. No em dashes in this file,
by team rule.
"""

from __future__ import annotations

import argparse
import base64
import io
import json
import os
import sys
import time
import urllib.request

# ---------------------------------------------------------------- config

MODEL = "gpt-4o"
DETAIL = "low"
INPUT_USD_PER_MTOK = 2.50
OUTPUT_USD_PER_MTOK = 10.00
FIX_SIGMA_M = 15.0
MIN_CONFIDENCE = 0.6
MIN_INTERVAL_S = 30.0
SIGMA_THRESHOLD_M = 10.0
API_URL = "https://api.openai.com/v1/chat/completions"

# Landmark list: the ONLY places the VLM may name. Coordinates are
# PROVED (venue and South Farms origins from the map3d contract and
# the world sim plan). Add venue landmarks Saturday with measured
# coordinates; never add a landmark with a guessed coordinate.
LANDMARKS = {
    "john-deere-tic": {
        "name": "John Deere Technology Innovation Center",
        "lat": 40.11038,
        "lon": -88.235456,
        "hint": "modern glass office building, John Deere TIC, venue",
    },
    "south-farms-hero-block": {
        "name": "South Farms hero block, Crop Sciences plots",
        "lat": 40.05894,
        "lon": -88.233207,
        "hint": "flat research crop plots south of campus, South Farms",
    },
    "demo-floor": {
        "name": "Demo floor inside the John Deere TIC",
        "lat": 40.11038,
        "lon": -88.235456,
        "hint": "indoor event space with demo tables and a screen",
    },
}

MOCK_RESPONSE = {
    "landmark_id": "john-deere-tic",
    "confidence": 0.82,
    "reason": "glass facade and John Deere signage visible",
}


def should_call_vlm(
    pose_sigma_m: float,
    last_call_epoch: float,
    now_epoch: float | None = None,
    sigma_threshold_m: float = SIGMA_THRESHOLD_M,
    min_interval_s: float = MIN_INTERVAL_S,
) -> bool:
    """Gate: only call when lost (sigma over threshold) and the
    interval since the last call has passed."""
    now = time.time() if now_epoch is None else now_epoch
    if pose_sigma_m < sigma_threshold_m:
        return False
    if now - last_call_epoch < min_interval_s:
        return False
    return True


def build_prompt() -> str:
    options = "\n".join(
        f"- {lid}: {info['name']} ({info['hint']})"
        for lid, info in LANDMARKS.items()
    )
    return (
        "You are looking at one photo from a farm robot's camera. "
        "Name which of these known landmarks the photo shows. Pick "
        "ONLY from this list. If the photo does not clearly show any "
        "of them, answer landmark_id null. Do not guess a landmark "
        "that is not on the list. Do not invent a row number or a "
        "field position.\n"
        f"{options}\n"
        "Answer as JSON only: {\"landmark_id\": string or null, "
        "\"confidence\": number 0 to 1, \"reason\": string}."
    )


def encode_image_b64(image_path: str) -> str:
    """Resize to 512 px longest side (detail low equivalent) and
    base64-encode. Falls back to the raw file if PIL is missing."""
    try:
        from PIL import Image
    except ImportError:
        with open(image_path, "rb") as fh:
            return base64.b64encode(fh.read()).decode("ascii")
    img = Image.open(image_path).convert("RGB")
    img.thumbnail((512, 512))
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=80)
    return base64.b64encode(buf.getvalue()).decode("ascii")


def cost_usd(usage: dict) -> float:
    prompt_tok = usage.get("prompt_tokens", 0)
    completion_tok = usage.get("completion_tokens", 0)
    return (
        prompt_tok * INPUT_USD_PER_MTOK / 1_000_000.0
        + completion_tok * OUTPUT_USD_PER_MTOK / 1_000_000.0
    )


def parse_fix(parsed: dict, source: str) -> dict | None:
    """Turn a parsed VLM answer into a coarse fix, or None. An
    unknown landmark id, a missing landmark, or a low confidence
    produces no fix. The sigma is always FIX_SIGMA_M."""
    landmark_id = parsed.get("landmark_id")
    confidence = parsed.get("confidence", 0.0)
    if landmark_id is None:
        return None
    info = LANDMARKS.get(landmark_id)
    if info is None:
        return None
    try:
        confidence = float(confidence)
    except (TypeError, ValueError):
        return None
    if confidence < MIN_CONFIDENCE:
        return None
    return {
        "landmark_id": landmark_id,
        "landmark_name": info["name"],
        "lat": info["lat"],
        "lon": info["lon"],
        "sigma_m": FIX_SIGMA_M,
        "confidence": confidence,
        "reason": parsed.get("reason", ""),
        "source": source,
    }


def call_vlm(image_path: str, api_key: str) -> tuple[dict, dict, float]:
    """One real API call. Returns (parsed answer, usage, latency_s).
    Raises on network or API errors; the caller decides what to do
    (the demo treats a failed call as no fix, never retries in a
    loop)."""
    image_b64 = encode_image_b64(image_path)
    body = json.dumps(
        {
            "model": MODEL,
            "messages": [
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": build_prompt()},
                        {
                            "type": "image_url",
                            "image_url": {
                                "url": f"data:image/jpeg;base64,{image_b64}",
                                "detail": DETAIL,
                            },
                        },
                    ],
                }
            ],
            "response_format": {"type": "json_object"},
            "max_tokens": 200,
        }
    ).encode("utf-8")
    req = urllib.request.Request(
        API_URL,
        data=body,
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {api_key}",
        },
        method="POST",
    )
    t0 = time.time()
    with urllib.request.urlopen(req, timeout=30) as resp:
        payload = json.loads(resp.read().decode("utf-8"))
    latency = time.time() - t0
    content = payload["choices"][0]["message"]["content"]
    return json.loads(content), payload.get("usage", {}), latency


def place_from_image(
    image_path: str,
    mock: bool = False,
    api_key: str | None = None,
) -> dict:
    """Full path: call (or mock), parse, return the fix dict or a
    no-fix dict. Never raises for a bad model answer; only file and
    network errors propagate."""
    if mock:
        fix = parse_fix(MOCK_RESPONSE, "MOCK")
        return {
            "fix": fix,
            "cost_usd": 0.0,
            "latency_s": 0.0,
            "usage": {},
            "mock": True,
        }
    key = api_key or os.environ.get("OPENAI_API_KEY")
    if not key:
        raise RuntimeError(
            "No API key: set OPENAI_API_KEY or use --mock. "
            "The key is never stored in this repo."
        )
    parsed, usage, latency = call_vlm(image_path, key)
    fix = parse_fix(parsed, "VLM")
    return {
        "fix": fix,
        "cost_usd": cost_usd(usage),
        "latency_s": latency,
        "usage": usage,
        "mock": False,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="VLM place recognition")
    parser.add_argument("--image", help="photo to identify")
    parser.add_argument("--mock", action="store_true",
                        help="use the canned response, no network")
    parser.add_argument("--pose-sigma", type=float, default=20.0,
                        help="current pose sigma in metres")
    parser.add_argument("--last-call", type=float, default=0.0,
                        help="epoch seconds of the last VLM call")
    args = parser.parse_args()

    if not should_call_vlm(args.pose_sigma, args.last_call):
        print("Gate closed: pose sigma under threshold or interval "
              "not elapsed. No call made.")
        return 0
    if args.image is None and not args.mock:
        parser.error("--image is required unless --mock is given")
    image = args.image or "mock.jpg"
    result = place_from_image(image, mock=args.mock)
    print(json.dumps(result, indent=2))
    if result["fix"] is None:
        print("No fix: landmark unknown or confidence too low.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
