"""The moves before a practice position."""
import json
import time
from types import SimpleNamespace

import chess

from app import db, train

SANS = "e4 e5 Nf3 Nc6 Bc4 Nf6".split()


def add(data, fen, game_id=None, ply=None):
    with db.connect() as con:
        cur = con.execute("INSERT INTO items(kind, fen, data, game_id, ply, created) VALUES('puzzle', ?, ?, ?, ?, ?)",
                          (fen, json.dumps(data), game_id, ply, time.time()))
        con.commit()
        return cur.lastrowid


def after(n):
    b = chess.Board()
    for s in SANS[:n]:
        b.push_san(s)
    return b.fen()


def test_until_the_position():
    assert train._until(SANS, after(4)) == ["e2e4", "e7e5", "g1f3", "b8c6"]
    assert len(train._until(SANS, after(6))) == 6
    assert train._until(SANS, "8/8/8/8/8/8/8/8 w - - 0 1") is None


def test_puzzle_game_is_fetched_once(monkeypatch):
    calls = []
    monkeypatch.setattr(train.httpx, "get", lambda url, **k: calls.append(url) or SimpleNamespace(
        raise_for_status=lambda: None, json=lambda: {"game": {"pgn": " ".join(SANS)}}))
    i = add({"source": {"lichess": "abcde"}}, after(5))
    try:
        assert train.history(i)["moves"][-1] == "f1c4" and train.history(i)["moves"][-1] == "f1c4"
        assert calls == ["https://lichess.org/api/puzzle/abcde"]
    finally:
        db.ex("DELETE FROM items WHERE id=?", i)


def test_offline_puzzle_has_no_history(monkeypatch):
    def down(*a, **k):
        raise train.httpx.ConnectError("offline")
    monkeypatch.setattr(train.httpx, "get", down)
    i = add({"source": {"lichess": "abcde"}}, after(5))
    try:
        assert train.history(i) == {"fen": None, "moves": []}
    finally:
        db.ex("DELETE FROM items WHERE id=?", i)
