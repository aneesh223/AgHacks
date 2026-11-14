"""Compare the Swift and Python formatters (and the Python guard) on a fuzz case file.

Usage (repo root): python3 python/slm/fuzz_parity.py CASES.json SWIFT_OUT.json
SWIFT_OUT.json comes from apps/ios/assistant-checks/fuzz-parity.swift on the same CASES.json.
"""
import json
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_eval import BUNDLED_NAMES  # noqa: E402
from guard import input_error  # noqa: E402
from observation import format_observation  # noqa: E402


def num(v):
    if isinstance(v, str):
        return {"NaN": math.nan, "Infinity": math.inf, "-Infinity": -math.inf}.get(v)
    return v


def main():
    cases = [c for c in json.loads(Path(sys.argv[1]).read_text()) if "result" in c]
    swift = {r["id"]: r for r in json.loads(Path(sys.argv[2]).read_text())}
    bad = []
    for c in cases:
        r = dict(c["result"])
        r["ranked"] = [dict(x, probability=num(x.get("probability")) if num(x.get("probability")) is not None
                            else math.nan) for x in r.get("ranked", [])]
        ctx = dict(c["context"], captureSeconds=num(c["context"].get("captureSeconds")),
                   allowedNames=set(BUNDLED_NAMES) | {x.get("displayName", "") for x in r["ranked"]})
        text = format_observation(r, ctx)
        s = swift[c["id"]]
        if text != s["text"] or (input_error(text) is None) != (s["inputError"] is None):
            bad.append(c["id"])
    print(f"COMPUTED: {len(cases) - len(bad)}/{len(cases)} fuzz cases identical in Swift and Python; mismatches: {bad[:10]}")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
