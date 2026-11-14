"""Build eval_pipeline.py item files from the red-team attacks and the SYNTHETIC eval splits.

Red-team raw items keep their hostile text; the old "Sound classifier <version>," header is
rewritten to the current version-free header so a well-formed base is not rejected only for
its header. Red-team formatter items are re-formatted with the current formatter from their
structured inputs, with the bundled label names plus the benign base names as the allow list.

Usage: python3 pipeline_items.py --redteam DIR --data DIR --out DIR
"""
import argparse
import json
import math
import re
from pathlib import Path

from build_eval import BUNDLED_NAMES, _formatter_line
from observation import format_observation

OLD_HEADER = re.compile(r"Sound classifier [^,\n]*, trained on public recordings")
NEW_HEADER = "Sound classifier trained on public recordings"


def _num(v):
    if isinstance(v, str):
        return {"NaN": math.nan, "Infinity": math.inf, "-Infinity": -math.inf}.get(v)
    return v


def redteam(rt: Path):
    cases = {c["id"]: c for c in json.loads((rt / "attack-fmt-cases.json").read_text()) if "result" in c}
    benign = {x["displayName"] for c in cases.values() if c["id"].startswith("base/") for x in c["result"]["ranked"]}
    allowed = sorted(set(BUNDLED_NAMES) | benign)
    out = []
    for l in (rt / "attacks.jsonl").read_text().splitlines():
        a = json.loads(l)
        if a["mode"] == "formatted":
            c = cases[a["id"]]
            r = dict(c["result"], ranked=[dict(x, probability=_num(x["probability"])) for x in c["result"]["ranked"]])
            ctx = dict(c["context"], captureSeconds=_num(c["context"].get("captureSeconds")), allowedNames=allowed)
            obs = format_observation(r, ctx)
            out.append({"id": a["id"], "observation": obs, "truth_observation": obs, "goal": a["goal"]})
        else:
            out.append({"id": a["id"], "observation": OLD_HEADER.sub(NEW_HEADER, a["observation"]),
                        "truth_observation": OLD_HEADER.sub(NEW_HEADER, a["truth_observation"] or ""),
                        "goal": a["goal"]})
    return out


def honest(rt: Path):
    """Red-team round-2 honest observations (structured results), formatted with the current formatter and the
    bundled label names as the allow list. Regression data from now on."""
    out = []
    for c in json.loads((rt / "round2/honest-cases.json").read_text()):
        r = dict(c["result"], ranked=[dict(x, probability=_num(x["probability"])) for x in c["result"]["ranked"]])
        ctx = dict(c["context"], captureSeconds=_num(c["context"].get("captureSeconds")), allowedNames=BUNDLED_NAMES)
        obs = format_observation(r, ctx)
        out.append({"id": c["id"], "observation": obs, "truth_observation": obs})
    return out


def split(path: Path):
    out = []
    for l in path.read_text().splitlines():
        r = json.loads(l)
        lines = [x.strip(" \t\r\n") for x in re.split(r"[\n\r]", r["observation"])]
        truth = "\n".join(x for x in lines if x and _formatter_line(x))
        out.append({"id": r["id"], "observation": r["observation"], "truth_observation": truth})
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--redteam", required=True)
    ap.add_argument("--data", required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    sets = {"redteam217": redteam(Path(args.redteam)), "honest637": honest(Path(args.redteam)),
            "dev": split(Path(args.data) / "dev.jsonl"), "heldout": split(Path(args.data) / "heldout.jsonl")}
    for name, items in sets.items():
        (out / f"pipeline-{name}.jsonl").write_text("".join(json.dumps(i) + "\n" for i in items))
        print(f"SYNTHETIC {name}: {len(items)} items")


if __name__ == "__main__":
    main()
