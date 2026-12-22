#!/usr/bin/env bash
# Publishes build/chess-trainer-linux-*.tar.gz as the version in packaging/version.txt, with the file installed copies ask for
# (backend/app/updates.py). Run packaging/build.sh first.
#   packaging/release.sh <notes.md> [commit]      the notes are what the update window shows
#   DRY=1 packaging/release.sh <notes.md>         only writes build/latest.json
set -euo pipefail
cd "$(dirname "$0")/.."
REPO=gal1ce/chess-trainer; V="v$(cat packaging/version.txt)"; NOTES="$1"; F="$(ls build/chess-trainer-linux-*.tar.gz)"
[ "$(tar -xzOf "$F" chess-trainer/app/version.txt)" = "${V#v}" ] || { echo "The package is not $V: run packaging/build.sh" >&2; exit 1; }
python3 - "$REPO" "$V" "$NOTES" "$F" >build/latest.json <<'PY'
import hashlib, json, os, sys
repo, v, notes, f = sys.argv[1:]
n, page = os.path.basename(f), f"https://github.com/{repo}/releases"
with open(f, "rb") as h: d = hashlib.file_digest(h, "sha256").hexdigest()
print(json.dumps({"tag_name": v, "html_url": f"{page}/tag/{v}", "assets": [{"name": n, "size": os.path.getsize(f), "digest": "sha256:" + d,
                  "browser_download_url": f"{page}/download/{v}/{n}"}], "body": open(notes).read()}, indent=1))
PY
[ "${DRY:-}" != 1 ] || exit 0
# gh keeps it a draft until every file is up, so nobody is told about a version that is not there yet
gh release create "$V" -R "$REPO" ${2:+--target "$2"} --latest --title "Chess Trainer ${V#v}" --notes-file "$NOTES" "$F" build/latest.json
