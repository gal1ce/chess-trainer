import chess
import pytest

from app import chesscore, importer
from app.chesscore import classify, hanging, wp
from tests.conftest import moves


def test_wp_formula_matches_report():
    assert wp(0) == pytest.approx(50)
    assert wp(300) == pytest.approx(75.1, abs=0.1)
    assert wp(-300) == pytest.approx(100 - wp(300))
    assert wp(10000) > 99.9


def test_classes():
    assert classify(0, True, 0) == "best"
    assert classify(2.9, False, None) == "good"
    assert classify(4.5, False, 1) == "good"          # top 3 within 5
    assert classify(4.5, False, None) == "imprecise"
    assert classify(12, False, None) == "inaccuracy"
    assert classify(25, False, None) == "mistake"
    assert classify(30, False, None) == "blunder"


def test_hanging_piece():
    # white knight on e5 attacked by the d6 pawn: attacked by a lower-value piece
    b = chess.Board("rnbqkb1r/ppp2ppp/3p1n2/4N3/4P3/8/PPPP1PPP/RNBQKB1R w KQkq - 0 4")
    assert [h["square"] for h in hanging(b, chess.WHITE)] == ["e5"]
    assert hanging(b, chess.BLACK) == []


def test_pgn_import_detects_side_and_result():
    pgn = """[Event "vs bot"]\n[White "player_one"]\n[Black "Martin"]\n[Result "1-0"]\n\n1. e4 e5 2. Qh5 Nc6 3. Bc4 Nf6 4. Qxf7# 1-0"""
    ids = importer.import_pgn_text(pgn)
    from app import db
    g = db.one("SELECT * FROM games WHERE id=?", ids[0])
    assert g["my_color"] == "w" and g["result"] == "win" and g["termination"] == "checkmated"
    assert importer.import_pgn_text(pgn) == ids          # idempotent


def test_pgn_import_unknown_side():
    with pytest.raises(ValueError):
        importer.import_pgn_text('[White "a"]\n[Black "b"]\n\n1. e4 e5 *')


def test_bh5_game(analysed):
    """100000000001: 10...Bh5? lets 11.g4 trap the bishop (REPORT.md, −1.0 → −6.0)."""
    mv = moves("100000000001")
    assert len(mv) == 36
    bh5 = next(m for m in mv if m["san"] == "Bh5")
    assert bh5["mine"] and bh5["move_no"] == 10
    assert bh5["cls"] in ("mistake", "blunder") and bh5["explain"]
    assert bh5["refutation"][0] == "g4"
    assert bh5["top"][0]["san"] != "Bh5"
    # the bishop on g4 was already attacked by the h3 pawn: the null-move threat finds hxg4
    assert bh5["threat"]["san"] == "hxg4" and bh5["threat"]["gain"] >= 15


def test_stalemate_games(analysed):
    from app import db
    import json
    for gid in ("100000000002", "100000000003"):
        stats = json.loads(db.one("SELECT stats FROM games WHERE id=?", gid)["stats"])
        assert stats["stalemate"] is True
        assert stats["thrown"] is True            # I was winning (≥85%) and only drew
        assert stats["max_wp"] >= 97


def test_rows_are_consistent(analysed):
    for gid in analysed:
        mv = moves(gid)
        assert [m["ply"] for m in mv] == list(range(len(mv)))
        for m in mv:
            assert 0 <= m["loss"] <= 100
            assert m["cls"] in ("best", "good", "imprecise", "inaccuracy", "mistake", "blunder")
            b = chess.Board(m["fen"])
            assert b.is_legal(chess.Move.from_uci(m["uci"]))
            for t in m["top"]:
                assert b.is_legal(chess.Move.from_uci(t["uci"]))
            if m["cls"] == "best":
                assert m["loss"] == 0


def test_second_account_game(analysed):
    mv = moves("100000000006")
    assert mv and any(m["mine"] for m in mv)
    assert chesscore.accuracy_from_loss(0) == pytest.approx(100, abs=0.1)
