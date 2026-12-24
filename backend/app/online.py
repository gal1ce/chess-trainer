"""Rated games against people on Lichess, on the app's own board, through Lichess's Board API (made for exactly this).

The player signs in on lichess.org (OAuth with PKCE, no registration and no client secret); the key stays in the settings and may only play.
All of it runs on the server's event loop: a seek is an open connection that ends when it is closed, a game a stream of
states. The page asks for the state with ?after=<v> and gets the answer when something has changed.

Help of any kind is forbidden there. While a game runs, barred() closes everything that could give some: engine, reviews, courses."""
import asyncio
import base64
import hashlib
import json
import logging
import math
import re
import secrets
import time
from urllib.parse import urlencode

import chess
import httpx

from . import db, importer, jobs

log = logging.getLogger("online")
SITE = "https://lichess.org"
CLIENT = "lossless"
KEY, OPEN, TOFILE = "lichess_play", "lichess_open", "lichess_tofile"     # settings: who is signed in, the game going on, ended ones not filed yet
SECRET = (KEY, OPEN, TOFILE)                     # never sent to the page
QUIET = httpx.Timeout(10, read=30)               # the streams send an empty line every few seconds
FAST = 480                                       # seconds for 40 moves: Lichess pairs nothing quicker through this API
CALL = 180                                       # the same for a game with somebody one names, or with the computer
SCOPE = "board:play challenge:write follow:read follow:write"
NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{1,29}")
BARRED = ("/api/look", "/api/play/", "/api/games/", "/api/explain/", "/api/courses", "/api/train/item", "/api/train/queue")
TERM = {"mate": "checkmated", "resign": "resigned", "outoftime": "timeout", "timeout": "abandoned", "noStart": "abandoned",
        "stalemate": "stalemate", "insufficientMaterialClaim": "timevsinsufficient"}
ACTS = {"abort": "abort", "resign": "resign", "draw": "draw/yes", "no-draw": "draw/no", "takeback": "takeback/yes",
        "no-takeback": "takeback/no", "claim": "claim-victory", "claim-draw": "claim-draw"}


def _client() -> httpx.AsyncClient:
    return httpx.AsyncClient(base_url=SITE, timeout=10, headers={"User-Agent": CLIENT})


def _shown(rating, unsure) -> str:
    """The way Lichess writes it: a question mark after a rating that is still being found."""
    return f"{rating}{'?' if unsure else ''}"


def _ratings(account: dict) -> dict:
    perfs = account.get("perfs") or {}
    return {k: _shown(perfs[k]["rating"], perfs[k].get("prov")) for k in ("blitz", "rapid", "classical") if "rating" in perfs.get(k, {})}


def _clock(base, inc, least: int) -> None:
    """Refuses a time that Lichess does not have, or not through this API."""
    if type(base) is not int or type(inc) is not int or not 0 <= inc <= 60 or not 0 < base <= 10800 or (base % 60 and base not in (15, 30, 45, 90)) or base + 40 * inc < least:
        raise ValueError("Lichess has no such time here.")


def _color(color) -> None:
    if color not in ("random", "white", "black"):
        raise ValueError("That is not a colour.")


def _named(name) -> str:
    if not NAME.fullmatch(str(name).strip()):
        raise ValueError("That is not a name on Lichess.")
    return str(name).strip()


def _asked(c: dict) -> dict:
    """A challenge from somebody, the way the page shows it."""
    who, t = c.get("challenger") or {}, c.get("timeControl") or {}
    base, inc = t.get("limit") or 0, t.get("increment") or 0
    theirs = c.get("finalColor") if c.get("color") != "random" else None
    return {"id": c["id"], "name": who.get("name") or "Anonymous", "title": who.get("title") or "", "rating": _shown(who["rating"], who.get("provisional")) if who.get("rating") else None,
            "base": base, "inc": inc, "rated": bool(c.get("rated")), "color": {"white": "b", "black": "w"}.get(theirs), "rematch": c.get("rematchOf"),
            "fits": t.get("type") == "clock" and base + 40 * inc >= CALL and (c.get("variant") or {}).get("key", "standard") == "standard"}


def stakes(me: tuple, they: tuple, white: bool) -> dict:
    """What a game does to the rating (Glicko-2 the way Lichess reckons: one game, the deviation not widened first, White a little ahead).
    me, they: rating and deviation. It can be a point off, since Lichess tells both only as whole numbers."""
    scale, ahead = 173.7178, 11.78 if white else -11.78
    phi, far = me[1] / scale, they[1] / scale
    g = 1 / math.sqrt(1 + 3 * far * far / math.pi ** 2)
    e = 1 / (1 + math.exp(-g * (me[0] - they[0] + ahead) / scale))
    pull = g / (1 / phi ** 2 + g * g * e * (1 - e)) * scale
    return {k: round(pull * (s - e)) for k, s in (("win", 1), ("draw", 0.5), ("loss", 0))}


def ending(status: str, winner: str | None, moves: list[str]) -> str:
    """The app's word for how a game ended."""
    if status == "outoftime" and not winner:
        return "timevsinsufficient"
    if status != "draw":
        return TERM.get(status, status)
    b = chess.Board()
    for u in moves:
        b.push_uci(u)
    return ("insufficient" if b.is_insufficient_material() else "repetition" if b.is_repetition(3)
            else "50move" if b.halfmove_clock >= 100 else "agreed")


class Online:
    def __init__(self):
        self.v = int(time.time() * 1000)         # grows across restarts too, so a page never takes the new state for an old one
        self.seek: dict | None = None
        self.out: dict | None = None             # the challenge the player has sent and that is not answered yet
        self.inbox: list[dict] = []              # the ones others have sent
        self.game: dict | None = None
        self.err = ""
        self.ratings: dict | None = None         # the player's own on Lichess: {"rapid": "1432", "classical": "1500?"}
        self._login: dict | None = None
        self._http: httpx.AsyncClient | None = None
        self._changed: asyncio.Event | None = None
        self._tasks: dict[str, asyncio.Task] = {}
        self._tried: set[str] = set()
        self._heard = asyncio.Event()            # set while the event stream is open
        self._mine: set[str] = set()             # challenges that become a game here when they are accepted; the game has the same id
        self._seen = self._late = -1e9           # when the page last asked, and until when a seek that was taken back may still be answered

    # ------------------------------------------------------------------ state
    @property
    def busy(self) -> bool:
        return bool(self.game and not self.game["end"])

    def _tell(self) -> None:
        self.v += 1
        if self._changed:
            self._changed.set()
        self._changed = None

    def state(self) -> dict:
        me = db.get_setting(KEY)
        g = self.game
        return {"v": self.v, "name": me["name"] if me else None, "ratings": self.ratings if me else None, "seek": self.seek, "out": self.out, "opening": bool(not g and self._runs("game") and db.get_setting(OPEN)), "inbox": self.inbox,
                "more": bool(me and "challenge:write" in me.get("scope", "")), "err": self.err,
                "game": g and {k: x for k, x in g.items() if k != "at"} | {"age": round(time.monotonic() - g["at"], 3)}}

    async def wait(self, after: int, most: float = 8) -> dict:
        self.resume()
        self._seen = time.monotonic()
        if db.get_setting(KEY) and not self._runs("events"):
            self._run("events", self._events())  # challenges come in as long as the app is open
        if after == self.v:
            self._changed = self._changed or asyncio.Event()
            try:
                await asyncio.wait_for(self._changed.wait(), most)
            except TimeoutError:
                pass
        return self.state()

    # ------------------------------------------------------------------ plumbing
    def _run(self, name: str, work) -> None:
        self._stop(name)
        self._tasks[name] = asyncio.get_running_loop().create_task(work)

    def _stop(self, name: str) -> None:
        t = self._tasks.pop(name, None)
        if t and t is not asyncio.current_task():
            t.cancel()

    def _runs(self, name: str) -> bool:
        return name in self._tasks and not self._tasks[name].done()

    @property
    def http(self) -> httpx.AsyncClient:
        self._http = self._http or _client()
        return self._http

    def _auth(self) -> dict:
        me = db.get_setting(KEY)
        if not me:
            raise ValueError("Sign in to Lichess first.")
        return {"Authorization": f"Bearer {me['token']}"}

    async def _post(self, path: str, data: dict | None = None) -> httpx.Response:
        try:
            r = await self.http.post(path, data=data, headers=self._auth())
        except httpx.HTTPError:
            raise ValueError("Lichess cannot be reached right now.")
        if r.status_code >= 400:
            raise ValueError(self._why(r))
        return r

    async def _get(self, path: str, **params) -> httpx.Response:
        try:
            r = await self.http.get(path, params=params, headers=self._auth())
        except httpx.HTTPError:
            raise ValueError("Lichess cannot be reached right now.")
        if r.status_code >= 400:
            raise ValueError(self._why(r))
        return r

    def _why(self, r: httpx.Response) -> str:
        if r.status_code == 401:
            db.ex("DELETE FROM settings WHERE key=?", KEY)
            self._tell()
            return "Lichess has signed you out. Sign in again."
        if r.status_code == 429:
            return "Lichess asks for a minute's pause."
        try:
            e = r.json().get("error")
        except (ValueError, AttributeError):
            e = None
        return f"Lichess: {e}" if isinstance(e, str) else f"Lichess answered with error {r.status_code}."

    def _fail(self, text: str) -> None:
        self._stop("seek")
        self._stop("call")
        self.err, self.seek, self.out = text, None, None
        self._tell()

    # ------------------------------------------------------------------ signing in
    def login(self, base: str) -> str:
        """Where to send the browser. base is this app's own address."""
        verifier = secrets.token_urlsafe(48)
        self._login = {"state": secrets.token_urlsafe(16), "verifier": verifier, "back": f"{base}/api/online/back"}
        challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
        return f"{SITE}/oauth?" + urlencode({"response_type": "code", "client_id": CLIENT, "redirect_uri": self._login["back"], "scope": SCOPE,
                                             "code_challenge_method": "S256", "code_challenge": challenge, "state": self._login["state"]})

    async def back(self, code: str, state: str) -> None:
        asked, self._login = self._login, None
        self.err = ""
        if not asked or not secrets.compare_digest(state.encode(), asked["state"].encode()):
            return self._fail("That sign-in has expired. Try it again.")
        if not code:
            return self._fail("Lichess did not sign you in.")
        try:
            r = await self.http.post("/api/token", data={"grant_type": "authorization_code", "code": code, "code_verifier": asked["verifier"],
                                                         "redirect_uri": asked["back"], "client_id": CLIENT})
            r.raise_for_status()
            token = r.json()["access_token"]
            r = await self.http.get("/api/account", headers={"Authorization": f"Bearer {token}"})
            r.raise_for_status()
            me = r.json()
            self.ratings = _ratings(me)
            db.set_setting(KEY, {"token": token, "id": me["id"], "name": me["username"], "scope": SCOPE})
        except (httpx.HTTPError, KeyError, ValueError) as e:
            log.warning("sign-in: %s", type(e).__name__)
            return self._fail("Lichess did not sign you in.")
        self._tell()

    async def logout(self) -> None:
        if self.busy:
            raise ValueError("Finish the game first.")
        self.cancel()
        self._stop("events")
        try:
            await self.http.delete("/api/token", headers=self._auth())
        except httpx.HTTPError:
            log.warning("the key could not be taken back on Lichess")
        db.ex("DELETE FROM settings WHERE key IN (?, ?, ?)", *SECRET)
        self.game, self.inbox = None, []
        self._tell()

    async def _account(self) -> None:
        """How the player stands on Lichess now: when the app starts and after every game."""
        try:
            r = await self.http.get("/api/account", headers=self._auth())
            r.raise_for_status()
            self.ratings = _ratings(r.json())
            self._tell()
        except (httpx.HTTPError, ValueError) as e:
            log.warning("account: %s", type(e).__name__)

    # ------------------------------------------------------------------ looking for an opponent
    def look_for(self, minutes: int, inc: int, rated: bool, color: str = "random", span: list | None = None) -> None:
        self._free()
        if type(minutes) is not int or type(inc) is not int or not 1 <= minutes <= 180 or not 0 <= inc <= 180 or minutes * 60 + 40 * inc < FAST:
            raise ValueError("Lichess pairs only rapid and slower games here.")
        _color(color)
        if span and not (len(span) == 2 and all(type(x) is int for x in span) and 0 <= span[0] < span[1] <= 4000):
            raise ValueError("That is not a range of ratings.")
        self.cancel()
        self.game, self.err = None, ""
        self.seek = {"time": minutes, "inc": inc, "rated": rated, "color": color, "span": span or None, "since": time.time()}
        self._run("seek", self._seek(self.seek))
        self._tell()

    def _free(self) -> None:
        self._auth()
        if self.busy or db.get_setting(OPEN):
            self.resume()
            raise ValueError("A game is still going on.")

    def cancel(self) -> None:
        """Closing the connection takes the seek back. Someone may have accepted it just then, so it is listened for a little longer."""
        if self.out:
            self._stop("call")
            if gid := self.out["id"]:
                self._run("uncall", self._take_back(gid))
            self.out = None
            self._tell()
        if self.seek:
            self._stop("seek")
            self.seek, self._late = None, time.monotonic() + 10
            self._tell()

    async def _take_back(self, gid: str) -> None:
        try:
            await self._post(f"/api/challenge/{gid}/cancel")
        except ValueError as e:                  # it ends by itself once nothing keeps it open
            log.warning("cancel: %s", e)

    async def _seek(self, seek: dict) -> None:
        if not self._runs("events"):
            self._heard.clear()
            self._run("events", self._events())
        try:                                     # first the ears, then the call
            await asyncio.wait_for(self._heard.wait(), 15)
        except TimeoutError:
            return self._fail("Lichess cannot be reached right now.") if self.seek is seek else None
        form = {"time": seek["time"], "increment": seek["inc"], "rated": str(seek["rated"]).lower()}
        if seek["color"] != "random":            # left out, Lichess sees to it that both colours come up equally often
            form["color"] = seek["color"]
        if seek["span"]:
            form["ratingRange"] = f"{seek['span'][0]}-{seek['span'][1]}"
        failed = 0
        while self.seek is seek:
            try:
                async with self.http.stream("POST", "/api/board/seek", data=form, headers=self._auth(), timeout=QUIET) as r:
                    if r.status_code >= 400:
                        await r.aread()
                        return self._fail(self._why(r))
                    async for _ in r.aiter_lines():
                        failed = 0
                await asyncio.sleep(5)           # accepted: the event stream brings the game. If it does not, ask again
            except ValueError as e:
                return self._fail(str(e))
            except httpx.HTTPError:
                failed += 1
                if failed > 4:
                    return self._fail("The connection to Lichess was lost.")
                await asyncio.sleep(2 * failed)

    def _listening(self) -> bool:
        return bool(db.get_setting(KEY) and (self.seek or self.out or time.monotonic() < max(self._late, self._seen + 60)))

    async def _events(self) -> None:
        """Hears of challenges and of games that start, as long as the app is open or an opponent is looked for."""
        while self._listening():
            try:
                async with self.http.stream("GET", "/api/stream/event", headers=self._auth(), timeout=QUIET) as r:
                    if r.status_code >= 400:
                        await r.aread()
                        why = self._why(r)
                        if self.seek or r.status_code == 401:
                            return self._fail(why)
                        await asyncio.sleep(60)
                        continue
                    if self.inbox:               # the open ones are all told again
                        self.inbox = []
                        self._tell()
                    self._heard.set()
                    async for line in r.aiter_lines():
                        if line.strip():
                            self._event(json.loads(line))
                        if not self._listening():
                            return
            except ValueError as e:
                log.warning("events: %s", e)
                if self.seek:
                    return self._fail(str(e))
            except httpx.HTTPError:
                pass
            finally:
                self._heard.clear()
            await asyncio.sleep(2)

    def _event(self, e: dict) -> None:
        g, c, kind = e.get("game") or {}, e.get("challenge") or {}, e.get("type")
        if kind == "gameStart" and self._wanted(g):
            self._begin(g["gameId"])
        elif kind == "gameFinish":               # the new ratings come with it, at once
            if self.game and self.game["id"] == g.get("gameId") and g.get("ratingDiff") is not None:
                mine = self.game["color"]
                self.game[mine]["gain"] = g["ratingDiff"]
                self.game["b" if mine == "w" else "w"]["gain"] = (g.get("opponent") or {}).get("ratingDiff")
                self._tell()
        elif kind == "challenge" and (c.get("challenger") or {}).get("id") != db.get_setting(KEY)["id"]:
            x = _asked(c)
            x["fits"] = x["fits"] and e.get("compat", {}).get("board", True)
            self.inbox = [*(y for y in self.inbox if y["id"] != c["id"]), x]
            self._tell()
        elif kind == "challengeCanceled":
            self._drop(c["id"])
        elif kind == "challengeDeclined" and self.out and self.out["id"] == c["id"]:
            self._fail(f"{self.out['name']} declined: {c.get('declineReason') or 'no reason given.'}")

    def _wanted(self, g: dict) -> bool:
        """The stream also tells of games that were already going on: by post, or on the site."""
        if self.busy or self.game and self.game["id"] == g.get("gameId") or g.get("hasMoved") or (g.get("variant") or {}).get("key", "standard") != "standard" or not g.get("compat", {}).get("board", True):
            return False
        return g["gameId"] in self._mine or ((bool(self.seek) or time.monotonic() < self._late) and g.get("speed") in ("rapid", "classical") and g.get("source") in ("lobby", "pool"))

    def _drop(self, gid: str) -> None:
        if any(x["id"] == gid for x in self.inbox):
            self.inbox = [x for x in self.inbox if x["id"] != gid]
            self._tell()

    def _begin(self, gid: str) -> None:
        self._stop("seek")
        self._stop("call")
        self.seek = self.out = None
        self.game, self.err = None, ""
        self._drop(gid)
        self.attach(gid)
        self._tell()

    # ------------------------------------------------------------------ challenges
    def challenge(self, name: str, base: int, inc: int, rated: bool, color: str = "random") -> None:
        """Asks somebody by name. The challenge stands as long as its connection is open."""
        self._free()
        name = _named(name)
        if name.lower() == db.get_setting(KEY)["id"]:
            raise ValueError("That is you.")
        _clock(base, inc, CALL)
        _color(color)
        self.cancel()
        self.err = ""
        self.out = {"id": None, "name": name, "base": base, "inc": inc, "rated": rated, "color": color, "since": time.time()}
        self._run("call", self._call(self.out))
        self._tell()

    async def _call(self, out: dict) -> None:
        form = {"clock.limit": out["base"], "clock.increment": out["inc"], "rated": str(out["rated"]).lower(), "color": out["color"], "keepAliveStream": "true"}
        try:
            async with self.http.stream("POST", f"/api/challenge/{out['name']}", data=form, headers=self._auth(), timeout=httpx.Timeout(10, read=90)) as r:
                if r.status_code >= 400:
                    await r.aread()
                    return self._fail(f"There is no {out['name']} on Lichess." if r.status_code == 404 else self._why(r))
                async for line in r.aiter_lines():
                    d = json.loads(line) if line.strip() else {}
                    d = d.get("challenge", d)
                    if d.get("id"):
                        out["id"] = d["id"]
                        out["name"] = (d.get("destUser") or {}).get("name") or out["name"]
                        self._mine.add(d["id"])
                        self._tell()
                    if d.get("done") == "accepted" and out["id"]:
                        return None if self.busy else self._begin(out["id"])
                    if d.get("done"):
                        break
            await asyncio.sleep(1.5)             # why it was declined, and a game that has started, come over the event stream
            if self.out is out:
                self._fail(f"{out['name']} did not accept.")
        except (httpx.HTTPError, ValueError) as e:
            log.warning("challenge: %s", type(e).__name__)
            if self.out is out:
                self._fail("The connection to Lichess was lost.")

    async def accept(self, gid: str) -> None:
        self._free()
        c = next((x for x in self.inbox if x["id"] == gid), None)
        if not c or not c["fits"]:
            raise ValueError("That challenge is not open any more." if not c else "That game cannot be played here.")
        self.cancel()
        self._mine.add(gid)
        try:
            await self._post(f"/api/challenge/{gid}/accept")
        except ValueError:
            self._drop(gid)
            raise
        if not self.busy and not self._runs("game"):         # the event stream may have been quicker
            self._begin(gid)

    async def decline(self, gid: str) -> None:
        if any(x["id"] == gid for x in self.inbox):
            self._drop(gid)
            await self._post(f"/api/challenge/{gid}/decline", {"reason": "generic"})

    async def computer(self, level: int, base: int, inc: int, color: str = "random") -> None:
        self._free()
        if type(level) is not int or not 1 <= level <= 8:
            raise ValueError("The computer has the levels 1 to 8.")
        _clock(base, inc, CALL)
        _color(color)
        self.cancel()
        r = await self._post("/api/challenge/ai", {"level": level, "clock.limit": base, "clock.increment": inc, "color": color})
        self._begin(r.json()["id"])

    async def rematch(self) -> None:
        """The same game with the colours changed. If they have asked for it already, that is accepted."""
        g = self.game
        if not g or not g["end"]:
            raise ValueError("There is no ended game.")
        they = g["b" if g["color"] == "w" else "w"]
        color, base, inc = "black" if g["color"] == "w" else "white", int(g["base"]), int(g["inc"])
        if they["ai"]:
            return await self.computer(they["ai"], base, inc, color)
        if c := next((x for x in self.inbox if x["fits"] and x["name"] == they["name"]), None):
            return await self.accept(c["id"])
        self.challenge(they["name"], base, inc, g["rated"], color)

    # ------------------------------------------------------------------ people
    async def friends(self) -> list[dict]:
        """Whom the player follows, those who are there first."""
        r = await self._get("/api/rel/following")
        all_ = [json.loads(x) for x in r.text.splitlines() if x.strip()]
        on = {}
        for i in range(0, min(len(all_), 300), 100):
            r = await self._get("/api/users/status", ids=",".join(x["id"] for x in all_[i:i + 100]))
            on |= {x["id"]: x for x in r.json()}
        out = [{"name": x["username"], "title": x.get("title") or "", "rapid": _ratings(x).get("rapid"),
                "online": bool(on.get(x["id"], {}).get("online")), "playing": bool(on.get(x["id"], {}).get("playing"))} for x in all_]
        return sorted(out, key=lambda x: (not x["online"], x["name"].lower()))

    async def bond(self, name: str) -> dict:
        d = (await self._get(f"/api/user/{_named(name)}")).json()
        return {"follows": bool(d.get("following")), "blocks": bool(d.get("blocking")), "can": d.get("followable", True)}

    async def relate(self, what: str, name: str) -> None:
        await self._post(f"/api/rel/{what}/{_named(name)}")

    # ------------------------------------------------------------------ the game
    def attach(self, gid: str) -> None:
        db.set_setting(OPEN, gid)
        self._run("game", self._follow(gid))

    def resume(self) -> None:
        """A game that went on while the app was closed, or ended without being filed."""
        gid = db.get_setting(OPEN)
        if not db.get_setting(KEY):
            return
        if gid and not self._runs("game"):
            self.attach(gid)
        if self.ratings is None and "account" not in self._tasks:
            self._run("account", self._account())
        for x in db.get_setting(TOFILE) or []:
            if x not in self._tried:
                self._tried.add(x)
                self._run(f"file {x}", self._file(x))

    async def _follow(self, gid: str) -> None:
        wait = 1
        while True:
            try:
                async with self.http.stream("GET", f"/api/board/game/stream/{gid}", headers=self._auth(), timeout=QUIET) as r:
                    if r.status_code in (400, 401, 403, 404):
                        await r.aread()
                        if r.status_code != 401:
                            db.ex("DELETE FROM settings WHERE key=?", OPEN)
                        self.game = None
                        return self._fail(self._why(r))
                    r.raise_for_status()
                    async for line in r.aiter_lines():
                        if line.strip():
                            self.take(json.loads(line))
                            wait = 1
                        if self.game and self.game["end"]:
                            break
            except ValueError as e:
                self.game = None
                return self._fail(str(e))
            except httpx.HTTPStatusError as e:
                wait = 60 if e.response.status_code == 429 else wait
            except httpx.HTTPError as e:
                log.warning("game stream: %s", type(e).__name__)
            if self.game and self.game["id"] == gid and self.game["end"]:
                db.ex("DELETE FROM settings WHERE key=?", OPEN)
                if self.game["end"]["result"] != "none" and len(self.game["moves"]) > 1:
                    db.set_setting(TOFILE, [*(db.get_setting(TOFILE) or []), gid])
                    self.resume()
                return
            await asyncio.sleep(wait)
            wait = min(10, wait * 2)

    def take(self, e: dict) -> None:
        """One line of the game's stream."""
        if e["type"] == "gameFull":
            me = db.get_setting(KEY)["id"]
            clock = e.get("clock") or {}
            seat = lambda p: {"name": f"Stockfish level {p['aiLevel']}" if p.get("aiLevel") else p.get("name") or "Anonymous", "rating": _shown(p["rating"], p.get("provisional")) if p.get("rating") else None, "title": p.get("title") or "", "gain": None, "ai": p.get("aiLevel")}
            old = self.game if self.game and self.game["id"] == e["id"] else {}
            self.game = {"id": e["id"], "color": "w" if (e["white"].get("id") or "").lower() == me else "b", "rated": bool(e.get("rated")),
                         "w": seat(e["white"]), "b": seat(e["black"]), "base": clock.get("initial", 0) / 1000, "inc": clock.get("increment", 0) / 1000,
                         "moves": [], "left": {}, "after": old.get("after", []), "chat": old.get("chat", []), "chatting": True, "end": None, "offer": None, "gone": None, "first": None,
                         "saved": None, "stake": old.get("stake"), "at": time.monotonic()}
            if e.get("rated") and not self.game["stake"]:
                self._run("stake", self._stake(self.game, e.get("speed")))
            self._run("chat", self._chat(e["id"]))
            e = e["state"]
        g = self.game
        if not g:
            return
        if e["type"] == "chatLine":
            if e["room"] == "player":
                g["chat"] = [*g["chat"], self._line(e["username"], e["text"])]
                self._tell()
            return
        if e["type"] == "opponentGone":
            g["gone"] = time.time() + e.get("claimWinInSeconds", 0) if e["gone"] else None
            return self._tell()
        if e["type"] != "gameState":
            return
        moves = e["moves"].split()
        g["moves"], g["at"] = moves, time.monotonic()
        g["left"] = {"w": e["wtime"] / 1000, "b": e["btime"] / 1000}
        n = len(moves)
        after = (g["after"] + [None] * n)[:n]    # what was left after each move; a gap in the connection leaves a gap here
        if n and after[-1] is None:              # what comes without a move, such as time given, changes nothing there
            after[-1] = g["left"]["w" if n % 2 else "b"]
        if n > 1 and after[-2] is None:          # two moves in one line: the other clock has stood still since the first of them
            after[-2] = g["left"]["b" if n % 2 else "w"]
        g["after"] = after
        they = "b" if g["color"] == "w" else "w"
        g["offer"] = next((k for k in ("draw", "takeback") if e.get(f"{they}{k}")), None)
        g["asked"] = next((k for k in ("draw", "takeback") if e.get(f"{g['color']}{k}")), None)
        g["first"] = time.time() + e["expiration"]["millisToMove"] / 1000 - e["expiration"].get("idleMillis", 0) / 1000 if e.get("expiration") else None
        if e["status"] not in ("created", "started"):
            won = e.get("winner")
            g["end"] = {"result": "none" if e["status"] == "aborted" else "draw" if not won else "win" if won[0] == g["color"] else "loss",
                        "how": ending(e["status"], won, moves)}
            g["offer"] = g["gone"] = g["first"] = None
        self._tell()

    async def _stake(self, g: dict, speed: str) -> None:
        try:
            at = []
            for c in (g["color"], "b" if g["color"] == "w" else "w"):
                r = await self.http.get(f"/api/user/{g[c]['name']}", headers=self._auth())
                r.raise_for_status()
                p = r.json()["perfs"][speed]
                at.append((p["rating"], p["rd"]))
            g["stake"] = stakes(at[0], at[1], g["color"] == "w")
            self._tell()
        except (httpx.HTTPError, KeyError, ValueError) as e:
            log.warning("stake: %s", type(e).__name__)

    @staticmethod
    def _line(who: str, text: str) -> dict:
        me = db.get_setting(KEY) or {}
        return {"me": who.lower() == me.get("id"), "sys": who.lower() == "lichess", "text": text}

    async def _chat(self, gid: str) -> None:
        """What was written before the stream was there; and since the stream closes with the game, what is written in the minutes after it."""
        ended = None
        while (g := self.game) and g["id"] == gid:
            if ended is None or g["end"]:
                try:
                    r = await self.http.get(f"/api/board/game/{gid}/chat", headers=self._auth())
                    r.raise_for_status()
                    chat = [self._line(x["user"], x["text"]) for x in r.json()]
                    if g is self.game and len(chat) > len(g["chat"]):
                        g["chat"] = chat
                        self._tell()
                except (httpx.HTTPError, KeyError, TypeError, ValueError) as e:
                    log.warning("chat: %s", type(e).__name__)
            if not g["end"]:
                ended = 0
            elif (ended := ended or time.monotonic()) and time.monotonic() - ended > 180:
                break
            await asyncio.sleep(5 if g["end"] else 1)
        if g and g["id"] == gid:
            g["chatting"] = False
            self._tell()

    async def say(self, text: str) -> None:
        text = " ".join(text.split())
        if not self.game:
            raise ValueError("There is no game going on.")
        if not 0 < len(text) <= 140:
            raise ValueError("A message has up to 140 letters.")
        await self._post(f"/api/board/game/{self.game['id']}/chat", {"room": "player", "text": text})
        if self.game and self.game["end"]:       # nobody tells of it any more
            self._run("chat", self._chat(self.game["id"]))

    async def _file(self, gid: str) -> None:
        """Fetches an ended game and puts it among the others, while the next one may already be going on."""
        shown = lambda: self.game if self.game and self.game["id"] == gid else None
        for wait in (0.5, 2, 5, 15, 60, 60):     # just after the end the export may still show the game as going on
            await asyncio.sleep(wait)
            try:
                r = await self.http.get(f"/game/export/{gid}", params={"pgnInJson": "true", "clocks": "true", "evals": "false", "opening": "true"},
                                        headers=self._auth() | {"Accept": "application/json"})
                r.raise_for_status()
                d, me = r.json(), db.get_setting(KEY)
                if d["status"] in ("created", "started"):
                    continue
                saved = store(d, me)
                db.set_setting(TOFILE, [x for x in db.get_setting(TOFILE) or [] if x != gid])
                if g := shown():
                    g["saved"] = saved
                    for c, side in (("w", "white"), ("b", "black")):
                        g[c]["gain"] = d["players"][side].get("ratingDiff", g[c]["gain"])
                    self._tell()
                if d.get("rated") and wait < 15 and d["status"] not in ("aborted", "noStart") and not any("ratingDiff" in p for p in d["players"].values()):
                    continue                         # Lichess works the new ratings out a moment after the end
                self._run("account", self._account())
                return
            except (httpx.HTTPError, KeyError, ValueError) as e:
                log.warning("filing %s: %s", gid, type(e).__name__)
        if shown():
            self.err = "The game is on Lichess but could not be fetched yet. It is tried again when the app starts."
            self._tell()

    async def move(self, uci: str) -> None:
        if not self.busy:
            raise ValueError("There is no game going on.")
        if not re.fullmatch(r"[a-h][1-8][a-h][1-8][qrbn]?", uci):
            raise ValueError("That is not a move.")
        await self._post(f"/api/board/game/{self.game['id']}/move/{uci}")

    async def act(self, what: str) -> None:
        if not self.busy or what not in ACTS:
            raise ValueError("That cannot be done now.")
        await self._post(f"/api/board/game/{self.game['id']}/{ACTS[what]}")

    async def give_time(self) -> None:
        if not self.busy:
            raise ValueError("There is no game going on.")
        await self._post(f"/api/round/{self.game['id']}/add-time/15")

    def leave(self) -> None:
        if self.busy:
            raise ValueError("The game is still going on.")
        self.game, self.err = None, ""
        self._tell()

    async def close(self) -> None:
        for name in list(self._tasks):
            self._stop(name)
        if self._http:
            await self._http.aclose()
            self._http = None


def store(d: dict, me: dict) -> str:
    """Files a finished Lichess game (its JSON export) with the others and has it analysed. Returns its id."""
    gid = f"li-{d['id']}"
    if db.one("SELECT 1 FROM games WHERE id=?", gid):
        return gid
    w, b = d["players"]["white"], d["players"]["black"]
    name = lambda p: f"Stockfish level {p['aiLevel']}" if p.get("aiLevel") else (p.get("user") or {}).get("name") or "Anonymous"
    color = "w" if (w.get("user") or {}).get("id") == me["id"] else "b"
    won, clock, op = d.get("winner"), d.get("clock") or {}, d.get("opening") or {}
    base, inc = clock.get("initial"), clock.get("increment", 0)
    pgn = d["pgn"]
    moves = [m.uci() for m in importer.mainline(pgn)]
    db.ex("""INSERT INTO games(id, source, account, url, pgn, white, black, white_elo, black_elo, my_color, result, termination,
             time_control, base, inc, time_class, rated, end_time, eco, opening, ply_count, status)
             VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,'queued')""",
          gid, "lichess", me["name"], f"{SITE}/{d['id']}", pgn, name(w), name(b), w.get("rating"), b.get("rating"), color,
          "draw" if not won else "win" if won[0] == color else "loss", ending(d["status"], won, moves),
          None if base is None else f"{base}+{inc}" if inc else str(base), base, inc, "rapid" if d.get("speed") == "classical" else d.get("speed"),
          int(bool(d.get("rated"))), int(d["lastMoveAt"] / 1000), op.get("eco"), re.sub(r"[:,]", "", op["name"]) if op.get("name") else None, len(moves))
    jobs.enqueue("analyse", gid, priority=100_000)
    return gid


online = Online()


def barred(path: str) -> bool:
    """Whether an address gives help that is not allowed while a game against a person runs."""
    return online.busy and path.startswith(BARRED)
