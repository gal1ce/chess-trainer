#!/bin/sh
# Puts Chess Trainer into your home folder and the application menu. No root needed. Run it again to update.
#   ./install.sh            install or update, then start
#   ./install.sh --remove   take the app away; your games and settings stay
set -eu
share="${XDG_DATA_HOME:-$HOME/.local/share}"
base="$share/chess-trainer"; app="$base/program"; bin="$HOME/.local/bin/chess-trainer"
menu="$share/applications/chess-trainer.desktop"
say() { printf '%s\n' "$*"; }

stop_running() {      # only our own: the pid stands in the file the running app holds, and must still be our program
  [ -f "$base/data/running" ] || return 0
  pid="$(cut -d" " -f1 "$base/data/running")"; [ -n "$pid" ] || return 0
  case "$(readlink "/proc/$pid/exe" 2>/dev/null)" in "$app"/*) ;; *) return 0 ;; esac
  kill "$pid" 2>/dev/null || return 0
  i=0; while [ -d "/proc/$pid" ] && [ $i -lt 50 ]; do sleep 0.2; i=$((i + 1)); done
}

if [ "${1:-}" = "--remove" ]; then
  stop_running
  rm -rf "$app"; rm -f "$bin" "$menu"
  say "Chess Trainer is removed. Your games and settings are still in $base/data"
  exit 0
fi

here="$(cd "$(dirname "$0")" && pwd)"
[ "$here" != "$app" ] || { say "This is the installed copy. Run install.sh from the folder you unpacked."; exit 1; }
if ! "$here/python/bin/python3" -c '' 2>/dev/null; then
  say "This package does not run on this computer. It is for 64-bit Linux (glibc), $(uname -m) is what you have."; exit 1
fi
say "Installing Chess Trainer…"
mkdir -p "$base/data" "$share/applications" "$(dirname "$bin")"
rm -rf "$app.new"
# CT_MOVE=1: the package was only unpacked for this, on the same disk
if [ "${CT_MOVE:-}" = 1 ]; then mv "$here" "$app.new"; else mkdir "$app.new"; cp -a "$here/." "$app.new/"; fi
stop_running
rm -rf "$app"; mv "$app.new" "$app"
ln -sf "$app/chess-trainer" "$bin"
cat >"$menu" <<EOF
[Desktop Entry]
Type=Application
Name=Chess Trainer
Comment=Learn from your own chess games
Exec="$app/chess-trainer"
Icon=$app/icon.svg
Terminal=false
Categories=Game;BoardGame;
Keywords=chess;
EOF
update-desktop-database "$share/applications" 2>/dev/null || true
say "Done. Chess Trainer is in your application menu now."
[ "${NO_START:-}" = 1 ] || { say "Opening it…"; setsid "$app/chess-trainer" </dev/null >/dev/null 2>&1 & }
