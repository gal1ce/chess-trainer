"""Games on Lichess, against a stand-in for its Board API."""
import asyncio
import json

import httpx
import pytest
from fastapi.testclient import TestClient

from app import db, main, online, people

client = TestClient(main.app, base_url="http://127.0.0.1:8765")
ME = {"token": "lio_secret", "id": "me", "name": "Me"}
MATE = "f2f3 e7e5 g2g4 d8h4"
PGN = '[White "Them"]\n[Black "Me"]\n[Result "0-1"]\n\n1. f3 { [%clk 0:10:00] } e5 { [%clk 0:10:00] } 2. g4 { [%clk 0:09:50] } Qh4# { [%clk 0:09:55] } 0-1'


def state(moves="", status="started", **more):
    return {"type": "gameState", "moves": moves, "wtime": 590000, "btime": 595000, "winc": 0, "binc": 0, "status": status, **more}


def full(**s):
    return {"type": "gameFull", "id": "abcd1234", "rated": True, "speed": "rapid", "clock": {"initial": 600000, "increment": 0},
            "white": {"id": "them", "name": "Them", "rating": 1500, "provisional": True}, "black": {"id": "me", "name": "Me", "rating": 1490}, "state": state(**s)}


EXPORT = {"id": "abcd1234", "rated": True, "speed": "rapid", "status": "mate", "winner": "black", "lastMoveAt": 1766570000000, "pgn": PGN,
          "clock": {"initial": 600, "increment": 0, "totalTime": 600}, "opening": {"eco": "A00", "name": "Barnes Opening: Fool's Mate", "ply": 4},
          "players": {"white": {"user": {"name": "Them", "id": "them"}, "rating": 1500, "ratingDiff": -6},
                      "black": {"user": {"name": "Me", "id": "me"}, "rating": 1490, "ratingDiff": 6}}}


@pytest.fixture
def o(monkeypatch):
    x = online.Online()
    monkeypatch.setattr(online, "online", x)
    db.set_setting(online.KEY, ME)
    yield x
    db.ex("DELETE FROM settings WHERE key IN (?, ?, ?)", *online.SECRET)
    db.ex("DELETE FROM jobs WHERE key='li-abcd1234'")
    db.ex("DELETE FROM games WHERE id='li-abcd1234'")


def lines(*xs):
    return httpx.Response(200, content="".join(json.dumps(x) + "\n" if x else "\n" for x in xs).encode())


def lichess(monkeypatch, answer):
    sent = []

    async def handle(r):
        sent.append((r.method, r.url.path, r.content.decode()))
        return answer(r)
    monkeypatch.setattr(online, "_client", lambda: httpx.AsyncClient(base_url=online.SITE, transport=httpx.MockTransport(handle)))
    return sent


def test_from_seek_to_filed_game(o, monkeypatch):
    def answer(r):
        p = r.url.path
        assert r.headers["authorization"] == "Bearer lio_secret"
        if p == "/api/stream/event":
            game = {"gameId": "abcd1234", "speed": "rapid", "source": "lobby", "hasMoved": False, "variant": {"key": "standard"}}
            return lines(None, {"type": "gameStart", "game": game | {"gameId": "bypost00", "speed": "correspondence"}}, {"type": "gameStart", "game": game})
        if p == "/api/board/game/stream/abcd1234":
            return lines(full(), state("f2f3"), state("f2f3 e7e5"), None, state(MATE, "mate", winner="black"))
        if p.endswith("/chat"):
            return httpx.Response(200, json=[{"user": "Them", "text": "hi"}, {"user": "lichess", "text": "Draw offer sent"}, {"user": "Me", "text": "gg"}])
        if p == "/game/export/abcd1234":         # the first time the new ratings are not there yet
            asked.append(p)
            early = {c: {k: v for k, v in x.items() if k != "ratingDiff"} for c, x in EXPORT["players"].items()}
            return httpx.Response(200, json=EXPORT if len(asked) > 1 else EXPORT | {"players": early})
        return lines(None)
    asked = []
    sent = lichess(monkeypatch, answer)

    async def go():
        o.look_for(10, 0, True)
        for _ in range(100):
            await asyncio.sleep(0.05)
            if o.game and o.game["b"]["gain"] is not None:
                break
        await o.close()
    asyncio.run(go())
    assert o.game["b"]["rating"] == "1490" and o.game["w"]["rating"] == "1500?"
    assert [(c["me"], c["sys"], c["text"]) for c in o.game["chat"]] == [(False, False, "hi"), (False, True, "Draw offer sent"), (True, False, "gg")]
    assert o.seek is None and o.err == "" and not o.busy and not any("color" in x[2] for x in sent)
    assert o.game["color"] == "b" and o.game["end"] == {"result": "win", "how": "checkmated"} and (o.game["w"]["gain"], o.game["b"]["gain"]) == (-6, 6)
    g = db.one("SELECT * FROM games WHERE id='li-abcd1234'")
    assert (g["source"], g["account"], g["my_color"], g["result"], g["termination"], g["time_control"], g["time_class"], g["rated"], g["ply_count"]) == \
        ("lichess", "Me", "b", "win", "checkmated", "600", "rapid", 1, 4)
    assert g["opening"] == "Barnes Opening Fool's Mate" and db.get_setting(online.OPEN) is None and db.get_setting(online.TOFILE) == []
    assert db.one("SELECT 1 FROM jobs WHERE kind='analyse' AND key='li-abcd1234'")


def test_no_help_while_a_game_runs(o, monkeypatch):
    monkeypatch.setattr(o, "_run", lambda name, work: work.close())
    start = {"fen": "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"}
    o.take(full(moves="e2e4"))
    assert o.busy and o.game["left"] == {"w": 590, "b": 595} and o.game["after"] == [590]
    for path in ("/api/look", "/api/play/move", "/api/courses/x/judge"):
        assert client.post(path, json=start).status_code == 409
    assert client.get("/api/games/whatever").status_code == 409 and client.get("/api/games").status_code == 200
    o.take(state("e2e4 e7e5", wdraw=True))
    assert o.game["offer"] == "draw"
    o.take(state("e2e4 e7e5 g1f3 b8c6") | {"wtime": 580000, "btime": 570000})
    assert o.game["after"] == [590, 595, 580, 570]
    o.take(state("e2e4 e7e5", "aborted"))
    assert o.game["end"]["result"] == "none" and not o.busy and client.get("/api/games/whatever").status_code == 404


def test_moves_and_refusals(o, monkeypatch):
    sent = lichess(monkeypatch, lambda r: httpx.Response(400, json={"error": "Not your turn"}) if "e7e5" in r.url.path else httpx.Response(200, json={"ok": True}))

    async def go():
        o.take(full())
        o._stop("chat")
        o.take({"type": "chatLine", "room": "spectator", "username": "x", "text": "no"})
        o.take({"type": "chatLine", "room": "player", "username": "Them", "text": "hello"})
        assert [c["text"] for c in o.game["chat"]] == ["hello"]
        await o.move("e2e4")
        with pytest.raises(ValueError, match="Not your turn"):
            await o.move("e7e5")
        with pytest.raises(ValueError):
            await o.move("../resign")
        with pytest.raises(ValueError):
            o.look_for(10, 0, True)
        with pytest.raises(ValueError):
            await o.logout()
        await o.act("resign")
        await o.say(" good  luck ")
        with pytest.raises(ValueError):
            await o.say("x" * 141)
        await o.close()
    asyncio.run(go())
    assert [s[1] for s in sent] == [f"/api/board/game/abcd1234/{x}" for x in ("move/e2e4", "move/e7e5", "resign", "chat")] and "text=good+luck" in sent[-1][2]
    o.game = None
    for t, inc in ((3, 0), (5, 4), (0, 60), ("10", 0)):
        with pytest.raises(ValueError):
            o.look_for(t, inc, True)


def test_cancel_closes_the_seek(o, monkeypatch):
    closed = []

    class Open(httpx.AsyncByteStream):
        def __init__(self, path): self.path = path

        async def __aiter__(self):
            while True:
                yield b"\n"
                await asyncio.sleep(0.02)

        async def aclose(self): closed.append(self.path)
    sent = lichess(monkeypatch, lambda r: httpx.Response(200, stream=Open(r.url.path)))

    async def go():
        with pytest.raises(ValueError):
            o.look_for(15, 10, False, "green")
        o.look_for(15, 10, False, "black")
        await asyncio.sleep(0.2)
        assert o.seek and not closed and "color=black" in next(x[2] for x in sent if x[1] == "/api/board/seek")
        o.cancel()
        await asyncio.sleep(0.1)
        assert closed == ["/api/board/seek"] and o.seek is None      # the events are followed a little longer
        await o.close()
    asyncio.run(go())


def asks(gid, **more):
    return {"type": "challenge", "compat": {"board": True}, "challenge": {"id": gid, "challenger": {"id": "them", "name": "Them", "rating": 1500}, "destUser": {"id": "me", "name": "Me"},
            "variant": {"key": "standard"}, "rated": True, "speed": "blitz", "timeControl": {"type": "clock", "limit": 300, "increment": 3}, "color": "white", "finalColor": "white", **more}}


def test_challenges_from_others(o, monkeypatch):
    sent = lichess(monkeypatch, lambda r: httpx.Response(200, json={"ok": True}))
    monkeypatch.setattr(o, "attach", lambda gid: started.append(gid))
    started = []

    async def go():
        o._event(asks("aaaa1111"))
        o._event(asks("bbbb2222", variant={"key": "atomic"}))
        o._event(asks("cccc3333", challenger={"id": "me", "name": "Me"}))
        o._event(asks("dddd4444", timeControl={"type": "clock", "limit": 60, "increment": 0}))
        assert [(c["id"], c["fits"], c["color"]) for c in o.inbox] == [("aaaa1111", True, "b"), ("bbbb2222", False, "b"), ("dddd4444", False, "b")]
        o._event({"type": "challengeCanceled", "challenge": {"id": "dddd4444"}})
        with pytest.raises(ValueError, match="cannot be played"):
            await o.accept("bbbb2222")
        await o.decline("bbbb2222")
        o._event({"type": "gameStart", "game": {"gameId": "zzzz9999", "speed": "rapid", "source": "lobby"}})      # one started on the site
        assert not started
        await o.accept("aaaa1111")
        await o.close()
    asyncio.run(go())
    assert started == ["aaaa1111"] and o.inbox == []
    assert [x[1] for x in sent] == ["/api/challenge/bbbb2222/decline", "/api/challenge/aaaa1111/accept"]


def test_challenging_somebody(o, monkeypatch):
    done = {"Them": "accepted", "Shy": "declined"}
    sent = lichess(monkeypatch, lambda r: httpx.Response(200, json={"id": "aiai1111"}) if r.url.path.endswith("/ai")
                   else lines({"id": "abcd1234", "destUser": {"name": r.url.path.rsplit("/", 1)[1]}}, None, {"done": done[r.url.path.rsplit("/", 1)[1]]}))
    monkeypatch.setattr(o, "attach", lambda gid: started.append(gid))
    started = []

    async def go():
        for bad in (("Them", 60, 0), ("Them", 200, 0), ("../x", 600, 0), ("me", 600, 0)):
            with pytest.raises(ValueError):
                o.challenge(*bad, True)
        o.challenge("Them", 180, 2, True)
        await asyncio.sleep(0.1)
        assert started == ["abcd1234"] and o.out is None
        o.challenge("Shy", 300, 0, False, "black")
        await asyncio.sleep(0.1)
        o._event({"type": "challengeDeclined", "challenge": {"id": "abcd1234", "declineReason": "Not now."}})
        assert o.out is None and o.err == "Shy declined: Not now."
        await o.computer(4, 600, 0)
        o.take(full(moves=MATE, status="mate", winner="black"))      # the return game: colours changed
        await o.rematch()
        assert o.out["name"] == "Them" and o.out["color"] == "white" and o.out["base"] == 600
        await o.close()
    asyncio.run(go())
    assert started == ["abcd1234", "aiai1111"] and "clock.limit=180" in sent[0][2] and "keepAliveStream=true" in sent[0][2]


def test_requests_in_a_game(o, monkeypatch):
    sent = lichess(monkeypatch, lambda r: httpx.Response(200, json={"ok": True}))

    async def go():
        o.take(full(moves="e2e4 e7e5", btakeback=True))
        o._stop("chat")
        assert o.game["asked"] == "takeback" and o.game["offer"] is None
        for what in ("takeback", "no-takeback", "claim-draw"):
            await o.act(what)
        await o.give_time()
        o.take(state("e2e4 e7e5") | {"btime": 610000})
        assert o.game["after"][1] == 595 and o.game["left"]["b"] == 610
        o.take(state("e2e4"))                    # taken back
        assert o.game["moves"] == ["e2e4"] and len(o.game["after"]) == 1
        await o.close()
    asyncio.run(go())
    assert [x[1] for x in sent] == ["/api/board/game/abcd1234/" + x for x in ("takeback/yes", "takeback/no", "claim-draw")] + ["/api/round/abcd1234/add-time/15"]


def test_what_a_game_does_to_the_rating(o):
    assert online.stakes((1478, 168), (1407, 117), False)["win"] == 53      # a real game
    x = online.stakes((1500, 60), (1500, 60), True)
    assert x["win"] > 0 > x["loss"] and abs(x["draw"]) <= 1

    async def go():
        o.take(full(moves=MATE, status="mate", winner="black"))
        o._event({"type": "gameFinish", "game": {"gameId": "abcd1234", "ratingDiff": 6, "opponent": {"ratingDiff": -7}}})
        assert (o.game["b"]["gain"], o.game["w"]["gain"]) == (6, -7)
        await o.close()
    asyncio.run(go())


def test_whom_the_player_follows(o, monkeypatch):
    def answer(r):
        if r.url.path == "/api/rel/following":
            return lines({"id": "ann", "username": "Ann", "perfs": {"rapid": {"rating": 1300}}}, {"id": "bob", "username": "Bob"})
        return httpx.Response(200, json=[{"id": "ann"}, {"id": "bob", "online": True, "playing": True}])
    lichess(monkeypatch, answer)

    async def go():
        x = await o.friends()
        await o.close()
        return x
    assert [(f["name"], f["online"], f["playing"], f["rapid"]) for f in asyncio.run(go())] == [("Bob", True, True, None), ("Ann", False, False, "1300")]


def test_signing_in(o, monkeypatch):
    db.ex("DELETE FROM settings WHERE key=?", online.KEY)
    sent = lichess(monkeypatch, lambda r: httpx.Response(200, json={"access_token": "lio_new"} if r.url.path == "/api/token" else {"id": "me", "username": "Me", "perfs": {"rapid": {"rating": 1432}, "classical": {"rating": 1500, "prov": True}}}))
    to = client.get("/api/online/login", follow_redirects=False).headers["location"]
    q = httpx.URL(to).params
    assert to.startswith("https://lichess.org/oauth?") and q["redirect_uri"] == "http://127.0.0.1:8765/api/online/back" and q["scope"] == online.SCOPE
    client.get("/api/online/back?code=x&state=wrong", follow_redirects=False)
    assert db.get_setting(online.KEY) is None and not sent
    state_ = httpx.URL(client.get("/api/online/login", follow_redirects=False).headers["location"]).params["state"]
    r = client.get(f"/api/online/back?code=x&state={state_}", follow_redirects=False)
    assert r.headers["location"].endswith("/#/play?on=lichess") and db.get_setting(online.KEY)["name"] == "Me"
    assert "lio_new" not in client.get("/api/settings").text + client.get("/api/online").text
    assert client.get("/api/online").json()["ratings"] == {"rapid": "1432", "classical": "1500?"}
    assert online.KEY not in client.get("/api/settings").json()
    assert client.post("/api/online/seek", json={}, headers={"Origin": "https://evil.example"}).status_code == 403


def test_how_games_end():
    assert online.ending("outoftime", None, []) == "timevsinsufficient" and online.ending("outoftime", "white", []) == "timeout"
    assert online.ending("draw", None, ["g1f3", "g8f6", "f3g1", "f6g8"] * 2) == "repetition" and online.ending("draw", None, ["e2e4"]) == "agreed"


def test_who_the_opponent_is(monkeypatch):
    asked = []

    def get(url, **_):
        asked.append(url)
        return httpx.Response(
            200, json={"id": "opp_77", "title": "FM", "flair": "nature.lizard", "profile": {"flag": "GB-SCT"}}, request=httpx.Request("GET", url))
    monkeypatch.setattr(people.httpx, "get", get)
    p = client.get("/api/people/@Opp_77").json()
    assert (p["title"], p["country"]) == ("FM", "XS") and p["photo"] is None
    assert asked == ["https://lichess.org/api/user/opp_77"]
    client.get("/api/people/@Opp_77")
    assert len(asked) == 1


def test_profile_of_an_opponent(monkeypatch):
    said = {"https://lichess.org/api/user/opp_78": {"username": "Opp_78", "createdAt": 1.6e12, "seenAt": 1.7e12, "count": {"win": 5, "draw": 1, "loss": 4}, "playTime": {"total": 7200},
                                                    "perfs": {"rapid": {"rating": 1400, "games": 10, "prov": True}, "blitz": {"rating": 1500, "games": 0}}},
            "https://api.chess.com/pub/player/opp_78": {"url": "https://www.chess.com/member/Opp_78", "joined": 1, "last_online": 2, "status": "basic"},
            "https://api.chess.com/pub/player/opp_78/stats": {"chess_rapid": {"last": {"rating": 640}, "record": {"win": 3, "loss": 2, "draw": 0}}}}
    monkeypatch.setattr(people.httpx, "get", lambda url, **_: httpx.Response(200 if url in said else 404, json=said.get(url), request=httpx.Request("GET", url)))
    a, b = client.get("/api/people/@Opp_78/about").json(), client.get("/api/people/Opp_78/about").json()
    assert a["speeds"] == [{"name": "Rapid", "rating": "1400?", "games": 10}] and a["record"]["loss"] == 4 and a["hours"] == 2 and not a["online"]
    assert b["speeds"] == [{"name": "Rapid", "rating": "640", "games": 5}] and b["name"] == "Opp_78"
    assert client.get("/api/people/@nobody99/about").status_code == 400
