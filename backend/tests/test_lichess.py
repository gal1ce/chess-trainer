"""Step 6: Lichess puzzle import, puzzles and threat drills built from real puzzles, Glicko-2 puzzle ratings."""
import csv
import json
import time

import pytest

from app import db, glicko, lichess, srs, train

from .conftest import FIX

SAMPLE = FIX / "lichess_sample.csv"


def test_glicko2_matches_the_paper():
    # Glickman's worked example: 1500/200/0.06 against 1400/30 (win), 1550/100 (loss), 1700/300 (loss)
    r, rd, vol = glicko.rate(1500, 200, 0.06, [(1400, 30, 1), (1550, 100, 0), (1700, 300, 0)])
    assert round(r, 2) == pytest.approx(1464.06, abs=0.02)
    assert round(rd, 2) == pytest.approx(151.52, abs=0.02)
    assert vol == pytest.approx(0.05999, abs=1e-5)


@pytest.fixture(scope="module")
def imported():
    with open(SAMPLE, newline="") as f:
        n = lichess.import_rows(f)
    return n


def test_import_keeps_only_the_filtered_puzzles(imported):
    with open(SAMPLE, newline="") as f:
        rows = list(csv.reader(f))[1:]
    kept = {r[0] for r in rows if lichess.keep(r)}
    assert imported == len(kept) > 0
    stored = {r["id"] for r in db.q("SELECT id FROM lichess_puzzles")}
    assert stored == kept
    # a dropped row really fails the filter (rating, RD, popularity or play count)
    dropped = next(r for r in rows if r[0] not in kept)
    assert not lichess.keep(dropped)
    p = db.one("SELECT * FROM lichess_puzzles WHERE id='0000D'")
    assert p["rating"] == 1460 and "endgame" in p["themes"]


def _row(pid: str) -> dict:
    return dict(db.one("SELECT * FROM lichess_puzzles WHERE id=?", pid))


def test_puzzle_steps_follow_the_lichess_solution(imported):
    # 0000D: White plays Qxd6, Black answers Rd8, Qxd8+ Bxd8
    d = lichess.build_puzzle(_row("0000D"), int(db.get_setting("analysis_nodes")))
    assert d["side"] == "b"
    assert d["source"]["intro"]["uci"] == "d3d6"
    assert [s["best"] for s in d["steps"]] == ["f8d8", "f6d8"]
    assert d["steps"][0]["reply"] == "d6d8" and d["steps"][1]["reply"] is None
    assert all(s["good"][0] == s["best"] for s in d["steps"])
    it = {"steps": d["steps"], "source": d["source"]}
    r = train.check_move(it, 0, "f8d8", want_prose=False)
    assert r["ok"] and r["next_step"] == 1 and r["reply"] == "d6d8"
    assert train.check_move(it, 1, "f6d8", want_prose=False)["done"]
    # taking the free-looking pawn instead loses the bishop's defence: rejected, with a refutation
    bad = train.check_move(it, 0, "b6b3", want_prose=False)
    assert not bad["ok"]


def test_threat_drill_from_a_puzzle(imported):
    # IARJj: after Qb7, White's threat is Qc5+ (deflection); the drill gives Black the move to see it
    d = lichess.build_threat(_row("IARJj"), int(db.get_setting("analysis_nodes")), int(db.get_setting("threat_nodes")))
    assert d is not None
    assert d["side"] == "b"
    assert "f8c5" in d["threat"]["accepted"]
    assert d["threat"]["top_gain"] >= 15
    assert d["steps"][0]["good"]


def _add(kind: str, data: dict) -> int:
    now = time.time()
    with db.tx() as con:
        cur = con.execute("INSERT INTO items(kind, fen, data, created) VALUES(?,?,?,?)",
                          (kind, data["steps"][0]["fen"], json.dumps(data), now))
        con.execute("INSERT INTO cards(item_id, box, due) VALUES(?, 0, ?)", (cur.lastrowid, now))
    return cur.lastrowid


def test_ratings_and_scheduling(imported):
    nodes = int(db.get_setting("analysis_nodes"))
    a = _add("puzzle", lichess.build_puzzle(_row("0000D"), nodes))
    start = lichess.rating("overall")["r"]
    r1 = srs.record(a, True, True, 0, 0, 4000, 9000)
    assert r1["ratings"][0]["after"] > r1["ratings"][0]["before"]
    assert r1["retired"] and r1["due"] > time.time() + 3000 * 86400     # solved first try: not scheduled again
    # a later attempt on the same puzzle does not move the rating again
    assert srs.record(a, False, False, 2, 1, 4000, None)["ratings"] == []
    assert lichess.rating("overall")["r"] > start

    b = _add("puzzle", lichess.build_puzzle(_row("00008"), nodes))
    before = lichess.rating("overall")["r"]
    r2 = srs.record(b, True, False, 1, 0, 4000, 30000)
    assert lichess.rating("overall")["r"] < before                       # a miss counts as a loss
    assert not r2["retired"] and r2["box"] == 1                          # missed: scheduled again
