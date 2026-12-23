#!/usr/bin/env bash
# Start Lossless: build the frontend when sources changed, run the API + background workers.
#   ./run.sh          only start it
#   ./run.sh --open   and open it in the browser; when it is running already, only that (after a restart if the code has changed)
# ./install.sh puts it into the application menu.
set -euo pipefail
cd "$(dirname "$0")"
PORT="${PORT:-8765}"
OPEN=0
for a in "$@"; do
  case "$a" in
    --open) OPEN=1 ;;
    *) echo "Usage: ./run.sh [--open]" >&2; exit 2 ;;
  esac
done

if [ ! -d backend/.venv ]; then (cd backend && uv sync -q); fi
R=(--running --port "$PORT"); if [ "$OPEN" = 1 ]; then R+=(--open); fi
if (cd backend && .venv/bin/python -m app.serve "${R[@]}"); then exit 0; fi
if [ ! -d frontend/node_modules ]; then (cd frontend && npm install --silent); fi
if [ ! -f frontend/dist/index.html ] || [ -n "$(find frontend/src frontend/public frontend/index.html -newer frontend/dist/index.html -print -quit)" ]; then
  (cd frontend && npm run build --silent)
fi
(cd backend && .venv/bin/python -m app.get_engine)      # only when there is no Stockfish yet

echo "Lossless: http://127.0.0.1:$PORT"
if [ "$OPEN" = 1 ]; then
  (sleep 1.5 && $(command -v xdg-open || echo open) "http://127.0.0.1:$PORT" >/dev/null 2>&1 || true) &
fi
cd backend
export PORT      # a restart starts this file again
exec .venv/bin/python -m app.serve --port "$PORT"
