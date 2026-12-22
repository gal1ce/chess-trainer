import json
import time

import chess
import pytest

from app import db, explain, items, srs, train

BH5 = "100000000001"
DAY = 86400


@pytest.fixture(scope="module")
def built(analysed):
    db.ex("DELETE FROM attempts"); db.ex("DELETE FROM cards"); db.ex("DELETE FROM items")
    n = sum(items.extract_game(g) for g in analysed)
    assert n > 0
    return {r["id"]: r for r in db.q("SELECT id, kind, ply, game_id FROM items")}


def _item(kind, ply, gid=BH5):
    r = db.one("SELECT id FROM items WHERE kind=? AND game_id=? AND ply=?", kind, gid, ply)
    assert r, (kind, ply)
    return train.item(r["id"])


def test_bh5_items(built):
    it = _item("own_mistake", 19)
    b = chess.Board(it["fen"])
    assert [b.san(chess.Move.from_uci(u)) for u in it["steps"][0]["good"]] == ["Bxf3"]
    assert it["source"]["played"] == "Bh5" and not it["crit"]      # Bd7 is only 5.9% worse: gap 5.8
    assert "threat" in it["hint"]["category"]
    t = _item("threat", 19)
    assert "h3g4" in t["threat"]["accepted"]
    assert all(i["kind"] != "own_mistake" or json.loads(db.one("SELECT data FROM items WHERE id=?", k)["data"])
               ["source"]["wp_before"] > 10 for k, i in built.items())


def test_kinds_and_no_duplicates(built):
    kinds = {r["kind"] for r in built.values()}
    assert {"own_mistake", "threat", "quiet"} <= kinds
    for r in db.q("SELECT kind, data FROM items"):
        d = json.loads(r["data"])
        for st in d["steps"]:
            assert st["good"] and st["best"] in st["good"]
            b = chess.Board(st["fen"])
            assert all(chess.Move.from_uci(u) in b.legal_moves for u in st["good"])
        if r["kind"] == "quiet":
            assert "plan" in d
    # a position trained as a missed chance is not also an own mistake
    mc = {r["fen"] for r in db.q("SELECT fen FROM items WHERE kind='missed_chance'")}
    om = {r["fen"] for r in db.q("SELECT fen FROM items WHERE kind='own_mistake'")}
    assert not (mc & om)


def test_check_moves(built):
    it = _item("own_mistake", 19)
    b = chess.Board(it["fen"])
    good = train.check_move(it, 0, b.parse_san("Bxf3").uci(), want_prose=False)
    assert good["ok"] and good.get("done")
    bad = train.check_move(it, 0, b.parse_san("Bh5").uci(), want_prose=False)
    assert not bad["ok"] and bad["same_as_game"] and bad["refutation"][0] == "g4"
    assert bad["class"] in ("mistake", "blunder")
    for _ in range(120):                     # the explanation is built in the background
        ex = explain.by_key(bad["explain"]["key"])
        if ex and ex["template"]:
            break
        time.sleep(0.5)
    assert ex["template"]["why_not"]
    weird = train.check_move(it, 0, b.parse_san("a6").uci(), want_prose=False)   # outside the top lines
    assert not weird["ok"] and weird["refutation"]
    assert train.check_move(it, 0, "a1a8")["illegal"]


def test_check_threat(built):
    it = _item("threat", 19)
    assert train.check_threat(it, "h3g4")["ok"]
    nb = chess.Board(it["threat"]["fen"])
    r = train.check_threat(it, nb.parse_san("a3").uci())
    assert not r["ok"] and r["gain"] < it["threat"]["top_gain"] - 5


def test_srs_boxes(built):
    iid = next(iter(built))
    db.ex("DELETE FROM attempts WHERE item_id=?", iid)
    db.ex("UPDATE cards SET box=0, streak=0, learned=0, last_day=NULL WHERE item_id=?", iid)
    t0 = 1_800_000_000
    r = srs.record(iid, True, True, 0, 0, 3000, 5000, now=t0)
    assert r["box"] == 1 and r["due"] == t0 + DAY
    assert not srs.record(iid, True, True, 0, 0, 3000, 5000, now=t0 + 60)["moved"]   # same day
    r = srs.record(iid, True, True, 0, 0, 3000, 5000, now=t0 + DAY)
    assert r["box"] == 2 and r["interval_days"] == 3
    r = srs.record(iid, True, True, 0, 0, 3000, 99000, now=t0 + 4 * DAY)               # slow: stays
    assert r["box"] == 2 and r["streak"] == 3 and r["learned"]
    r = srs.record(iid, True, False, 1, 0, 3000, 9000, now=t0 + 8 * DAY)               # missed: back to 1
    assert r["box"] == 1 and r["streak"] == 0 and not r["learned"]
    r = srs.record(iid, True, True, 0, 1, 3000, 9000, now=t0 + 9 * DAY)                # hinted: back to 1
    assert r["box"] == 1


def test_queue_due_first(built):
    ids = list(built)
    db.ex("UPDATE cards SET box=0, due=0, last_day=NULL")
    db.ex("UPDATE cards SET box=2, due=100 WHERE item_id=?", ids[-1])
    db.ex("UPDATE cards SET box=3, due=50 WHERE item_id=?", ids[-2])
    db.ex("UPDATE cards SET box=3, due=9e12 WHERE item_id=?", ids[-3])               # not due yet
    q = srs.queue(limit=5, now=1000)
    assert q[:2] == [ids[-2], ids[-1]] and ids[-3] not in q and len(q) == 5
    assert ids[-2] not in srs.queue(limit=5, exclude=[ids[-2]], now=1000)
    c = srs.counts(now=1000)
    assert sum(v["due"] for v in c.values()) == 2
