"""Training items from analysed games (SPEC §6): own mistakes, missed chances, threat drills, quiet positions.

An item is a start position plus everything the puzzle player needs to judge answers without the engine in the
common case: the accepted (Good) moves per step, the opponent's replies for multi-move tactics, hints, and for
threat drills the set of opponent moves that count as "the threat"."""
import json
import time

import chess

from . import db, engine, facts, motifs
from .chesscore import NAME, REAL_THREAT, classify, hanging, pv_san, wp

MAX_STEPS = 4                 # my moves in one tactical line
THREAT_MARGIN = 5.0           # an opponent move counts as the threat if its gain is within this of the top threat
KINDS = ("own_mistake", "missed_chance", "threat", "quiet")
TACTICAL = ("own_mistake", "missed_chance", "threat")
PROMPT = {
    "own_mistake": "Find a better move",
    "missed_chance": "Your opponent just blundered. Punish it.",
    "threat": "What is your opponent threatening?",
    "quiet": "No tactics here. Find a good move.",
}


# ---------------------------------------------------------------------------------------------------- building
def good_moves(top: list[dict]) -> list[str]:
    """Moves among the engine's top lines that are Good (SPEC §2): within a few win% of the best."""
    if not top:
        return []
    bw = top[0]["wp"]
    return [t["uci"] for k, t in enumerate(top) if classify(round(bw - t["wp"], 1), k == 0, k) in ("best", "good")]


def _top(board: chess.Board, lines: list[dict]) -> list[dict]:
    return [{"uci": l["pv"][0], "san": board.san(chess.Move.from_uci(l["pv"][0])), "cp": l["cp"], "mate": l["mate"],
             "wp": round(wp(l["cp"]), 1), "line": pv_san(board, l["pv"], 10)} for l in lines if l["pv"]]


def _gap(top: list[dict]) -> float | None:
    return round(top[0]["wp"] - top[1]["wp"], 1) if len(top) > 1 else None


def _step(fen: str, top: list[dict], last: str | None, prev_fen: str | None) -> dict:
    return {"fen": fen, "top": [{k: t[k] for k in ("uci", "san", "wp", "mate")} for t in top],
            "good": good_moves(top), "best": top[0]["uci"], "best_san": top[0]["san"], "best_line": top[0]["line"],
            "gap": _gap(top), "last": last, "prev_fen": prev_fen, "reply": None, "reply_san": None}


def build_steps(row: dict, prev: dict | None, nodes: int) -> list[dict]:
    """The first step is the game position; while the next move after the best line is critical (gap ≥ 15),
    the opponent's best reply is played and another step follows."""
    steps = [_step(row["fen"], row["top"], prev["uci"] if prev else None, prev["fen"] if prev else None)]
    if (row.get("gap") or 0) < REAL_THREAT:
        return steps
    while len(steps) < MAX_STEPS:
        st = steps[-1]
        b = chess.Board(st["fen"])
        b.push(chess.Move.from_uci(st["best"]))
        if b.is_game_over():
            break
        rl = engine.analyse(b, nodes, 1)
        if not rl or not rl[0]["pv"]:
            break
        reply = chess.Move.from_uci(rl[0]["pv"][0])
        reply_san = b.san(reply)
        before_reply = b.fen()
        b.push(reply)
        if b.is_game_over() or b.legal_moves.count() < 2:
            break
        top = _top(b, engine.analyse(b, nodes, 4))
        gap = _gap(top)
        if not top or gap is None or gap < REAL_THREAT:
            break
        st["reply"], st["reply_san"] = reply.uci(), reply_san
        steps.append(_step(b.fen(), top, reply.uci(), before_reply))
    return steps


def _concrete_threat(row: dict) -> bool:
    nb = chess.Board(row["fen"])
    nb.push(chess.Move.null())
    t = engine.threat(chess.Board(row["fen"]), int(db.get_setting("threat_nodes")))
    return bool(t) and facts.real_threat(nb, row["threat"]["line"], t["cp"], int(db.get_setting("threat_nodes")))[0]


MOTIF_HINT = {
    "fork": "Look for a fork.",
    "skewer": "Look for a skewer.",
    "discovered_attack": "Look for a discovered attack.",
    "back_rank_mate": "Look at the back rank.",
}


def hint_for(row: dict, steps: list[dict]) -> dict:
    """Hint (a): the category of the idea, from facts only; hint (b) is the piece, hint (c) the move."""
    b = chess.Board(steps[0]["fen"])
    me = b.turn
    best = chess.Move.from_uci(steps[0]["best"])
    top0 = row["top"][0]
    text = None
    if top0.get("mate") and top0["mate"] > 0:
        text = f"There is a forced mate (in {top0['mate']})."
    elif row.get("threat") and row["threat"]["gain"] >= REAL_THREAT and _concrete_threat(row):
        text = "Your opponent has a threat. What does their last move want?"
    if text is None:
        walk = motifs.walk_line(b, top0["line"][:2])
        for m in (walk[0]["motifs"] if walk else []):
            by = m.get("by")
            if m["type"] in MOTIF_HINT and (by is None or by["color"] == ("White" if me else "Black")):
                text = MOTIF_HINT[m["type"]]
                break
    if text is None:
        if b.gives_check(best):
            text = "Look at checks."
        elif b.is_capture(best):
            text = "Something can be taken."
        elif hanging(b, not me):
            text = "One of their pieces is not defended well enough."
        elif hanging(b, me):
            text = "One of your pieces is in danger."
        else:
            text = "No tactic here: find the move that improves your position the most."
    return {"category": text, "from": chess.square_name(best.from_square)}


def plan_facts(fen: str) -> dict:
    """Shown after a quiet position: open files, pawn breaks, the least active piece (by mobility)."""
    b = chess.Board(fen)
    me = b.turn
    files = []
    for f in range(8):
        mine = any(b.piece_at(chess.square(f, r)) == chess.Piece(chess.PAWN, me) for r in range(8))
        theirs = any(b.piece_at(chess.square(f, r)) == chess.Piece(chess.PAWN, not me) for r in range(8))
        if not mine:
            files.append({"file": "abcdefgh"[f], "open": not theirs})
    breaks = []
    for m in b.legal_moves:
        if b.piece_type_at(m.from_square) != chess.PAWN:
            continue
        a = b.copy(stack=False)
        a.push(m)
        hits = [s for s in a.attacks(m.to_square) if a.piece_at(s) == chess.Piece(chess.PAWN, not me)]
        if hits or b.is_capture(m):
            breaks.append(b.san(m))
    pieces = []
    for s, p in b.piece_map().items():
        if p.color == me and p.piece_type not in (chess.PAWN, chess.KING):
            mob = sum(1 for m in b.legal_moves if m.from_square == s)
            pieces.append((mob, NAME[p.piece_type], chess.square_name(s)))
    pieces.sort()
    least = {"piece": pieces[0][1], "square": pieces[0][2], "moves": pieces[0][0]} if pieces else None
    return {"open_files": [f["file"] for f in files if f["open"]],
            "half_open_files": [f["file"] for f in files if not f["open"]],
            "pawn_breaks": breaks[:6], "least_active": least}


def threat_step(row: dict, tnodes: int) -> dict | None:
    """Step 1 of a threat drill: the null-move position, with every opponent move that counts as the threat."""
    b = chess.Board(row["fen"])
    nb = b.copy(stack=False)
    nb.push(chess.Move.null())
    if not nb.is_valid() or nb.is_game_over():
        return None
    lines = engine.analyse(nb, tnodes, 4)
    my_wp = row["wp_before"]
    cands = []
    for l in lines:
        if not l["pv"]:
            continue
        m = chess.Move.from_uci(l["pv"][0])
        line = pv_san(nb, l["pv"], 8)
        gain = round(max(0.0, my_wp - wp(-l["cp"])), 1)
        real, follow = facts.real_threat(nb, line, l["cp"], tnodes) if gain >= REAL_THREAT - THREAT_MARGIN else (False, None)
        cands.append({"uci": m.uci(), "san": nb.san(m), "gain": gain, "line": line, "concrete": real,
                      "follow_up": follow[:3] if follow else None})
    real = [c for c in cands if c["concrete"]]
    if not real:
        return None
    top = max(c["gain"] for c in real)
    if top < REAL_THREAT:
        return None
    return {"fen": nb.fen(), "my_wp": my_wp, "top_gain": top, "cands": cands,
            "accepted": [c["uci"] for c in real if c["gain"] >= top - THREAT_MARGIN]}


def _quiet(r: dict) -> bool:
    return (not r.get("hang_mine_before") and not r.get("hang_opp_before") and not r.get("check")
            and not (r.get("threat") and r["threat"]["gain"] >= REAL_THREAT) and (r.get("gap") or 0) < REAL_THREAT)


def candidates(rows: list[dict]) -> list[tuple[str, int]]:
    """(kind, index of the row whose position is trained)."""
    out = []
    taken = set()
    for i, r in enumerate(rows):
        if r["mine"] or r["loss"] < 20 or i + 1 >= len(rows):
            continue
        nxt = rows[i + 1]
        if nxt["mine"] and nxt["cls"] not in ("best", "good") and nxt["loss"] >= 5 and nxt["top"]:
            out.append(("missed_chance", i + 1))
            taken.add(i + 1)
    for i, r in enumerate(rows):
        if not r["mine"] or not r["top"] or i in taken:
            continue
        if r["wp_before"] > 10 and 5 <= r["loss"] < 20 and _quiet(r):
            out.append(("quiet", i))
        elif r["wp_before"] > 10 and r["loss"] >= 10:
            out.append(("own_mistake", i))
    for i, r in enumerate(rows):
        if r["mine"] and r["top"] and r.get("threat") and r["threat"]["gain"] >= REAL_THREAT:
            out.append(("threat", i))
    return out


def build_item(kind: str, rows: list[dict], i: int, game: dict, nodes: int, tnodes: int) -> dict | None:
    r = rows[i]
    prev = rows[i - 1] if i > 0 else None
    steps = build_steps(r, prev, nodes) if kind in TACTICAL else build_steps({**r, "gap": 0}, prev, nodes)
    data = {
        "kind": kind, "prompt": PROMPT[kind], "side": "w" if chess.Board(r["fen"]).turn else "b",
        "steps": steps, "hint": hint_for(r, steps),
        "crit": r.get("crit") == "critical", "tactical": kind in TACTICAL,
        "speed_target": 20 if kind in TACTICAL else 45,
        "source": {"game_id": game["id"], "ply": r["ply"], "played": r["san"], "played_uci": r["uci"],
                   "cls": r["cls"], "loss": r["loss"], "wp_before": r["wp_before"],
                   "opponent": game["black"] if game["my_color"] == "w" else game["white"],
                   "date": game["end_time"], "time_class": game["time_class"], "result": game["result"],
                   "move_no": r["move_no"]},
    }
    if kind == "missed_chance" and prev:
        data["source"]["their_blunder"] = prev["san"]
        data["source"]["their_loss"] = prev["loss"]
    if kind == "quiet":
        data["plan"] = plan_facts(r["fen"])
    if kind == "threat":
        t = threat_step(r, tnodes)
        if t is None:
            return None
        data["threat"] = t
        data["step2_prompt"] = "Now stop it."
    return data


def extract_game(game_id: str) -> int:
    """Build all training items for one analysed game. Returns how many were added."""
    g = db.one("SELECT * FROM games WHERE id=?", game_id)
    if not g or g["status"] != "done":
        return 0
    game = dict(g)
    rows = [json.loads(x["data"]) for x in db.q("SELECT data FROM moves WHERE game_id=? ORDER BY ply", game_id)]
    nodes = int(db.get_setting("analysis_nodes"))
    tnodes = int(db.get_setting("threat_nodes"))
    cands = candidates(rows)
    built = engine.map_parallel(lambda c: (c, build_item(c[0], rows, c[1], game, nodes, tnodes)), cands)
    now = time.time()
    added = 0
    with db.tx() as con:
        for (kind, i), data in built:
            if data is None:
                continue
            cur = con.execute("""INSERT INTO items(kind, fen, data, game_id, ply, created) VALUES(?,?,?,?,?,?)
                                 ON CONFLICT(kind, fen) DO NOTHING""",
                              (kind, rows[i]["fen"], json.dumps(data), game_id, rows[i]["ply"], game["end_time"] or now))
            if cur.rowcount:
                con.execute("INSERT OR IGNORE INTO cards(item_id, box, due) VALUES(?, 0, ?)", (cur.lastrowid, now))
                added += 1
    return added
