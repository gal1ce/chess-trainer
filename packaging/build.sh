#!/usr/bin/env bash
# One archive with everything in it (Python, Stockfish, the built pages, the puzzles) for a Linux computer that has none of it.
#   packaging/build.sh [output folder]      default: build/
# Needs uv, npm and the internet; the puzzles come from data/lichess when that file is there. Nothing personal goes in:
# data/ (games, settings, own pictures) is never copied.
set -euo pipefail
cd "$(dirname "$0")/.."
ROOT="$PWD"; OUT="$(realpath -m "${1:-build}")"; W="$OUT/work"; D="$OUT/chess-trainer"
PY=3.13; ARCH="$(uname -m)"
rm -rf "$D"; mkdir -p "$D/app/backend" "$D/app/frontend" "$W"

python_part() {
  UV_PYTHON_INSTALL_DIR="$W/python" uv python install -q --no-bin "$PY"
  cp -a "$(find "$W/python" -maxdepth 1 -type d -name "cpython-$PY.*-linux-*" | sort -V | tail -1)" "$D/python"
  (cd backend && uv export -q --frozen --no-dev --no-emit-project -o "$W/requirements.txt" >/dev/null)
  uv pip install -q --python "$D/python/bin/python3" --break-system-packages -r "$W/requirements.txt"
  rm -rf "$D"/python/{include,share} "$D"/python/lib/python$PY/{test,idlelib,tkinter,ensurepip,turtledemo} "$D"/python/lib/{tcl*,tk*,itcl*,thread*,libtcl*,libtk*}
}
engine_part() {      # kept between builds
  [ -x "$W/engine/stockfish" ] || (cd backend && uv run -q --no-dev python -m app.get_engine "$W/engine")
  cp -a "$W/engine" "$D/app/engine"
}
pages_part() {
  [ -d frontend/node_modules ] || (cd frontend && npm ci --silent)
  (cd frontend && npx vite build --logLevel warn --emptyOutDir --outDir "$D/app/frontend/dist")
}
puzzles_part() {
  local src=data/lichess/lichess_db_puzzle.csv.zst out="$W/lichess_db_puzzle.csv.zst"
  if [ ! -f "$src" ]; then
    echo "Downloading the Lichess puzzles (about 300 MB)…"
    src="$W/all.csv.zst"; [ -f "$src" ] || { curl -fL --progress-bar -o "$src.part" https://database.lichess.org/lichess_db_puzzle.csv.zst; mv "$src.part" "$src"; }
  fi
  [ "$out" -nt "$src" ] || (cd backend && uv run -q --no-dev python scripts/trim_puzzles.py "$(realpath "../$src" 2>/dev/null || echo "$src")" "$out")
  mkdir -p "$D/app/data/lichess"; cp "$out" "$D/app/data/lichess/"
}
pids=()
for part in python engine pages puzzles; do ${part}_part & pids+=($!); done
for p in "${pids[@]}"; do wait "$p"; done

mkdir -p "$D/app/backend/app"; cp backend/app/*.py "$D/app/backend/app/"; cp -r backend/app/courses "$D/app/backend/app/"
cp packaging/version.txt "$D/app/"
cp packaging/{install.sh,chess-trainer,icon.svg,README.txt} "$D/"
chmod +x "$D/install.sh" "$D/chess-trainer"
"$D/python/bin/python3" -m compileall -q "$D/python/lib" "$D/app/backend/app" || true
FILE="$OUT/chess-trainer-linux-$ARCH.tar.gz"
tar -C "$OUT" --owner=0 --group=0 -czf "$FILE" chess-trainer
echo "$FILE  $(du -h "$FILE" | cut -f1)"
