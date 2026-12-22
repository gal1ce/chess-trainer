"""The profile: what comes from chess.com, countries of opponents, candidates for great moves, puzzle level."""
import json
import time

import httpx
import pytest

from app import db, lichess, profile


class R:
    def __init__(self, body, code=200):
        self.body, self.status_code = body, code

    def json(self):
        return self.body

    def raise_for_status(self):
        if self.status_code >= 400:
            raise httpx.HTTPStatusError("no", request=None, response=None)


def test_settings():
    for k, v in (("motto", " x"), ("motto", "a" * 121), ("motto", 3), ("puzzle_level", "hard")):
        with pytest.raises(ValueError):
            profile.check_setting(k, v)
    profile.check_setting("motto", "I hate chess")
    profile.check_setting("puzzle_level", "harder")


def test_site_is_kept_for_a_day_without_a_connection(monkeypatch):
    monkeypatch.setattr(httpx, "get", lambda url, **k: R({"chess_rapid": {"best": {"rating": 687}}, "tactics": {"highest": {"rating": 1451}}}
                                                         if url.endswith("/stats") else {"joined": 5, "league": "Champion"}))
    v = profile.site("Someone")
    assert v["joined"] == 5 and v["best"] == {"rapid": 687} and v["puzzles"] == 1451
    profile._site.clear()

    def down(*a, **k):
        raise httpx.ConnectError("down")
    monkeypatch.setattr(httpx, "get", down)
    assert profile.site("someone") == v
    assert profile.site("nobody-yet") == {}
    assert profile.site("../x") == {}


def test_countries(games, monkeypatch):
    names = profile._missing()
    assert names and names == [n.lower() for n in names]
    monkeypatch.setattr(profile, "PAUSE", 0)
    monkeypatch.setattr(httpx, "get", lambda url, **k: R({"country": "https://api.chess.com/pub/country/TR"}) if names[0] in url else R({}, 404))
    profile.find_lands()
    for _ in range(100):
        if not profile._missing():
            break
        time.sleep(0.02)
    assert profile._missing() == []
    assert profile.lands()[names[0]] == "TR" and len(profile.lands()) == 1


def test_finds(analysed):
    v = profile.finds(0)
    assert v["at"] > 0
    for m in v["moves"]:
        d = json.loads(db.one("SELECT data FROM moves WHERE game_id=? AND ply=?", m["g"], m["ply"])["data"])
        assert d["mine"] and d["loss"] <= 2 and len(m["options"]) >= 2
    assert profile.finds(v["at"])["moves"] == []


def test_new_level_only_moves_untried_puzzles(monkeypatch):
    monkeypatch.setattr(lichess, "fill", lambda *a: 0)
    ids = [db.ex("INSERT INTO items(kind, fen, data, created) VALUES('puzzle', ?, '{}', 0)", f).lastrowid for f in ("untried", "tried")]
    for i in ids:
        db.ex("INSERT INTO cards(item_id, due) VALUES(?, 0)", i)
    db.ex("INSERT INTO attempts(item_id, ts, solved, first_try) VALUES(?, 0, 0, 0)", ids[1])
    try:
        lichess.new_level()
        assert [db.one("SELECT suspended s FROM cards WHERE item_id=?", i)["s"] for i in ids] == [1, 0]
        assert sum(profile.practice_days().values()) >= 1
    finally:
        for i in ids:
            db.ex("DELETE FROM attempts WHERE item_id=?", i); db.ex("DELETE FROM cards WHERE item_id=?", i); db.ex("DELETE FROM items WHERE id=?", i)
