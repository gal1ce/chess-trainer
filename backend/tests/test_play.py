"""Bots, free analysis and other players' pictures."""
import random

import chess
import httpx
import pytest
from fastapi.testclient import TestClient

from app import db, main, own, people, play

PNG = b"\x89PNG\r\n\x1a\n0000"
MATE = ["f2f3", "e7e5", "g2g4", "d8h4"]
client = TestClient(main.app)          # without its lifespan: no workers


def test_bots_are_checked():
    bots = db.get_setting("bots")
    play.check_bots(bots)
    for bad in ([], [{**bots[0], "name": " "}], [{**bots[0], "elo": 50}], [{**bots[0], "elo": "700"}], [bots[0], bots[0]], [{**bots[0], "id": "../x"}], "x"):
        assert client.put("/api/settings", json={"bots": bad}).status_code == 400
    assert db.get_setting("bots") == bots


def test_a_bot_replies_with_a_legal_move():
    for elo in (300, 900, 1800):
        r = client.post("/api/play/move", json={"moves": ["e2e4"], "elo": elo}).json()
        b = chess.Board()
        b.push_uci("e2e4")
        assert chess.Move.from_uci(r["uci"]) in b.legal_moves
    assert client.post("/api/play/move", json={"moves": ["e2e5"], "elo": 600}).status_code == 400
    assert client.post("/api/play/move", json={"moves": MATE, "elo": 600}).status_code == 400


def test_a_stronger_bot_finds_the_mate_more_often():
    b = chess.Board("6k1/5ppp/8/8/8/8/5PPP/R5K1 w - - 0 1")
    hit = {e: sum(play.choose(b, e, random.Random(i)).uci() == "a1a8" for i in range(30)) for e in (300, 1300)}
    assert hit[1300] > 20 and hit[1300] >= hit[300]


def test_finished_game_is_filed():
    r = client.post("/api/play/finish", json={"moves": MATE, "color": "b", "bot": "nora"}).json()
    g = db.one("SELECT * FROM games WHERE id=?", r["id"])
    assert (g["source"], g["account"], g["bot"], g["result"], g["termination"], g["white"], g["white_elo"]) == \
        ("bot", "Bots", "nora", "win", "checkmated", "Nora", 650)
    assert "Qh4#" in g["pgn"] and '[Result "0-1"]' in g["pgn"]
    assert db.one("SELECT 1 FROM jobs WHERE kind='analyse' AND key=?", r["id"])
    assert client.post("/api/play/finish", json={"moves": MATE[:2], "color": "w", "bot": "nora"}).status_code == 400
    lost = client.post("/api/play/finish", json={"moves": MATE[:2], "color": "w", "bot": "nora", "resigned": True}).json()["id"]
    assert db.one("SELECT result, termination FROM games WHERE id=?", lost)["termination"] == "resigned"


def test_strongest():
    r = client.post("/api/play/move", json={"moves": ["e2e4", "e7e5", "d1h5", "b8c6", "f1c4", "a7a6"], "elo": 3600, "think": 0.3})
    assert r.status_code == 200 and r.json()["san"] == "Qxf7#"
    bot = {"id": "x1", "name": "X", "title": "", "elo": 3600, "about": "", "face": "abc1", "country": "US"}
    play.check_bots([bot])
    for bad in ({"elo": 3601}, {"face": "<svg>"}, {"country": "usa"}):
        with pytest.raises(ValueError):
            play.check_bots([{**bot, **bad}])


def test_timed_game():
    body = {"moves": MATE[:3], "color": "w", "bot": "nora", "tc": "180+2", "clocks": [180, 179.5, 0]}
    gid = client.post("/api/play/finish", json={**body, "flag": "w"}).json()["id"]
    g = db.one("SELECT * FROM games WHERE id=?", gid)
    assert (g["result"], g["termination"], g["time_control"], g["base"], g["inc"], g["time_class"]) == ("loss", "timeout", "180+2", 180, 2, "blitz")
    assert "[%clk 0:02:59.5]" in g["pgn"] and '[TimeControl "180+2"]' in g["pgn"]
    gid = client.post("/api/play/finish", json={**body, "flag": "b"}).json()["id"]
    assert db.one("SELECT result FROM games WHERE id=?", gid)["result"] == "win"
    for bad in ({"clocks": [1, 2]}, {"tc": "abc"}, {"tc": "5"}, {"flag": "x"}, {"tc": None, "clocks": None, "flag": "w"}, {}):
        assert client.post("/api/play/finish", json={**body, **bad}).status_code == 400, bad
    assert [play.speed(60, 1), play.speed(180, 0), play.speed(300, 5), play.speed(600, 0)] == ["bullet", "blitz", "blitz", "rapid"]
    assert not play._can_win(play.chess.Board("8/8/8/4k3/8/8/4KN2/q7 w - - 0 1"), True)


def test_look():
    r = client.post("/api/look", json={"fen": "6k1/5ppp/8/8/8/8/5PPP/R5K1 w - - 0 1"}).json()
    assert r["lines"][0]["uci"] == "a1a8" and r["lines"][0]["mate"] == 1 and r["wp"] > 99
    assert client.post("/api/look", json={"fen": "R5k1/5ppp/8/8/8/8/5PPP/6K1 b - - 1 1"}).json()["over"] == "checkmate"
    assert client.post("/api/look", json={"fen": "nonsense"}).status_code == 400


def test_faces(tmp_path, monkeypatch):
    monkeypatch.setattr(own, "DIR", tmp_path)
    assert client.post("/api/own/face/me", files={"files": ("a.png", PNG)}).json()["faces"]["me"]
    assert client.get("/api/own/face-me").content == PNG
    assert client.post("/api/own/face/me", files={"files": ("a.png", b"<svg/>")}).status_code == 400
    assert client.request("DELETE", "/api/own/face/me").json()["faces"] == {}


def test_people(tmp_path, monkeypatch):
    monkeypatch.setattr(people, "DIR", tmp_path)
    asked = []

    def get(url, **_):
        asked.append(url)
        req = httpx.Request("GET", url)
        if "elsewhere" in url or url.endswith(".png"):
            return httpx.Response(200, content=PNG, request=req) if url.endswith(".png") else httpx.Response(200, json={"avatar": "https://evil.example/x.png"}, request=req)
        if "offline" in url:
            raise httpx.ConnectError("no")
        if "nobody" in url:
            return httpx.Response(404, request=req)
        return httpx.Response(200, json={"avatar": "https://images.chesscomfiles.com/a.png", "title": "GM", "country": "https://api.chess.com/pub/country/TR"}, request=req)
    monkeypatch.setattr(httpx, "get", get)
    a = client.get("/api/people/SomeOne").json()
    assert a["title"] == "GM" and a["country"] == "TR" and client.get(a["photo"]).content == PNG
    client.get("/api/people/someone")
    assert len(asked) == 2                                          # kept
    assert client.get("/api/people/nobody").json() == {"title": None, "photo": None}
    assert client.get("/api/people/elsewhere").json()["photo"] is None and not any("evil" in u for u in asked)
    assert client.get("/api/people/offline").json()["later"]        # asked again next time


def test_titles_and_faces_for_people(tmp_path, monkeypatch):
    monkeypatch.setattr(own, "DIR", tmp_path)
    t = {"me": "GM", "u-some_one-1": "Boss", "n-1a2b": "IM"}
    assert client.put("/api/settings", json={"titles": t}).json()["titles"] == t
    for bad in ({"../x": "GM"}, {"me": "far too long"}, {"me": ""}, ["GM"]):
        assert client.put("/api/settings", json={"titles": bad}).status_code == 400
    client.put("/api/settings", json={"titles": {}})
    assert client.post("/api/own/face/u-some_one-1", files={"files": ("a.png", PNG)}).json()["faces"]["u-some_one-1"]
    assert client.get("/api/own/face-u-some_one-1").content == PNG
