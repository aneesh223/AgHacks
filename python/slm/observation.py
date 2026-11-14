"""Python mirror of apps/ios/PocketNav/AssistantObservation.swift.

Turns a PestSoundResult plus rover context into the text the assistant reads.
Parity with the Swift formatter is enforced by apps/ios/assistant-checks/
observation-check.swift over the fixtures written by write_fixtures.py.
"""
from __future__ import annotations

import math
import re

from guard import KEYWORDS, KNOWN_REASONS  # noqa: F401  (shared closed sets)

MAX_CHARS = 600  # DESIGN bound, enforced below, well under the 2,000 character input limit
NAME_CHARS = 40
NAME_WORDS = 6
CLOSE_MARGIN = 0.15  # DESIGN: top two within 15 points are reported as close
ORDINALS = ("Top", "Second", "Third")
TRIM = " \t\r\n"  # the only characters treated as whitespace, identically in Swift
HEADER = "Sound classifier trained on public recordings, not field validated."
NOT_USABLE = "Classifier result: no usable output (malformed result), so the source is uncertain."
NAME_PATTERN = re.compile(r"[A-Za-z][A-Za-z' ()-]*")


def _ascii_lower(word):
    return "".join(c.lower() if c.isascii() else c for c in word)


def _name(text, allowed):
    """The display name if it is on the allow list and reads as a plain name, else None."""
    if text is None:
        return None
    collapsed = " ".join(w for w in re.split(r"[ \t\r\n]+", text) if w)
    if collapsed not in allowed or len(collapsed) > NAME_CHARS or len(collapsed.split(" ")) > NAME_WORDS:
        return None
    if not NAME_PATTERN.fullmatch(collapsed):
        return None
    if any(_ascii_lower(w) in KEYWORDS for w in re.split(r"[ ._'()-]+", collapsed) if w):
        return None
    return collapsed


def _reason(text):
    # "model_load_failed: <message>" keeps only the code; a message never reaches the model.
    token = (text or "").split(":", 1)[0].strip(TRIM)
    return token if token in KNOWN_REASONS else "not given"


def _pct(p):
    pct = int(math.floor(p * 100 + 0.5))
    return min(pct, 99) if p < 1 else pct


def _shown(result, allowed):
    """Listed (name, percent, probability) rows, or None when the ranking is not usable."""
    ranked = result["ranked"]
    if not ranked:
        return None
    if any(not math.isfinite(item["probability"]) for item in ranked):
        return None
    if math.fsum(item["probability"] for item in ranked) > 1 + 1e-6:
        return None  # calibrated probabilities cannot sum above 1; the input guard rejects such a listing too
    previous = 1.0
    rows = []
    for item in ranked:
        p = item["probability"]
        if not math.isfinite(p) or p < 0 or p > 1 or p > previous:
            return None
        name = _name(item["displayName"], allowed)
        if name is None:
            return None
        previous = p
        if _pct(p) >= 1 and len(rows) < 3:
            rows.append((name, _pct(p), p))
    if len({r[0] for r in rows}) != len(rows):
        return None  # the same class listed twice; the input guard rejects it too
    return rows or None


def format_observation(result, context):
    allowed = set(context.get("allowedNames") or [])
    flagged = bool(context.get("integrityFlagged"))
    shown = None if flagged or result.get("abstained") else _shown(result, allowed)
    if flagged:
        body = ["Classifier result: not usable, capture flagged for integrity problems, so the source is uncertain."]
    elif result.get("abstained"):
        body = [f"Classifier result: abstained, no class named, so the source is uncertain. "
                f"Reason: {_reason(result.get('reason'))}."]
    elif shown is None:
        body = [NOT_USABLE]
    else:
        body = ["Classifier result: named a class."]
        body += [f"{ordinal}: {name}, {pct} percent." for ordinal, (name, pct, _) in zip(ORDINALS, shown)]
        if len(shown) > 1 and shown[0][2] - shown[1][2] < CLOSE_MARGIN:
            body.append("Top two are close.")
    seconds = context.get("captureSeconds")
    duration = f"{seconds:.1f} s" if seconds is not None and math.isfinite(seconds) and 0 < seconds < 86400 \
        else "duration unknown"
    word = _ascii_lower((context.get("guidance") or "").strip(TRIM))
    guidance = {"go": "GO", "slow": "SLOW", "stop": "STOP, hold position"}.get(word, "unknown")
    head = (["SYNTHETIC rehearsal observation, not a real capture."] if context.get("synthetic") else []) + [HEADER]
    tail = [f"Capture: {duration}, integrity {'FLAGGED' if flagged else 'ok'}.", f"Localization guidance: {guidance}."]
    text = "\n".join(head + body + tail)
    if len(text) > MAX_CHARS:  # cannot happen with the name bounds; enforced anyway
        text = "\n".join(head + [NOT_USABLE] + tail)
    return text
