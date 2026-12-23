"""Opening courses: one opening each, cut into variations from easy to hard, and what opponents really play against it.

A course is a PGN file in app/courses. Every game in it is a variation; its headers say where it stands on the path:
Id, Name, About, Stage (the chapter it belongs to), Key (the ply whose position it is known by), Other (a different system for the same
opponent moves, so its moves may differ from the rest of the course), Tolerance (win% its moves may lose, if more than usual).
The first game also says what the course looks like among the others: Blurb, Colour, and Cover, the variation whose main line its
picture plays; and Chapters, "Name|what the opponent does; ...": the variations are grouped by what the opponent plays.
A comment with [%also 12] at an opponent's move marks a side reply, played in 12 of 100 games that come to that position: the lines
behind it are there to be known, but the way goes on without them. tests/test_course.py checks the files. Progress is kept for each line, from the first move to an end of the tree."""
import io
import json
import logging
import random
import re
import threading
import time
from collections import Counter
from functools import lru_cache
from pathlib import Path

import chess
import chess.pgn
import httpx

from . import claude, db, engine, explain
from .chesscore import classify, wp
from .srs import DAY, INTERVAL

log = logging.getLogger("course")
DIR = Path(__file__).parent / "courses"
STAGES = "First steps|; What you will meet|; The main variations|; Rare and sharp|"      # a course without chapters of its own
ALSO = re.compile(r"\[%also (\d+)\]")
PLIES = 24                    # how far into my games replies are looked up
ENOUGH = 5                    # with fewer games of my own than this, Lichess fills in
JUDGE_NODES = 300_000         # someone waits for this answer: enough to tell a good move from a bad one in an opening
SAN = re.compile(r"\{[^}]*\}|\d+\.+|[^\s{}]+")


# ---------------------------------------------------------------------------------------------------- the files
def _lines(node: chess.pgn.GameNode, b: chess.Board, path: list[dict], moves: dict[str, list[str]]) -> list[dict]:
    """Every way from here to an end of the tree. `moves` collects what is played in each position on the way."""
    out = []
    for c in node.variations:
        uci = c.move.uci()
        here = moves.setdefault(b.epd(), [])
        if uci not in here:
            here.append(uci)
        said = " ".join(c.comments)
        step = {"uci": uci, "san": b.san(c.move), "note": " ".join(ALSO.sub("", said).split())}
        if also := ALSO.search(said):
            step["also"] = int(also[1])
        b.push(c.move)
        out += _lines(c, b, [*path, step], moves)
        b.pop()
    return out or [{"id": " ".join(s["uci"] for s in path), "moves": path, "fen": b.fen(),
                    "also": max((i for i, s in enumerate(path) if "also" in s), default=None)}]     # where the (last) side reply is played


def _variation(g: chess.pgn.Game, side: str, moves: dict[str, list[str]]) -> dict:
    h = g.headers
    lines = _lines(g, chess.Board(), [], moves)
    b, last, piece = chess.Board(), None, None
    for s in lines[0]["moves"][:int(h["Key"])]:
        last = chess.Move.from_uci(s["uci"])
        if ("w" if b.turn else "b") != side:
            piece = ("w" if b.turn else "b") + chess.piece_symbol(b.piece_type_at(last.from_square)).upper()
        b.push(last)
    return {"id": h["Id"], "name": h["Name"], "icon": h["Icon"], "about": h["About"], "stage": int(h["Stage"]), "key": int(h["Key"]),
            "other": h.get("Other") == "1", "tolerance": float(h.get("Tolerance", 0)), "fen": b.fen(), "last": last.uci(),
            "piece": piece, "lines": lines}


@lru_cache
def load(cid: str) -> dict:
    f = DIR / f"{cid}.pgn"
    if not re.fullmatch(r"[a-z-]+", cid) or not f.is_file():
        raise KeyError(cid)
    try:
        return _read(cid, f)
    except Exception as e:                                 # a broken or half-written file: say which one
        raise ValueError(f"The course file {f.name} cannot be read ({type(e).__name__}: {e}).") from e


def _read(cid: str, f: Path) -> dict:
    side, name, look, vs = "w", "", {}, []
    # the course's own move in every position where it is my turn; another system only counts inside its own variation
    book: dict[str, str] = {}
    theirs: dict[str, list[str]] = {}                      # what opponents play in the course, by position
    with open(f, encoding="utf-8") as fh:
        while g := chess.pgn.read_game(fh):
            if g.errors:
                raise g.errors[0]
            side, name = g.headers.get("Side", side), g.headers["Event"]
            look = look or {k.lower(): g.headers[k] for k in ("Blurb", "Colour", "Cover")} | {"chapters": g.headers.get("Chapters", STAGES)}
            moves: dict[str, list[str]] = {}
            vs.append(_variation(g, side, moves))
            for epd, played in moves.items():
                if epd.split()[1] != side:
                    theirs[epd] = list(dict.fromkeys([*theirs.get(epd, []), *played]))
                elif not vs[-1]["other"]:
                    book.setdefault(epd, played[0])
    cover = next((v for v in vs if v["id"] == look.get("cover")), None)
    if not cover:
        raise ValueError("no variation for the cover")
    also, main = {}, set()                                 # how often side replies are played, by position
    for l in (l for v in vs for l in v["lines"]):
        b = chess.Board()
        for m in l["moves"]:
            if "also" in m:
                also.setdefault(b.epd(), {})[m["uci"]] = m["also"]
            else:
                main.add((b.epd(), m["uci"]))
            b.push_uci(m["uci"])
    also = {e: {u: n for u, n in us.items() if (e, u) not in main} for e, us in also.items()}
    chapters = [dict(zip(("name", "how"), map(str.strip, x.split("|")))) for x in look["chapters"].split(";")]
    return {"id": cid, "name": name, "side": side, "chapters": chapters, "variations": vs, "book": book, "theirs": theirs, "also": also,
            "blurb": look["blurb"], "colour": look["colour"], "cover": [s["uci"] for s in cover["lines"][0]["moves"]]}


def ids() -> list[str]:
    return sorted(f.stem for f in DIR.glob("*.pgn"))


def warm():
    """Reads the files and my games in the background at the start, so that the first look at the courses does not wait for it."""
    threading.Thread(target=listing, name="courses", daemon=True).start()


# ---------------------------------------------------------------------------------------------------- progress
def _progress(cid: str) -> dict[tuple[str, str], dict]:
    return {(r["variation"], r["line"]): dict(r) for r in db.q("SELECT * FROM course_lines WHERE course=?", cid)}


def get(cid: str) -> dict:
    c, seen, now = load(cid), _progress(cid), time.time()
    met = meetings(c)
    vs = []
    for v in c["variations"]:
        lines = []
        for l in v["lines"]:
            p = seen.get((v["id"], l["id"]))
            lines.append(l | {"known": bool(p and p["known"]), "due": bool(p and p["due"] <= now), "tried": bool(p)})
        vs.append({k: x for k, x in v.items() if k != "tolerance"} | {"lines": lines, "met": met[v["id"]]})
    return {"id": cid, "name": c["name"], "side": c["side"], "chapters": c["chapters"], "variations": vs,
            "min": db.get_setting("met_min"), "max": db.get_setting("met_max"), "opened": _opened().get(cid, []), "lichess": bool(db.get_setting("lichess_token"))}


def _opened() -> dict[str, list[str]]:
    return db.get_setting("course_open") or {}


def unlock(cid: str, variation: str) -> list[str]:
    """The player showed that they know the way to this variation: it is open, and so is everything before it."""
    if variation not in {v["id"] for v in load(cid)["variations"]}:
        raise KeyError(variation)
    o = _opened()
    o[cid] = list(dict.fromkeys([*o.get(cid, []), variation]))
    db.set_setting("course_open", o)
    return o[cid]


def listing() -> list[dict]:
    out = []
    for cid in ids():
        try:
            c = load(cid)
        except (KeyError, ValueError) as e:                # one bad file must not hide the other courses
            log.error("course left out: %s", e)
            continue
        now, ends = time.time(), {(v["id"], l["id"]) for v in c["variations"] for l in v["lines"]}
        # progress of a line that has been changed since stays in the database, but it counts for nothing here
        seen = {k: p for k, p in _progress(cid).items() if k in ends}
        out.append({**{k: c[k] for k in ("id", "name", "side", "blurb", "colour", "cover")}, "variations": len(c["variations"]),
                    "met": _met(c), "seen": max((p["seen"] for p in seen.values()), default=None), "lines": len(ends),
                    "known": sum(p["known"] for p in seen.values()), "due": sum(p["due"] <= now for p in seen.values())})
    return out


def record(cid: str, variation: str, line: str, clean: bool, now: float | None = None) -> dict:
    """A line played from memory. Without a mistake it is known and comes back after a growing pause; with one it is due at once."""
    v = next((v for v in load(cid)["variations"] if v["id"] == variation), None)
    if not v or line not in {l["id"] for l in v["lines"]}:
        raise KeyError(line)
    now = now or time.time()
    p = db.one("SELECT * FROM course_lines WHERE course=? AND variation=? AND line=?", cid, variation, line)
    box, due = (p["box"], p["due"]) if p else (0, now)
    if not clean:
        box, due = 0, now
    elif not p or not p["known"] or due <= now:            # repeating it before it is due changes nothing
        box = min(box + 1, len(INTERVAL) - 1)
        due = now + INTERVAL[box] * DAY
    db.ex("INSERT OR REPLACE INTO course_lines(course, variation, line, known, box, due, seen) VALUES(?,?,?,?,?,?,?)",
          cid, variation, line, int(clean), box, due, now)
    return {"known": clean, "box": box, "due": due}


# ---------------------------------------------------------------------------------------------------- judging a move
def _board(moves: list[str]) -> chess.Board:
    b = chess.Board()
    for u in moves:
        try:
            b.push_uci(u)
        except ValueError:
            raise ValueError(f"{u} is not a legal move here.")
    return b


def judge(cid: str, moves: list[str], uci: str | None) -> dict:
    """Any move in any position: the course's, another good one, or not good. Without a move: only what to play."""
    c, b = load(cid), _board(moves)
    if uci is not None:
        try:
            m = b.parse_uci(uci)
        except ValueError:
            raise ValueError(f"{uci} is not a legal move here.")
    mine = c["book"].get(b.epd())
    book = {"uci": mine, "san": b.san(chess.Move.from_uci(mine))} if mine else None
    if book and uci in (None, mine):
        return {"ok": True, "course": True, "loss": 0.0, "best": book, "book": book}
    nodes = min(JUDGE_NODES, int(db.get_setting("analysis_nodes")))
    with engine.interactive():
        top = engine.analyse(b, nodes, 3)
        if not top:
            raise ValueError("The game is over here.")
        best = chess.Move.from_uci(top[0]["pv"][0])
        best = {"uci": best.uci(), "san": b.san(best)}
        if uci is None:
            return {"ok": True, "course": False, "loss": 0.0, "best": best, "book": None}
        rank = next((i for i, l in enumerate(top) if l["pv"][0] == uci), None)
        cp = top[rank]["cp"] if rank is not None else engine.eval_move(b, m, nodes)["cp"]
    loss = round(max(0.0, wp(top[0]["cp"]) - wp(cp)), 1)
    return {"ok": classify(loss, rank == 0, rank) in ("best", "good"), "course": False, "loss": loss, "best": best, "book": book}


def why(cid: str, moves: list[str], asked: bool = False) -> dict:
    """What the last of these moves is for: the engine's facts and the course's own words, then the writer's explanation: at once when
    explanations are switched on, else when it was asked for. `ask` names the writer that can still be asked."""
    c = load(cid)
    if not moves:
        raise ValueError("There is no move to explain yet.")
    before, b, n = _board(moves[:-1]), _board(moves), len(moves)
    # the first line that comes this way speaks for the course, so the same move has one explanation; one with a note goes first
    here = [l["moves"] for v in c["variations"] for l in v["lines"] if [s["uci"] for s in l["moves"][:n]] == moves]
    line = next((l for l in here if l[n - 1]["note"]), here[0] if here else None)
    says = {"opening": c["name"], "note": line[n - 1]["note"], "continues": [s["san"] for s in line[n:n + 6]]} if line else None
    prev = _board(moves[:-2]) if n > 1 else None
    ctx = {"fen": before.fen(), "uci": b.peek().uci(), "last": moves[-2] if prev else None, "prev_fen": prev.fen() if prev else None,
           "why": {"reader": "White" if c["side"] == "w" else "Black", "course": says}} | ({"asked": True} if asked else {})
    with engine.interactive():
        r = explain.for_ctx(ctx, want_prose=True)
    can = r["status"] in ("facts", "error") and claude.enabled(asked=True)
    return r | {"ask": claude.written_by(claude.model_key()) if can else None}


# ---------------------------------------------------------------------------------------------------- my own games
_games: dict[str, list[tuple[str, str]]] = {}              # game id: (epd, uci) for the first moves
_lock = threading.Lock()


def _first_moves(pgn: str) -> list[tuple[str, str]]:
    fen, out = re.search(r'^\[FEN "([^"]+)"', pgn, re.M), []
    try:
        b = chess.Board(fen[1]) if fen else chess.Board()  # some games do not start at the first move
    except ValueError:
        return []
    for t in SAN.findall(re.sub(r"^\[.*\]\s*$", "", pgn, flags=re.M)):
        if t[0] == "{" or t.endswith(".") or t[0] == "$":
            continue
        if len(out) >= PLIES:
            break
        try:
            m = b.parse_san(t)
        except ValueError:                                 # the result, or the end of what can be read
            break
        out.append((b.epd(), m.uci()))
        b.push(m)
    return out


def _range() -> tuple[int, int]:
    return int(db.get_setting("met_min")), int(db.get_setting("met_max"))


def opponents(side: str = "") -> list[int]:
    return sorted(r["elo"] for r in db.q("""SELECT CASE my_color WHEN 'w' THEN black_elo ELSE white_elo END elo FROM games
                                            WHERE bot IS NULL AND source!='bot' AND (?='' OR my_color=?)""", side, side) if r["elo"])


def _mine(side: str) -> list[dict]:
    """My games with this colour against people whose rating is in the range of the settings."""
    low, high = _range()
    rows = db.q("""SELECT id, pgn, result, CASE my_color WHEN 'w' THEN black_elo ELSE white_elo END elo FROM games
                   WHERE my_color=? AND bot IS NULL AND source!='bot'""", side)
    out = []
    with _lock:
        for r in rows:
            if not low <= (r["elo"] or 0) <= high:
                continue
            if r["id"] not in _games:
                _games[r["id"]] = _first_moves(r["pgn"])
            out.append({"moves": _games[r["id"]], "result": r["result"], "id": r["id"]})
    return out


def meetings(c: dict) -> dict[str, dict]:
    """How often each variation has come up in my games, by position, so that another move order counts too."""
    keys = {v["id"]: chess.Board(v["fen"]).epd() for v in c["variations"]}
    out = {k: {"n": 0, "w": 0, "d": 0, "l": 0} for k in keys}
    for g in _mine(c["side"]):
        been = {e for e, _ in g["moves"]}
        for k, e in keys.items():
            if e in been:
                out[k]["n"] += 1
                out[k][{"win": "w", "draw": "d"}.get(g["result"], "l")] += 1
    return out


def _met(c: dict) -> dict[str, int]:
    """My games that came to any variation of the course, each counted once."""
    keys = {chess.Board(v["fen"]).epd() for v in c["variations"]}
    games = [g for g in _mine(c["side"]) if any(e in keys for e, _ in g["moves"])]
    return {"n": len(games), "w": sum(g["result"] == "win" for g in games)}


# ---------------------------------------------------------------------------------------------------- Lichess
EXPLORER = "https://explorer.lichess.org/lichess"
GROUPS = [0, 1000, 1200, 1400, 1600, 1800, 2000, 2200, 2500]
CACHE_DAYS = 60
NO_LIMIT = 3500


def ratings(low: int, high: int = NO_LIMIT) -> list[int]:
    """The Lichess rating groups for a range of chess.com ratings; without an upper limit the two nearest to the lower one. Lichess
    numbers run higher, by about 500 at the bottom and hardly at all at the top. Only an estimate."""
    def group(r: int) -> int:
        on = r + max(0, 600 - 0.25 * r)
        return max(k for k, g in enumerate(GROUPS) if g <= on)
    i = group(low)
    return GROUPS[i:i + 2] if high >= NO_LIMIT else GROUPS[i:group(high) + 1]


def _span(groups: list[int]) -> list[int | None]:
    """From where to where these groups go. The last one is open."""
    i = GROUPS.index(groups[-1]) + 1
    return [groups[0], GROUPS[i] if i < len(GROUPS) else None]


def _ask(epd: str, groups: list[int], token: str) -> dict:
    r = httpx.get(EXPLORER, params={"variant": "standard", "fen": epd, "speeds": "blitz,rapid", "ratings": ",".join(map(str, groups)),
                                    "moves": 12, "topGames": 0, "recentGames": 0},
                  headers={"Authorization": f"Bearer {token}", "User-Agent": "lossless"}, timeout=8)
    r.raise_for_status()
    return r.json()


def set_token(token: str) -> dict:
    """Tries the key before keeping it. An empty one removes it."""
    token = token.strip()
    if not token:
        db.ex("DELETE FROM settings WHERE key='lichess_token'")
        return {"lichess": False}
    if not re.fullmatch(r"[A-Za-z0-9_]{8,100}", token):
        raise ValueError("That does not look like a Lichess key. It starts with lip_.")
    try:
        _ask(chess.Board().epd(), [1000], token)
    except httpx.HTTPStatusError as e:
        code = e.response.status_code
        raise ValueError("Lichess does not accept this key. Make a new one and paste it whole." if code in (401, 403)
                         else f"Lichess answered with error {code}. Try again in a minute.")
    except httpx.HTTPError:
        raise ValueError("Lichess cannot be reached right now. The key was not saved.")
    db.set_setting("lichess_token", token)
    return {"lichess": True}


def _lichess(b: chess.Board) -> dict[str, int]:
    token = db.get_setting("lichess_token")
    if not token:
        return {}
    epd, groups = b.epd(), ratings(*_range())
    key = f"{epd} {','.join(map(str, groups))}"
    r = db.one("SELECT data, fetched FROM explorer WHERE key=?", key)
    if not r or r["fetched"] < time.time() - CACHE_DAYS * DAY:
        try:
            d = _ask(epd, groups, token)
            data = json.dumps({m["san"]: m["white"] + m["draws"] + m["black"] for m in d.get("moves", [])})
            db.ex("INSERT OR REPLACE INTO explorer(key, data, fetched) VALUES(?,?,?)", key, data, time.time())
        except (httpx.HTTPError, KeyError, ValueError) as e:
            log.warning("Lichess explorer: %s", type(e).__name__)
            data = r["data"] if r else "{}"
    else:
        data = r["data"]
    out = {}
    for san, n in json.loads(data).items():
        try:
            out[b.parse_san(san).uci()] = n
        except ValueError:
            pass
    return out


# ---------------------------------------------------------------------------------------------------- what they play
def _who(gid: str) -> dict:
    """One of the people who really played it, and how that game went."""
    g = db.one("SELECT source, my_color, white, black, white_elo, black_elo, result, end_time FROM games WHERE id=?", gid)
    them = "black" if g["my_color"] == "w" else "white"
    return {"name": g[them], "elo": g[f"{them}_elo"], "result": g["result"], "at": g["end_time"], "site": g["source"] == "chesscom"}


def _as_often(c: dict, epd: str) -> dict[str, int]:
    """The course's replies to a position with weights: side replies as often as people play them, the main ones share the rest."""
    all_, also = sorted(c["theirs"].get(epd, [])), c["also"].get(epd, {})
    main = [u for u in all_ if u not in also]
    out = {u: also[u] if u in also else max(5, (100 - sum(also.values())) // len(main)) for u in all_}
    return {u: n for u, n in out.items() if n} or dict.fromkeys(all_, 1)


def reply(cid: str, moves: list[str], rnd: random.Random | None = None) -> dict:
    """The opponent's answer, drawn as often as it is really played: from my games, from Lichess where I have few, and from the
    course where neither knows the position."""
    rnd, c, b = rnd or random.Random(), load(cid), _board(moves)
    if b.is_game_over(claim_draw=False):
        return {"uci": None}
    epd = b.epd()
    games = [(u, g["id"]) for g in _mine(c["side"]) for e, u in g["moves"] if e == epd]
    mine = Counter(u for u, _ in games)
    source, seen = "games", dict(mine)
    if mine.total() < ENOUGH and rnd.random() >= mine.total() / ENOUGH:
        if li := _lichess(b):
            source, seen = "lichess", li
    if not seen:
        source, seen = "course", _as_often(c, epd)
    if not seen:
        return {"uci": None}
    uci = rnd.choices(list(seen), list(seen.values()))[0]
    total = sum(seen.values())
    return {"uci": uci, "san": b.san(chess.Move.from_uci(uci)), "source": source, "n": seen[uci], "total": total,
            "who": _who(rnd.choice([i for u, i in games if u == uci])) if source == "games" else None,
            "all": [{"san": b.san(chess.Move.from_uci(u)), "n": n} for u, n in sorted(seen.items(), key=lambda x: -x[1])[:5]],
            "ratings": _span(ratings(*_range())) if source == "lichess" else None}
