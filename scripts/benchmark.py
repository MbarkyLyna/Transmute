"""Compare models and prompt variants on the bundled samples. Every verdict comes from running both programs.

Examples:
  python scripts/benchmark.py --mock --samples invoice --variants full
  python scripts/benchmark.py --models qwen/qwen3-coder:free,meta-llama/llama-3.3-70b-instruct:free \
      --variants full,no_runtime --runs 3 --temperature 0.4 --sleep 5 --export-sft results/sft.jsonl

--variants no_runtime is the ablation: the same task without the cobol_rt library in the prompt, which measures
how much of the result comes from the model and how much from the runtime library.
--export-sft writes verified (prompt, translation) pairs as chat JSONL: rejection-sampling data for fine-tuning.
"""
import argparse
import csv
import json
import sys
import time
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from backend.app.adapters.cobol_python import ADAPTERS  # noqa: E402
from backend.app.agent.loop import migrate  # noqa: E402
from backend.app.config import settings  # noqa: E402
from backend.app.llm import MockClient, get_client  # noqa: E402
from backend.app.samples import list_samples, load_sample  # noqa: E402


def run_one(adapter, sample, client, max_attempts, mode=None):
    last = {}
    for ev in migrate(adapter, sample["source"], sample["tests"], sample["golden"], client, max_attempts, sample["copybooks"], mode):
        if ev["type"] == "attempt_result" and "first" not in last:
            last["first"] = ev["pass_rate"]
        if ev["type"] == "done":
            last["report"], last["code"] = ev["report"], ev["code"]
        if ev["type"] == "error":
            last["error"] = ev["message"]
    return last


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--models", default=settings.llm_model)
    ap.add_argument("--samples", default=",".join(s["id"] for s in list_samples()))
    ap.add_argument("--variants", default="full")
    ap.add_argument("--mode", default=settings.translation_mode, choices=["whole", "modular"])
    ap.add_argument("--runs", type=int, default=1)
    ap.add_argument("--temperature", type=float, default=0.0)
    ap.add_argument("--max-attempts", type=int, default=settings.max_attempts)
    ap.add_argument("--sleep", type=float, default=0.0, help="seconds between LLM runs (free-tier rate limits)")
    ap.add_argument("--base-url")
    ap.add_argument("--api-key")
    ap.add_argument("--mock", action="store_true")
    ap.add_argument("--out", default=str(ROOT / "results"))
    ap.add_argument("--export-sft")
    a = ap.parse_args(argv)

    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    adapter = ADAPTERS["cobol->python"]
    rows, sft = [], []
    for model in ([""] if a.mock else a.models.split(",")):
        for variant in a.variants.split(","):
            adapter.variant = variant
            for sid in a.samples.split(","):
                sample = load_sample(sid)
                for run in range(a.runs):
                    client = MockClient() if a.mock else get_client(model, a.temperature, a.base_url, a.api_key)
                    t0 = time.time()
                    r = run_one(adapter, sample, client, a.max_attempts, a.mode)
                    rep = r.get("report", {})
                    rows.append({"model": client.model, "variant": variant, "mode": a.mode, "sample": sid, "run": run,
                                 "first_attempt_pass_rate": r.get("first", 0), "converged": int(rep.get("converged", False)),
                                 "iterations": rep.get("iterations", 0), "tokens": rep.get("prompt_tokens", 0) + rep.get("completion_tokens", 0),
                                 "wall_s": round(time.time() - t0, 1), "error": r.get("error", "")})
                    print(rows[-1], flush=True)
                    if rep.get("converged") and a.export_sft:
                        msgs = adapter.initial_messages(sample["source"], adapter.analyze(sample["source"], sample["copybooks"]), sample["copybooks"])
                        sft.append({"messages": msgs + [{"role": "assistant", "content": f"```python\n{r['code']}```"}],
                                    "meta": {"sample": sid, "model": client.model, "variant": variant}})
                    time.sleep(a.sleep)
    adapter.variant = None

    with open(out / "benchmark.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    agg = defaultdict(list)
    for r in rows:
        agg[(r["model"], r["variant"], r["mode"])].append(r)
    md = ["| model | prompt variant | mode | valid runs | errors | converged | mean first-attempt pass rate | mean iterations | tokens |",
          "|---|---|---|---|---|---|---|---|---|"]
    for (m, v, md_), rs in agg.items():
        ok = [r for r in rs if not r["error"]]  # provider/network errors say nothing about the model: excluded from rates
        n = max(1, len(ok))
        md.append(f"| {m} | {v} | {md_} | {len(ok)} | {len(rs) - len(ok)} | {sum(r['converged'] for r in ok)}/{len(ok)} "
                  f"| {sum(r['first_attempt_pass_rate'] for r in ok) / n:.2f} | {sum(r['iterations'] for r in ok) / n:.1f} "
                  f"| {sum(r['tokens'] for r in rs)} |")
    (out / "benchmark.md").write_text("\n".join(md) + "\n")
    print("\n".join(md))
    if a.export_sft:
        Path(a.export_sft).parent.mkdir(parents=True, exist_ok=True)
        Path(a.export_sft).write_text("".join(json.dumps(x) + "\n" for x in sft))
        print(f"wrote {len(sft)} verified pairs to {a.export_sft}")
    return rows


if __name__ == "__main__":
    main()
