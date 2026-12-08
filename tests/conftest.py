import os

os.environ["LLM_MODE"] = "mock"  # tests must never call a real model or read the API key from .env
import sys
from pathlib import Path

# Tests must not depend on the developer's .env: pin the settings before the app is imported.
# (load_dotenv never overrides variables that already exist in the environment.)
os.environ.update({"LLM_MODE": "mock", "TRANSLATION_MODE": "whole", "PROMPT_VARIANT": "full", "VERIFY_MODE": "auto",
                   "ALLOW_CUSTOM": "0", "MAX_ATTEMPTS": "4", "LLM_TEMPERATURE": "0"})
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
