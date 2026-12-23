#!/bin/sh
# Puts Lossless into your home folder and the application menu (macOS: Applications in your home folder). No root needed. Run it again to update.
#   ./install.sh            install or update, then start
#   ./install.sh --remove   take the app away; your games and settings stay
set -eu
share="${XDG_DATA_HOME:-$HOME/.local/share}"
base="$share/lossless"; app="$base/program"; bin="$HOME/.local/bin/lossless"
menu="$share/applications/lossless.desktop"; mac="$HOME/Applications/Lossless.app"; os="$(uname -s)"
old="$share/chess-trainer"      # the name until 0.1.9
say() { printf '%s\n' "$*"; }

stop_running() {      # stop_running <base>. Only our own: the pid stands in the file the running app holds, and must still be our program
  [ -f "$1/data/running" ] || return 0
  pid="$(cut -d" " -f1 "$1/data/running")"; [ -n "$pid" ] || return 0
  case "$(readlink "/proc/$pid/exe" 2>/dev/null || ps -p "$pid" -o comm= 2>/dev/null)" in "$1/program"/*) ;; *) return 0 ;; esac
  kill "$pid" 2>/dev/null || return 0
  i=0; while kill -0 "$pid" 2>/dev/null && [ $i -lt 50 ]; do sleep 0.2; i=$((i + 1)); done
}

from_old_name() {      # the games and settings of an installation from before the new name come along
  if [ -d "$old/data" ] && [ ! -e "$base/data/trainer.db" ]; then
    rmdir "$base/data" 2>/dev/null || [ ! -e "$base/data" ] || { say "Both $old/data and $base/data have something in them. Move one away and run this again." >&2; exit 1; }
    mv "$old/data" "$base/data"
  fi
  rm -rf "$old/program" "$old/program.new" "$old/update"; rmdir "$old" 2>/dev/null || true
  if [ "$(readlink "$HOME/.local/bin/chess-trainer")" = "$old/program/chess-trainer" ]; then      # not the ones of a copy of the source
    rm -f "$HOME/.local/bin/chess-trainer" "$share/applications/chess-trainer.desktop"
  fi
}

if [ "${1:-}" = "--remove" ]; then
  stop_running "$base"
  rm -rf "$app"; rm -f "$bin" "$menu"; [ "$os" != Darwin ] || rm -rf "$mac"
  say "Lossless is removed. Your games and settings are still in $base/data"
  exit 0
fi

here="$(cd "$(dirname "$0")" && pwd -P)"      # -P: updates from the old name come in through a link (build.sh)
[ "$here" != "$app" ] || { say "This is the installed copy. Run install.sh from the folder you unpacked."; exit 1; }
if ! "$here/python/bin/python3" -c '' 2>/dev/null; then
  say "This package does not run on this computer. It is $(cat "$here/app/target.txt" 2>/dev/null), and this is $os on $(uname -m). Linux needs glibc 2.35, macOS version 13."; exit 1
fi
say "Installing Lossless…"
mkdir -p "$base" "$(dirname "$bin")"
rm -rf "$app.new"
# CT_MOVE=1: the package was only unpacked for this, on the same disk
if [ "${CT_MOVE:-}" = 1 ]; then mv "$here" "$app.new"; else mkdir "$app.new"; cp -a "$here/." "$app.new/"; fi
stop_running "$base"
cd "$base"      # an update starts this in the old folder, which goes away
if [ -d "$old/program" ]; then stop_running "$old"; from_old_name; fi
mkdir -p "$base/data"
rm -rf "$app"; mv "$app.new" "$app"
ln -sf "$app/lossless" "$bin"
if [ "$os" = Darwin ]; then
  # a small app that starts the program and ends: the page is in the browser. Made here, so macOS has nothing to warn about
  rm -rf "$mac"; mkdir -p "$mac/Contents/MacOS" "$mac/Contents/Resources"
  cp "$app/icon.icns" "$mac/Contents/Resources/icon.icns"
  cat >"$mac/Contents/Info.plist" <<EOF
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
<key>CFBundleName</key><string>Lossless</string>
<key>CFBundleIdentifier</key><string>io.github.gal1ce.lossless</string>
<key>CFBundleExecutable</key><string>Lossless</string>
<key>CFBundleIconFile</key><string>icon</string>
<key>CFBundlePackageType</key><string>APPL</string>
<key>CFBundleShortVersionString</key><string>$(cat "$app/app/version.txt")</string>
<key>LSUIElement</key><true/>
</dict></plist>
EOF
  cat >"$mac/Contents/MacOS/Lossless" <<EOF
#!/bin/sh
nohup "$app/lossless" </dev/null >/dev/null 2>&1 &
EOF
  chmod +x "$mac/Contents/MacOS/Lossless"
  say "Done. Lossless is in the Applications folder of your home folder; Spotlight finds it too."
  [ "${NO_START:-}" = 1 ] || { say "Opening it…"; nohup "$app/lossless" </dev/null >/dev/null 2>&1 & }
  exit 0
fi
mkdir -p "$share/applications"
cat >"$menu" <<EOF
[Desktop Entry]
Type=Application
Name=Lossless
Comment=Learn from your own chess games
Exec="$app/lossless"
Icon=$app/icon.svg
Terminal=false
Categories=Game;BoardGame;
Keywords=chess;
EOF
update-desktop-database "$share/applications" 2>/dev/null || true
say "Done. Lossless is in your application menu now."
[ "${NO_START:-}" = 1 ] || { say "Opening it…"; setsid "$app/lossless" </dev/null >/dev/null 2>&1 & }
