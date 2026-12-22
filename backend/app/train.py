"""Judging answers in the puzzle player (SPEC §6, puzzle flow)."""
import json
import logging
import threading

import chess
import httpx

from . import db, engine, explain
from .chesscore import classify, pv_san, wp

log = logging.getLogger("train")
from .items import THREAT_MARGIN


def item(item_id: int) -> dict:
    r = db.one("""SELECT i.*, c.box, c.due, c.streak, c.learned FROM items i LEFT JOIN cards c ON c.item_id=i.id
                  WHERE i.id=?""", item_id)
    if not r:
        raise KeyError(item_id)
    d = json.loads(r["data"])
    return {"id": r["id"], "kind": r["kind"], "fen": r["fen"], "game_id": r["game_id"], "ply": r["ply"],
            "card": {"box": r["box"], "due": r["due"], "streak": r["streak"], "learned": r["learned"]}, **d}


def _until(sans: list[str], fen: str) -> list[str] | None:
    """The game's moves (as uci) up to the position in question; None when it never comes up."""
    want, b, out = fen.split()[:2], chess.Board(), []
    for san in sans:
        if b.fen().split()[:2] == want:
            return out
        m = b.parse_san(san)
        out.append(m.uci())
        b.push(m)
    return out if b.fen().split()[:2] == want else None


def history(item_id: int) -> dict:
    """How the game got to this position: {fen, moves}. Own games are in the database. Of a Lichess puzzle only the last
    move is, so the game is fetched once by the puzzle's number and kept. Empty when it cannot be had."""
    it = item(item_id)
    if it["game_id"]:
        rows = db.q("SELECT json_extract(data, '$.uci') u, json_extract(data, '$.fen') f FROM moves WHERE game_id=? AND ply<? ORDER BY ply",
                    it["game_id"], it["ply"])
        return {"fen": rows[0]["f"] if rows else it["fen"], "moves": [r["u"] for r in rows]}
    if it.get("history"):
        return it["history"]
    pid = (it.get("source") or {}).get("lichess")
    if not pid:
        return {"fen": None, "moves": []}
    try:
        r = httpx.get(f"https://lichess.org/api/puzzle/{pid}", timeout=8, headers={"User-Agent": "chess-trainer"})
        r.raise_for_status()
        moves = _until(r.json()["game"]["pgn"].split(), it["fen"])
    except (httpx.HTTPError, KeyError, ValueError) as e:
        log.info("no game for puzzle %s: %s", pid, e)
        moves = None
    if not moves:
        return {"fen": None, "moves": []}
    h = {"fen": chess.STARTING_FEN, "moves": moves}
    db.ex("UPDATE items SET data=json_set(data, '$.history', json(?)) WHERE id=?", json.dumps(h), item_id)
    return h


def check_threat(it: dict, uci: str) -> dict:
    """Step 1 of a threat drill: is this opponent move the threat?"""
    t = it["threat"]
    nb = chess.Board(t["fen"])
    m = chess.Move.from_uci(uci)
    if m not in nb.legal_moves:
        return {"ok": False, "illegal": True}
    known = next((c for c in t["cands"] if c["uci"] == uci), None)
    if known:
        gain = known["gain"]
    else:
        with engine.interactive():
            line = engine.eval_move(nb, m, int(db.get_setting("threat_nodes")))
        gain = round(max(0.0, t["my_wp"] - wp(-line["cp"])), 1)
    ok = uci in t["accepted"] or gain >= t["top_gain"] - THREAT_MARGIN
    out = {"ok": ok, "gain": gain, "san": nb.san(m)}
    if ok:
        out["line"] = known["line"] if known else [nb.san(m)]
        out["follow_up"] = known.get("follow_up") if known else None
    return out


def check_move(it: dict, step: int, uci: str, want_prose: bool = True) -> dict:
    """A move in a solving step. Good → continue or done; not Good → the refutation and the explanation."""
    st = it["steps"][step]
    b = chess.Board(st["fen"])
    m = chess.Move.from_uci(uci)
    if m not in b.legal_moves:
        return {"ok": False, "illegal": True}
    san = b.san(m)
    ok = uci in st["good"]
    line = None
    if not ok:
        # one search of this move gives the verdict and the refutation; the full explanation is built afterwards
        with engine.interactive():
            line = engine.eval_move(b, m, int(db.get_setting("analysis_nodes")))
        loss = round(max(0.0, st["top"][0]["wp"] - wp(line["cp"])), 1)
        rank = next((k for k, t in enumerate(st["top"]) if t["uci"] == uci), None)
        # Lichess puzzles are strict: another move must keep the solution's result (or also mate)
        ok = loss <= st["tol"] if "tol" in st else classify(loss, False, rank) == "good"
    if ok:
        out = {"ok": True, "san": san, "best": uci == st["best"], "best_san": st["best_san"]}
        if uci == st["best"] and st.get("reply") and step + 1 < len(it["steps"]):
            out.update(reply=st["reply"], reply_san=st["reply_san"], next_step=step + 1)
        else:
            out["done"] = True
        return out
    ctx = {"fen": st["fen"], "uci": uci, "last": st.get("last"), "prev_fen": st.get("prev_fen")}
    src = it.get("source") or {}
    same = step == 0 and uci == src.get("played_uci") and bool(it.get("game_id"))
    if same:
        ctx = explain._ctx(it["game_id"], it["ply"])          # the game move: same facts as the review
    k = explain.key(st["fen"], uci)
    ex = explain.by_key(k)
    if ex is None or ex.get("template") is None:
        threading.Thread(target=_explain_bg, args=(ctx, want_prose), daemon=True).start()
        ex = {"key": k, "template": None, "prose": None, "status": "building"}
    elif want_prose and ex["status"] in ("facts", "error"):
        ex = explain.for_ctx(ctx, want_prose=True)
    after = b.copy(stack=False)
    after.push(m)
    rank = next((i for i, t in enumerate(st["top"]) if t["uci"] == uci), None)
    return {"ok": False, "san": san, "loss": loss, "class": classify(loss, False, rank),
            "refutation": pv_san(after, line["pv"][1:], 10),
            "explain": {x: ex.get(x) for x in ("key", "template", "prose", "status")}, "same_as_game": same}


def check_game_move(gid: str, ply: int, uci: str) -> dict:
    """A try in the review: judged like a training move, without building an explanation or recording anything."""
    r = db.one("SELECT data FROM moves WHERE game_id=? AND ply=?", gid, ply)
    if not r:
        raise KeyError((gid, ply))
    row = json.loads(r["data"])
    b = chess.Board(row["fen"])
    m = chess.Move.from_uci(uci)
    if m not in b.legal_moves:
        return {"ok": False, "illegal": True}
    top = row["top"]
    rank = next((k for k, t in enumerate(top) if t["uci"] == uci), None)
    refutation: list[str] = []
    if rank is not None:
        loss = round(max(0.0, top[0]["wp"] - top[rank]["wp"]), 1)
        refutation = top[rank]["line"][1:]
    elif uci == row["uci"]:
        loss, refutation = row["loss"], row["refutation"]
    else:
        with engine.interactive():
            line = engine.eval_move(b, m, int(db.get_setting("analysis_nodes")))
        loss = round(max(0.0, row["wp_before"] - wp(line["cp"])), 1)
        after = b.copy(stack=False)
        after.push(m)
        refutation = pv_san(after, line["pv"][1:], 10)
    cls = classify(loss, rank == 0, rank)
    return {"ok": cls in ("best", "good"), "san": b.san(m), "loss": loss, "class": cls,
            "wp": round(max(0.0, row["wp_before"] - loss), 1), "refutation": refutation}


_building: set[str] = set()
_building_lock = threading.Lock()


def _explain_bg(ctx: dict, want_prose: bool) -> None:
    k = explain.key(ctx["fen"], ctx["uci"])
    with _building_lock:
        if k in _building:
            return
        _building.add(k)
    try:
        with engine.interactive():
            explain.for_ctx(ctx, want_prose=want_prose)
    except Exception:
        log.exception("explanation for a training move failed")
    finally:
        with _building_lock:
            _building.discard(k)
