"""Preflight for a real LLM: one tiny call with your .env settings, with readable errors.

  python scripts/check_llm.py              # sends one short prompt using LLM_BASE_URL / LLM_API_KEY / LLM_MODEL
  python scripts/check_llm.py --list-free  # lists free models from the provider's /models endpoint (OpenRouter format)
"""
import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import httpx  # noqa: E402

from backend.app.config import settings  # noqa: E402
from backend.app.llm import LLMError, OpenAICompatClient  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--list-free", action="store_true")
ap.add_argument("--model")
a = ap.parse_args()
key = settings.llm_api_key
print(f"base_url : {settings.llm_base_url}\nmodel    : {a.model or settings.llm_model}\napi key  : {'set (' + str(len(key)) + ' chars)' if key else 'MISSING'}")
if settings.llm_mode == "mock":
    print("NOTE: LLM_MODE=mock in .env. The server will use canned answers; set LLM_MODE=openai for real calls.")

if a.list_free:
    r = httpx.get(settings.llm_base_url.rstrip("/") + "/models", timeout=30)
    r.raise_for_status()
    free = [m for m in r.json()["data"] if str(m.get("pricing", {}).get("prompt")) in ("0", "0.0") and str(m.get("pricing", {}).get("completion")) in ("0", "0.0")]
    for m in sorted(free, key=lambda m: -(m.get("context_length") or 0)):
        print(f"{m['id']:<60} ctx={m.get('context_length')}")
    print(f"{len(free)} free models")
    sys.exit(0)

c = OpenAICompatClient(settings.llm_base_url, key, a.model or settings.llm_model, settings.llm_timeout)
try:
    r = c.chat([{"role": "user", "content": "Reply with exactly: OK"}])
except LLMError as e:
    print("FAILED:", e)
    sys.exit(1)
print(f"reply    : {r.text[:80]!r}\ntokens   : {r.prompt_tokens} in / {r.completion_tokens} out\nlatency  : {r.latency:.1f}s\nOK: the LLM path works.")
