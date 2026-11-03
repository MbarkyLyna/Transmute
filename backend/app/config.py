"""Settings read from environment (.env is loaded in development)."""
import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[2]
load_dotenv(ROOT / ".env")


def _bool(name: str, default: str) -> bool:
    return os.getenv(name, default).strip().lower() in {"1", "true", "yes"}


@dataclass(frozen=True)
class Settings:
    llm_mode: str = os.getenv("LLM_MODE", "mock")  # mock | openai
    llm_base_url: str = os.getenv("LLM_BASE_URL", "https://router.huggingface.co/v1")
    llm_api_key: str = os.getenv("LLM_API_KEY", "")
    llm_model: str = os.getenv("LLM_MODEL", "Qwen/Qwen3-Coder-30B-A3B-Instruct")
    llm_max_tokens: int = int(os.getenv("LLM_MAX_TOKENS", "12000"))
    translation_mode: str = os.getenv("TRANSLATION_MODE", "whole")  # whole | modular
    llm_timeout: float = float(os.getenv("LLM_TIMEOUT", "180"))
    max_attempts: int = int(os.getenv("MAX_ATTEMPTS", "4"))
    verify_mode: str = os.getenv("VERIFY_MODE", "auto")  # auto | live | golden
    allow_custom: bool = _bool("ALLOW_CUSTOM", "0")
    prompt_variant: str = os.getenv("PROMPT_VARIANT", "full")  # full | no_runtime (ablation)
    temperature: float = float(os.getenv("LLM_TEMPERATURE", "0"))
    run_timeout: float = float(os.getenv("RUN_TIMEOUT", "5"))
    # EUR per million tokens, only for the cost column (0 = self-hosted/free)
    price_in: float = float(os.getenv("PRICE_IN_PER_MTOK", "0"))
    price_out: float = float(os.getenv("PRICE_OUT_PER_MTOK", "0"))
    samples_dir: Path = ROOT / "samples"
    frontend_dir: Path = ROOT / "frontend"


settings = Settings()
