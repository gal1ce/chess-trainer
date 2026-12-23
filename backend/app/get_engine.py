"""Download the official Stockfish when this computer has none: python -m app.get_engine [folder [system]]
With a folder it is always put there (packaging), also the one for another system, such as windows-x86_64."""
import hashlib
import io
import sys
import tarfile
import zipfile
from pathlib import Path

import httpx

from . import db, engine, system

RELEASE = "https://github.com/official-stockfish/Stockfish/releases/download/sf_19/"
MAC = ("stockfish-macos-universal.tar.gz", "a1f0e3bcc5a6927a11fe6fc8e54a779754645f3c2bae2cf13420fd1957adaa77")
BUILDS = {      # machine → archive, sha256 (from the release page)
    "linux-x86_64": ("stockfish-linux-x86-64-universal.tar.gz", "9defc0d4e55d49c65a6d042f3e571a39fcea499ade6dbe741b53b8c65e03611f"),
    "linux-aarch64": ("stockfish-linux-arm64-universal.tar.gz", "fe26cfd1d9db4c8af3d21e24d9ff34cacb31c1f940085a7583da11796f2bac01"),
    "macos-x86_64": MAC, "macos-arm64": MAC,
    "windows-x86_64": ("stockfish-windows-x86-64-universal.zip", "3c8bf1f9ea66a09350a40df4f632288285ac206d99f33ab5842c408fc30b48a7"),
}


def _files(raw: bytes, name: str) -> dict[str, bytes]:
    if name.endswith(".zip"):
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            return {i.filename: z.read(i) for i in z.infolist() if not i.is_dir()}
    with tarfile.open(fileobj=io.BytesIO(raw)) as t:
        return {m.name: t.extractfile(m).read() for m in t.getmembers() if m.isfile()}


def fetch(to: Path, target: str = "") -> Path:
    target = target or f"{system.NAME}-{system.machine()}"
    if target not in BUILDS:
        raise SystemExit(f"No Stockfish build for {target}: install it with your package manager.")
    name, sha = BUILDS[target]
    print("Downloading Stockfish 19 (about 80 MB)…", flush=True)
    r = httpx.get(RELEASE + name, follow_redirects=True, timeout=120)
    r.raise_for_status()
    if hashlib.sha256(r.content).hexdigest() != sha:
        raise SystemExit("The Stockfish download is damaged. Try again.")
    to.mkdir(parents=True, exist_ok=True)
    files, out = _files(r.content, name), to / ("stockfish.exe" if target.startswith("windows") else "stockfish")
    out.write_bytes(max(files.values(), key=len))       # the program itself holds the network, so it is by far the largest
    out.chmod(0o755)
    for f, data in files.items():
        if Path(f).name in ("Copying.txt", "AUTHORS"):
            (to / Path(f).name).write_bytes(data)
    return out


if __name__ == "__main__":
    if len(sys.argv) > 1:
        fetch(Path(sys.argv[1]), *sys.argv[2:3])
    else:
        db.init()
        if not engine.find():
            fetch(db.ROOT / "engine")
