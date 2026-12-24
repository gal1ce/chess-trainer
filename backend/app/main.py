"""HTTP API and static frontend."""
import json
import logging
from contextlib import asynccontextmanager
from pathlib import Path

import httpx
from fastapi import Body, FastAPI, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from starlette.concurrency import run_in_threadpool

from . import claude, crowd, coords, course, db, engine, explain, idle, importer, jobs, lichess, online, own, people, play, player, profile, shapes, srs, system, tasks, train, updates, worker

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(levelname)s %(message)s")
DIST = db.ROOT / "frontend" / "dist"


@asynccontextmanager
async def lifespan(app: FastAPI):
    db.init()
    worker.start()
    tasks.sync_all()
    tasks.queue_recent_explanations()
    tasks.queue_missing_items()
    lichess.startup()
    idle.start()
    updates.cleanup()
    course.warm()
    online.online.resume()
    yield
    await online.online.close()
    worker.stop()


app = FastAPI(lifespan=lifespan)


@app.middleware("http")
async def seen(request: Request, call_next):
    idle.touch()
    if online.barred(request.url.path):
        return JSONResponse({"detail": "Not while a Lichess game is going on: no help is allowed there."}, status_code=409)
    return await call_next(request)


@app.exception_handler(ValueError)
async def value_error(request: Request, exc: ValueError):
    return JSONResponse({"detail": str(exc)}, status_code=400)


def _game_summary(r) -> dict:
    return {k: r[k] for k in ("id", "source", "account", "url", "white", "black", "white_elo", "black_elo",
                              "my_color", "result", "termination", "time_control", "time_class", "rated",
                              "end_time", "eco", "opening", "ply_count", "status", "bot")} | {
        "stats": json.loads(r["stats"]) if r["stats"] else None}


# ------------------------------------------------------------------ status, settings
@app.get("/api/status")
def status():
    games = {r["status"]: r["n"] for r in db.q("SELECT status, COUNT(*) n FROM games GROUP BY status")}
    accounts = [dict(r) | {"archives_done": None} for r in db.q("SELECT username, last_sync FROM accounts")]
    latest = db.one("SELECT MAX(end_time) t FROM games")["t"]
    return {"games": games, "latest_game": latest, "jobs": jobs.counts(), "workers": worker.state, "accounts": accounts}


def _settings() -> dict:
    """The Lichess keys stay here: the page only learns whether there is one."""
    s = {k: v for k, v in db.all_settings().items() if k not in online.SECRET}
    return s | {"lichess_token": bool(s.get("lichess_token"))}


@app.get("/api/settings")
def get_settings():
    return _settings()


@app.put("/api/settings")
async def put_settings(request: Request):
    body = await request.json()
    for k, v in body.items():
        if k not in db.DEFAULTS:
            raise HTTPException(400, f"unknown setting {k}")
        claude.check_setting(k, v)
        player.check_setting(k, v)
        profile.check_setting(k, v)
        if k == "bots":
            play.check_bots(v)
        if k in ("met_min", "met_max") and (type(v) is not int or not 0 <= v <= 3500):
            raise HTTPException(400, "A rating is between 0 and 3500.")
        if k == "titles":
            people.check_titles(v)
    if body.get("met_min", db.get_setting("met_min")) > body.get("met_max", db.get_setting("met_max")):
        raise HTTPException(400, "The lowest rating is above the highest.")
    harder = body.get("puzzle_level", db.get_setting("puzzle_level")) != db.get_setting("puzzle_level")
    before = db.get_setting("accounts")
    for k, v in body.items():
        db.set_setting(k, v)
    if harder:
        lichess.new_level()
    if "accounts" in body:
        player.accounts_changed(before)
    if body.get("setup_done") or body.get("claude_on") or "writer" in body:
        await run_in_threadpool(tasks.queue_recent_explanations)
    return _settings()


@app.get("/api/setup")
def setup():
    """What this computer has, for the first questions."""
    return {"engine": engine.find() is not None, "claude": claude.available(), "gemini": claude.available("gemini"), "writer": claude.writer(), "os": system.NAME}


@app.get("/api/writer")
def writer_ready(who: str = "claude"):
    """Whether claude (who=gemini: agy) is on this computer now, and signed in. None: it does not say."""
    return {"here": claude.available(who), "signed": claude.signed_in(who)}


@app.get("/api/claude/models")
def claude_models(fresh: bool = False, who: str = "claude"):
    """What the installed claude (who=gemini: agy) offers, for the model menu. An empty list comes with the reason."""
    try:
        return {"models": claude.models(fresh, who), "error": None}
    except claude.ClaudeError as e:
        return {"models": [], "error": str(e)}


# ------------------------------------------------------------------ the player's own pieces and board picture
@app.get("/api/own")
def own_state():
    return own.state()


@app.post("/api/own/pieces")
async def own_pieces(files: list[UploadFile]):
    return own.save_pieces([(f.filename or "", await f.read()) for f in files])


@app.post("/api/own/board")
async def own_board(files: list[UploadFile]):
    return own.save_board(files[0].filename or "", await files[0].read())


@app.post("/api/own/face/{who}")
async def own_face(who: str, files: list[UploadFile]):
    return own.save_face(who, await files[0].read())


@app.delete("/api/own/face/{who}")
def own_face_drop(who: str):
    return own.drop_face(who)


@app.get("/api/own/{stem}")
def own_picture(stem: str):
    f = own.picture(stem)
    if f is None:
        raise HTTPException(404, "no such picture")
    # an SVG can hold scripts: as a picture they never run, and this keeps it so when the file is opened itself
    return FileResponse(f[0], media_type=f[1], headers={"Content-Security-Policy": "default-src 'none'; style-src 'unsafe-inline'; sandbox",
                                                        "Cache-Control": "max-age=31536000"})


# ------------------------------------------------------------------ a folder of pictures for opponents without one
@app.get("/api/crowd")
def crowd_state():
    return crowd.state()


@app.post("/api/crowd/{what}")
def crowd_set(what: str, request: Request, b: dict = Body({})):
    _ours(request)
    if what == "folder":
        return crowd.choose(str(b.get("dir") or ""))
    if what in ("ask", "mix"):
        return getattr(crowd, what)()
    raise HTTPException(404, "no such thing")


@app.get("/api/crowd/{who}")
def crowd_picture(who: str):
    f = crowd.picture(who)
    if f is None:
        raise HTTPException(404, "no picture")
    return FileResponse(f[0], media_type=f[1], headers={"Cache-Control": "max-age=604800", "X-Content-Type-Options": "nosniff"})


# ------------------------------------------------------------------ other players, bots, free analysis
@app.get("/api/people/{name}")
def person(name: str):
    return people.one(name)


@app.get("/api/people/{name}/exists")
def person_exists(name: str):
    return {"exists": people.exists(name)}


@app.get("/api/people/{name}/about")
def person_about(name: str):
    return people.about(name)


@app.get("/api/people/{name}/photo")
def person_photo(name: str):
    f = people.photo(name)
    if f is None:
        raise HTTPException(404, "no picture")
    return FileResponse(f[0], media_type=f[1], headers={"Cache-Control": "max-age=604800"})


@app.get("/api/profile")
def profile_about():
    return profile.about()


@app.get("/api/profile/countries")
def profile_countries(find: bool = False):
    return profile.countries(find)


@app.get("/api/profile/site")
def profile_site(name: str = ""):
    return profile.mine(name)


@app.get("/api/profile/finds")
def profile_finds(after: float = 0):
    return profile.finds(after)


@app.post("/api/play/move")
async def play_move(request: Request):
    b = await request.json()
    return await run_in_threadpool(play.reply, b["moves"], b["elo"], b.get("think"), str(b.get("bot") or ""))


@app.post("/api/play/finish")
async def play_finish(request: Request):
    b = await request.json()
    return {"id": await run_in_threadpool(play.finish, b["moves"], b["color"], b["bot"], bool(b.get("resigned")),
                                          b.get("tc"), b.get("clocks"), b.get("flag"))}


@app.post("/api/look")
async def look(request: Request):
    b = await request.json()
    return await run_in_threadpool(play.look, b["fen"], bool(b.get("deep")))


# ------------------------------------------------------------------ games
@app.post("/api/sync")
def sync():
    tasks.sync_all()
    return {"ok": True}


@app.get("/api/games")
def games(limit: int = 50, offset: int = 0, account: str | None = None, result: str | None = None,
          source: str | None = None):
    where, args = [], []
    if account:
        where.append("account=?"); args.append(account)
    if result:
        where.append("result=?"); args.append(result)
    if source:
        where.append("source=?"); args.append(source)
    w = ("WHERE " + " AND ".join(where)) if where else ""
    rows = db.q(f"SELECT * FROM games {w} ORDER BY end_time DESC LIMIT ? OFFSET ?", *args, limit, offset)
    total = db.one(f"SELECT COUNT(*) n FROM games {w}", *args)["n"]
    return {"total": total, "games": [_game_summary(r) for r in rows]}


@app.get("/api/games/shapes")
def game_shapes():
    """My win% move by move and the position after the opening, for every analysed game (lists draw them)."""
    return shapes.all_shapes()


@app.get("/api/games/{gid}")
def game(gid: str, peek: bool = False):
    """peek: only for the few numbers after a game, so no explanations are written for it."""
    r = db.one("SELECT * FROM games WHERE id=?", gid)
    if not r:
        raise HTTPException(404)
    if r["status"] in ("pending", "queued", "error"):
        jobs.enqueue("analyse", gid, priority=100_000, retry=True)
        if r["status"] != "queued":
            db.ex("UPDATE games SET status='queued' WHERE id=?", gid)
    moves = [json.loads(m["data"]) for m in db.q("SELECT data FROM moves WHERE game_id=? ORDER BY ply", gid)]
    if r["status"] == "done" and not peek:
        explain.queue_game(gid, explain.PRIO_OPENED)
        done = {x["ply"] for x in db.q("SELECT ply FROM explanations WHERE game_id=? AND status IN ('ok', 'rejected')", gid)}
        for m in moves:
            m["has_prose"] = m["ply"] in done
    return _game_summary(r) | {"pgn": r["pgn"], "moves": moves}


@app.get("/api/games/{gid}/position/{ply}")
def position(gid: str, ply: int):
    try:
        return explain.preview(gid, ply)
    except KeyError:
        raise HTTPException(404, "move not analysed yet")


@app.post("/api/games/{gid}/try/{ply}")
async def try_move(gid: str, ply: int, request: Request):
    """Another move in a position of a reviewed game: is it good, and if not, what refutes it?"""
    body = await request.json()
    try:
        return await run_in_threadpool(train.check_game_move, gid, ply, body["uci"])
    except KeyError:
        raise HTTPException(404, "move not analysed yet")


@app.get("/api/games/{gid}/explain/{ply}")
def explain_move(gid: str, ply: int, prose: bool = False):
    try:
        return explain.for_game_move(gid, ply, want_prose=prose)
    except KeyError:
        raise HTTPException(404, "move not analysed yet")


@app.post("/api/import/pgn")
async def import_pgn(request: Request):
    body = await request.json()
    return await _import(body.get("text", ""), body.get("color"))


@app.post("/api/import/file")
async def import_file(file: UploadFile, color: str | None = None):
    text = (await file.read()).decode("utf-8", errors="replace")
    return await _import(text, color)


async def _import(text, color):
    ids = importer.import_pgn_text(text, my_color=color)
    for gid in ids:
        jobs.enqueue("analyse", gid, priority=100_000)
        db.ex("UPDATE games SET status='queued' WHERE id=? AND status='pending'", gid)
    return {"ids": ids}


# ------------------------------------------------------------------ training
@app.get("/api/train/counts")
def train_counts():
    return srs.counts()


@app.get("/api/train/queue")
def train_queue(kinds: str = "", limit: int = 20, exclude: str = ""):
    ks = [k for k in kinds.split(",") if k] or None
    ex = [int(x) for x in exclude.split(",") if x]
    lichess.ensure(ks or [])
    return {"ids": srs.queue(ks, limit, ex)}


@app.get("/api/puzzles/status")
def puzzles_status():
    return {"imported": lichess.count(), "file": bool(lichess.source_file()),
            "pool": {k: lichess.pool_size(k) for k in lichess.POOL}, "ratings": lichess.ratings()}


@app.get("/api/train/item/{item_id}")
def train_item(item_id: int):
    try:
        return train.item(item_id)
    except KeyError:
        raise HTTPException(404, "no such item")


@app.get("/api/train/item/{item_id}/history")
def train_history(item_id: int):
    try:
        return train.history(item_id)
    except KeyError:
        raise HTTPException(404, "no such item")


@app.post("/api/train/item/{item_id}/check")
async def train_check(item_id: int, request: Request):
    body = await request.json()
    it = train.item(item_id)
    if body.get("phase") == "threat":
        return await run_in_threadpool(train.check_threat, it, body["uci"])
    return await run_in_threadpool(train.check_move, it, int(body.get("step", 0)), body["uci"])


@app.post("/api/train/item/{item_id}/attempt")
async def train_attempt(item_id: int, request: Request):
    b = await request.json()
    return srs.record(item_id, bool(b["solved"]), bool(b["first_try"]), int(b.get("misses", 0)),
                      int(b.get("hints", 0)), b.get("t_first_ms"), b.get("t_solve_ms"), b.get("session_id"),
                      {k: b[k] for k in ("fast_wrong",) if k in b})


@app.get("/api/explain/{key}")
def explain_by_key(key: str):
    r = explain.by_key(key)
    if r is None:                 # not built yet (it is built in the background after a wrong move)
        return {"key": key, "template": None, "prose": None, "status": "building"}
    return r


# ------------------------------------------------------------------ opening courses
@app.get("/api/opponents")
def opponents(side: str = ""):
    """The ratings of the people I have played, lowest first."""
    return course.opponents(side)


@app.get("/api/courses")
def courses():
    return course.listing()


@app.get("/api/courses/{cid}")
def course_one(cid: str):
    try:
        return course.get(cid)
    except KeyError:
        raise HTTPException(404, "no such course")


@app.post("/api/courses/{cid}/line")
async def course_line(cid: str, request: Request):
    b = await request.json()
    try:
        return course.record(cid, b["variation"], b["line"], bool(b["clean"]))
    except KeyError:
        raise HTTPException(404, "no such line")


@app.post("/api/courses/{cid}/open")
async def course_open(cid: str, request: Request):
    try:
        return course.unlock(cid, (await request.json())["variation"])
    except KeyError:
        raise HTTPException(404, "no such variation")


@app.post("/api/courses/{cid}/judge")
async def course_judge(cid: str, request: Request):
    b = await request.json()
    try:
        return await run_in_threadpool(course.judge, cid, b["moves"], b.get("uci"))
    except KeyError:
        raise HTTPException(404, "no such course")


@app.post("/api/courses/{cid}/why")
async def course_why(cid: str, request: Request):
    b = await request.json()
    try:
        return await run_in_threadpool(course.why, cid, b["moves"], bool(b.get("ask")))
    except KeyError:
        raise HTTPException(404, "no such course")


@app.post("/api/courses/{cid}/reply")
async def course_reply(cid: str, request: Request):
    b = await request.json()
    try:
        return await run_in_threadpool(course.reply, cid, b["moves"])
    except KeyError:
        raise HTTPException(404, "no such course")


@app.post("/api/lichess/key")
async def lichess_key(request: Request):
    return await run_in_threadpool(course.set_token, str((await request.json()).get("key", "")))


# ------------------------------------------------------------------ games against people on Lichess
def _ours(request: Request) -> str:
    """This app's own address. Another site open in the same browser must not be able to play or sign in for the player."""
    base = str(request.base_url).rstrip("/")
    origin = request.headers.get("origin")
    if request.url.hostname not in ("127.0.0.1", "localhost") or (origin and httpx.URL(origin).host not in ("127.0.0.1", "localhost")):
        raise HTTPException(403, "Only from the app itself.")
    return base


@app.get("/api/online")
async def online_state(after: int = 0):
    return await online.online.wait(after)


@app.get("/api/online/login")
async def online_login(request: Request):
    return RedirectResponse(online.online.login(_ours(request)), status_code=303)


@app.get("/api/online/back")
async def online_back(request: Request, code: str = "", state: str = ""):
    base = _ours(request)
    await online.online.back(code, state)
    return RedirectResponse(f"{base}/#/play?on=lichess", status_code=303)


@app.get("/api/online/friends")
async def online_friends(request: Request):
    _ours(request)
    return await online.online.friends()


@app.get("/api/online/bond/{name}")
async def online_bond(name: str, request: Request):
    _ours(request)
    return await online.online.bond(name)


@app.post("/api/online/{what}")
async def online_do(what: str, request: Request):
    _ours(request)
    o, b = online.online, await request.json()
    if what == "seek":
        o.look_for(b["time"], b["inc"], bool(b["rated"]), str(b.get("color", "random")), b.get("span"))
    elif what == "challenge":
        o.challenge(str(b["name"]), b["base"], b["inc"], bool(b["rated"]), str(b.get("color", "random")))
    elif what == "computer":
        await o.computer(b["level"], b["base"], b["inc"], str(b.get("color", "random")))
    elif what in ("accept", "decline"):
        await getattr(o, what)(str(b["id"]))
    elif what in ("rematch", "logout"):
        await getattr(o, what)()
    elif what == "time":
        await o.give_time()
    elif what in ("follow", "unfollow", "block", "unblock"):
        await o.relate(what, str(b["name"]))
    elif what == "move":
        await o.move(str(b["uci"]))
    elif what == "chat":
        await o.say(str(b["text"]))
    elif what in ("cancel", "leave"):
        getattr(o, what)()
    else:
        await o.act(what)
    return o.state()


# ------------------------------------------------------------------ coordinates
@app.post("/api/coords/trials")
async def coord_trials(request: Request):
    return coords.add_trials((await request.json())["trials"])


@app.get("/api/coords/levels")
def coord_levels():
    return coords.levels()


@app.get("/api/coords/stats")
def coord_stats(mode: str, orientation: str):
    return {**coords.stats(mode, orientation), "history": coords.history()}


@app.get("/api/coords/runs")
def coord_runs(mode: str):
    return coords.runs(mode)


@app.get("/api/coords/positions")
def coord_positions(n: int = 40):
    return coords.positions(n)


# ------------------------------------------------------------------ updates
@app.get("/api/update")
def update_info(fresh: bool = False):
    return updates.check(force=fresh) | {"started": updates.STARTED}


@app.post("/api/update/apply")
def update_apply():
    return updates.apply()


@app.post("/api/update/restart")
def update_restart():
    return updates.start_again()


@app.post("/api/update/{how}")
async def update_not_now(how: str, request: Request):
    if how not in ("later", "skip"):
        raise HTTPException(404)
    getattr(updates, how)(str((await request.json())["version"]))
    return {"ok": True}


# ------------------------------------------------------------------ frontend
if DIST.exists():
    app.mount("/assets", StaticFiles(directory=DIST / "assets"), name="assets")
    app.mount("/pieces", StaticFiles(directory=DIST / "pieces"), name="pieces")


@app.get("/{path:path}", include_in_schema=False)
def spa(path: str):
    f = DIST / path
    if path and f.is_file():
        return FileResponse(f)
    index = DIST / "index.html"
    if not index.exists():
        return JSONResponse({"detail": "frontend not built: run ./run.sh"}, status_code=503)
    return FileResponse(index)
