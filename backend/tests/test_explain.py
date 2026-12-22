import copy

import pytest

from app import claude, explain, facts

GOOD = {
    "why_not": "After Bh5, White plays g4 and your bishop on h5 is trapped by the pawn on g4. White can take it later "
               "with gxh5, and all you get back is that pawn. Your winning chances drop from 40% to 9%.",
    "what_to_notice": "White's last move, h3, attacked your bishop on g4. On g4 your bishop can also capture the "
                      "knight on f3.",
    "what_best_does": "Bxf3 trades your attacked bishop for White's knight on f3. Your chances stay at 40%.",
    "line_notes": [{"line": "refutation", "ply": 0, "note": "g4 attacks your bishop on h5."},
                   {"line": "best", "ply": 1, "note": "Nxf3 recaptures."}],
}


@pytest.fixture(scope="module")
def bh5(analysed):
    ctx = explain._ctx("100000000001", 19)
    _, d = explain.get_facts(ctx)
    return ctx["fen"], d["facts"]


def test_facts_bh5(bh5):
    fen, f = bh5
    assert f["move"]["san"] == "Bh5"
    assert f["threat_before"]["move"] == "hxg4" and f["threat_before"]["captures"]["piece"] == "bishop"
    assert f["refutation"]["line"][0] == "g4"
    assert any(m["type"] == "trapped" and m["piece"]["square"] == "h5" for m in f["refutation"]["steps"][0]["motifs"])
    assert f["best"]["san"] == "Bxf3"
    assert f["kind"] in ("wrong_fix", "trapped_piece")
    t = facts.template(f)
    assert "trapped" in t["why_not"] and "h3" in t["what_to_notice"]


def test_validator_accepts_true_prose(bh5):
    fen, f = bh5
    assert claude.validate(fen, f, GOOD) == []


@pytest.mark.parametrize("field,text,needle", [
    ("why_not", "After Bh5, White plays Qa8 winning the b7 pawn.", "Qa8"),           # move not in the facts
    ("what_best_does", "Bxf3 removes the knight on e4.", "knight on e4"),            # wrong piece placement
    ("what_to_notice", "Your bishop on g4 attacks the rook on a8.", "attack claim"),  # false attack
    ("why_not", "Your chances drop from 40% to 22%.", "22%"),                        # invented number
])
def test_validator_rejects(bh5, field, text, needle):
    fen, f = bh5
    p = copy.deepcopy(GOOD)
    p[field] = text
    problems = claude.validate(fen, f, p)
    assert any(needle in x for x in problems), problems


def test_line_note_out_of_range(bh5):
    fen, f = bh5
    p = copy.deepcopy(GOOD)
    p["line_notes"] = [{"line": "best", "ply": 40, "note": "x"}]
    assert claude.validate(fen, f, p)


@pytest.mark.live
@pytest.mark.parametrize("who", claude.WRITERS)
def test_live(bh5, who, monkeypatch):
    fen, f = bh5
    monkeypatch.setattr(claude, "writer", lambda: who)
    status, prose, problems = claude.explain(fen, f)
    assert status == "ok", problems


def test_tempo_is_not_a_threat(games):
    """After 1.e4 d6 2.d4 Nf6 3.Bd3 (Black to move), a free White move like Nc3 gains win% but is not a threat; e5 (kicking the knight,
    exf6 next) is."""
    from app import db, engine, facts, motifs
    import chess
    b = chess.Board()
    for s in ("e4", "d6", "d4", "Nf6", "Bd3"):
        b.push_san(s)
    nb = b.copy(stack=False)
    nb.push(chess.Move.null())
    assert not motifs.concrete(nb, ["Nc3", "g6"])
    tn = int(db.get_setting("threat_nodes"))
    cp = engine.analyse(nb, tn, 1)[0]["cp"]
    assert facts.real_threat(nb, ["Nc3", "g6"], cp, tn) == (False, None)
    real, follow = facts.real_threat(nb, ["e5", "Nd5"], cp, tn)
    assert real and follow[0] == "exf6"


def test_position_preview_has_no_side_effects(analysed):
    from app import db
    jobs_before = db.one("SELECT COUNT(*) n FROM jobs")["n"]
    p = explain.preview("100000000001", 19)
    assert p["san"] == "Bh5" and p["fen"].split(" ")[1] == "b"
    assert p["best"]["uci"] and p["last"]
    assert db.one("SELECT COUNT(*) n FROM jobs")["n"] == jobs_before
