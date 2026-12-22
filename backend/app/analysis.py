"""Analyse one game: engine lines for every position, threats before my moves, per-move classes."""
import io
import json
import time

import chess
import chess.pgn

from . import db, engine
from .chesscore import classify, criticality, hanging, needs_explaining, pv_san, wp

MULTIPV = 4


def _terminal_cp(board: chess.Board) -> int | None:
    """Score for the side to move in a finished position."""
    if board.is_checkmate():
        return -engine.MATE
    if board.is_game_over(claim_draw=False):
        return 0
    return None


def load_game(pgn_text: str) -> tuple[chess.pgn.Game, list[chess.pgn.ChildNode]]:
    g = chess.pgn.read_game(io.StringIO(pgn_text))
    return g, list(g.mainline())


def analyse_game(game_id: str, progress=None) -> dict:
    row = db.one("SELECT * FROM games WHERE id=?", game_id)
    if row is None:
        raise KeyError(game_id)
    nodes = int(db.get_setting("analysis_nodes"))
    tnodes = int(db.get_setting("threat_nodes"))
    me = chess.WHITE if row["my_color"] == "w" else chess.BLACK
    game, mainline = load_game(row["pgn"])
    boards = [game.board()]
    for n in mainline:
        b = boards[-1].copy(stack=False)
        b.push(n.move)
        boards.append(b)

    # 1. engine lines for every position (parallel, cached)
    def ana(b):
        return engine.analyse(b, nodes, MULTIPV)
    lines = engine.map_parallel(ana, boards)
    if progress:
        progress(0.7)

    # 2. null-move threats before my moves, and played-move scores where the move isn't in the top lines
    my_idx = [i for i in range(len(mainline)) if boards[i].turn == me]
    threats = dict(zip(my_idx, engine.map_parallel(lambda i: engine.threat(boards[i], tnodes), my_idx)))

    # 3. per-move rows
    base, inc = row["base"], row["inc"] or 0
    prev_clock = {chess.WHITE: base, chess.BLACK: base}
    rows = []
    for i, node in enumerate(mainline):
        b, after = boards[i], boards[i + 1]
        mover = b.turn
        top = lines[i]
        move = node.move
        uci = move.uci()
        san = b.san(move)
        best_cp = top[0]["cp"] if top else 0
        rank = next((k for k, l in enumerate(top) if l["pv"] and l["pv"][0] == uci), None)
        term = _terminal_cp(after)
        if rank is not None:
            played_cp = top[rank]["cp"]
        elif term is not None:
            played_cp = -term
        else:
            played_cp = -lines[i + 1][0]["cp"] if lines[i + 1] else 0
        # eval of the position after the move, mover POV (for the graph): the deeper look of the next position
        after_cp = -term if term is not None else (-lines[i + 1][0]["cp"] if lines[i + 1] else played_cp)
        wb, wa = wp(best_cp), wp(played_cp)
        loss = round(max(0.0, wb - wa), 1)
        is_best = rank == 0
        cls = classify(loss, is_best, rank)
        gap = round(wp(top[0]["cp"]) - wp(top[1]["cp"]), 1) if len(top) > 1 else (100.0 if top else None)

        clock = node.clock()
        spent = None
        if clock is not None and prev_clock[mover] is not None:
            spent = round(max(0.0, prev_clock[mover] - clock + inc), 1)
            prev_clock[mover] = clock
        elif clock is not None:
            prev_clock[mover] = clock

        sign = 1 if mover == chess.WHITE else -1
        r = {
            "ply": i, "move_no": b.fullmove_number, "color": "w" if mover == chess.WHITE else "b",
            "mine": mover == me, "san": san, "uci": uci, "fen": b.fen(),
            "clock": clock, "spent": spent,
            "eval_before": sign * best_cp, "eval_after": sign * after_cp,     # white POV, for the graph
            "cp_best": best_cp, "cp_played": played_cp,                       # mover POV
            "wp_before": round(wb, 1), "wp_after": round(wa, 1), "loss": loss,
            "cls": cls, "rank": rank, "gap": gap, "crit": criticality(gap),
            "explain": needs_explaining(cls, wb, wa),
            "top": [{"uci": l["pv"][0], "san": b.san(chess.Move.from_uci(l["pv"][0])), "cp": l["cp"],
                     "mate": l["mate"], "wp": round(wp(l["cp"]), 1), "line": pv_san(b, l["pv"], 10)}
                    for l in top if l["pv"]],
            "refutation": pv_san(after, lines[i + 1][0]["pv"], 10) if lines[i + 1] else [],
            "check": b.is_check(), "capture": b.is_capture(move), "gives_check": b.gives_check(move),
            "piece": chess.piece_name(b.piece_type_at(move.from_square)),
        }
        if mover == me:
            t = threats.get(i)
            if t and t["pv"]:
                nb = b.copy(stack=False)
                nb.push(chess.Move.null())
                # how much I'd lose if I passed: my win% now vs. after the opponent's free move
                gain = round(wb - wp(-t["cp"]), 1)
                r["threat"] = {"uci": t["pv"][0], "san": nb.san(chess.Move.from_uci(t["pv"][0])),
                               "gain": max(0.0, gain), "line": pv_san(nb, t["pv"], 8)}
            else:
                r["threat"] = None
            r["hang_mine_before"] = hanging(b, me)
            r["hang_opp_before"] = hanging(b, not me)
            r["hang_mine_after"] = hanging(after, me)
        rows.append(r)

    final = boards[-1]
    with db.tx() as con:
        con.execute("DELETE FROM moves WHERE game_id=?", (game_id,))
        con.executemany("INSERT INTO moves(game_id, ply, data) VALUES(?,?,?)",
                        [(game_id, r["ply"], json.dumps(r)) for r in rows])
        stats = game_stats(rows, me, final, row)
        con.execute("UPDATE games SET status='done', analysed_at=?, stats=? WHERE id=?",
                    (time.time(), json.dumps(stats), game_id))
    return stats


def game_stats(rows: list[dict], me: bool, final: chess.Board, game_row) -> dict:
    """Game-level summary. The deeper per-type statistics live in progress.py and read the move rows."""
    from .chesscore import accuracy_from_loss
    out = {}
    for side, key in ((True, "me"), (False, "opp")):
        mv = [r for r in rows if r["mine"] == side]
        counted = [r for r in mv if not (r["wp_before"] <= 10 and r["wp_after"] <= 10)]
        acc = (sum(accuracy_from_loss(r["loss"]) for r in counted) / len(counted)) if counted else None
        cnt = {}
        for r in mv:
            cnt[r["cls"]] = cnt.get(r["cls"], 0) + 1
        out[key] = {"accuracy": round(acc, 1) if acc is not None else None, "classes": cnt}
    mine = [r for r in rows if r["mine"]]
    out["max_wp"] = max((r["wp_before"] for r in mine), default=50.0)
    out["min_wp"] = min((r["wp_before"] for r in mine), default=50.0)
    out["thrown"] = out["max_wp"] >= 85 and game_row["result"] != "win"
    out["stalemate"] = final.is_stalemate()
    big = max(rows, key=lambda r: r["loss"] if r["mine"] else -1, default=None)
    out["biggest"] = {"ply": big["ply"], "san": big["san"], "loss": big["loss"]} if big and big["mine"] else None
    missed = 0
    for i, r in enumerate(rows[:-1]):
        if not r["mine"] and r["loss"] >= 20:
            nxt = rows[i + 1]
            if nxt["cls"] not in ("best", "good"):
                missed += 1
    out["missed_chances"] = missed
    return out
