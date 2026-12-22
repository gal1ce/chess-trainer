"""Download the official Stockfish when this computer has none: python -m app.get_engine [folder]
With a folder it is always put there (packaging)."""
import hashlib
import io
import platform
import sys
import tarfile
from pathlib import Path

import httpx

from . import db, engine

RELEASE = "https://github.com/official-stockfish/Stockfish/releases/download/sf_19/"
BUILDS = {      # machine → archive, sha256 (from the release page)
    "x86_64": ("stockfish-linux-x86-64-universal.tar.gz", "9defc0d4e55d49c65a6d042f3e571a39fcea499ade6dbe741b53b8c65e03611f"),
    "aarch64": ("stockfish-linux-arm64-universal.tar.gz", "fe26cfd1d9db4c8af3d21e24d9ff34cacb31c1f940085a7583da11796f2bac01"),
}


def fetch(to: Path) -> Path:
    if platform.machine() not in BUILDS:
        raise SystemExit(f"No Stockfish build for {platform.machine()}: install it with your package manager.")
    name, sha = BUILDS[platform.machine()]
    print("Downloading Stockfish 19 (about 80 MB)…", flush=True)
    r = httpx.get(RELEASE + name, follow_redirects=True, timeout=120)
    r.raise_for_status()
    if hashlib.sha256(r.content).hexdigest() != sha:
        raise SystemExit("The Stockfish download is damaged. Try again.")
    to.mkdir(parents=True, exist_ok=True)
    with tarfile.open(fileobj=io.BytesIO(r.content)) as t:
        files = [m for m in t.getmembers() if m.isfile()]
        exe = max(files, key=lambda m: m.size)          # the program itself holds the network, so it is by far the largest
        for m, out in [(exe, "stockfish")] + [(m, Path(m.name).name) for m in files if Path(m.name).name in ("Copying.txt", "AUTHORS")]:
            (to / out).write_bytes(t.extractfile(m).read())
    (to / "stockfish").chmod(0o755)
    return to / "stockfish"


if __name__ == "__main__":
    if len(sys.argv) > 1:
        fetch(Path(sys.argv[1]))
    else:
        db.init()
        if not engine.find():
            fetch(db.ROOT / "engine")
