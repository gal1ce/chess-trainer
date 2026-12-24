"""Pictures for opponents who have none: a folder on this computer, chosen by the player. The files are only read, never copied, so the
folder can change at any time. Who gets which picture follows from the name: the same person keeps the same face."""
import hashlib
import os
import shutil
import subprocess
import threading
from pathlib import Path

from . import db, own

KEY = "crowd"                     # {"dir": path, "seed": n}; the seed deals the pictures out anew
TYPES = {k: v for k, v in own.TYPES.items() if k != "svg"} | {"gif": "image/gif", "avif": "image/avif"}
MOST, LARGEST = 5000, 25_000_000
_asking = threading.Lock()
_seen: tuple[tuple, list[str]] | None = None


def _files() -> list[str]:
    global _seen
    d = (db.get_setting(KEY) or {}).get("dir")
    try:
        key = (d, os.stat(d).st_mtime_ns) if d else None
        if not key:
            return []
        if not _seen or _seen[0] != key:
            _seen = (key, _list(Path(d)))
        return _seen[1]
    except OSError:                # a drive that is not there today
        return []


def _list(d: Path) -> list[str]:
    with os.scandir(d) as it:
        return sorted(e.name for e in it if not e.name.startswith(".") and e.name.rsplit(".", 1)[-1].lower() in TYPES
                      and e.is_file() and 0 < e.stat().st_size <= LARGEST)[:MOST]


def state() -> dict:
    c, files = db.get_setting(KEY) or {}, _files()
    # the stamp goes into the addresses of the pictures: another folder, other files or another deal, and the browser asks again
    v = hashlib.sha1(repr((c.get("dir"), c.get("seed"), files)).encode()).hexdigest()[:10] if files else None
    return {"dir": c.get("dir") or "", "n": len(files), "v": v, "some": _some(), "ask": _dialog("") is not None}


def _some(n: int = 7) -> list[str]:
    """Made-up names that have different pictures: the settings show these."""
    got: dict[str, str] = {}
    for i in range(200 if _files() else 0):
        if len(got) < n and (f := picture(f"n-{i:x}")):
            got.setdefault(f[0].name, f"n-{i:x}")
    return list(got.values())


def choose(folder: str) -> dict:
    folder = folder.strip().strip("'\"")
    if not folder:
        db.set_setting(KEY, None)
        return state()
    d = Path(folder).expanduser()
    if not d.is_absolute() or not d.is_dir():
        raise ValueError("There is no such folder.")
    try:
        if not _list(d):
            raise ValueError("There are no pictures in this folder itself (JPEG, PNG, WebP, GIF or AVIF).")
    except OSError:
        raise ValueError("This folder cannot be read.")
    db.set_setting(KEY, {"dir": str(d), "seed": (db.get_setting(KEY) or {}).get("seed", 0)})
    return state()


def mix() -> dict:
    if c := db.get_setting(KEY):
        db.set_setting(KEY, c | {"seed": c.get("seed", 0) + 1})
    return state()


def _dialog(start: str) -> list[str] | None:
    if not (os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY")):
        return None
    if z := shutil.which("zenity"):
        return [z, "--file-selection", "--directory", "--title=Pictures for opponents", *([f"--filename={start}/"] if start else [])]
    if k := shutil.which("kdialog"):
        return [k, "--title", "Pictures for opponents", "--getexistingdirectory", start or str(Path.home())]
    return None


def ask() -> dict:
    """The system's own window for a folder; a browser never tells a page where a folder is."""
    cmd = _dialog((db.get_setting(KEY) or {}).get("dir") or "")
    if not cmd or not _asking.acquire(blocking=False):
        raise ValueError("The window for choosing a folder is already open." if cmd else "No window for choosing a folder here. Type where it is.")
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=600)
    except (OSError, subprocess.TimeoutExpired):
        raise ValueError("The window for choosing a folder did not work. Type where it is.")
    finally:
        _asking.release()
    return choose(r.stdout.rstrip("\n")) if r.returncode == 0 and r.stdout.strip() else state()


def picture(who: str) -> tuple[Path, str] | None:
    files = _files()
    if not files or not own.FACE.fullmatch(who):
        return None
    c = db.get_setting(KEY)
    # the highest number wins: a new file in the folder takes a few people over and leaves the others as they are
    name = max(files, key=lambda f: hashlib.blake2b(f"{c.get('seed', 0)}\0{who}\0{f}".encode(), digest_size=8).digest())
    f = Path(c["dir"]) / name
    return (f, TYPES[name.rsplit(".", 1)[-1].lower()]) if f.is_file() else None
