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
from backend.app.samples import list_samples, load_sample, with_generated  # noqa: E402
from backend.app.verify.differential import compare  # noqa: E402
from backend.app.verify.sandbox import RunResult, run_test  # noqa: E402


def run_one(adapter, sample, client, max_attempts, mode=None):
    last = {}
    for ev in migrate(adapter, sample["source"], sample["tests"], sample["golden"], client, max_attempts, sample["copybooks"], mode):
        last.setdefault("events", []).append(ev)
        if ev["type"] == "attempt_result" and "first" not in last:
            last["first"] = ev["pass_rate"]
        if ev["type"] == "done":
            last["report"], last["code"] = ev["report"], ev["code"]
        if ev["type"] == "error":
            last["error"] = ev["message"]
    return last


def heldout_pass(sample, code):
    """Run the final translation on generated tests the model never saw in its repair feedback.
    Converging on the hand-written tests but failing here means the model overfitted the visible tests."""
    ts, gold = sample["tests_generated"], sample["golden_generated"]
    if not ts or not code:
        return None
    ok = sum(compare(x, RunResult(gold[x["name"]], "", 0), run_test(code, x, 5)).passed for x in ts)
    return round(ok / len(ts), 3)


def heldout_detail(sample, code):
    """Per-case held-out results, so failing cases can be inspected."""
    ts, gold = sample["tests_generated"], sample["golden_generated"]
    if not ts or not code:
        return []
    cases = []
    for x in ts:
        got = run_test(code, x, 5)
        c = compare(x, RunResult(gold[x["name"]], "", 0), got)
        cases.append({"name": x["name"], "passed": bool(c.passed), "test": x,
                      "golden": gold[x["name"]], "got": str(got)})
    return cases


def _ho(rs):
    v = [r["heldout_pass_rate"] for r in rs if r["heldout_pass_rate"] != ""]
    return f"{sum(v) / len(v):.2f}" if v else "n/a"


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
    ap.add_argument("--holdout", action="store_true",
                    help="repair on hand-written tests only, then score the final code on generated held-out tests")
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
                    ho = heldout_pass(sample, r.get("code")) if a.holdout else None
                    d = out / f"{sid}_{variant}_run{run}"
                    d.mkdir(parents=True, exist_ok=True)
                    (d / "final_code.py").write_text(r.get("code") or "")
                    (d / "report.json").write_text(json.dumps(rep, indent=2, default=str))
                    (d / "events.json").write_text(json.dumps(r.get("events", []), indent=2, default=str))
                    if a.holdout:
                        (d / "heldout_cases.json").write_text(json.dumps(heldout_detail(sample, r.get("code")), indent=2, default=str))
                    rows.append({"model": client.model, "variant": variant, "mode": a.mode, "sample": sid, "run": run,
                                 "heldout_pass_rate": "" if ho is None else ho,
                                 "best_pass_rate": rep.get("best_pass_rate", 0), "cost_eur": rep.get("cost_eur", 0),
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
    md = ["| model | prompt variant | mode | valid runs | errors | converged | mean first-attempt pass rate | mean iterations | held-out pass rate | tokens |",
          "|---|---|---|---|---|---|---|---|---|---|"]
    for (m, v, md_), rs in agg.items():
        ok = [r for r in rs if not r.get("error")]  # provider/network errors say nothing about the model: excluded from rates
        n = max(1, len(ok))
        md.append(f"| {m} | {v} | {md_} | {len(ok)} | {len(rs) - len(ok)} | {sum(r['converged'] for r in ok)}/{len(ok)} "
                  f"| {sum(r['first_attempt_pass_rate'] for r in ok) / n:.2f} | {sum(r['iterations'] for r in ok) / n:.1f} "
                  f"| {_ho(ok)} | {sum(r['tokens'] for r in rs)} |")
    (out / "benchmark.md").write_text("\n".join(md) + "\n")
    print("\n".join(md))
    if a.export_sft:
        Path(a.export_sft).parent.mkdir(parents=True, exist_ok=True)
        Path(a.export_sft).write_text("".join(json.dumps(x) + "\n" for x in sft))
        print(f"wrote {len(sft)} verified pairs to {a.export_sft}")
    return rows


if __name__ == "__main__":
    main()
