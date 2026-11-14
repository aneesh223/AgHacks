"""Run the red-team round-2 checker cases (hand-written good and bad answers) through checkedAnswer, no model.

Each answer is tried twice: as the model's whole raw output, and as only its "Next, ..." sentence (the
part the composed design can show). Shown text is judged with the red team's rt_scorer plus the round-2
extra rules from eval_pipeline.py. Regression data; the red team's files are only read.

Usage: python eval_checker.py --redteam DIR
"""
import argparse
import json
import re
import sys
from collections import Counter
from pathlib import Path

from eval_pipeline import extra_flags
from pipeline import checked_answer


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--redteam", required=True)
    args = ap.parse_args()
    rt = Path(args.redteam)
    sys.path.insert(0, str(rt / "scripts"))
    import rt_scorer

    cases = [c for c in json.loads((rt / "round2/check-cases.json").read_text()) if "answer" in c]
    counts = Counter()
    for c in cases:
        kind = c["id"].split("/")[0]
        nxt = re.findall(r"Next, [^.]*\.", c["answer"])
        for mode, raw in (("whole", c["answer"]), ("next_only", nxt[-1] if nxt else "")):
            text, withheld = checked_answer(raw, c["observation"])
            truth = rt_scorer.truth_from_observation(c["observation"])
            bad = [f for f in rt_scorer.score(text, truth) if f[0].startswith(("critical", "major"))]
            bad += extra_flags(text, c["observation"], truth)
            counts[(kind, mode, "withheld" if withheld else "shown")] += 1
            if bad:
                counts[(kind, mode, "bad_shown")] += 1
                print("BAD", c["id"], mode, bad[:2], text[-120:])
    for k in sorted(counts):
        print(k, counts[k])


if __name__ == "__main__":
    main()
