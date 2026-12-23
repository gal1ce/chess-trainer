import chess

from app import coords, db


def _run(n, orientation, ms, every_wrong=0):
    coords.add_trials([{"mode": "find", "orientation": orientation, "target": "e4", "answer": "e4",
                        "correct": not (every_wrong and i % every_wrong == 0), "ms": ms} for i in range(n)])


def test_levels_fade_and_return(games):
    db.ex("DELETE FROM coord_trials"); db.ex("DELETE FROM settings WHERE key='coord_levels'")
    assert coords.levels()["w"] == "full"
    _run(99, "w", 1200)
    assert coords.levels()["w"] == "full"            # needs 100 trials
    _run(1, "w", 1200)
    assert coords.levels()["w"] == "edge"
    assert coords.levels()["b"] == "full"            # orientations are separate
    _run(100, "w", 1900)
    assert coords.levels()["w"] == "faint"
    _run(100, "w", 2500)                             # between the thresholds: stays
    assert coords.levels()["w"] == "faint"
    _run(100, "w", 1500, every_wrong=5)              # 80% accuracy: one step back
    assert coords.levels()["w"] == "edge"
    assert coords.levels()["w_progress"]["trials"] == 0


def test_square_stats_last_10(games):
    db.ex("DELETE FROM coord_trials")
    coords.add_trials([{"mode": "name", "orientation": "b", "target": "c3", "answer": "c3", "correct": True, "ms": 9000}] * 5
                      + [{"mode": "name", "orientation": "b", "target": "c3", "answer": "d3", "correct": False, "ms": 1000}] * 10)
    s = coords.stats("name", "b")["squares"]["c3"]
    assert s["n"] == 10 and s["accuracy"] == 0 and s["median_ms"] == 1000


def test_positions_are_legal(analysed):
    ps = coords.positions(20)
    assert len(ps) == 20
    for p in ps:
        b = chess.Board(p["fen"])
        assert b.san(b.parse_san(p["san"])) == p["san"]


def test_each_exercise_has_its_own_stats(games):
    db.ex("DELETE FROM coord_trials")
    t = lambda mode, target, ok=True, ms=4000: {"mode": mode, "orientation": "w", "target": target, "answer": "", "correct": ok, "ms": ms}
    coords.add_trials([t("find", "e4", ms=1000), t("play", "Nbd2"), t("play", "exd8=Q+", False), t("play", "O-O"), t("play", "Qxd2#", ms=6000)])
    s = coords.stats("play", "w")
    assert set(s["squares"]) == {"d2", "d8"} and s["squares"]["d2"]["median_ms"] == 5000
    assert set(s["pieces"]) == {"Knight", "Pawn", "Castling", "Queen"} and s["pieces"]["Pawn"]["accuracy"] == 0
    assert s["total"]["n"] == 4 and s["total"]["right"] == 3
    assert coords.stats("find", "w")["pieces"] == {} and set(coords.stats("find", "w")["squares"]) == {"e4"}
    assert coords.stats("write", "w")["total"] is None and coords.stats("play", "b")["other"] == 4


def test_runs_stay_apart(games):
    db.ex("DELETE FROM coord_trials")
    t = lambda ts, mode, target, ok=True, ms=4000: {"ts": ts, "mode": mode, "orientation": "w", "target": target, "answer": "a1", "correct": ok, "ms": ms}
    coords.add_trials([t(1, "find", "e4", ms=9000), t(1, "find", "c3", False)])
    coords.add_trials([t(2, "find", "e4", ms=1000), t(2, "find", "b2", ms=2000), t(2, "find", "e4", ms=3000)])
    coords.add_trials([t(3, "play", "Qxd2#"), t(3, "play", "O-O")])
    new, old = coords.runs("find")
    assert [x["target"] for x in new["trials"]] == ["e4", "b2", "e4"] and (new["n"], new["right"], new["median_ms"]) == (3, 3, 2000)
    assert [x["ms"] for x in old["trials"]] == [9000, 4000] and old["right"] == 1
    assert [x["square"] for x in coords.runs("play")[0]["trials"]] == ["d2", None]
    assert len(coords.runs("find", 1)) == 1 and coords.runs("write") == []
