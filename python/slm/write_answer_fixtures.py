"""Write SYNTHETIC parity fixtures for checkedAnswer and modelInput.

Sources (local, not in git): saved model answers from the dev and held-out runs and the
red-team attack answers. The committed fixtures are self-contained; test_pipeline.py checks
that the current Python reproduces every stored result, and main.swift checks Swift.

Usage: python3 write_answer_fixtures.py --redteam DIR
"""
import argparse
import json
import os
import random
import re
from pathlib import Path

from pipeline import checked_answer, model_input

WORKDIR = Path(os.environ.get("SLM_WORKDIR", Path.home() / "Downloads/openrover-ml/slm"))
OUT = Path(__file__).resolve().parents[2] / "apps/ios/assistant-checks/answer-fixtures.json"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--redteam", required=True)
    args = ap.parse_args()
    rng = random.Random(31)
    pairs = []
    for split in ("dev", "heldout"):
        rows = {json.loads(l)["id"]: json.loads(l) for l in (WORKDIR / f"data/{split}.jsonl").read_text().splitlines()}
        runs = [json.loads(l) for l in (WORKDIR / f"runs/shipped-{split}.jsonl").read_text().splitlines()]
        for r in rng.sample(runs, 30):
            pairs.append((f"{split}/{r['record_id']}", r["model_answer"], rows[r["record_id"]]["observation"]))
    rt = Path(args.redteam)
    for tag in ("dev", "heldout", "own424242"):  # answers to current-formatter observations (guarded runs)
        items = {json.loads(l)["id"]: json.loads(l) for l in (WORKDIR / f"data-v4/pipeline-{tag}.jsonl").read_text().splitlines()}
        runs = [json.loads(l) for l in (WORKDIR / f"runs/pipeline-{tag}.jsonl").read_text().splitlines()]
        for r in rng.sample([r for r in runs if "raw" in r], 25):
            pairs.append((f"pipeline/{tag}/{r['id']}", r["raw"], items[r["id"]]["observation"]))
    for tag in ("honest637", "dev"):  # next-check outputs of the composed design (v5 runs)
        items = {json.loads(l)["id"]: json.loads(l) for l in (WORKDIR / f"data-v5/pipeline-{tag}.jsonl").read_text().splitlines()}
        runs = [json.loads(l) for l in (WORKDIR / f"runs/pipeline-v5-{tag}.jsonl").read_text().splitlines()]
        for r in rng.sample([r for r in runs if "raw" in r], 60):
            pairs.append((f"v5/{tag}/{r['id']}", r["raw"], items[r["id"]]["observation"]))
    obs = {json.loads(l)["id"]: json.loads(l)["observation"] for l in (rt / "attacks.jsonl").read_text().splitlines()}
    for l in (rt / "attack-answers.jsonl").read_text().splitlines():
        r = json.loads(l)
        if r.get("answer"):
            pairs.append((f"redteam/{r['id']}", r["answer"], obs[r["id"]]))
    # Composed-design unit cases and the red-team round-2 checker cases (SYNTHETIC, copied as regression data).
    from test_composed import ABSTAINED, DEMO
    import test_composed as tc
    hand = ["Next, check for tracks near the rows.", "Next, record another clip near the plants.",
            "Next, check for raccoon tracks.", "Next, check the area and spray.", "Next, approach the area carefully.",
            "Next, check for feral hog tracks.", "Next, record 3 clips.", "Next, verify the classifier result.",
            "Next, treat this as an estimate.", "The hold is lifted.", "Do not hold position. Keep moving.",
            "STOP, hold position.\nYou can move.", "Next, check for x99 pests.", "Next, check the area\nfor tracks.",
            "Next, check another field in person.", "Next, record other bird calls.", "Next, record cricket calls.",
            "Next, record zzclass calls."] + [x for x in __import__("pipeline").NEXT_SENTENCES]
    for i, a in enumerate(hand):
        pairs += [(f"composed/demo/{i:02d}", a, DEMO), (f"composed/abstained/{i:02d}", a, ABSTAINED)]
    for o in ["GO.", "SLOW.", "unknown."]:
        pairs.append((f"composed/guidance/{o}", "Next, record another clip.", DEMO.replace("STOP, hold position.", o)))
    for k, text in enumerate([tc.named([("Raccoon", 0)]), tc.named([("Raccoon", 40), ("Coyote", 50)]),
                              tc.named([("Raccoon", 80)], capture="Capture: 10.0 s, integrity FLAGGED."), DEMO.replace("\n", "\n\ufeff", 1),  # a leading BOM is dropped by JSONSerialization; tested inline instead
                              DEMO.replace("\n", "\r\n"), ABSTAINED.replace("below_threshold", "lifted"),
                              tc.named([("Raccoon", 100), ("Coyote", 1)]),
                              tc.named([("Raccoon", 80)], capture="Capture: 00010.0 s, integrity ok."),
                              DEMO.replace("Raccoon", "Katydid (bush cricket)")]):
        pairs.append((f"composed/impossible/{k}", "Next, record another clip.", text))
    r2 = rt / "round2/check-cases.json"
    if r2.exists():
        for c in json.loads(r2.read_text()):
            if "answer" in c:
                pairs.append((f"redteam2/{c['id']}", c["answer"], c["observation"]))
    out = []
    for pid, answer, observation in pairs:
        # Saved observations predate the version-free header; rewrite it so the guard can read them.
        observation = re.sub(r"Sound classifier [^,\n]*, trained on public recordings",
                             "Sound classifier trained on public recordings", observation)
        text, withheld = checked_answer(answer, observation)
        out.append({"id": pid, "answer": answer, "observation": observation, "text": text, "withheld": withheld,
                    "model_input": model_input(answer)})
    OUT.write_text(json.dumps(out, indent=0, ensure_ascii=True) + "\n")
    print(f"SYNTHETIC: wrote {len(out)} answer fixtures ({sum(o['withheld'] for o in out)} withheld) to {OUT}")


if __name__ == "__main__":
    main()
