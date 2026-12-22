#!/usr/bin/env bash
# Start Chess Trainer: build the frontend when sources changed, run the API + background workers, open the browser.
set -euo pipefail
cd "$(dirname "$0")"
PORT="${PORT:-8765}"

if [ ! -d backend/.venv ]; then (cd backend && uv sync -q); fi
if [ ! -d frontend/node_modules ]; then (cd frontend && npm install --silent); fi
if [ ! -f frontend/dist/index.html ] || [ -n "$(find frontend/src frontend/public frontend/index.html -newer frontend/dist/index.html -print -quit)" ]; then
  (cd frontend && npm run build --silent)
fi
(cd backend && .venv/bin/python -m app.get_engine)      # only when there is no Stockfish yet

if [ "${NO_BROWSER:-}" != "1" ]; then
  (sleep 1.5 && xdg-open "http://127.0.0.1:$PORT" >/dev/null 2>&1 || true) &
fi
cd backend
exec .venv/bin/python -m uvicorn app.main:app --host 127.0.0.1 --port "$PORT" --log-level warning
