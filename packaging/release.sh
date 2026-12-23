#!/usr/bin/env bash
# Publishes the packages as the version in packaging/version.txt, with the file installed copies ask for (backend/app/updates.py).
#   packaging/release.sh <notes.md> [commit]      the notes are what the update window shows
#   DRY=1 packaging/release.sh <notes.md>         only writes latest.json
# The files come from FROM (default build/): the packages of packaging/build.sh and Lossless-Setup.exe, best the ones that
# .github/workflows/packages.yml has tried:  gh run download <run> -R gal1ce/lossless -D build/tried
set -euo pipefail
cd "$(dirname "$0")/.."
REPO=gal1ce/lossless; V="v$(cat packaging/version.txt)"; NOTES="$1"; FROM="${FROM:-build}"
mapfile -t F < <(find "$FROM" -maxdepth 2 -name 'lossless-*.tar.gz' | sort); mapfile -t SETUP < <(find "$FROM" -maxdepth 2 -name 'Lossless-Setup.exe')
[ ${#F[@]} = 5 ] && [ ${#SETUP[@]} = 1 ] || { echo "Five packages and Lossless-Setup.exe are needed in $FROM; found ${#F[@]} and ${#SETUP[@]}" >&2; exit 1; }
for f in "${F[@]}"; do
  [ "$(tar -xzOf "$f" lossless/app/version.txt)" = "${V#v}" ] || { echo "$f is not $V: run packaging/build.sh" >&2; exit 1; }
done
python3 - "$REPO" "$V" "$NOTES" "${F[@]}" >"$FROM/latest.json" <<'PY'
import hashlib, json, os, sys
repo, v, notes, *files = sys.argv[1:]
page, assets = f"https://github.com/{repo}/releases", []
for f in files:
    n = os.path.basename(f)
    with open(f, "rb") as h: d = hashlib.file_digest(h, "sha256").hexdigest()
    assets.append({"name": n, "size": os.path.getsize(f), "digest": "sha256:" + d, "browser_download_url": f"{page}/download/{v}/{n}"})
    # 0.1.8 and 0.1.9 look for the package under the old name: the same file, named twice
    if n == "lossless-linux-x86_64.tar.gz": assets.append(assets[-1] | {"name": n.replace("lossless", "chess-trainer")})
print(json.dumps({"tag_name": v, "html_url": f"{page}/tag/{v}", "assets": assets, "body": open(notes).read()}, indent=1))
PY
[ "${DRY:-}" != 1 ] || exit 0
# gh keeps it a draft until every file is up, so nobody is told about a version that is not there yet
gh release create "$V" -R "$REPO" ${2:+--target "$2"} --latest --title "Lossless ${V#v}" --notes-file "$NOTES" "${F[@]}" "${SETUP[0]}" "$FROM/latest.json"
