#!/bin/sh
# try.sh <folder with the package>: installs it the way install.sh does, starts it, asks it things, updates and removes it.
set -eux
here="$(cd "$(dirname "$0")/.." && pwd)"; f="$(ls "$(cd "$1" && pwd)"/lossless-*.tar.gz)"
export NO_BROWSER=1
base="$HOME/.local/share/lossless"; py="$base/program/python/bin/python3"; run="$base/data/running"
mkdir -p "$base/update"; cd "$base/update"; tar -xzf "$f"
NO_START=1 CT_MOVE=1 sh ./lossless/install.sh
cd /
if [ "$(uname -s)" = Darwin ]; then open "$HOME/Applications/Lossless.app"      # as a click does, so a browser opens too
else nohup "$HOME/.local/bin/lossless" >/dev/null 2>&1 & fi
i=0; while [ ! -s "$run" ] && [ $i -lt 60 ]; do sleep 1; i=$((i + 1)); done
"$py" "$here/packaging/try.py" "$run" analyse || { cat "$base/data/log.txt"; exit 1; }
first="$(cut -d' ' -f1 "$run")"
# again over the running one, as an update does
mkdir -p "$base/update"; cd "$base/update"; tar -xzf "$f"; cd /
CT_MOVE=1 sh "$base/update/lossless/install.sh"; sleep 3
"$py" "$here/packaging/try.py" "$run" || { cat "$base/data/log.txt"; exit 1; }
[ "$(cut -d' ' -f1 "$run")" != "$first" ]
sh "$base/program/install.sh" --remove
[ ! -e "$base/program" ] && [ -f "$base/data/trainer.db" ]
