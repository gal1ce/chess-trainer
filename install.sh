#!/bin/sh
# Installs Lossless on Linux and macOS: the program, an entry in the application menu and the command  lossless. No root needed.
# Windows: install.ps1
#   curl -fsSL https://raw.githubusercontent.com/gal1ce/lossless/main/install.sh | sh
#   ./install.sh             the newest release; it updates itself afterwards. In a copy of the source that has your games in it
#                            (data/), the menu and the command start that copy instead
#   ./install.sh --source    the menu and the command start this copy of the source
#   ./install.sh --remove    take it away again; your games and settings stay
# NO_START=1 only installs.
set -eu
REPO="gal1ce/lossless"
share="${XDG_DATA_HOME:-$HOME/.local/share}"
base="$share/lossless"; bin="$HOME/.local/bin/lossless"; menu="$share/applications/lossless.desktop"
old_bin="$HOME/.local/bin/chess-trainer"; old_menu="$share/applications/chess-trainer.desktop"      # the name until 0.1.9
say() { printf '%s\n' "$*"; }
die() { printf '%s\n' "$*" >&2; exit 1; }
get() {      # get <url> <file> [quiet]
  if command -v curl >/dev/null 2>&1; then
    if [ "${3:-}" = quiet ]; then curl -fsSL -o "$2" "$1" 2>/dev/null; else curl -fL --progress-bar -o "$2" "$1"; fi
  elif command -v wget >/dev/null 2>&1; then
    if [ "${3:-}" = quiet ]; then wget -qO "$2" "$1"; else wget -q --show-progress -O "$2" "$1"; fi
  else die "curl or wget is needed to download it."; fi
}
path_hint() {
  case ":$PATH:" in *":$HOME/.local/bin:"*) say "In a terminal:  lossless" ;;
    *) say "The command  lossless  works after you log in again. Until then:  ~/.local/bin/lossless" ;; esac
}

from_release() {
  case "$(uname -s)" in Linux) os=linux ;; Darwin) os=macos ;; *) die "This is for Linux and macOS. For Windows: https://github.com/$REPO" ;; esac
  arch="$(uname -m)"
  if [ $os = macos ]; then [ "$(sysctl -n hw.optional.arm64 2>/dev/null)" != 1 ] || arch=arm64      # also in a terminal that runs under Rosetta
  elif [ "$arch" = arm64 ]; then arch=aarch64; fi
  file="lossless-$os-$arch.tar.gz"; from="https://github.com/$REPO/releases/latest/download"
  mkdir -p "$base/update"; cd "$base/update"; rm -f package.tar.gz latest.json      # the app clears this folder when it starts
  say "Downloading Lossless…"
  dir=lossless
  if [ "$os-$arch" = linux-x86_64 ] && ! get "$from/$file" package.tar.gz quiet; then      # until 0.1.9 it had another name
    file="chess-trainer-linux-x86_64.tar.gz"; dir=chess-trainer
  fi
  [ $dir = lossless ] && [ -s package.tar.gz ] || get "$from/$file" package.tar.gz || die "The download failed. Is there a $file at https://github.com/$REPO/releases ?"
  if get "$from/latest.json" latest.json quiet; then
    want="$(tr ',{}' '\n\n\n' <latest.json | grep -A6 "\"name\" *: *\"$file\"" | sed -n 's/.*"digest" *: *"sha256:\([0-9a-f]*\)".*/\1/p' | head -n 1)"
    if command -v sha256sum >/dev/null 2>&1; then have="$(sha256sum package.tar.gz)"; else have="$(shasum -a 256 package.tar.gz)"; fi
    [ "${have%% *}" = "$want" ] || die "The download is not the file the release names. Run this again."
  fi
  tar -xzf package.tar.gz
  CT_MOVE=1 sh ./$dir/install.sh
  [ $dir = chess-trainer ] || path_hint
}

from_source() {
  for x in uv npm; do command -v $x >/dev/null 2>&1 || die "$x is missing. It is needed to run the source (uv: https://docs.astral.sh/uv, npm: https://nodejs.org)."; done
  case "$here" in *[\"\'\`\$\\%]*) die "The path of this folder has a character in it that a menu entry cannot hold: $here" ;; esac
  say "Preparing $here…"
  (cd "$here/backend" && uv sync -q)
  [ -d "$here/frontend/node_modules" ] || (cd "$here/frontend" && npm install --silent)
  mkdir -p "$share/applications" "$(dirname "$bin")"
  cat >"$bin.new" <<EOF
#!/bin/sh
# Written by $here/install.sh: starts that copy of Lossless and opens it in the browser.
# From the menu there is no terminal: what it says is in data/log.txt, and it ends 20 minutes after the last tab was closed.
export PATH="\$PATH:\$HOME/.local/bin:$(dirname "$(command -v uv)"):$(dirname "$(command -v npm)")"
cd "$here" || exit 1
[ -t 2 ] && exec ./run.sh --open
mkdir -p data; export CT_IDLE_MINUTES="\${CT_IDLE_MINUTES:-20}"
./run.sh --open >data/log.txt 2>&1 || { notify-send "Lossless did not start" "See $here/data/log.txt" 2>/dev/null; exit 1; }
EOF
  chmod +x "$bin.new"; mv -f "$bin.new" "$bin"      # not written into: it may be a link into the installed program
  rm -f "$old_bin" "$old_menu"
  cat >"$menu" <<EOF
[Desktop Entry]
Type=Application
Name=Lossless
Comment=Learn from your own chess games
Exec="$bin"
Icon=$here/packaging/icon.svg
Terminal=false
Categories=Game;BoardGame;
Keywords=chess;
EOF
  update-desktop-database "$share/applications" 2>/dev/null || true
  say "Done. Lossless is in your application menu and starts from $here"
  path_hint
  [ "${NO_START:-}" = 1 ] || { say "Opening it…"; setsid "$bin" </dev/null >/dev/null 2>&1 & }
}

main() {
  here=""      # the source, when this file lies in it (and was not piped into sh)
  case "$0" in *install.sh) d="$(cd "$(dirname "$0")" && pwd)"; [ ! -f "$d/run.sh" ] || here="$d" ;; esac
  case "${1:-}" in
    --remove)
      if [ -f "$base/program/install.sh" ]; then sh "$base/program/install.sh" --remove
      elif [ -f "$share/chess-trainer/program/install.sh" ]; then sh "$share/chess-trainer/program/install.sh" --remove
      else rm -f "$old_bin" "$old_menu" "$HOME/.local/bin/lossless" "$share/applications/lossless.desktop"; say "Lossless is out of the menu. Your games and settings are where they were."; fi ;;
    --source) [ -n "$here" ] || die "This is not a copy of the source."; from_source ;;
    "") if [ -n "$here" ] && [ -f "$here/data/trainer.db" ]; then from_source; else from_release; fi ;;
    *) die "Usage: ./install.sh [--source | --remove]" ;;
  esac
}
main "$@"      # at the end, so a download of this file that was cut off does nothing
