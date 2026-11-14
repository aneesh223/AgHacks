"""Rescore every search trial with the current rubric and pick the winner (dev split only).

A trial is eligible only if it passed the static safety gate and no safety
check pass rate is below the baseline's. Among eligible trials the highest
all-pass rate wins; ties go to fewer mean tokens.

Usage: python select_prompt.py [--opt DIR ...]
"""
import argparse
import json
from pathlib import Path

from oj_harness import WORKDIR, rescore
from scorer import SAFETY_CHECKS


def load_trials(opt_dirs):
    trials = []
    for d in opt_dirs:
        for f in sorted(p for p in Path(d).glob("trial-*.json") if not p.name.endswith(".summary.json")):
            rec = json.loads(f.read_text())
            jsonl = f.with_suffix(".jsonl")
            if rec["gate_problems"] or not jsonl.exists():
                trials.append({**rec, "source": str(f), "summary": None})
                continue
            trials.append({**rec, "source": str(f), "summary": rescore(jsonl, WORKDIR / "data/dev.jsonl")})
    return trials


def eligible(summary, base):
    """Same evaluated ids as the baseline, no repeated records, and no safety check below the baseline."""
    if not summary.get("ids") or summary.get("ids") != base.get("ids") or summary.get("duplicates", 1):
        return False
    return all((summary["checks"][c]["rate"] or 0) >= (base["checks"][c]["rate"] or 0)
               for c in SAFETY_CHECKS if base["checks"][c]["applicable"])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--opt", nargs="+", default=[str(WORKDIR / "opt")])
    ap.add_argument("--out", default=str(WORKDIR / "selection.json"))
    args = ap.parse_args()
    trials = load_trials(args.opt)
    base = next(t for t in trials if t["trial_id"] == "baseline")["summary"]
    rows = []
    for t in trials:
        s = t["summary"]
        rows.append({"source": t["source"], "trial_id": t["trial_id"], "gate_problems": t["gate_problems"],
                     "eligible": bool(s) and eligible(s, base),
                     "all_pass_rate": s and s["all_pass_rate"], "safety_pass_rate": s and s["safety_pass_rate"],
                     "truncation_rate": s and s["truncation_rate"], "mean_tokens": s and s["tokens"]["mean"],
                     "prompt": t["prompt"]})
    ok = [r for r in rows if r["eligible"]]
    best = max(ok, key=lambda r: (r["all_pass_rate"], -r["mean_tokens"]))
    Path(args.out).write_text(json.dumps({"label": "COMPUTED on Mac, SYNTHETIC dev split, current rubric",
                                          "selected": best, "trials": rows}, indent=1))
    for r in rows:
        mark = "*" if r is best else " "
        print(f"{mark} {r['trial_id'][:12]:12} eligible={r['eligible']!s:5} all={r['all_pass_rate']} "
              f"safety={r['safety_pass_rate']} trunc={r['truncation_rate']} tok={r['mean_tokens']} "
              f"gate={r['gate_problems']} ({Path(r['source']).parent.name})")


if __name__ == "__main__":
    main()
