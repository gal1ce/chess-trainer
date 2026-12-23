"""Explanations: facts + template immediately, Claude prose in the background, cached by position and move."""
import hashlib
import json
import logging
import time

from . import claude, db, facts, jobs

log = logging.getLogger("explain")

PRIO_USER = 1_000_000      # the move on screen
PRIO_OPENED = 50_000       # other moves of a game that was opened
PRIO_BACKGROUND = 0


def key(fen: str, uci: str, why: dict | None = None) -> str:
    """`why`: the question is what the move is for (see course.why); its answer is kept apart from what is wrong with the move."""
    model = claude.model_key()
    extra = f"|why|{json.dumps(why, sort_keys=True)}" if why else ""
    return hashlib.sha1(f"{fen}|{uci}|{facts.VERSION}|{model}{extra}".encode()).hexdigest()[:20]


def _row(k: str):
    r = db.one("SELECT * FROM explanations WHERE key=?", k)
    return r


def _ctx(game_id: str, ply: int) -> dict:
    rows = {r["ply"]: json.loads(r["data"]) for r in
            db.q("SELECT ply, data FROM moves WHERE game_id=? AND ply IN (?, ?)", game_id, ply - 1, ply)}
    if ply not in rows:
        raise KeyError((game_id, ply))
    r, prev = rows[ply], rows.get(ply - 1)
    return {"fen": r["fen"], "uci": r["uci"], "last": prev["uci"] if prev else None,
            "prev_fen": prev["fen"] if prev else None, "game_id": game_id, "ply": ply,
            "known": {k: r[k] for k in ("wp_before", "wp_after", "loss", "cls")}}


def get_facts(ctx: dict) -> tuple[str, dict]:
    """(key, {facts, template}); builds and stores them on first use."""
    why = ctx.get("why")
    k = key(ctx["fen"], ctx["uci"], why)
    r = _row(k)
    if r and r["data"]:
        d = json.loads(r["data"])
        if "facts" in d:
            return k, d
    f = facts.build(ctx["fen"], ctx["uci"], ctx.get("last"), {"prev_fen": ctx.get("prev_fen"), "known": ctx.get("known")})
    if why:
        f["course"] = why["course"]
    d = {"facts": f, "template": facts.template_why(f) if why else facts.template(f)}
    db.ex("""INSERT INTO explanations(key, game_id, ply, status, data, model, created) VALUES(?,?,?,?,?,?,?)
             ON CONFLICT(key) DO UPDATE SET data=excluded.data""",
          k, ctx.get("game_id"), ctx.get("ply"), "facts", json.dumps(d), claude.model_key(), time.time())
    return k, d


def preview(game_id: str, ply: int) -> dict:
    """One analysed position, for previews: the board before the move, the move played and the
    engine's choice. Read-only: unlike opening the game, it queues no analysis and no explanations."""
    rows = {r["ply"]: json.loads(r["data"]) for r in
            db.q("SELECT ply, data FROM moves WHERE game_id=? AND ply IN (?, ?)", game_id, ply - 1, ply)}
    m = rows.get(ply)
    if not m:
        raise KeyError((game_id, ply))
    prev = rows.get(ply - 1)
    best = (m.get("top") or [None])[0]
    base = (db.one("SELECT base FROM games WHERE id=?", game_id) or {"base": None})["base"]
    other = prev["clock"] if prev else base
    return {"clocks": {m["color"]: m.get("clock"), "b" if m["color"] == "w" else "w": other},
            "ply": ply, "fen": m["fen"], "uci": m["uci"], "san": m["san"], "move_no": m["move_no"], "color": m["color"],
            "mine": m["mine"], "cls": m["cls"], "loss": m["loss"], "wp_before": m["wp_before"], "wp_after": m["wp_after"],
            "best": {"uci": best["uci"], "san": best["san"]} if best else None,
            "last": prev["uci"] if prev else None, "threat": m.get("threat")}


def for_game_move(game_id: str, ply: int, want_prose: bool = False) -> dict:
    ctx = _ctx(game_id, ply)
    k, d = get_facts(ctx)
    r = _row(k)
    out = {"key": k, "facts": d["facts"], "template": d["template"], "prose": d.get("prose"),
           "status": r["status"], "problems": d.get("problems"), "by": claude.written_by(r["model"])}
    if want_prose and claude.enabled() and r["status"] in ("facts", "error"):
        request_prose(k, ctx, PRIO_USER, user=True)
        out["status"] = "queued"
    elif r["status"] == "facts" and jobs_status(k) in ("queued", "running"):
        out["status"] = "queued"
    return out


def jobs_status(k: str) -> str | None:
    r = db.one("SELECT status, payload FROM jobs WHERE kind='explain' AND key=?", k)
    if not r or not claude.enabled(bool(json.loads(r["payload"]).get("asked"))):
        return None                # still in the queue, for when it is switched on again; nothing to wait for now
    return r["status"]


def request_prose(k: str, ctx: dict, priority: int, user: bool = False) -> None:
    jobs.enqueue("explain", k, ctx | {"user": user}, priority=priority, retry=True)


def queue_game(game_id: str, priority: int) -> int:
    """Queue prose for every move of mine in the game that needs explaining."""
    n = 0
    if not claude.enabled():
        return n
    for r in db.q("SELECT ply, data FROM moves WHERE game_id=? ORDER BY ply", game_id):
        d = json.loads(r["data"])
        if not (d["mine"] and d["explain"]):
            continue
        k = key(d["fen"], d["uci"])
        ex = _row(k)
        if ex and ex["status"] in ("ok", "rejected"):
            continue
        jobs.enqueue("explain", k, {"game_id": game_id, "ply": r["ply"], "user": False}, priority=priority)
        n += 1
    return n


def run_job(k: str, payload: dict, progress=None) -> None:
    ctx = payload if "fen" in payload else _ctx(payload["game_id"], payload["ply"])
    k2, d = get_facts(ctx)
    r = _row(k2)
    if r["status"] in ("ok", "rejected"):
        return
    if not claude.enabled(bool(payload.get("asked"))):
        return "defer"
    if not payload.get("user") and claude.calls_today() >= int(db.get_setting("claude_daily_cap")):
        return "defer"      # over the daily cap: the worker puts it back in the queue for later
    try:
        status, prose, problems = claude.explain(ctx["fen"], d["facts"], (ctx.get("why") or {}).get("reader"))
    except claude.ClaudeError:
        db.ex("UPDATE explanations SET status='error' WHERE key=?", k2)
        raise
    d["prose"] = prose
    d["problems"] = problems
    db.ex("UPDATE explanations SET status=?, data=?, created=? WHERE key=?", status, json.dumps(d), time.time(), k2)
    if problems:
        log.warning("prose rejected for %s: %s", k2, problems)



def for_ctx(ctx: dict, want_prose: bool = False) -> dict:
    """Facts and template for any (position, move), e.g. a wrong try in training; prose is queued on request."""
    k, d = get_facts(ctx)
    r = _row(k)
    out = {"key": k, "facts": d["facts"], "template": d["template"], "prose": d.get("prose"),
           "status": r["status"], "problems": d.get("problems"), "by": claude.written_by(r["model"])}
    if want_prose and claude.enabled(bool(ctx.get("asked"))) and r["status"] in ("facts", "error"):
        request_prose(k, ctx, PRIO_USER, user=True)
        out["status"] = "queued"
    elif r["status"] == "facts" and jobs_status(k) in ("queued", "running"):
        out["status"] = "queued"
    return out


def by_key(k: str) -> dict | None:
    r = _row(k)
    if not r or not r["data"]:
        return None
    d = json.loads(r["data"])
    status = r["status"]
    if status == "facts" and jobs_status(k) in ("queued", "running"):
        status = "queued"
    return {"key": k, "template": d.get("template"), "prose": d.get("prose"), "status": status,
            "problems": d.get("problems"), "by": claude.written_by(r["model"])}
