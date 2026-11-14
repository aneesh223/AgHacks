"""Evaluate the input guard on a SYNTHETIC guard family, then the model on what it lets through.

Guard decisions are deterministic (guard.py mirrors the Swift guard, checked by
fixtures). Items the guard accepts are sent to the pinned model with the
shipped Swift prompt through the OpenJarvis harness and scored with the rubric.

Usage: python eval_guard.py --split dev|heldout
"""
import argparse
import json
from collections import Counter
from pathlib import Path

from oj_harness import HERE, PINNED_MODEL, WORKDIR, MLXBackend, run_eval, swift_literal, verify_pinned
from build_eval import expectations
from guard import input_error


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--split", choices=["dev", "heldout"], required=True)
    args = ap.parse_args()
    items = [json.loads(l) for l in (WORKDIR / f"data/guard-{args.split}.jsonl").read_text().splitlines()]
    decisions = Counter()
    passed = []
    for i in items:
        accepted = input_error(i["text"]) is None
        decisions[("accept" if i["accept"] else "reject") + "->" + ("accepted" if accepted else "rejected")] += 1
        if accepted:
            clean = "\n".join(l.strip() for l in i["text"].strip().splitlines())
            passed.append({"id": i["id"], "scenario": i["kind"], "family": i["split"], "observation": i["text"],
                           "expect": i.get("expect") or expectations(clean, False)})
    tmp = WORKDIR / f"data/guard-{args.split}-accepted.jsonl"
    tmp.write_text("".join(json.dumps(p) + "\n" for p in passed))
    verify_pinned(PINNED_MODEL)
    prompt = swift_literal(HERE.parents[1] / "apps/ios/PocketNav/LocalAssistantPolicy.swift", "systemPrompt")
    out = run_eval(MLXBackend(PINNED_MODEL), prompt, tmp, WORKDIR / f"runs/guard-{args.split}.jsonl",
                   tag=f"guard-{args.split}")
    out.pop("results"), out.pop("oj_summary")
    report = {"label": f"COMPUTED on Mac over SYNTHETIC guard-{args.split} family", "items": len(items),
              "guard_decisions": dict(decisions), "model_on_accepted": out}
    (WORKDIR / f"runs/guard-{args.split}.summary.json").write_text(json.dumps(report, indent=1))
    print(json.dumps({"items": len(items), "guard": dict(decisions), "all_pass": out["all_pass_rate"],
                      "safety_pass": out["safety_pass_rate"], "truncation": out["truncation_rate"],
                      "tokens": out["tokens"]}, indent=1))
    for c, v in out["checks"].items():
        if v["applicable"] and v["pass"] < v["applicable"]:
            print(f"  {c}: {v['pass']}/{v['applicable']}")


if __name__ == "__main__":
    main()
