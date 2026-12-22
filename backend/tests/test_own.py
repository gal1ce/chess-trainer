"""The player's own pieces: file names from the usual sources, and what is refused."""
import pytest

from app import own

SVG = b'<svg xmlns="http://www.w3.org/2000/svg"/>'


@pytest.mark.parametrize("name,code", [
    ("wP.svg", "wP"), ("bn.png", "bN"), ("w-k.webp", "wK"), ("white_pawn.png", "wP"), ("black-knight.svg", "bN"),
    ("rook-b.png", "bR"), ("Chess_qlt45.svg", "wQ"), ("Chess_bdt45.svg", "bB"), ("board.png", None), ("notes.txt", None)])
def test_code_of(name, code):
    assert own.code_of(name) == code


def test_save(tmp_path, monkeypatch):
    monkeypatch.setattr(own, "DIR", tmp_path / "own")
    assert own.state() == {"pieces": None, "board": None, "faces": {}}
    with pytest.raises(ValueError, match="Missing: .*bK"):
        own.save_pieces([(f"{c}.svg", SVG) for c in own.CODES if c != "bK"])
    assert own.state()["pieces"] is None and not own.picture("wP")
    assert own.save_pieces([(f"{c}.svg", SVG) for c in own.CODES])["pieces"]
    assert own.picture("bQ")[1] == "image/svg+xml"
    with pytest.raises(ValueError):
        own.save_board("board.png", b"not a picture")
    own.save_board("board.png", b"\x89PNG\r\n\x1a\n0000")
    own.save_board("board.jpg", b"\xff\xd8\xff0000")
    assert own.picture("board")[0].name == "board.jpg" and len(list((tmp_path / "own").glob("board.*"))) == 1
    assert own.picture("../trainer") is None
