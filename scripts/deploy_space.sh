#!/usr/bin/env bash
# Usage: scripts/deploy_space.sh <hf-username> [space-name]
# Prereq: create an empty Docker Space at huggingface.co/new-space, and a git credential (HF token with write access).
set -euo pipefail
USER_HF="${1:?hf username}"; NAME="${2:-transmute}"
git remote get-url space >/dev/null 2>&1 || git remote add space "https://huggingface.co/spaces/${USER_HF}/${NAME}"
git push space HEAD:main
echo "Now set Space secrets: LLM_MODE=openai, LLM_API_KEY, LLM_MODEL (Settings > Variables and secrets)."
