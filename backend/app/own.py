"""The player's own pictures: one piece set, one board, and faces for the player and the bots. Kept in data/own (never in the repo)."""
import re
from pathlib import Path

from . import db

DIR = db.DATA / "own"
TYPES = {"svg": "image/svg+xml", "png": "image/png", "webp": "image/webp", "jpg": "image/jpeg", "jpeg": "image/jpeg"}
MAX = 4_000_000
CODES = [c + p for c in "wb" for p in "PNBRQK"]
FACE = re.compile(r"[a-z0-9]{1,16}|[ul]-[a-z0-9_-]{1,40}|n-[0-9a-f]{1,8}")     # "me", a bot, a chess.com or Lichess name, any other name
NAMES = {"pawn": "P", "knight": "N", "bishop": "B", "rook": "R", "queen": "Q", "king": "K"}


def code_of(filename: str) -> str | None:
    """wP.svg, wp.png, white_pawn.png, pawn-w.png, Chess_plt45.svg (Wikimedia) → wP"""
    s = Path(filename).stem.lower()
    if m := re.search(r"([pnbrqk])([ld])t\d*$", s):
        return ("w" if m[2] == "l" else "b") + m[1].upper()
    if kind := next((k for n, k in NAMES.items() if n in s), None):
        rest = re.sub("|".join(NAMES), " ", s)
        if m := re.search(r"white|black|(?<![a-z])[wb](?![a-z])", rest):
            return m[0][0] + kind
        return None
    if m := re.search(r"(?<![a-z])([wb])[-_ ]?([pnbrqk])(?![a-z])", s):
        return m[1] + m[2].upper()
    return None


def sniff(data: bytes) -> str | None:
    """The kind of a photo by its first bytes."""
    return "png" if data.startswith(b"\x89PNG") else "jpg" if data.startswith(b"\xff\xd8") else "webp" if data[8:12] == b"WEBP" else None


def _ext(filename: str, data: bytes) -> str:
    ext = Path(filename).suffix.lower().lstrip(".")
    head = data[:16]
    ok = (ext == "svg" and b"<svg" in data[:4000]) or (ext == "png" and head.startswith(b"\x89PNG")) \
        or (ext == "webp" and head[8:12] == b"WEBP") or (ext in ("jpg", "jpeg") and head.startswith(b"\xff\xd8"))
    if not ok:
        raise ValueError(f"{filename} is not an SVG, PNG, WebP or JPEG picture")
    if len(data) > MAX:
        raise ValueError(f"{filename} is larger than 4 MB")
    return ext


def _find(stem: str) -> Path | None:
    return next((f for e in TYPES if (f := DIR / f"{stem}.{e}").is_file()), None)


def _put(stem: str, ext: str, data: bytes) -> None:
    DIR.mkdir(parents=True, exist_ok=True)
    for e in TYPES:
        if e != ext:
            (DIR / f"{stem}.{e}").unlink(missing_ok=True)
    (DIR / f"{stem}.{ext}").write_bytes(data)


def save_pieces(files: list[tuple[str, bytes]]) -> dict:
    got = {}
    for name, data in files:
        if c := code_of(name):
            got[c] = (_ext(name, data), data)
    missing = [c for c in CODES if c not in got]
    if missing:
        raise ValueError(f"Twelve pictures are needed, named like wP.svg or black-queen.png. Missing: {', '.join(missing)}")
    for c, (ext, data) in got.items():
        _put(c, ext, data)
    return state()


def save_board(name: str, data: bytes) -> dict:
    _put("board", _ext(name, data), data)
    return state()


def save_face(who: str, data: bytes) -> dict:
    ext = sniff(data)
    if not FACE.fullmatch(who) or not ext:
        raise ValueError("That is not a PNG, WebP or JPEG picture")
    if len(data) > MAX:
        raise ValueError("The picture is larger than 4 MB")
    _put(f"face-{who}", ext, data)
    return state()


def drop_face(who: str) -> dict:
    if FACE.fullmatch(who) and (f := _find(f"face-{who}")):
        f.unlink()
    return state()


def state() -> dict:
    """stamps change with the files, so a replaced picture is not taken from the browser's cache"""
    ps = [_find(c) for c in CODES]
    b = _find("board")
    return {"pieces": max(int(p.stat().st_mtime) for p in ps if p) if all(ps) else None,
            "board": int(b.stat().st_mtime) if b else None,
            "faces": {f.stem[5:]: int(f.stat().st_mtime * 1000) for f in sorted(DIR.glob("face-*.*"))} if DIR.is_dir() else {}}


def picture(stem: str) -> tuple[Path, str] | None:
    f = _find(stem) if stem == "board" or stem in CODES or (stem.startswith("face-") and FACE.fullmatch(stem[5:])) else None
    return (f, TYPES[f.suffix[1:]]) if f else None
