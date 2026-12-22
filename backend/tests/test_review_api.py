"""The review's "find a better move" check and the game shapes used by the lists."""
from app import db, shapes, train

BH5 = "100000000001"          # 9...Bh5 loses the bishop to g4; 9...Bxf3 was the move


def test_try_in_review(analysed):
    good = train.check_game_move(BH5, 19, "g4f3")
    assert good["ok"] and good["san"] == "Bxf3" and good["loss"] <= 5
    played = train.check_game_move(BH5, 19, "g4h5")
    assert not played["ok"] and played["class"] in ("mistake", "blunder") and played["refutation"][0] == "g4"
    assert train.check_game_move(BH5, 19, "a1a8").get("illegal")


def test_try_records_nothing(analysed):
    n = lambda t: db.one(f"SELECT COUNT(*) n FROM {t}")["n"]
    before = (n("attempts"), n("jobs"), n("explanations"))
    train.check_game_move(BH5, 19, "g4h5")
    assert (n("attempts"), n("jobs"), n("explanations")) == before


def test_shapes(analysed):
    s = shapes.all_shapes()
    for g in db.q("SELECT id, ply_count, my_color FROM games WHERE status='done'"):
        w = s[g["id"]]["w"]
        assert len(w) == g["ply_count"] + 1 and all(0 <= x <= 100 for x in w)
        assert s[g["id"]]["fen"]
        assert 0 < len(s[g["id"]]["line"]) <= 8
    # my point of view: the blunder on ply 19 (I am Black there) drops my win chance
    assert s[BH5]["w"][20] < s[BH5]["w"][19] - 15
    assert shapes.all_shapes()[BH5] is s[BH5]          # served from memory the second time
