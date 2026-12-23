"""The first start: what is asked, what is accepted, and that a database from before it is left as it was."""
import os
import subprocess
import sys
import time

import httpx
import pytest
import zstandard
from fastapi.testclient import TestClient

from app import claude, db, engine, explain, gemini, idle, importer, lichess, people, tasks
from app.main import app


@pytest.fixture
def fresh(tmp_path, monkeypatch):
    """An empty data folder of its own."""
    import threading
    monkeypatch.setattr(db, "DATA", tmp_path)
    monkeypatch.setattr(db, "DB_PATH", tmp_path / "trainer.db")
    monkeypatch.setattr(db, "_local", threading.local())
    db.init()
    return tmp_path


def test_nobody_is_built_in(fresh):
    s = db.all_settings()
    assert s["accounts"] == [] and not (s["main_account"] or s["player_name"] or s["engine_path"] or s["setup_done"])


def test_an_older_database_is_not_asked_again(fresh):
    for name, n in (("second", 1), ("first", 3)):
        db.ex("INSERT INTO accounts(username) VALUES(?)", name)
        for i in range(n):
            db.ex("INSERT INTO games(id, source, account, pgn, my_color, result) VALUES(?, 'chesscom', ?, '', 'w', 'win')", f"{name}{i}", name)
    db.init()
    assert db.get_setting("setup_done") is True
    assert db.get_setting("accounts") == ["first", "second"] and db.get_setting("main_account") == "first"
    # a main account chosen before the order decided comes first
    db.set_setting("main_account", "second")
    db.init()
    assert db.get_setting("accounts") == ["second", "first"]
    # answered once, it is never touched again
    db.set_setting("accounts", [])
    db.init()
    assert db.get_setting("accounts") == []


def test_settings(fresh, monkeypatch):
    synced = []
    monkeypatch.setattr(tasks, "sync_all", lambda: synced.append(db.get_setting("accounts")))
    c = TestClient(app)          # without its start-up: no workers, no network
    r = c.put("/api/settings", json={"player_name": "Ayşe", "titles": {"me": "Usta"}, "accounts": ["Some-One", "other_1"]})
    assert r.status_code == 200 and r.json()["main_account"] == "Some-One" and synced == [["Some-One", "other_1"]]
    assert c.put("/api/settings", json={"accounts": ["other_1", "Some-One"], "country": "TR"}).json()["main_account"] == "other_1" and len(synced) == 1
    assert c.put("/api/settings", json={"accounts": ["other_1"]}).json()["main_account"] == "other_1"
    for bad in ({"accounts": ["a b"]}, {"accounts": "x"}, {"player_name": "x" * 33}, {"player_name": 3}, {"player_name": "a\nb"}, {"setup_done": "yes"},
                {"main_account": "other_1"}, {"country": "Turkey"}, {"country": None}):
        assert c.put("/api/settings", json=bad).status_code == 400, bad
    assert db.get_setting("player_name") == "Ayşe"


def test_exists(fresh, monkeypatch):
    codes = {"real": 200, "nobody": 404, "down": 503}
    monkeypatch.setattr(httpx, "get", lambda url, **k: httpx.Response(codes[url.rsplit("/", 1)[1]], json={}, request=httpx.Request("GET", url)))
    assert people.exists("Real") and not people.exists("nobody") and not people.exists("../x")
    with pytest.raises(ValueError, match="does not answer"):
        people.exists("down")
    assert people.one("real") == {"title": None, "photo": None}


def test_a_pasted_game_knows_the_name(fresh):
    db.set_setting("player_name", "Ayşe")
    gid, = importer.import_pgn_text('[White "Bob"]\n[Black "ayşe"]\n[Result "0-1"]\n\n1. f3 e5 2. g4 Qh4# 0-1')
    assert db.one("SELECT my_color FROM games WHERE id=?", gid)["my_color"] == "b"


def test_without_claude(fresh, monkeypatch):
    monkeypatch.setattr(gemini, "find", lambda: None)
    monkeypatch.setattr(claude.computer, "which", lambda n: "/bin/claude")
    assert not claude.enabled()          # nobody was asked yet
    db.set_setting("setup_done", True)
    assert claude.enabled()
    db.set_setting("claude_on", False)
    assert not claude.enabled() and explain.queue_game("x", 0) == 0
    monkeypatch.setattr(claude.computer, "which", lambda n: None)
    db.set_setting("claude_on", True)
    assert not claude.enabled()


def test_the_reader_is_the_player(fresh):
    assert "a chess player who wants" in claude.system()
    db.set_setting("main_account", "me")
    row = "INSERT INTO games(id, source, account, pgn, my_color, result, white_elo, black_elo, rated, time_class, end_time) VALUES(?, 'chesscom', ?, '', ?, 'win', ?, ?, 1, ?, ?)"
    db.ex(row, "a", "me", "w", 1432, 900, "rapid", 10)
    db.ex(row, "b", "me", "b", 900, 1200, "blitz", 20)
    db.ex(row, "c", "other", "w", 700, 900, "rapid", 30)
    assert "a club player (rated about 1450)" in claude.system() and "{" not in claude.system()


def test_puzzle_file(fresh):
    rows = "PuzzleId,FEN,Moves,Rating,RatingDeviation,Popularity,NbPlays,Themes,GameUrl,OpeningTags\nabc,8/8/8/8/8/8/8/K1k5 w - - 0 1,a1a2 c1c2,900,75,95,5000,mate,,\n"
    f = fresh / "p.csv.zst"
    f.write_bytes(zstandard.compress(rows.encode()))
    assert lichess.import_file(f) == 1 and lichess.count() == 1


def test_engine_is_found(fresh, monkeypatch):
    monkeypatch.setattr(db, "ROOT", fresh)
    monkeypatch.setattr(engine.shutil, "which", lambda n: None)
    assert engine.find() is None
    own = fresh / "engine" / ("stockfish.exe" if engine.system.WINDOWS else "stockfish")
    own.parent.mkdir()
    own.write_text("")
    db.set_setting("engine_path", "/not/there")
    assert engine.find() == str(own)


def test_idle(monkeypatch):
    killed = []
    monkeypatch.setattr(idle.os, "kill", lambda *a: killed.append(a))
    monkeypatch.setattr(idle.signal, "raise_signal", lambda *a: killed.append(a))      # Windows: for real it would end the tests
    idle.start()
    assert not killed          # off unless asked for
    monkeypatch.setenv("CT_IDLE_MINUTES", "0.002")
    idle.start()
    time.sleep(0.4)
    assert len(killed) == 1


def test_closing_while_an_engine_thinks(tmp_path):
    """The app has to end even when a search is running: a process left behind holds the lock, and Lossless would not start again."""
    code = """if 1:
        import threading, time, chess
        from app import db, engine, worker
        db.init()
        engine.analyse(chess.Board(), 1000, 1)
        def think():
            try:
                engine.analyse(chess.Board(), 500_000_000, 3)
            except Exception:                    # its engine is closed under it; printing that while Python ends would crash it
                pass
        threading.Thread(target=think, daemon=True).start()
        time.sleep(1.5)
        worker.stop()
    """
    env = {**os.environ, "CT_DATA": str(tmp_path)}
    exe = engine.find()
    code = code.replace("db.init()", f"db.init(); db.set_setting('engine_path', {exe!r})")
    assert subprocess.run([sys.executable, "-c", code], cwd=db.ROOT / "backend", env=env, timeout=60).returncode == 0
