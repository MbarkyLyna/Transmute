#!/usr/bin/env bash
# One command that produces the LLM evidence. Needs: gnucobol, a running free model (see .env.example), `pip install -r requirements.txt`.
# Output: results/evidence.md (no LLM), results/benchmark.{csv,md} (LLM), results/sft.jsonl (verified pairs).
# Every number is produced by running both programs; nothing is typed in by hand.
set -euo pipefail
cd "$(dirname "$0")/.."
MODEL="${1:-${LLM_MODEL:-qwen2.5-coder:7b}}"
RUNS="${RUNS:-3}"
python scripts/check_llm.py --model "$MODEL"
python scripts/evidence.py > /dev/null
# repair sees ONLY the hand-written tests; the final code is then scored on generated held-out tests (overfitting check)
python scripts/benchmark.py --models "$MODEL" --variants full,no_runtime --mode whole   --runs "$RUNS" --temperature 0.4 --holdout --out results/whole   --export-sft results/sft.jsonl
python scripts/benchmark.py --models "$MODEL" --variants full            --mode modular --runs "$RUNS" --temperature 0.4 --holdout --out results/modular
echo "Done. Read results/evidence.md, results/whole/benchmark.md, results/modular/benchmark.md"
