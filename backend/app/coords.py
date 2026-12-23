"""Coordinate and notation trainer: trials, per-square stats, and the label level used across the app (SPEC §11)."""
import json
import random
import re
import statistics
import time

import chess

from . import db

MODES = ("find", "name", "play", "write")
LEVELS = ["full", "edge", "faint", "off"]
WINDOW = 100                      # trials per orientation considered for a level change
UP_MS, UP_ACC = 2000, 0.95
DOWN_MS, DOWN_ACC = 3000, 0.85


def add_trials(trials: list[dict]) -> dict:
    t = time.time()
    with db.tx() as con:
        for x in trials:
            if x["mode"] not in MODES or x["orientation"] not in ("w", "b"):
                raise ValueError("bad trial")
            con.execute("INSERT INTO coord_trials(ts, mode, orientation, target, answer, correct, ms) VALUES(?,?,?,?,?,?,?)",
                        (x.get("ts", t), x["mode"], x["orientation"], x["target"], x.get("answer"),
                         int(bool(x["correct"])), int(x["ms"])))
    return update_levels()


def _levels_state() -> dict:
    row = db.one("SELECT value FROM settings WHERE key='coord_levels'")
    if row:
        return json.loads(row["value"])
    return {"w": {"level": "full", "since": 0}, "b": {"level": "full", "since": 0}}


def _save_levels(st: dict) -> None:
    db.ex("INSERT INTO settings(key, value) VALUES('coord_levels', ?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
          json.dumps(st))


def _window(orientation: str, since: int = 0) -> list:
    return db.q("""SELECT id, correct, ms FROM coord_trials WHERE orientation=? AND mode IN ('find', 'name') AND id>?
                   ORDER BY id DESC LIMIT ?""", orientation, since, WINDOW)


def update_levels() -> dict:
    """Move one level up after WINDOW trials (since the last change) at median < 2.0 s and >= 95%;
    move one level down when the last WINDOW trials drop below 3.0 s / 85%."""
    st = _levels_state()
    for o in ("w", "b"):
        cur = st[o]
        idx = LEVELS.index(cur["level"])
        fresh = _window(o, cur["since"])
        if len(fresh) >= WINDOW and idx < len(LEVELS) - 1:
            med = statistics.median(r["ms"] for r in fresh)
            acc = sum(r["correct"] for r in fresh) / len(fresh)
            if med < UP_MS and acc >= UP_ACC:
                cur.update(level=LEVELS[idx + 1], since=fresh[0]["id"])
                continue
        recent = _window(o)
        if len(recent) >= WINDOW and idx > 0:
            med = statistics.median(r["ms"] for r in recent)
            acc = sum(r["correct"] for r in recent) / len(recent)
            if med > DOWN_MS or acc < DOWN_ACC:
                cur.update(level=LEVELS[idx - 1], since=recent[0]["id"])
    _save_levels(st)
    return levels()


def levels() -> dict:
    st = _levels_state()
    out = {o: st[o]["level"] for o in ("w", "b")}
    for o in ("w", "b"):
        fresh = _window(o, st[o]["since"])
        out[o + "_progress"] = {"trials": len(fresh), "needed": WINDOW,
                                "median_ms": statistics.median(r["ms"] for r in fresh) if fresh else None,
                                "accuracy": sum(r["correct"] for r in fresh) / len(fresh) if fresh else None}
    return out


LANDS = re.compile(r"([a-h][1-8])(?:=[QRBN])?[+#]?$")
PIECES = {"N": "Knight", "B": "Bishop", "R": "Rook", "Q": "Queen", "K": "King", "O": "Castling"}


def _sum(rows: list) -> dict:
    return {"n": len(rows), "median_ms": statistics.median(x["ms"] for x in rows),
            "accuracy": sum(x["correct"] for x in rows) / len(rows)}


def stats(mode: str, orientation: str) -> dict:
    """How one exercise goes from one side: per square and, for moves, per piece, each over its last 10 answers; and all of
    it together. A move counts for the square it lands on. Castling has no square here: it names none."""
    rows = db.q("""SELECT target, correct, ms FROM coord_trials WHERE mode=? AND orientation=? ORDER BY id DESC LIMIT 4000""",
                mode, orientation)
    squares: dict[str, list] = {}
    pieces: dict[str, list] = {}
    for r in rows:
        at = LANDS.search(r["target"])
        keys = [(squares, at.group(1))] if at else []
        if mode in ("play", "write"):
            keys.append((pieces, PIECES.get(r["target"][0], "Pawn")))
        for group, k in keys:
            lst = group.setdefault(k, [])
            if len(lst) < 10:
                lst.append(r)
    other = db.one("SELECT COUNT(*) n FROM coord_trials WHERE mode=? AND orientation=?", mode, "b" if orientation == "w" else "w")
    return {"squares": {k: _sum(v) for k, v in squares.items()}, "pieces": {k: _sum(v) for k, v in pieces.items()},
            "total": {**_sum(rows), "right": sum(r["correct"] for r in rows)} if rows else None, "other": other["n"]}


def runs(mode: str, limit: int = 50) -> list[dict]:
    """The last runs of one exercise, newest first, each with its answers in the order they were given. The answers of a run
    are saved together, so they share one time."""
    rows = db.q("""SELECT ts, orientation, target, answer, correct, ms FROM coord_trials WHERE mode=? AND ts IN
                   (SELECT DISTINCT ts FROM coord_trials WHERE mode=? ORDER BY ts DESC LIMIT ?) ORDER BY ts DESC, id""", mode, mode, limit)
    out: list[dict] = []
    for r in rows:
        if not out or out[-1]["ts"] != r["ts"]:
            out.append({"ts": r["ts"], "trials": []})
        at = LANDS.search(r["target"])
        out[-1]["trials"].append({"orientation": r["orientation"], "target": r["target"], "answer": r["answer"],
                                  "correct": bool(r["correct"]), "ms": r["ms"], "square": at.group(1) if at else None})
    for x in out:
        x.update(_sum(x["trials"]), right=sum(t["correct"] for t in x["trials"]))
    return out


def history(days: int = 60) -> list[dict]:
    """Daily median time and accuracy per mode and orientation."""
    since = time.time() - days * 86400
    rows = db.q("""SELECT date(ts, 'unixepoch', 'localtime') d, mode, orientation, ms, correct FROM coord_trials
                   WHERE ts>? ORDER BY ts""", since)
    groups: dict[tuple, list] = {}
    for r in rows:
        groups.setdefault((r["d"], r["mode"], r["orientation"]), []).append(r)
    return [{"day": d, "mode": m, "orientation": o, "n": len(v),
             "median_ms": statistics.median(x["ms"] for x in v),
             "accuracy": sum(x["correct"] for x in v) / len(v)} for (d, m, o), v in sorted(groups.items())]


def positions(n: int = 40) -> list[dict]:
    """Real positions from my games with one legal move each, for the notation modes. Moves are varied:
    piece moves, captures, castling and checks show up regularly."""
    rows = db.q("SELECT data FROM moves ORDER BY RANDOM() LIMIT ?", n * 3)
    out = []
    for r in rows:
        d = json.loads(r["data"])
        b = chess.Board(d["fen"])
        legal = list(b.legal_moves)
        if not legal:
            continue
        # prefer the move actually played half of the time, otherwise a random legal non-pawn-heavy move
        m = chess.Move.from_uci(d["uci"]) if random.random() < 0.5 else random.choice(legal)
        out.append({"fen": d["fen"], "uci": m.uci(), "san": b.san(m)})
        if len(out) >= n:
            break
    return out
