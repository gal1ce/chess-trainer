"""Who the player met: the picture, title and country from their public chess.com profile, or from Lichess for a name with an @ before
it (nobody has a photo there, and the small drawings some have chosen are not shown). Fetched once a week at most and kept in data/faces. Someone without a picture is remembered as such."""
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
LICHESS = "https://lichess.org/api/user/{}"
LANDS = {"GB-ENG": "XE", "GB-SCT": "XS", "GB-WLS": "XW", "ES-CT": "XC"}       # Lichess's codes, in the way chess.com writes them
TTL = 7 * 86400
_lock = threading.Lock()


def check_titles(v) -> None:
    if not isinstance(v, dict) or len(v) > 5000 or not all(own.FACE.fullmatch(k) for k in v):
        raise ValueError("These are not titles.")
    if not all(isinstance(t, str) and 0 < len(t.strip()) <= 8 for t in v.values()):
        raise ValueError("A title has up to 8 letters.")


def _fetch(name: str) -> dict:
    """Raises httpx.HTTPError when the site cannot be reached."""
    if name.startswith("@"):
        return _fetch_lichess(name)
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


def _fetch_lichess(name: str) -> dict:
    r = httpx.get(LICHESS.format(name[1:]), headers=UA, timeout=8)
    if r.status_code == 404:
        return {"title": None, "photo": None}
    r.raise_for_status()
    p = r.json()
    land, title = str((p.get("profile") or {}).get("flag") or ""), p.get("title")
    land = LANDS.get(land, land)
    return {"title": title if isinstance(title, str) and len(title) <= 4 else None, "photo": None,
            "country": land if re.fullmatch(r"[A-Z]{2}", land) else None}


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
    if not NAME.fullmatch(name.removeprefix("@")):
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
    return {"title": row["title"], "photo": f"/api/people/{name}/photo?v={int(row['fetched'])}" if row["photo"] and name[0] != "@" else None,
            **({"country": row["country"]} if row["country"] else {})}


_about: dict[str, tuple[float, dict]] = {}


def about(name: str) -> dict:
    """The public profile of somebody, for the window that shows it. Kept for some minutes only: ratings change."""
    name = name.lower()
    if not NAME.fullmatch(name.removeprefix("@")):
        raise ValueError("That is not a name.")
    if name in _about and time.time() - _about[name][0] < 300:
        return _about[name][1]
    site = "Lichess" if name.startswith("@") else "chess.com"
    try:
        with _lock:
            p = _about_lichess(name[1:]) if site == "Lichess" else _about_chesscom(name)
    except (httpx.HTTPError, KeyError, ValueError) as e:
        gone = isinstance(e, httpx.HTTPStatusError) and e.response.status_code in (404, 410)
        raise ValueError(f"Nobody has this name on {site} any more." if gone else f"{site} does not answer right now.")
    if len(_about) > 200:
        _about.clear()
    _about[name] = (time.time(), p)
    return p


def _json(url: str) -> dict:
    r = httpx.get(url, headers=UA, timeout=8, follow_redirects=True)
    r.raise_for_status()
    return r.json()


def _about_lichess(name: str) -> dict:
    d = _json(LICHESS.format(name))
    p, n = d.get("profile") or {}, d.get("count") or {}
    seen = d.get("seenAt", 0) / 1000
    speeds = [{"name": k.capitalize(), "rating": f"{x['rating']}{'?' if x.get('prov') else ''}", "games": x["games"]}
              for k in ("bullet", "blitz", "rapid", "classical") if (x := (d.get("perfs") or {}).get(k)) and x.get("games")]
    return {"name": d["username"], "real": p.get("realName"), "bio": p.get("bio"), "place": p.get("location"), "joined": d.get("createdAt", 0) / 1000 or None,
            "seen": seen or None, "online": time.time() - seen < 180, "closed": bool(d.get("disabled") or d.get("tosViolation")),
            "hours": round((d.get("playTime") or {}).get("total", 0) / 3600) or None, "url": f"https://lichess.org/@/{d['username']}", "speeds": speeds,
            "record": {k: n.get(k, 0) for k in ("win", "draw", "loss")} if n else None}


def _about_chesscom(name: str) -> dict:
    d, st = _json(API.format(name)), _json(API.format(name) + "/stats")
    speeds, record = [], {"win": 0, "draw": 0, "loss": 0}
    for k in ("bullet", "blitz", "rapid", "daily"):
        x = st.get(f"chess_{k}") or {}
        if "last" in x:
            r = {w: (x.get("record") or {}).get(w, 0) for w in record}
            speeds.append({"name": k.capitalize(), "rating": str(x["last"]["rating"]), "games": sum(r.values())})
            record = {w: record[w] + r[w] for w in record}
    return {"name": d["url"].rsplit("/", 1)[-1], "real": d.get("name"), "bio": None, "place": d.get("location"), "joined": d.get("joined"),
            "seen": d.get("last_online"), "online": time.time() - (d.get("last_online") or 0) < 180, "closed": str(d.get("status", "")).startswith("closed"),
            "hours": None, "url": f"https://www.chess.com/member/{name}", "speeds": speeds, "record": record}


def photo(name: str) -> tuple[Path, str] | None:
    row = db.one("SELECT photo FROM people WHERE name=?", name.lower())
    f = DIR / row["photo"] if row and row["photo"] else None
    return (f, own.TYPES[f.suffix[1:]]) if f and f.is_file() else None
