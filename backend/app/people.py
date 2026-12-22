"""Who the player met: the picture and title from their public chess.com profile, fetched once a week at most and kept in
data/faces. Someone without a picture is remembered as such."""
import logging
import re
import threading
import time
from pathlib import Path
from urllib.parse import urlparse

import httpx

from . import db, own
from .importer import UA

log = logging.getLogger("people")
DIR = db.DATA / "faces"
API = "https://api.chess.com/pub/player/{}"
NAME = re.compile(r"[a-z0-9_-]{2,40}")
TTL = 7 * 86400
_lock = threading.Lock()


def check_titles(v) -> None:
    if not isinstance(v, dict) or len(v) > 5000 or not all(own.FACE.fullmatch(k) for k in v):
        raise ValueError("These are not titles.")
    if not all(isinstance(t, str) and 0 < len(t.strip()) <= 8 for t in v.values()):
        raise ValueError("A title has up to 8 letters.")


def _fetch(name: str) -> dict:
    """Raises httpx.HTTPError when chess.com cannot be reached."""
    r = httpx.get(API.format(name), headers=UA, timeout=8, follow_redirects=True)
    if r.status_code in (404, 410):
        return {"title": None, "photo": None, "gone": True}
    r.raise_for_status()
    p = r.json()
    url, photo = p.get("avatar") or "", None
    host = urlparse(url).hostname or ""
    if url.startswith("https://") and (host.endswith(".chesscomfiles.com") or host.endswith(".chess.com")):
        pic = httpx.get(url, headers=UA, timeout=8)
        if pic.status_code == 200 and len(pic.content) <= own.MAX and (ext := own.sniff(pic.content)):
            DIR.mkdir(parents=True, exist_ok=True)
            photo = f"{name}.{ext}"
            (DIR / photo).write_bytes(pic.content)
    title, land = p.get("title"), re.search(r"/country/([A-Z]{2})$", str(p.get("country")))
    return {"title": title if isinstance(title, str) and len(title) <= 4 else None, "photo": photo,
            "country": land.group(1) if land else None}


def _keep(name: str, p: dict) -> None:
    db.ex("INSERT OR REPLACE INTO people(name, title, photo, fetched, country) VALUES(?,?,?,?,?)",
          name, p["title"], p["photo"], time.time(), p.get("country"))


def exists(name: str) -> bool:
    """Is this a chess.com username? Asked before it becomes one of the player's accounts."""
    name = name.strip().lower()
    if not NAME.fullmatch(name):
        return False
    try:
        with _lock:
            p = _fetch(name)
    except (httpx.HTTPError, ValueError):
        raise ValueError("chess.com does not answer right now. Check your connection and try again.")
    _keep(name, p)
    return "gone" not in p


def one(name: str) -> dict:
    name = name.lower()
    if not NAME.fullmatch(name):
        return {"title": None, "photo": None}
    row = db.one("SELECT * FROM people WHERE name=?", name)
    if not row or time.time() - row["fetched"] > TTL:
        with _lock:                      # one at a time: chess.com asks for no parallel requests
            row = db.one("SELECT * FROM people WHERE name=?", name)
            if not row or time.time() - row["fetched"] > TTL:
                try:
                    p = _fetch(name)
                    _keep(name, p)
                except (httpx.HTTPError, ValueError) as e:
                    log.info("no profile for a player: %s", type(e).__name__)
                row = db.one("SELECT * FROM people WHERE name=?", name) or row
    if not row:
        return {"title": None, "photo": None, "later": True}
    return {"title": row["title"], "photo": f"/api/people/{name}/photo?v={int(row['fetched'])}" if row["photo"] else None,
            **({"country": row["country"]} if row["country"] else {})}


def photo(name: str) -> tuple[Path, str] | None:
    row = db.one("SELECT photo FROM people WHERE name=?", name.lower())
    f = DIR / row["photo"] if row and row["photo"] else None
    return (f, own.TYPES[f.suffix[1:]]) if f and f.is_file() else None
