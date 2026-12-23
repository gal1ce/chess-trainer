#!/usr/bin/env bash
# One archive for each system with everything in it (Python, Stockfish, the built pages, the puzzles), for a computer that has none
# of it. All of them are put together on Linux; nothing in them has to be compiled.
#   packaging/build.sh [target…]      default: all of TARGETS. OUT=<folder> instead of build/
# Needs uv, npm and the internet; the puzzles come from data/lichess when that file is there. Nothing personal goes in:
# data/ (games, settings, own pictures) is never copied. .github/workflows/packages.yml runs this and tries the results.
set -euo pipefail
cd "$(dirname "$0")/.."
OUT="$(realpath -m "${OUT:-build}")"; W="$OUT/work"; PY=3.13
TARGETS=(linux-x86_64 linux-aarch64 macos-arm64 macos-x86_64 windows-x86_64)
[ $# = 0 ] || TARGETS=("$@")
mkdir -p "$W"

python_part() {      # python_part <target> <folder>
  local key platform site
  case "$1" in
    linux-x86_64) key=linux-x86_64-gnu platform=x86_64-manylinux_2_28 ;;
    linux-aarch64) key=linux-aarch64-gnu platform=aarch64-manylinux_2_28 ;;
    macos-arm64) key=macos-aarch64-none platform=aarch64-apple-darwin ;;
    macos-x86_64) key=macos-x86_64-none platform=x86_64-apple-darwin ;;
    windows-x86_64) key=windows-x86_64-none platform=x86_64-pc-windows-msvc ;;
    *) echo "No target $1" >&2; return 1 ;;
  esac
  UV_PYTHON_INSTALL_DIR="$W/python" uv python install -q --no-bin "cpython-$PY-$key"
  cp -a "$(find "$W/python" -maxdepth 1 -type d -name "cpython-$PY.*-$key" | sort -V | tail -1)" "$2/python"
  find "${2:?}/python" -type l -lname '/*' -delete      # uv adds links to where it keeps Python on this computer
  if [ "$1" = windows-x86_64 ]; then
    site="$2/python/Lib/site-packages"
    rm -rf "${2:?}"/python/{include,libs,tcl,Scripts} "${2:?}"/python/Lib/{test,idlelib,tkinter,ensurepip,turtledemo} "${2:?}"/python/DLLs/{tcl*,tk*,_tkinter*}
  else
    site="$2/python/lib/python$PY/site-packages"
    rm -rf "${2:?}"/python/{include,share} "${2:?}"/python/lib/python$PY/{test,idlelib,tkinter,ensurepip,turtledemo} "${2:?}"/python/lib/{tcl*,tk*,itcl*,thread*,libtcl*,libtk*}
  fi
  uv pip install -q --target "$site" --python-platform "$platform" --python-version $PY --only-binary :all: -r "$W/requirements.txt"
  rm -rf "${site:?}/bin"
}
engine_part() {      # kept between builds
  ls "$W/engine-$1"/stockfish* >/dev/null 2>&1 || (cd backend && uv run -q --no-dev python -m app.get_engine "$W/engine-$1" "$1")
  cp -a "$W/engine-$1" "$2/app/engine"
}
pages_part() {
  [ -d frontend/node_modules ] || (cd frontend && npm ci --silent)
  (cd frontend && npx vite build --logLevel warn --emptyOutDir --outDir "$W/dist")
}
puzzles_part() {
  local src=data/lichess/lichess_db_puzzle.csv.zst out="$W/lichess_db_puzzle.csv.zst"
  if [ ! -f "$src" ]; then
    [ ! -f "$out" ] || return 0
    echo "Downloading the Lichess puzzles (about 300 MB)…"
    src="$W/all.csv.zst"; [ -f "$src" ] || { curl -fL --no-progress-meter -o "$src.part" https://database.lichess.org/lichess_db_puzzle.csv.zst; mv "$src.part" "$src"; }
  fi
  [ "$out" -nt "$src" ] || (cd backend && uv run -q --no-dev python scripts/trim_puzzles.py "$(realpath "../$src" 2>/dev/null || echo "$src")" "$out")
}
(cd backend && uv export -q --frozen --no-dev --no-emit-project -o "$W/requirements.txt" >/dev/null)
(cd backend && uv sync -q --no-dev --inexact)
pages_part & a=$!; puzzles_part & b=$!; wait $a; wait $b

for t in "${TARGETS[@]}"; do
  D="$OUT/$t/lossless"; rm -rf "${OUT:?}/${t:?}"; mkdir -p "$D/app/backend/app" "$D/app/frontend" "$D/app/data/lichess"
  python_part "$t" "$D"; engine_part "$t" "$D"
  cp -r "$W/dist" "$D/app/frontend/dist"; cp "$W/lichess_db_puzzle.csv.zst" "$D/app/data/lichess/"
  cp backend/app/*.py "$D/app/backend/app/"; cp -r backend/app/courses backend/app/players "$D/app/backend/app/"
  cp packaging/version.txt "$D/app/"; echo "$t" >"$D/app/target.txt"
  if [ "$t" = windows-x86_64 ]; then
    cp packaging/windows/{install.ps1,start.pyw,icon.ico} "$D/"; sed 's/$/\r/' packaging/windows/README.txt >"$D/README.txt"
  else
    cp packaging/{install.sh,lossless,icon.svg,README.txt} "$D/"; chmod +x "$D/install.sh" "$D/lossless"
    case "$t" in macos-*) cp packaging/icon.icns "$D/" ;; esac
  fi
  # the compiled form is the same on every system; the hash form does not mind what unpacking does to the dates
  UV_PYTHON_INSTALL_DIR="$W/python" uv run -q --no-project --python "$PY" python -m compileall -q --invalidation-mode unchecked-hash "$D/python" "$D/app/backend/app" >/dev/null || true
  names=(lossless)
  if [ "$t" = linux-x86_64 ]; then ln -s lossless "$OUT/$t/chess-trainer"; names+=(chess-trainer); fi      # 0.1.8 and 0.1.9 look for the folder under the old name
  tar -C "$OUT/$t" --owner=0 --group=0 -czf "$OUT/lossless-$t.tar.gz" "${names[@]}"
  echo "$OUT/lossless-$t.tar.gz  $(du -h "$OUT/lossless-$t.tar.gz" | cut -f1)"
done
