#!/usr/bin/env bash
# Start Ally. Usage: ./start.sh [all|bot|web]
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

target="${1:-all}"
case "$target" in
  bot)
    exec "$PY" main.py
    ;;
  web)
    exec "$PY" web.py
    ;;
  all)
    "$PY" main.py &
    bot_pid=$!
    "$PY" web.py &
    web_pid=$!
    cleanup() {
      kill "$bot_pid" "$web_pid" 2>/dev/null || true
      wait "$bot_pid" "$web_pid" 2>/dev/null || true
    }
    trap cleanup INT TERM EXIT
    wait -n "$bot_pid" "$web_pid"
    cleanup
    ;;
  *)
    echo "Usage: $0 [all|bot|web]" >&2
    exit 2
    ;;
esac
