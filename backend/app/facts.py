"""Fact packs: everything Claude is allowed to say about a move, computed from the engine and python-chess.

build(fen, uci, ...) works for any position (game moves and wrong tries in puzzles). It returns a dict that is
both shown in the UI and sent to Claude. template(facts) turns it into plain sentences, correct by construction.
"""
import chess

from . import db, engine, motifs
from .chesscore import NAME, VALUE, classify, criticality, hanging, pv_san, wp

VERSION = 5     # 5: only concrete threats count (motifs.concrete)
COLOR = {True: "White", False: "Black"}


def _line_lines(board: chess.Board, nodes: int):
    return engine.analyse(board, nodes, 4)


def _mat_word(n: int) -> str:
    n = abs(n)
    return {1: "a pawn", 2: "two pawns", 3: "a piece (3 pawns' worth)", 5: "a rook (5)", 9: "the queen (9)"}.get(
        n, f"{n} pawns' worth of material")


FOLLOW_UP_GAIN = 10.0


def real_threat(nb: chess.Board, line: list[str], cp: int, tnodes: int) -> tuple[bool, list[str] | None]:
    """nb: the null-move position (the threatening side to move); line: the threat line; cp: its score for the
    threatening side. A threat is real when it is concrete (motifs.concrete), or when it prepares something concrete:
    if the defender passes once more, the follow-up is concrete and gains at least FOLLOW_UP_GAIN more.
    Returns (real, follow-up line or None)."""
    if not line:
        return False, None
    if motifs.concrete(nb, line):
        return True, None
    b2 = nb.copy(stack=False)
    b2.push(nb.parse_san(line[0]))
    t2 = engine.threat(b2, tnodes)
    if not t2 or not t2.get("pv"):
        return False, None
    nb2 = b2.copy(stack=False)
    nb2.push(chess.Move.null())
    follow = pv_san(nb2, t2["pv"], 6)
    if follow and motifs.concrete(nb2, follow) and wp(t2["cp"]) - wp(cp) >= FOLLOW_UP_GAIN:
        return True, follow
    return False, None


def build(fen: str, uci: str, last_move_uci: str | None = None, row: dict | None = None) -> dict:
    nodes = int(db.get_setting("analysis_nodes"))
    tnodes = int(db.get_setting("threat_nodes"))
    b = chess.Board(fen)
    me = b.turn
    move = chess.Move.from_uci(uci)
    san = b.san(move)
    after = b.copy(stack=False)
    after.push(move)

    top = _line_lines(b, nodes)
    rank = next((k for k, l in enumerate(top) if l["pv"] and l["pv"][0] == uci), None)
    played = top[rank] if rank is not None else engine.eval_move(b, move, nodes)
    best = top[0] if top else played
    wb, wa = wp(best["cp"]), wp(played["cp"])
    loss = round(max(0.0, wb - wa), 1)
    cls = classify(loss, rank == 0, rank)
    if row and row.get("known"):
        # a game move: keep the numbers the review already shows (same analysis, no second estimate)
        k = row["known"]
        wb, wa, loss, cls = k["wp_before"], k["wp_after"], k["loss"], k["cls"]
    gap = round(wp(top[0]["cp"]) - wp(top[1]["cp"]), 1) if len(top) > 1 else None

    # refutation: the opponent's best line after the played move
    after_lines = _line_lines(after, nodes) if not after.is_game_over() else []
    ref_pv = after_lines[0]["pv"] if after_lines else []
    ref_san = pv_san(after, ref_pv, 10)
    ref_steps = motifs.walk_line(after, ref_san)

    # best line
    best_uci = best["pv"][0] if best.get("pv") else None
    best_san = pv_san(b, best.get("pv", []), 10)
    best_steps = motifs.walk_line(b, best_san)

    # the threat that was on the board before the move (null-move test)
    threat = None
    t = engine.threat(b, tnodes)
    if t and t.get("pv"):
        nb = b.copy(stack=False)
        nb.push(chess.Move.null())
        tsan = pv_san(nb, t["pv"], 8)
        gain = round(max(0.0, wb - wp(-t["cp"])), 1)
        real, follow = real_threat(nb, tsan, t["cp"], tnodes) if gain >= 10 and tsan else (False, None)
        if real:
            tm = nb.parse_san(tsan[0])
            threat = {"move": tsan[0], "line": tsan, "gain": gain, "follow_up": follow[:3] if follow else None,
                      "piece": NAME[nb.piece_type_at(tm.from_square)], "from": chess.square_name(tm.from_square),
                      "to": chess.square_name(tm.to_square),
                      "captures": motifs.pdesc(nb, tm.to_square) if nb.piece_at(tm.to_square) else None,
                      "steps": motifs.walk_line(nb, tsan[:4]),
                      "answered": bool(ref_san) and ref_san[0] != tsan[0],
                      "executed": bool(ref_san) and ref_san[0] == tsan[0]}

    # what the best move threatens next (null-move after it)
    best_threat = None
    if best_uci:
        ab = b.copy(stack=False)
        ab.push(chess.Move.from_uci(best_uci))
        bt = engine.threat(ab, tnodes)
        if bt and bt.get("pv"):
            nb = ab.copy(stack=False)
            nb.push(chess.Move.null())
            bsan = pv_san(nb, bt["pv"], 6)
            # bt is from my POV again (it's my move after the null move); gain = my win% if they pass − now
            g = round(wp(bt["cp"]) - wp(best["cp"]), 1)
            if g >= 10 and bsan:
                best_threat = {"move": bsan[0], "line": bsan, "gain": g}

    # what the opponent's last move changed
    last = None
    if last_move_uci:
        try:
            # rebuild the position before the opponent's move is not possible from the FEN alone; the caller passes
            # the previous FEN when it has one (row['prev_fen'])
            if row and row.get("prev_fen"):
                pb = chess.Board(row["prev_fen"])
                lm = chess.Move.from_uci(last_move_uci)
                last = {"move": pb.san(lm), "piece": NAME[pb.piece_type_at(lm.from_square)],
                        "to": chess.square_name(lm.to_square),
                        "now_attacks": motifs.new_attacks(pb, b, not me)}
        except (ValueError, AttributeError):
            last = None

    cap = b.piece_at(move.to_square)
    my_capture = VALUE[cap.piece_type] if cap else (1 if b.is_en_passant(move) else 0)
    reply_to = after.parse_san(ref_san[0]).to_square if ref_san else None
    facts = {
        "version": VERSION,
        "side": COLOR[me],
        "move": {"san": san, "uci": uci, "class": cls, "win_before": round(wb), "win_after": round(wa),
                 "loss": loss, "piece": NAME[b.piece_type_at(move.from_square)],
                 "from": chess.square_name(move.from_square), "to": chess.square_name(move.to_square),
                 "captures": motifs.pdesc(b, move.to_square) if b.piece_at(move.to_square) else None,
                 "gives_check": b.gives_check(move), "rank_among_top": rank},
        "criticality": criticality(gap), "gap": gap,
        "in_check": b.is_check(),
        "last_opponent_move": last,
        "threat_before": threat,
        "hanging_before": {"mine": hanging(b, me), "theirs": hanging(b, not me)},
        "hanging_after": {"mine": hanging(after, me)},
        "defenders_removed": motifs.defenders_removed(b, move),
        "gave_up_reply_square": motifs.squares_given_up(b, move, reply_to),
        "pins_after": motifs.pins(after, me),
        "trapped_after": motifs.trapped(after, me),
        "refutation": {"line": ref_san, "steps": ref_steps,
                       "material_change_for_me": (-(ref_steps[-1]["material"]) if ref_steps else 0) + my_capture,
                       "mate_in": after_lines[0]["mate"] if after_lines and (after_lines[0]["mate"] or 0) > 0 else None},
        "best": {"san": best_san[0] if best_san else None, "uci": best_uci, "line": best_san,
                 "win": round(wb), "steps": best_steps,
                 "material_change_for_me": best_steps[-1]["material"] if best_steps else 0,
                 "mate_in": best["mate"] if best.get("mate") and best["mate"] > 0 else None,
                 "threatens_next": best_threat},
        "good_alternatives": [{"san": pv_san(b, l["pv"], 1)[0], "win": round(wp(l["cp"]))}
                              for l in top[1:] if l["pv"] and wb - wp(l["cp"]) <= 5 and l["pv"][0] != uci],
    }
    facts["kind"] = kind_of(facts)
    return facts


def kind_of(f: dict) -> str:
    """Error type, matching REPORT.md's classes."""
    t = f["threat_before"]
    if f["in_check"]:
        return "in_check"
    if f["refutation"]["mate_in"]:
        return "allowed_mate"
    if t and t["gain"] >= 15:
        return "threat_ignored" if t["executed"] else "wrong_fix"
    if f["trapped_after"]:
        return "trapped_piece"
    if f["hanging_after"]["mine"]:
        return "hung_piece"
    steps = f["refutation"]["steps"]
    if any(m["type"] == "fork" for s in steps[:3] for m in s["motifs"]):
        return "fork"
    if any(m["type"] in ("pin", "skewer", "discovered_attack") for s in steps[:3] for m in s["motifs"]):
        return "pin_skewer_discovery"
    if f["best"]["material_change_for_me"] >= 2 and f["refutation"]["material_change_for_me"] > -2:
        return "missed_win"
    return "positional"


# ---------------------------------------------------------------- template text (no Claude)
def _p(d: dict) -> str:
    return f"{d['piece']} on {d['square']}"


def template(f: dict) -> dict:
    mv = f["move"]["san"]
    ref = f["refutation"]
    best = f["best"]
    why, notice, does = [], [], []

    t = f["threat_before"]
    if t and t["gain"] >= 15:
        what = f" taking your {t['captures']['piece']} on {t['captures']['square']}" if t["captures"] else ""
        if not what and t.get("follow_up"):
            what = f", with {t['follow_up'][0]} to follow"
        if t["executed"]:
            why.append(f"Your opponent already threatened {t['move']}{what}, and {mv} did nothing about it: "
                       f"they play {t['move']} now.")
        else:
            why.append(f"Your opponent threatened {t['move']}{what}. {mv} doesn't solve the problem.")
    for tr in f["trapped_after"]:
        why.append(f"After {mv}, your {_p(tr['piece'])} has no safe square left.")
    if f["defenders_removed"]:
        names = ", ".join(_p(d) for d in f["defenders_removed"])
        why.append(f"{mv} takes away the only defender of your {names}.")
    elif f["hanging_after"]["mine"] and not f["trapped_after"]:
        h = f["hanging_after"]["mine"][0]
        why.append(f"After {mv}, your {h['piece']} on {h['square']} can be taken"
                   f"{' (it has no defender)' if not h['defenders'] else ' by a cheaper piece'}.")
    if ref["line"]:
        first = ref["steps"][0] if ref["steps"] else None
        s = f"The answer is {ref['line'][0]}"
        if first and first["captures"]:
            s += f", taking your {first['captures']['piece']} on {first['captures']['square']}"
        elif first and first["check"]:
            s += " with check"
        for m in (first["motifs"] if first else []):
            if m["type"] == "fork":
                s += f": a fork of your {' and '.join(_p(x) for x in m['targets'])}"
            elif m["type"] == "pin" and m["absolute"]:
                s += f", pinning your {_p(m['pinned'])} to the king"
            elif m["type"] == "trapped":
                s += f", and your {_p(m['piece'])} is trapped"
        why.append(s + ".")
        if ref["mate_in"]:
            why.append(f"It leads to mate in {ref['mate_in']}.")
        elif ref["material_change_for_me"] <= -1:
            why.append(f"After {' '.join(ref['line'])} you are {_mat_word(ref['material_change_for_me'])} down.")
    if not why:
        why.append(f"{mv} lets your win chance drop from {f['move']['win_before']}% to {f['move']['win_after']}%. "
                   "There is no immediate tactic: the position just gets worse.")

    # what to notice
    last = f.get("last_opponent_move")
    if last and last["now_attacks"]:
        notice.append(f"Their last move {last['move']} now attacks your "
                      f"{', '.join(_p(x) for x in last['now_attacks'])}. Ask what their move changed first.")
    if t and t["gain"] >= 15 and not (last and last["now_attacks"]):
        notice.append(f"Before moving, look for their threat: {t['move']}.")
    said = {x["square"] for x in (last["now_attacks"] if last else [])}
    if t and t["captures"]:
        said.add(t["captures"]["square"])
    loose = [h for h in f["hanging_before"]["mine"] if h["square"] not in said]
    if loose:
        h = loose[0]
        notice.append(f"Your {h['piece']} on {h['square']} was already loose.")
    if f["hanging_before"]["theirs"]:
        h = f["hanging_before"]["theirs"][0]
        notice.append(f"Their {h['piece']} on {h['square']} was loose: "
                      f"{'nothing defends it' if not h['defenders'] else 'a cheaper piece attacks it'}.")
    if f["gave_up_reply_square"] and ref["line"]:
        notice.append(f"Before moving your {f['move']['piece']}, check what it was guarding: it covered the square "
                      f"of {ref['line'][0]}.")
    if f["criticality"] == "critical":
        notice.append("Only one move keeps the balance here. A position like this deserves extra time.")

    # what the best move does
    if best["san"]:
        bs = best["steps"][0] if best["steps"] else None
        s = f"{best['san']}"
        if bs and bs["captures"]:
            s += f" takes the {bs['captures']['piece']} on {bs['captures']['square']}"
        elif bs and bs["check"]:
            s += " gives check"
        else:
            s += " is the best move"
        if t and t["gain"] >= 15 and best["san"] != mv:
            s += f" and deals with {t['move']}"
        does.append(s + ".")
        for m in (bs["motifs"] if bs else []):
            if m["type"] == "fork":
                does.append(f"It forks the {' and '.join(_p(x) for x in m['targets'])}.")
            elif m["type"] == "pin":
                does.append(f"It pins the {_p(m['pinned'])}" + (" to the king." if m["absolute"] else f" to the {_p(m['behind'])}."))
            elif m["type"] == "skewer":
                does.append(f"It skewers the {_p(m['front'])} and the {_p(m['behind'])}.")
            elif m["type"] == "discovered_attack":
                does.append(f"Moving it uncovers an attack by the {_p(m['by'])} on the {_p(m['target'])}.")
        if best["threatens_next"]:
            does.append(f"It threatens {best['threatens_next']['move']} next.")
        if best["mate_in"]:
            does.append(f"It mates in {best['mate_in']}: {' '.join(best['line'])}.")
        elif best["material_change_for_me"] >= 1:
            does.append(f"After {' '.join(best['line'])} you are {_mat_word(best['material_change_for_me'])} up.")
        does.append(f"It keeps a {best['win']}% win chance instead of {f['move']['win_after']}%.")
        if f["good_alternatives"]:
            does.append("Also good: " + ", ".join(a["san"] for a in f["good_alternatives"]) + ".")
    return {"why_not": " ".join(why), "what_to_notice": " ".join(notice), "what_best_does": " ".join(does)}


def template_why(f: dict) -> dict:
    """What a move is for, in the same fields as template(). `course` is what the opening course says about it."""
    m, best, says = f["move"], f["best"], f.get("course") or {}
    why = [says["note"]] if says.get("note") else []
    if m["captures"]:
        why.append(f"{m['san']} takes the {_p(m['captures'])}.")
    elif m["gives_check"]:
        why.append(f"{m['san']} gives check.")
    if f["threat_before"] and f["threat_before"]["gain"] >= 15 and not f["threat_before"]["executed"]:
        why.append(f"It has to do with {f['threat_before']['move']}, which was threatened.")
    if not why:
        why.append(f"{m['san']} is {'the best move' if m['class'] == 'best' else 'a good move' if m['class'] == 'good' else 'playable' if m['loss'] < 10 else 'not a good move'} here.")
    notice = f"The win chance of {f['side']} is {m['win_after']}% after it."
    if says.get("continues"):
        notice += f" The course goes on with {' '.join(says['continues'][:4])}."
    does = ""
    if best["san"] and best["san"] != m["san"] and m["loss"] >= 1:
        does = f"The engine's first choice is {best['san']}, with {best['win']}% instead of {m['win_after']}%."
    return {"why_not": " ".join(why), "what_to_notice": notice, "what_best_does": does}


def for_game_move(game_id: str, ply: int) -> dict:
    import json
    row = db.one("SELECT data FROM moves WHERE game_id=? AND ply=?", game_id, ply)
    if not row:
        raise KeyError((game_id, ply))
    r = json.loads(row["data"])
    prev = None
    if ply > 0:
        p = db.one("SELECT data FROM moves WHERE game_id=? AND ply=?", game_id, ply - 1)
        if p:
            prev = json.loads(p["data"])
    return build(r["fen"], r["uci"], prev["uci"] if prev else None, {"prev_fen": prev["fen"]} if prev else None)
