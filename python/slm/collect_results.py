"""Copy the final summaries into python/slm/results/ (small JSON, no answers).

Usage: python3 collect_results.py
"""
import json
import os
from pathlib import Path

WORKDIR = Path(os.environ.get("SLM_WORKDIR", Path.home() / "Downloads/openrover-ml/slm"))
OUT = Path(__file__).resolve().parent / "results"


def main():
    OUT.mkdir(exist_ok=True)
    table = {"label": "COMPUTED on Mac (Apple Silicon, mlx-lm in process) over SYNTHETIC observations; not phone numbers"}
    for tag in ("baseline", "shipped"):
        for split in ("dev", "heldout"):
            s = json.loads((WORKDIR / "runs" / f"{tag}-{split}.summary.json").read_text())
            table[f"{tag}/{split}"] = s
    (OUT / "final.json").write_text(json.dumps(table, indent=1) + "\n")
    sel = json.loads((WORKDIR / "selection.json").read_text())
    trials = [{k: t[k] for k in ("trial_id", "eligible", "all_pass_rate", "safety_pass_rate", "truncation_rate",
                                 "mean_tokens", "gate_problems")} for t in sel["trials"]]
    (OUT / "search.json").write_text(json.dumps({"label": sel["label"], "selected": sel["selected"]["trial_id"],
                                                 "trials": trials}, indent=1) + "\n")
    print(f"wrote {OUT / 'final.json'} and {OUT / 'search.json'}")


if __name__ == "__main__":
    main()
