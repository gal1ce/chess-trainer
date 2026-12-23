"""What the profile page shows beyond the list of games: the public chess.com profile, the days with practice, how the
puzzle rating went, where the opponents come from, and the moves that may be great ones (frontend/src/lib/rating.ts decides)."""
import json
import logging
import re
import threading
import time

import httpx

from . import db, people
from .importer import UA

log = logging.getLogger("profile")
SITE_TTL = 3600
PAUSE = 0.1                      # between two questions about opponents. chess.com asks for no parallel requests; one after another is fine
BUSY = 10.0                      # how long to wait when it says there were too many; twice as long each time in a row
_site: dict[str, tuple[float, dict]] = {}
_busy = threading.Lock()
_rest = 0.0                      # after trouble with chess.com nothing is asked before this time


def check_setting(key: str, value) -> None:
    if key == "motto" and not (isinstance(value, str) and value == value.strip() and len(value) <= 120 and value.isprintable()):
        raise ValueError("The line about you has up to 120 characters.")
    if key == "puzzle_level" and value not in ("easier", "normal", "harder"):
        raise ValueError("Puzzles are easier, normal or harder.")


def _kept() -> dict:
    f = db.DATA / "profile.json"
    try:
        v = json.loads(f.read_text(encoding="utf-8"))
        return v if isinstance(v, dict) else {}
    except (OSError, ValueError):
        return {}


def site(name: str) -> dict:
    """The public profile, asked for once an hour; without a connection the last one known."""
    name = name.lower()
    if not people.NAME.fullmatch(name):
        return {}
    at, v = _site.get(name, (0.0, {}))
    if time.time() - at < SITE_TTL:
        return v
    v = _kept().get(name, {})
    try:
        a, b = (httpx.get(people.API.format(name) + end, headers=UA, timeout=8, follow_redirects=True) for end in ("", "/stats"))
        a.raise_for_status()
        b.raise_for_status()
        p, s = a.json(), b.json()
        v = {"url": p.get("url"), "joined": p.get("joined"), "league": p.get("league"),
             "best": {k: s[f"chess_{k}"]["best"]["rating"] for k in ("bullet", "blitz", "rapid", "daily") if s.get(f"chess_{k}", {}).get("best")},
             "puzzles": s.get("tactics", {}).get("highest", {}).get("rating")}
        (db.DATA / "profile.json").write_text(json.dumps(_kept() | {name: v}), encoding="utf-8")
    except (httpx.HTTPError, ValueError, KeyError, TypeError, AttributeError) as e:
        log.info("no chess.com profile: %s", type(e).__name__)
    _site[name] = (time.time(), v)
    return v


def opponents() -> list[str]:
    """Everyone met on chess.com, the latest first."""
    return [r["n"] for r in db.q("""SELECT LOWER(CASE my_color WHEN 'w' THEN black ELSE white END) n, MAX(end_time) t
                                    FROM games WHERE source='chesscom' GROUP BY n ORDER BY t DESC""")]


def lands() -> dict[str, str]:
    known = {r["name"]: r["country"] for r in db.q("SELECT name, country FROM people WHERE country IS NOT NULL")}
    known |= {r["name"]: r["country"] for r in db.q("SELECT name, country FROM lands WHERE country IS NOT NULL")}
    return {n: known[n] for n in opponents() if n in known}


def _missing() -> list[str]:
    have = {r["name"] for r in db.q("SELECT name FROM lands UNION SELECT name FROM people WHERE country IS NOT NULL")}
    return [n for n in opponents() if n not in have and people.NAME.fullmatch(n)]


def _ask(site: httpx.Client, name: str) -> str | None:
    for again in range(5):
        r = site.get(people.API.format(name))
        if r.status_code != 429:
            break
        time.sleep(BUSY * 2 ** again)
    if r.status_code in (404, 410):
        return None
    r.raise_for_status()
    m = re.search(r"/country/([A-Z]{2})$", str(r.json().get("country")))
    return m.group(1) if m else None


def find_lands() -> None:
    """Fills in the countries one by one in the background, after every sync and while the page is open. Each opponent is asked about
    once. Any trouble ends it; it goes on from there when asked again two minutes later."""
    if time.time() < _rest or not _busy.acquire(blocking=False):
        return

    def run():
        global _rest
        try:
            with httpx.Client(headers=UA, timeout=8, follow_redirects=True) as c:
                for n in _missing():
                    db.ex("INSERT OR REPLACE INTO lands(name, country) VALUES(?,?)", n, _ask(c, n))
                    time.sleep(PAUSE)
        except (httpx.HTTPError, ValueError) as e:
            _rest = time.time() + 120
            log.info("countries: stopped for now, %s", type(e).__name__)
        except Exception:
            _rest = time.time() + 120
            log.exception("countries")
        finally:
            _busy.release()
    threading.Thread(target=run, daemon=True, name="lands").start()


def practice_days() -> dict[str, int]:
    """Positions and squares answered on each day, by this computer's clock."""
    rows = db.q("""SELECT d, SUM(n) n FROM (
                     SELECT DATE(ts, 'unixepoch', 'localtime') d, COUNT(*) n FROM attempts GROUP BY d
                     UNION ALL SELECT DATE(ts, 'unixepoch', 'localtime') d, COUNT(*) n FROM coord_trials GROUP BY d) GROUP BY d""")
    return {r["d"]: r["n"] for r in rows}


def about() -> dict:
    log_ = [r["after"] for r in db.q("SELECT after FROM rating_log WHERE category='overall' ORDER BY ts, id")]
    solved = db.one("SELECT COALESCE(SUM(solved), 0) n FROM attempts")["n"]
    squares = db.one("SELECT COALESCE(SUM(correct), 0) n FROM coord_trials")["n"]
    return {"practice": practice_days(), "puzzles": [round(x) for x in log_],
            "solved": solved, "squares": squares}


def mine(name: str = "") -> dict:
    """The public profile of one of the player's own accounts, the main one unless another is named; nobody else's."""
    main = db.get_setting("main_account") or ""
    own = {a.lower() for a in [main, *(db.get_setting("accounts") or [])]}
    name = name or main
    return site(name) if name and name.lower() in own else {}


def countries(find: bool = False) -> dict:
    left = len(_missing())
    if left and find:
        find_lands()
    return {"lands": lands(), "left": left, "of": len(opponents())}


def finds(after: float) -> dict:
    """The player's own moves that could be brilliant or great, from games analysed since `after`. The limits are the outer
    ones of rating.ts, which takes the real decision; `at` is what to ask with next time."""
    at = db.one("SELECT MAX(analysed_at) t FROM games WHERE status='done'")["t"] or 0
    rows = db.q("""SELECT m.game_id g, m.ply, m.data, p.data prev FROM moves m JOIN games g ON g.id=m.game_id
                   LEFT JOIN moves p ON p.game_id=m.game_id AND p.ply=m.ply-1
                   WHERE g.status='done' AND g.analysed_at>? AND g.analysed_at<=? AND json_extract(m.data, '$.mine')
                     AND json_extract(m.data, '$.cls') IN ('best', 'good') AND json_extract(m.data, '$.loss')<=2
                     AND json_extract(m.data, '$.wp_after')>=39 AND json_extract(m.data, '$.top[1].wp')<98
                   ORDER BY g.end_time DESC, m.game_id, m.ply""", after, at)
    out = []
    for r in rows:
        d, p = json.loads(r["data"]), json.loads(r["prev"]) if r["prev"] else None
        out.append({"g": r["g"], "ply": r["ply"], "fen": d["fen"], "san": d["san"], "cls": d["cls"], "loss": d["loss"],
                    "options": [{"san": t["san"], "wp": t["wp"]} for t in d["top"][:3]],
                    "before": p["uci"][2:4] if p and p["capture"] else None})
    return {"at": at, "moves": out}
