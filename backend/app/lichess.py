"""Lichess puzzles (SPEC §6, build step 6): filtered import of the CC0 puzzle database, general puzzles near the
player's puzzle rating, threat drills made from puzzle positions, and the Glicko-2 puzzle ratings.

A Lichess puzzle row starts one move early: the first move in `moves` is the opponent's, then the solution
alternates (player, opponent, player, ...)."""
import csv
import io
import json
import logging
import random
import threading
import time
from pathlib import Path

import chess
import zstandard

from . import db, engine, glicko
from .chesscore import REAL_THREAT, pv_san, wp
from .items import PROMPT, _gap, _step, _top, build_steps, hint_for, threat_step

log = logging.getLogger("lichess")

FILE_NAME = "lichess_db_puzzle.csv.zst"
# filtered import: well-established ratings, popular, often played, a range wide enough to grow in
MIN_RATING, MAX_RATING, MAX_RD, MIN_POP, MIN_PLAYS = 500, 2000, 85, 90, 2000

TOL = 1.0                      # another move is accepted if it keeps the solution's win% within this (or also mates)
WEAK_THEMES = ["hangingPiece", "trappedPiece", "pin", "quietMove", "mateIn1", "defensiveMove", "fork",
               "discoveredAttack"]                                   # SPEC §8
THREAT_THEMES = ["fork", "hangingPiece", "trappedPiece", "pin", "skewer", "discoveredAttack", "mateIn1",
                 "mateIn2", "attraction", "deflection", "doubleCheck"]
WINDOW = 150                   # puzzles are picked within ±WINDOW of the rating
POOL = {"puzzle": 30, "threat": 12}
LEVEL = {"easier": -200, "normal": 0, "harder": 200}     # what the player asked for, on top of the rating

# hint (a) from the puzzle's own themes (Lichess facts), most specific first
THEME_HINT = [
    ("mateIn1", "There is mate in one."),
    ("mateIn2", "There is a forced mate in two."),
    ("mateIn3", "There is a forced mate in three."),
    ("backRankMate", "Look at their back rank."),
    ("mate", "There is a forced mate."),
    ("fork", "One piece can attack two things at once."),
    ("skewer", "Look along a line: something valuable stands in front of something else."),
    ("pin", "Something is pinned, or can be pinned."),
    ("discoveredAttack", "Moving one piece can uncover an attack by another."),
    ("doubleCheck", "Two pieces can give check at once."),
    ("trappedPiece", "One of their pieces has nowhere to go."),
    ("hangingPiece", "Something is not defended."),
    ("deflection", "Pull a defender away from what it guards."),
    ("attraction", "Lure a piece onto a bad square."),
    ("defensiveMove", "First deal with your opponent's threat."),
    ("promotion", "A pawn can promote."),
    ("advancedPawn", "An advanced pawn is the key."),
    ("quietMove", "The key move is quiet: no check and no capture."),
    ("sacrifice", "Be ready to give up material."),
]


# ---------------------------------------------------------------------------------------------------- import
def source_file() -> Path | None:
    for d in (db.DATA / "lichess", db.ROOT / "data" / "lichess"):
        if (d / FILE_NAME).exists():
            return d / FILE_NAME
    return None


def keep(row: list[str]) -> bool:
    try:
        rating, rd, pop, plays = int(row[3]), int(row[4]), int(row[5]), int(row[6])
    except (ValueError, IndexError):
        return False
    return MIN_RATING <= rating <= MAX_RATING and rd <= MAX_RD and pop >= MIN_POP and plays >= MIN_PLAYS


def import_rows(lines, batch: int = 5000) -> int:
    """Import CSV lines (header first). Returns the number of puzzles stored."""
    r = csv.reader(lines)
    header = next(r)
    if header[:3] != ["PuzzleId", "FEN", "Moves"]:
        raise ValueError(f"not a Lichess puzzle CSV: {header[:3]}")
    n = 0
    buf = []

    def flush():
        with db.tx() as con:
            con.executemany("""INSERT OR IGNORE INTO lichess_puzzles(id, fen, moves, rating, rd, popularity, plays,
                               themes, opening) VALUES(?,?,?,?,?,?,?,?,?)""", buf)
        buf.clear()

    for row in r:
        if not keep(row):
            continue
        buf.append((row[0], row[1], row[2], int(row[3]), int(row[4]), int(row[5]), int(row[6]), row[7],
                    row[9] if len(row) > 9 else ""))
        n += 1
        if len(buf) >= batch:
            flush()
    if buf:
        flush()
    return n


def import_file(path: Path | None = None) -> int:
    path = path or source_file()
    if path is None:
        raise FileNotFoundError(FILE_NAME)
    t = time.time()
    with path.open("rb") as f, zstandard.ZstdDecompressor().stream_reader(f, read_across_frames=True) as z:
        n = import_rows(io.TextIOWrapper(z, encoding="utf-8", newline=""))
    db.set_setting("lichess_imported", {"ts": time.time(), "count": n, "file": path.name})
    log.info("imported %d Lichess puzzles in %.0f s", n, time.time() - t)
    return n


def count() -> int:
    return db.one("SELECT COUNT(*) n FROM lichess_puzzles")["n"]


# ---------------------------------------------------------------------------------------------------- ratings
def rating(cat: str) -> dict:
    r = db.one("SELECT * FROM ratings WHERE category=?", cat)
    if r is None:
        return {"category": cat, "r": glicko.START[0], "rd": glicko.START[1], "vol": glicko.START[2], "games": 0}
    n = db.one("SELECT COUNT(*) n FROM rating_log WHERE category=?", cat)["n"]
    return dict(r) | {"games": n}


def update_rating(cat: str, opp: float, opp_rd: float, score: float, item_id: int | None, now: float) -> dict:
    cur = rating(cat)
    r, rd, vol = glicko.rate(cur["r"], cur["rd"], cur["vol"], [(opp, opp_rd, score)])
    rd = max(rd, glicko.MIN_RD)
    db.ex("""INSERT INTO ratings(category, r, rd, vol) VALUES(?,?,?,?)
             ON CONFLICT(category) DO UPDATE SET r=excluded.r, rd=excluded.rd, vol=excluded.vol""", cat, r, rd, vol)
    db.ex("""INSERT INTO rating_log(ts, category, item_id, before, after, rd, score, opp) VALUES(?,?,?,?,?,?,?,?)""",
          now, cat, item_id, cur["r"], r, rd, score, opp)
    return {"category": cat, "before": round(cur["r"]), "after": round(r), "rd": round(rd)}


def ratings() -> dict:
    return {c: {k: (round(v) if isinstance(v, float) else v) for k, v in rating(c).items()}
            for c in ("overall", "threat", "conversion")}


# ---------------------------------------------------------------------------------------------------- items
def _hint(themes: list[str], board: chess.Board, sol: chess.Move) -> dict:
    text = next((h for t, h in THEME_HINT if t in themes), None)
    if text is None:
        text = ("Look at checks." if board.gives_check(sol) else
                "Something can be taken." if board.is_capture(sol) else
                "Find the move that changes the position the most.")
    return {"category": text, "from": chess.square_name(sol.from_square)}


def build_puzzle(p: dict, nodes: int) -> dict | None:
    """A general puzzle: the opponent's first move is shown, then every player move is a step."""
    moves = p["moves"].split()
    b = chess.Board(p["fen"])
    m0 = chess.Move.from_uci(moves[0])
    if m0 not in b.legal_moves or len(moves) < 2:
        return None
    intro = {"fen": b.fen(), "uci": moves[0], "san": b.san(m0)}
    prev_fen = b.fen()
    b.push(m0)
    last = moves[0]
    themes = p["themes"].split()
    side = "w" if b.turn else "b"
    steps = []
    for k in range(1, len(moves), 2):
        sol = chess.Move.from_uci(moves[k])
        if sol not in b.legal_moves:
            return None
        lines = engine.analyse(b, nodes, 3)
        if not lines:
            return None
        top = _top(b, lines)
        st = _step(b.fen(), top, last, prev_fen)
        s = next((t for t in top if t["uci"] == sol.uci()), None)
        if s is None:
            l = engine.eval_move(b, sol, nodes)
            s = {"wp": round(wp(l["cp"]), 1), "mate": l.get("mate")}
        alts = []
        for t in top:
            if t["uci"] == sol.uci():
                continue
            if s["mate"] and s["mate"] > 0:
                if t["mate"] and 0 < t["mate"] <= s["mate"]:
                    alts.append(t["uci"])
            elif t["wp"] >= s["wp"] - TOL:
                alts.append(t["uci"])
        st.update(good=[sol.uci()] + alts, best=sol.uci(), best_san=b.san(sol),
                  best_line=pv_san(b, moves[k:], 10), tol=TOL)
        if k == 1:
            hint = _hint(themes, b, sol)
        b.push(sol)
        if k + 1 < len(moves):
            rep = chess.Move.from_uci(moves[k + 1])
            st["reply"], st["reply_san"] = rep.uci(), b.san(rep)
            prev_fen = b.fen()
            b.push(rep)
            last = rep.uci()
        steps.append(st)
    return {
        "kind": "puzzle", "prompt": f"Find the best move for {'White' if side == 'w' else 'Black'}.", "side": side,
        "steps": steps, "hint": hint, "crit": False, "tactical": True, "speed_target": 30,
        "source": {"lichess": p["id"], "rating": p["rating"], "rd": p["rd"], "themes": themes, "intro": intro},
    }


def build_threat(p: dict, nodes: int, tnodes: int) -> dict | None:
    """A threat drill from a puzzle: the puzzle position with the turn given back to the side that just blundered.
    Kept only when the null-move test finds a concrete threat (≥ 15) and the puzzle's own first move is among
    the moves that count as the threat."""
    moves = p["moves"].split()
    b = chess.Board(p["fen"])
    m0 = chess.Move.from_uci(moves[0])
    if m0 not in b.legal_moves or len(moves) < 2:
        return None
    b.push(m0)
    tb = b.copy(stack=False)
    tb.turn = not tb.turn
    tb.ep_square = None
    if not tb.is_valid() or tb.is_game_over():
        return None
    lines = engine.analyse(tb, nodes, 3)
    if not lines:
        return None
    top = _top(tb, lines)
    row = {"fen": tb.fen(), "top": top, "wp_before": top[0]["wp"], "gap": _gap(top)}
    t = threat_step(row, tnodes)
    if t is None or moves[1] not in t["accepted"] or t["top_gain"] < REAL_THREAT:
        return None
    steps = build_steps(row, None, nodes)
    return {
        "kind": "threat", "prompt": PROMPT["threat"], "side": "w" if tb.turn else "b",
        "steps": steps, "hint": hint_for(row, steps), "crit": True, "tactical": True, "speed_target": 20,
        "threat": t, "step2_prompt": "Now stop it.",
        "source": {"lichess": p["id"], "rating": p["rating"], "rd": p["rd"], "themes": p["themes"].split()},
    }


# ---------------------------------------------------------------------------------------------------- pools
_lock = threading.Lock()


def _pick(kind: str, n: int) -> list[dict]:
    """Unused puzzles near the rating; 70% from the trained themes."""
    r = rating("threat" if kind == "threat" else "overall")["r"]
    if kind == "puzzle":
        r += LEVEL.get(db.get_setting("puzzle_level"), 0)
    themes = THREAT_THEMES if kind == "threat" else WEAK_THEMES
    out: dict[str, dict] = {}
    for _ in range(n * 6):
        if len(out) >= n:
            break
        theme = random.choice(themes) if (kind == "threat" or random.random() < 0.7) else None
        x = r + random.uniform(-WINDOW, WINDOW)
        sql = """SELECT * FROM lichess_puzzles WHERE rating >= ? AND rating <= ?
                 AND id NOT IN (SELECT id FROM lp_used WHERE kind=?)"""
        args: list = [round(x), round(r + WINDOW), kind]
        if theme:
            sql += " AND (' ' || themes || ' ') LIKE ?"
            args.append(f"% {theme} %")
        rows = db.q(sql + " ORDER BY rating LIMIT 25", *args)
        rows = [dict(x) for x in rows if x["id"] not in out]
        if rows:
            p = random.choice(rows)
            out[p["id"]] = p
    return list(out.values())


def pool_size(kind: str) -> int:
    return db.one("""SELECT COUNT(*) n FROM items i JOIN cards c ON c.item_id=i.id
                     WHERE i.kind=? AND i.game_id IS NULL AND c.box=0 AND c.suspended=0
                       AND NOT EXISTS (SELECT 1 FROM attempts a WHERE a.item_id=i.id)""", kind)["n"]


def fill(kind: str, want: int) -> int:
    """Build puzzles of this kind until `want` are ready and unseen. Returns how many were added."""
    if not count():
        return 0
    with _lock:
        need = want - pool_size(kind)
        if need <= 0:
            return 0
        nodes = int(db.get_setting("analysis_nodes"))
        tnodes = int(db.get_setting("threat_nodes"))
        added = 0
        for _ in range(4):                    # threat drills are often rejected: try a few rounds
            cands = _pick(kind, need * (3 if kind == "threat" else 1))
            if not cands:
                break
            build = (lambda p: (p, build_threat(p, nodes, tnodes))) if kind == "threat" else \
                    (lambda p: (p, build_puzzle(p, nodes)))
            built = engine.map_parallel(build, cands)
            now = time.time()
            with db.tx() as con:
                for p, data in built:
                    item_id = None
                    if data is not None and added < need:
                        cur = con.execute("""INSERT INTO items(kind, fen, data, game_id, ply, created)
                                             VALUES(?,?,?,NULL,NULL,?) ON CONFLICT(kind, fen) DO NOTHING""",
                                          (kind, data["steps"][0]["fen"], json.dumps(data), now))
                        if cur.rowcount:
                            item_id = cur.lastrowid
                            con.execute("INSERT OR IGNORE INTO cards(item_id, box, due) VALUES(?, 0, ?)", (item_id, now))
                            added += 1
                    con.execute("INSERT OR IGNORE INTO lp_used(id, kind, item_id) VALUES(?,?,?)",
                                (p["id"], kind, item_id))
            need_left = want - pool_size(kind)
            if need_left <= 0:
                break
            need = need_left
        log.info("lichess %s pool: +%d", kind, added)
        return added


def new_level() -> None:
    """The puzzles waiting were picked for the old level: those never tried step aside and others are built."""
    db.ex("""UPDATE cards SET suspended=1 WHERE box=0 AND item_id IN (SELECT i.id FROM items i WHERE i.kind='puzzle' AND i.game_id IS NULL
             AND NOT EXISTS (SELECT 1 FROM attempts a WHERE a.item_id=i.id))""")
    threading.Thread(target=lambda: fill("puzzle", POOL["puzzle"]), daemon=True).start()


def ensure(kinds: list[str], sync_min: int = 4) -> None:
    """Make sure a few puzzles are ready now; build the rest of the pool in the background."""
    ks = [k for k in kinds if k in POOL]
    if not ks or not count():
        return
    for k in ks:
        if k == "puzzle" and pool_size(k) < sync_min:
            fill(k, sync_min)
    threading.Thread(target=lambda: [fill(k, POOL[k]) for k in ks], daemon=True).start()


def startup() -> None:
    """Import the puzzle file on first run (background), then prepare the pools."""
    def run():
        try:
            if not count() and source_file():
                import_file()
            for k in POOL:
                fill(k, POOL[k])
        except Exception:
            log.exception("lichess startup failed")
    threading.Thread(target=run, daemon=True).start()
