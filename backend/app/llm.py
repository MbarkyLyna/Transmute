"""LLM access: any OpenAI-compatible endpoint, plus an explicit mock for tests/offline UI."""
import re
import time
from dataclasses import dataclass
from typing import Protocol

import httpx

from .config import ROOT, settings


@dataclass
class LLMResult:
    text: str
    prompt_tokens: int
    completion_tokens: int
    latency: float
    model: str
    mock: bool = False


class LLMError(RuntimeError):
    pass


def explain_http(status: int, body: str) -> str:
    hint = {401: "API key rejected: check LLM_API_KEY (no quotes, no spaces).",
            402: "Not enough credits for this model.",
            403: "Forbidden: key lacks access, or the provider blocked the request.",
            404: "Model id not found, or no endpoint matches your account's data policy "
                 "(OpenRouter: Settings > Privacy > enable 'free endpoints that train on request data' for :free models).",
            408: "Provider timed out: retry.",
            429: "Rate limited: wait, or use --sleep 10 with the benchmark. Free models are heavily rate limited."}.get(status, "")
    return f"LLM call failed: HTTP {status}. {hint} Provider said: {body[:400]}".strip()


class LLMClient(Protocol):
    model: str
    mock: bool

    def chat(self, messages: list[dict]) -> LLMResult: ...


class OpenAICompatClient:
    mock = False

    def __init__(self, base_url: str, api_key: str, model: str, timeout: float, temperature: float = 0.0):
        self.base_url, self.api_key, self.model, self.timeout = base_url.rstrip("/"), api_key, model, timeout
        self.temperature = temperature

    def chat(self, messages: list[dict]) -> LLMResult:
        if not self.api_key and "localhost" not in self.base_url and "127.0.0.1" not in self.base_url:
            raise LLMError("LLM_API_KEY is empty. Set it in .env (HF token, or any key for your endpoint).")
        t0 = time.time()
        for attempt in range(4):  # transient failures (network drops, 429, 5xx) are retried with backoff
            try:
                r = httpx.post(
                    f"{self.base_url}/chat/completions",
                    headers={"Authorization": f"Bearer {self.api_key}"} if self.api_key else {},
                    json={"model": self.model, "messages": messages, "temperature": self.temperature,
                          "max_tokens": settings.llm_max_tokens},
                    timeout=self.timeout,
                )
                r.raise_for_status()
                break
            except httpx.HTTPStatusError as e:
                if e.response.status_code in (408, 429, 500, 502, 503, 504) and attempt < 3:
                    time.sleep(10 * (attempt + 1))
                    continue
                raise LLMError(explain_http(e.response.status_code, e.response.text)) from e
            except httpx.HTTPError as e:
                if attempt < 3:
                    time.sleep(10 * (attempt + 1))
                    continue
                raise LLMError(f"LLM call failed (network, after 4 tries): {e}") from e
        data = r.json()
        if not data.get("choices"):
            raise LLMError(f"LLM returned no choices: {str(data)[:400]}")
        text = data["choices"][0]["message"].get("content") or ""
        if not text.strip():
            raise LLMError("LLM returned an empty answer (a reasoning model may have spent all max_tokens thinking: "
                           "raise LLM_MAX_TOKENS in .env)")
        text = re.sub(r"<think>.*?</think>", "", text, flags=re.S).strip()  # Qwen3 reasoning traces
        u = data.get("usage") or {}
        return LLMResult(text, u.get("prompt_tokens", 0), u.get("completion_tokens", 0),
                         time.time() - t0, self.model)


class MockClient:
    """Replays canned translations for the bundled INVOICE sample.

    Attempt 1 is deliberately wrong (float maths, no ACCEPT truncation, no size error) so the
    repair loop is exercised; attempt 2+ is correct. It does NOT translate anything.
    """
    mock = True
    model = "mock (canned answers, not a real model)"

    def chat(self, messages: list[dict]) -> LLMResult:
        blob = "\n".join(m["content"] for m in messages)
        if "PROGRAM-ID. INVOICE" not in blob and "PROGRAM-ID INVOICE" not in blob:
            raise LLMError("Mock mode only knows the bundled INVOICE sample. Set LLM_MODE=openai.")
        if "UNIT PARAGRAPHS:" in blob or "not equivalent to the COBOL original" in blob:
            return self._modular(messages, blob)
        attempt = 1 + sum(1 for m in messages if m["role"] == "assistant")
        f = "mock_attempt1.py" if attempt == 1 else "mock_attempt2.py"
        code = (ROOT / "samples" / "invoice" / f).read_text()
        return LLMResult(f"```python\n{code}\n```", len(blob) // 4, len(code) // 4, 0.01, self.model, True)


def _canned_functions(filename: str, wanted: set | None) -> str:
    import ast
    src = (ROOT / "samples" / "invoice" / filename).read_text()
    out = [ast.get_source_segment(src, n) for n in ast.parse(src).body
           if isinstance(n, ast.FunctionDef) and (wanted is None or n.name in wanted)]
    return "```python\n" + "\n\n".join(out) + "\n```"


def _mock_modular(self, messages, blob):
    import re as _re
    if "not equivalent to the COBOL original" in messages[-1]["content"]:
        text = _canned_functions("mock_modular_good.py", None)  # repair: send every function, correct versions
    else:
        names = {"p_" + _re.sub(r"[^A-Za-z0-9]", "_", p.strip())
                 for p in _re.search(r"UNIT PARAGRAPHS: (.*)", blob).group(1).split(",")}
        bad = {"p_READ_INPUT", "p_COMPUTE_AMOUNTS"}  # deliberately wrong on the first pass
        text = _canned_functions("mock_modular_bad.py", names & bad) if names & bad else _canned_functions("mock_modular_good.py", names)
    return LLMResult(text, len(blob) // 4, len(text) // 4, 0.01, self.model, True)


MockClient._modular = _mock_modular


def get_client(model: str | None = None, temperature: float | None = None, base_url: str | None = None,
               api_key: str | None = None) -> LLMClient:
    if settings.llm_mode == "mock" and model is None:
        return MockClient()
    return OpenAICompatClient(base_url or settings.llm_base_url, api_key if api_key is not None else settings.llm_api_key,
                              model or settings.llm_model, settings.llm_timeout,
                              settings.temperature if temperature is None else temperature)
