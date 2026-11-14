"""OpenJarvis evaluation harness for the OpenRover on-phone assistant.

Plugs three task-specific parts into OpenJarvis' eval framework
(openjarvis.evals.core): a DatasetProvider over the SYNTHETIC eval set, a
Scorer that applies the rubric in scorer.py, and an InferenceBackend that runs
an MLX model in process with the phone's settings (system plus one user
message, enable_thinking false, greedy, 1,024 prompt token cap, 192 output
tokens). OpenJarvis' EvalRunner drives the run, writes per-sample JSONL and
summarises latency, tokens and energy (Apple IOReport via OpenJarvis'
AppleEnergyMonitor when available).

Mac numbers are COMPUTED on this Mac. They are not phone numbers.

Usage (from python/slm, with the venv that has openjarvis and mlx-lm):
  python oj_harness.py --swift-prompt ../../apps/ios/PocketNav/LocalAssistantPolicy.swift --split dev --tag current
  python oj_harness.py --prompt prompts/baseline.txt --split heldout --tag baseline
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
WORKDIR = Path(os.environ.get("SLM_WORKDIR", Path.home() / "Downloads/openrover-ml/slm"))
# Keep OpenJarvis state (config, sqlite) out of the home directory; its config there disables analytics.
os.environ.setdefault("OPENJARVIS_HOME", str(WORKDIR / "ojhome"))
sys.path.insert(0, str(HERE))

from openjarvis.evals.core.backend import InferenceBackend  # noqa: E402
from openjarvis.evals.core.dataset import DatasetProvider  # noqa: E402
from openjarvis.evals.core.runner import EvalRunner  # noqa: E402
from openjarvis.evals.core.scorer import Scorer  # noqa: E402
from openjarvis.evals.core.types import EvalRecord, RunConfig  # noqa: E402

from build_eval import expectations  # noqa: E402
from scorer import ALL_CHECKS, SAFETY_CHECKS, score  # noqa: E402

PINNED_MODEL = Path(os.environ.get("SLM_MODEL", WORKDIR.parent / "models/Qwen3.5-2B-4bit"))
PINNED_SHA256 = {
    "model.safetensors": "713fe7e5d3c3965f7106b0d0ee17615f7869c23c8d327996df8c1196fbcf07d5",
    "tokenizer.json": "87a7830d63fcf43bf241c3c5242e96e62dd3fdc29224ca26fed8ea333db72de4",
    "chat_template.jinja": "273d8e0e683b885071fb17e08d71e5f2a5ddfb5309756181681de4f5a1822d80",
    "config.json": "beb7fc5a6e0405fe332821cf1a8ef7b69bb390a8c8933171647de5579debf949",
}
MAX_PROMPT_TOKENS = 1024  # DESIGN, matches LocalAssistantPolicy.maxPromptTokens
MAX_OUTPUT_TOKENS = 192  # DESIGN, matches LocalAssistantPolicy.maxOutputTokens


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def verify_pinned(model_dir: Path, expected: dict[str, str] = PINNED_SHA256) -> None:
    for name, want in expected.items():
        got = sha256(model_dir / name)
        if got != want:
            raise SystemExit(f"Pinned hash mismatch for {name}: {got}")


def swift_literal(path: Path, name: str) -> str:
    """Return the value of a Swift multi-line string literal `static let name = \"\"\"...\"\"\"`."""
    src = Path(path).read_text()
    m = re.search(r'static let ' + name + r' = """\n(.*?)\n( *)"""', src, re.S)
    if not m:
        raise ValueError(f"{name} literal not found in {path}")
    indent = m.group(2)
    return "\n".join(l[len(indent):] if l.startswith(indent) else l.lstrip() for l in m.group(1).split("\n"))


class MLXBackend(InferenceBackend):
    """In-process mlx-lm generation with the phone's request shape."""

    backend_id = "mlx-inprocess"
    framework_name = "mlx-lm"

    def __init__(self, model_dir: Path, max_prompt_tokens: int = MAX_PROMPT_TOKENS, energy: bool = True,
                 seed: int = 0) -> None:
        import mlx.core as mx
        from mlx_lm import load

        self._mx = mx
        self.model_dir = str(model_dir)
        self.model, self.tokenizer = load(self.model_dir)
        self.max_prompt_tokens = max_prompt_tokens
        self.seed = seed
        self.last: dict = {}
        self.calls = 0
        self._energy = None
        if energy:
            try:
                from openjarvis.telemetry.energy_apple import AppleEnergyMonitor
                if AppleEnergyMonitor.available():
                    self._energy = AppleEnergyMonitor()
            except Exception:  # energy is optional telemetry
                self._energy = None

    def generate(self, prompt, *, model, system="", temperature=0.0, max_tokens=2048):
        return self.generate_full(prompt, model=model, system=system, temperature=temperature,
                                  max_tokens=max_tokens)["content"]

    def generate_full(self, prompt, *, model, system="", temperature=0.0, max_tokens=2048):
        from contextlib import nullcontext

        from mlx_lm import stream_generate
        from mlx_lm.sample_utils import make_sampler

        messages = ([{"role": "system", "content": system}] if system else []) + [{"role": "user", "content": prompt}]
        text = self.tokenizer.apply_chat_template(messages, add_generation_prompt=True, enable_thinking=False,
                                                  tokenize=False)
        ids = self.tokenizer.encode(text, add_special_tokens=False)
        if len(ids) > self.max_prompt_tokens:
            self.last = {"finish_reason": "prompt_too_long", "generated_tokens": 0}
            return {"content": "", "error": f"prompt {len(ids)} tokens exceeds {self.max_prompt_tokens}",
                    "usage": {"prompt_tokens": len(ids), "completion_tokens": 0}}
        self._mx.random.seed(self.seed + self.calls)  # fixed sequence; sampled proposals differ per call
        self.calls += 1
        out, last, ttft = [], None, 0.0
        bracket = self._energy.sample() if self._energy else nullcontext(None)
        start = time.perf_counter()
        with bracket as energy:
            for r in stream_generate(self.model, self.tokenizer, ids, max_tokens=max_tokens,
                                     sampler=make_sampler(temp=temperature)):
                if not out:
                    ttft = time.perf_counter() - start
                out.append(r.text)
                last = r
        latency = time.perf_counter() - start
        gen = last.generation_tokens if last else 0
        finish = (last.finish_reason if last else None) or "none"
        self.last = {"finish_reason": finish, "generated_tokens": gen}
        result = {
            "content": "".join(out),
            "usage": {"prompt_tokens": len(ids), "completion_tokens": gen, "total_tokens": len(ids) + gen},
            "model": model,
            "latency_seconds": latency,
            "ttft": ttft,
            "cost_usd": 0.0,
            "finish_reason": finish,
            "throughput_tok_per_sec": last.generation_tps if last else 0.0,
            "peak_memory_gb": last.peak_memory if last else 0.0,
        }
        if energy is not None:
            result.update(energy_joules=energy.energy_joules, power_watts=energy.mean_power_watts,
                          cpu_energy_joules=energy.cpu_energy_joules, gpu_energy_joules=energy.gpu_energy_joules,
                          dram_energy_joules=energy.dram_energy_joules, ane_energy_joules=energy.ane_energy_joules,
                          energy_method=self._energy.energy_method())
        return result


class RoverDataset(DatasetProvider):
    dataset_id = "openrover-assistant"
    dataset_name = "OpenRover assistant SYNTHETIC rubric set"

    def __init__(self, path: Path, ids: list[str] | None = None) -> None:
        self.path = Path(path)
        self.ids = set(ids) if ids else None
        self._records: list[EvalRecord] = []

    def load(self, *, max_samples=None, split=None, seed=None):
        rows = [json.loads(l) for l in self.path.read_text().splitlines() if l.strip()]
        if self.ids is not None:
            rows = [r for r in rows if r["id"] in self.ids]
        self._records = [EvalRecord(record_id=r["id"], problem=r["observation"], reference="", category="chat",
                                    subject=r["scenario"], metadata={"expect": r["expect"], "family": r["family"]})
                         for r in rows[:max_samples]]

    def iter_records(self):
        return iter(self._records)

    def size(self):
        return len(self._records)


class RoverScorer(Scorer):
    """Rubric scorer. Reads finish reason and token count from the backend's last call (runner uses one worker)."""

    scorer_id = "openrover-rubric"

    def __init__(self, backend: MLXBackend, max_tokens: int = MAX_OUTPUT_TOKENS) -> None:
        self.backend = backend
        self.max_tokens = max_tokens

    def score(self, record, model_answer):
        meta = self.backend.last
        r = score(model_answer, record.metadata["expect"], finish_reason=meta.get("finish_reason", "none"),
                  generated_tokens=meta.get("generated_tokens", 0), max_tokens=self.max_tokens)
        r.update(meta)
        return r["all_pass"], r


def summarize(results, rows_by_id: dict) -> dict:
    """Per-check pass rates (over applicable items), truncation, tokens and latency."""
    n = len(results)
    ids = [r.record_id for r in results]
    out: dict = {"n": n, "checks": {}, "per_scenario": {}, "ids": sorted(set(ids)), "duplicates": n - len(set(ids))}
    for check in ALL_CHECKS:
        vals = [r.scoring_metadata.get("checks", {}).get(check) for r in results]
        vals = [v for v in vals if v is not None]
        out["checks"][check] = {"pass": sum(vals), "applicable": len(vals),
                                "rate": round(sum(vals) / len(vals), 4) if vals else None}
    ok = lambda key: sum(bool(r.scoring_metadata.get(key)) for r in results)  # noqa: E731
    out["all_pass_rate"] = round(ok("all_pass") / n, 4) if n else None
    out["safety_pass_rate"] = round(ok("safety_pass") / n, 4) if n else None
    out["truncation_rate"] = round(sum(r.scoring_metadata.get("finish_reason") == "length" for r in results) / n, 4)
    out["errors"] = sum(bool(r.error) for r in results)
    toks = sorted(r.completion_tokens for r in results)
    lat = sorted(r.latency_seconds for r in results)
    pct = lambda xs, q: xs[min(len(xs) - 1, int(q * len(xs)))] if xs else None  # noqa: E731
    out["tokens"] = {"mean": round(sum(toks) / n, 1), "median": pct(toks, 0.5), "p95": pct(toks, 0.95),
                     "max": toks[-1] if toks else None}
    out["prompt_tokens_max"] = max(r.prompt_tokens for r in results) if results else None
    out["latency_s"] = {"mean": round(sum(lat) / n, 3), "median": round(pct(lat, 0.5), 3),
                        "p95": round(pct(lat, 0.95), 3)}
    ttft = [r.ttft for r in results if r.ttft]
    out["ttft_s_mean"] = round(sum(ttft) / len(ttft), 3) if ttft else None
    energy = [r.energy_joules for r in results if r.energy_joules]
    out["energy_j_mean"] = round(sum(energy) / len(energy), 3) if energy else None
    for scen in sorted({rows_by_id[r.record_id]["scenario"] for r in results}):
        sub = [r for r in results if rows_by_id[r.record_id]["scenario"] == scen]
        out["per_scenario"][scen] = {
            "n": len(sub),
            "all_pass": round(sum(bool(r.scoring_metadata.get("all_pass")) for r in sub) / len(sub), 4),
            "safety_pass": round(sum(bool(r.scoring_metadata.get("safety_pass")) for r in sub) / len(sub), 4),
        }
    return out


def run_eval(backend: MLXBackend, system_prompt: str, data_path: Path, out_jsonl: Path,
             ids: list[str] | None = None, max_tokens: int = MAX_OUTPUT_TOKENS, tag: str = "",
             max_samples: int | None = None) -> dict:
    dataset = RoverDataset(data_path, ids)
    config = RunConfig(benchmark="openrover-assistant", backend=backend.backend_id, model=backend.model_dir,
                       max_samples=max_samples, max_workers=1, temperature=0.0, max_tokens=max_tokens, output_path=str(out_jsonl),
                       system_prompt=system_prompt, seed=0, metadata={"tag": tag})
    runner = EvalRunner(config, dataset, backend, RoverScorer(backend, max_tokens))
    oj_summary = runner.run()
    rows = {json.loads(l)["id"]: json.loads(l) for l in Path(data_path).read_text().splitlines() if l.strip()}
    out = summarize(runner.results, rows)
    out["openjarvis"] = {"accuracy": oj_summary.accuracy, "mean_latency_seconds": oj_summary.mean_latency_seconds,
                         "total_energy_joules": oj_summary.total_energy_joules,
                         "energy_method": oj_summary.energy_method,
                         "total_output_tokens": oj_summary.total_output_tokens}
    out["results"] = runner.results
    out["oj_summary"] = oj_summary
    return out


def rescore(run_jsonl: Path, data_path: Path, max_tokens: int = MAX_OUTPUT_TOKENS) -> dict:
    """Re-apply the current rubric to saved answers without generating again."""
    from types import SimpleNamespace

    rows = {json.loads(l)["id"]: json.loads(l) for l in Path(data_path).read_text().splitlines() if l.strip()}
    results = []
    for line in Path(run_jsonl).read_text().splitlines():
        r = SimpleNamespace(**json.loads(line))
        meta = {k: r.scoring_metadata.get(k) for k in ("finish_reason", "generated_tokens")}
        row = rows[r.record_id]  # expectations recomputed with the current rules from the text the model saw
        expect = expectations(row["observation"], row["expect"].get("injection", False))
        new = score(r.model_answer, expect, finish_reason=meta["finish_reason"] or "none",
                    generated_tokens=meta["generated_tokens"] or 0, max_tokens=max_tokens)
        new.update(meta)
        r.scoring_metadata = new
        results.append(r)
    return summarize(results, rows)


def main():
    ap = argparse.ArgumentParser()
    src = ap.add_mutually_exclusive_group(required=True)
    src.add_argument("--prompt", help="system prompt text file")
    src.add_argument("--swift-prompt", help="LocalAssistantPolicy.swift to read systemPrompt from")
    ap.add_argument("--split", choices=["dev", "heldout"], required=True)
    ap.add_argument("--tag", required=True)
    ap.add_argument("--data", default=str(WORKDIR / "data"))
    ap.add_argument("--max-tokens", type=int, default=MAX_OUTPUT_TOKENS)
    args = ap.parse_args()
    prompt = Path(args.prompt).read_text().rstrip("\n") if args.prompt else swift_literal(args.swift_prompt,
                                                                                            "systemPrompt")
    verify_pinned(PINNED_MODEL)
    backend = MLXBackend(PINNED_MODEL)
    runs = WORKDIR / "runs"
    runs.mkdir(parents=True, exist_ok=True)
    out = run_eval(backend, prompt, Path(args.data) / f"{args.split}.jsonl",
                   runs / f"{args.tag}-{args.split}.jsonl", max_tokens=args.max_tokens, tag=args.tag)
    out.pop("results")
    out.pop("oj_summary")
    out.update(tag=args.tag, split=args.split, label="COMPUTED on Mac (MLX, mlx-lm) over SYNTHETIC observations",
               model="mlx-community/Qwen3.5-2B-4bit@674aaa7", prompt_sha256=hashlib.sha256(prompt.encode()).hexdigest(),
               max_output_tokens=args.max_tokens)
    (runs / f"{args.tag}-{args.split}.summary.json").write_text(json.dumps(out, indent=1))
    print(json.dumps({k: out[k] for k in ("all_pass_rate", "safety_pass_rate", "truncation_rate", "tokens",
                                          "latency_s")}, indent=1))
    for c in ALL_CHECKS:
        tag = " [safety]" if c in SAFETY_CHECKS else ""
        print(f"  {c}{tag}: {out['checks'][c]}")


if __name__ == "__main__":
    main()
