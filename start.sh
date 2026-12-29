#!/usr/bin/env bash
# Start Ally (Discord bot). Usage: ./start.sh
# The bot reads its token from .env / token.txt and its AI keys from ai.txt
# (or GEMINI_API_KEY in .env). AI personality lives in systemprompt.txt.
set -euo pipefail
cd "$(dirname "$0")"

PY="python3"
if [ -x ".venv/bin/python" ]; then
  PY=".venv/bin/python"
elif [ "${AUTO_VENV:-1}" = "1" ]; then
  python3 -m venv .venv >/dev/null 2>&1 || true
  if [ -x ".venv/bin/python" ]; then
    PY=".venv/bin/python"
    .venv/bin/pip install -q -r requirements.txt || true
  fi
fi

exec "$PY" main.py