"""The course files are sound, progress is kept, and opponents answer the way they do in my games."""
import random
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import chess
import httpx
import pytest

from app import course, db, engine
from app.chesscore import wp

LIMIT = 5.0                    # win% a course move may lose against the best one


@pytest.mark.parametrize("cid", course.ids())
def test_file(cid):
    c = course.load(cid)
    vs = c["variations"]
    assert len({v["id"] for v in vs}) == len(vs)
    assert [v["stage"] for v in vs] == sorted(v["stage"] for v in vs), "chapter by chapter"
    assert {v["stage"] for v in vs} == set(range(1, len(c["chapters"]) + 1)), "no empty chapter"
    for v in vs:
        assert v["piece"] and v["about"]
        assert v["lines"][0]["also"] is None, "the main line comes first"
        assert all(("w" if l["also"] % 2 == 0 else "b") != c["side"] for l in v["lines"] if l["also"] is not None), "a side reply is theirs"
        assert all(len(l["moves"]) >= v["key"] - 1 for l in v["lines"][:1])
        if v["other"]:
            continue
        for l in v["lines"]:                                # one answer to every position, or training contradicts itself
            b = chess.Board()
            for s in l["moves"]:
                if ("w" if b.turn else "b") == c["side"]:
                    assert c["book"][b.epd()] == s["uci"], f"{v['id']}: {s['san']} in {b.fen()}"
                b.push_uci(s["uci"])


@pytest.mark.parametrize("cid", course.ids())
def test_moves_are_good(cid):
    c, todo = course.load(cid), {}
    for v in c["variations"]:
        for l in v["lines"]:
            b = chess.Board()
            for s in l["moves"]:
                if ("w" if b.turn else "b") == c["side"]:
                    todo[b.epd(), s["uci"]] = (b.copy(stack=False), s, v)
                b.push_uci(s["uci"])

    def loss(x, nodes=1_000_000):
        b, s, v = x
        top = engine.analyse(b, nodes, 3)
        cp = next((t["cp"] for t in top if t["pv"][0] == s["uci"]), None)
        if cp is None:
            cp = engine.eval_move(b, chess.Move.from_uci(s["uci"]), nodes)["cp"]
        # another system may cost a little more: gambits are sharp on purpose, and say so
        return v["id"], s["san"], b.fen(), wp(top[0]["cp"]) - wp(cp), max(LIMIT, v["tolerance"])
    with ThreadPoolExecutor(int(db.get_setting("engine_workers"))) as pool:
        def over(rows, nodes):
            return [x for x, r in zip(rows, pool.map(lambda x: loss(x, nodes), rows)) if r[3] > r[4] + 1.5]
        # the search differs a little from run to run: what looks bad gets a second, deeper look
        bad = [(v["id"], s["san"], b.fen()) for b, s, v in over(over(list(todo.values()), 1_000_000), 3_000_000)]
    assert not bad


def test_progress():
    v = course.load("london")["variations"][0]
    line, t = v["lines"][0]["id"], 1_800_000_000.0
    assert course.record("london", v["id"], line, False, t)["due"] == t
    first = course.record("london", v["id"], line, True, t)
    assert first["known"] and first["due"] == t + course.DAY
    assert course.record("london", v["id"], line, True, t + 60)["due"] == first["due"], "too early to count again"
    assert course.record("london", v["id"], line, True, first["due"])["box"] == 2
    assert not course.record("london", v["id"], line, False, first["due"])["known"]
    with pytest.raises(KeyError):
        course.record("london", v["id"], "e2e4", True)
    got = next(x for x in course.get("london")["variations"] if x["id"] == v["id"])
    assert got["lines"][0]["tried"] and not got["lines"][0]["known"]


@pytest.fixture
def met():
    def add(i, moves, elo, color="w"):
        db.ex("""INSERT OR REPLACE INTO games(id, source, pgn, my_color, result, white_elo, black_elo, status)
                 VALUES(?, 'pgn', ?, ?, 'win', ?, ?, 'done')""", f"met-{i}", f'[Event "x"]\n[White "a (b) 1. c4"]\n\n{moves} 1-0\n', color, elo, elo)
    for i in range(6):
        add(i, "1. d4 {[%clk 0:10:00]} 1... d5 {[%clk 0:09:58]} 2. Bf4 Nc6 3. e3", 640)
    add(6, "1. d4 d5 2. Bf4 Bf5 3. e3", 350)
    yield
    db.ex("DELETE FROM games WHERE id LIKE 'met-%'")


def test_reply_is_what_they_played(met):
    moves = ["d2d4", "d7d5", "c1f4"]
    for seed in range(8):
        r = course.reply("london", moves, random.Random(seed))
        assert (r["san"], r["source"], r["n"]) == ("Nc6", "games", 6), "the 350 is below the limit"
        assert r["who"]["elo"] == 640 and r["who"]["result"] == "win" and not r["who"]["site"], "someone who really played it"
    assert next(v for v in course.get("london")["variations"] if v["id"] == "mirror")["met"]["n"] == 6
    db.set_setting("met_min", 0)
    try:
        assert course.reply("london", moves)["total"] == 7
        db.set_setting("met_max", 400)
        r = course.reply("london", moves)
        assert (r["san"], r["total"]) == ("Bf5", 1), "only the 350 is left"
        db.set_setting("met_max", 640)
        assert course.reply("london", moves)["total"] == 7, "the limit itself counts"
    finally:
        db.set_setting("met_max", 3500)
        db.set_setting("met_min", 500)


def test_reply_falls_back(monkeypatch):
    moves = ["d2d4", "g8f6", "c1f4", "c7c5", "e2e3"]
    assert course.reply("london", moves)["source"] == "course"
    assert course.reply("london", ["a2a3", "a7a6", "h2h3"])["uci"] is None
    db.set_setting("lichess_token", "lip_test12345")
    asked = []

    def ask(epd, groups, token):
        asked.append(groups)
        return {"moves": [{"san": "Qb6", "white": 10, "draws": 1, "black": 9}, {"san": "Qh9", "white": 1, "draws": 0, "black": 0}]}
    monkeypatch.setattr(course, "_ask", ask)
    try:
        r = course.reply("london", moves)
        assert (r["source"], r["san"], r["n"]) == ("lichess", "Qb6", 20)
        course.reply("london", moves)
        assert len(asked) == 1, "kept, not asked twice"
        monkeypatch.setattr(course, "_ask", lambda *a: (_ for _ in ()).throw(httpx.ConnectError("no")))
        assert course.reply("london", [*moves[:4], "c2c3"])["uci"] is None
    finally:
        course.set_token("")
        db.ex("DELETE FROM explorer")


def test_key(monkeypatch):
    from fastapi.testclient import TestClient
    from app.main import app
    web = TestClient(app)                                   # without `with`: no workers
    with pytest.raises(ValueError):
        course.set_token("two words")

    def no(*a):
        raise httpx.HTTPStatusError("", request=httpx.Request("GET", "https://x"), response=httpx.Response(401))
    monkeypatch.setattr(course, "_ask", no)
    assert web.post("/api/lichess/key", json={"key": "lip_test12345"}).status_code == 400
    assert web.get("/api/settings").json()["lichess_token"] is False
    monkeypatch.setattr(course, "_ask", lambda *a: {})
    assert web.post("/api/lichess/key", json={"key": "lip_test12345"}).json() == {"lichess": True}
    assert "lip_test12345" not in web.get("/api/settings").text
    assert web.post("/api/lichess/key", json={"key": ""}).json() == {"lichess": False}
    assert web.put("/api/settings", json={"lichess_token": "x"}).status_code == 400
    assert web.put("/api/settings", json={"met_min": "x"}).status_code == 400
    assert web.put("/api/settings", json={"met_min": 900, "met_max": 600}).status_code == 400
    assert web.put("/api/settings", json={"met_max": 499}).status_code == 400, "below the lowest one"
    assert web.put("/api/settings", json={"met_min": 300, "met_max": 600}).json()["met_max"] == 600
    web.put("/api/settings", json={"met_min": 500, "met_max": 3500})
    assert web.get("/api/opponents?side=w").json() == sorted(web.get("/api/opponents?side=w").json())


def test_lichess_groups():
    assert course.ratings(500) == [0, 1000], "no upper limit: the two nearest"
    assert course.ratings(500, 1000) == [0, 1000, 1200]
    assert course.ratings(300, 400) == [0], "a narrow range still asks for one group"
    assert course.ratings(0, 3499)[-1] == 2500
    assert course._span([1000, 1200]) == [1000, 1400] and course._span([2500]) == [2500, None]


def test_unlock():
    try:
        assert course.unlock("london", "queen") == ["queen"]
        assert course.unlock("london", "queen") == ["queen"], "once is enough"
        assert course.get("london")["opened"] == ["queen"]
        with pytest.raises(KeyError):
            course.unlock("london", "nothing")
    finally:
        db.ex("DELETE FROM settings WHERE key='course_open'")


def test_judge():
    start = ["d2d4", "d7d5"]
    assert course.judge("london", start, "c1f4")["course"]
    other = course.judge("london", start, "c2c4")
    assert other["ok"] and not other["course"] and other["book"]["san"] == "Bf4"
    assert not course.judge("london", start, "g2g4")["ok"]
    assert course.judge("london", start, None)["best"]["san"] == "Bf4"
    assert course.judge("london", ["a2a3", "a7a6"], None)["book"] is None
    with pytest.raises(ValueError):
        course.judge("london", start, "e1e5")


@pytest.mark.parametrize("cid", course.ids())
def test_every_variation_has_its_own_sign(cid):
    signs = (Path(__file__).parents[2] / "frontend/src/lib/course/signs.ts").read_text()
    icons = [v["icon"] for v in course.load(cid)["variations"]]
    assert len(set(icons)) == len(icons)
    assert all(f"/{i}-fill.svg" in signs for i in icons)


def test_listing(met):
    all_ = course.listing()
    london = next(c for c in all_ if c["id"] == "london")
    assert london["met"] == {"n": 6, "w": 6}, "each game once, only above the limit"
    assert not any(c["met"]["n"] for c in all_ if c["side"] == "b"), "they were played with White"
    assert london["cover"][:3] == ["d2d4", "d7d5", "c1f4"] and london["variations"] == 38
    assert all(c["blurb"] and c["colour"].startswith("#") for c in all_)
    assert len({c["colour"] for c in all_}) == len(all_), "told apart by their colour"


def test_progress_of_a_line_that_is_gone():
    """A course file may be edited later: what was learned in a line that has changed must not push the numbers over the total."""
    v = course.load("london")["variations"][0]
    before = next(c for c in course.listing() if c["id"] == "london")
    for var, line in ((v["id"], "d2d4 a7a6 a2a3"), ("no-such-variation", v["lines"][0]["id"])):
        db.ex("INSERT INTO course_lines(course, variation, line, known, box, due, seen) VALUES('london',?,?,1,1,0,4000000000)", var, line)
    try:
        assert next(c for c in course.listing() if c["id"] == "london") == before
        assert len(course.get("london")["variations"][0]["lines"]) == len(v["lines"])
    finally:
        db.ex("DELETE FROM course_lines WHERE seen=4000000000")


def test_a_broken_file_does_not_hide_the_others(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient
    from app.main import app
    good = (course.DIR / "london.pgn").read_text(encoding="utf-8")
    files = {"good": good, "empty": "", "half": good[:good.index("[Stage")], "illegal": good.replace("1. d4", "1. d5", 1), "headers": good.replace("[Key ", "[Kay ", 1),
             "cover": good.replace("[Cover ", "[Cover \"nothing\"]\n[Old ", 1), "nomoves": '[Event "x"]\n[Id "x"]\n\n*\n', "Bad_name2": good}
    for name, text in files.items():
        (tmp_path / f"{name}.pgn").write_text(text, encoding="utf-8")
    monkeypatch.setattr(course, "DIR", tmp_path)
    course.load.cache_clear()
    try:
        web = TestClient(app)
        assert [c["id"] for c in web.get("/api/courses").json()] == ["good"]
        r = web.get("/api/courses/headers")
        assert r.status_code == 400 and "headers.pgn" in r.json()["detail"]
        assert web.get("/api/courses/nothing").status_code == 404
        (tmp_path / "headers.pgn").write_text(good, encoding="utf-8")
        assert web.get("/api/courses/headers").status_code == 200, "repaired without a restart"
    finally:
        course.load.cache_clear()


def test_reply_knows_a_position_by_another_road():
    c = course.load("caro-kann")
    there = ["e2e4", "c7c6", "b1c3", "d7d5", "d2d4", "d5e4", "c3e4", "c8f5"]     # the course plays 2.d4 and 3.Nc3
    assert not any([s["uci"] for s in l["moves"][:8]] == there for v in c["variations"] for l in v["lines"])
    r = course.reply("caro-kann", there)
    assert r["source"] == "course" and r["uci"] in {"e4g3", "e4c5", "f1d3", "e4g5", "d1f3", "e4c3"}


def test_blunders_are_not_played_as_often_as_real_replies():
    c = course.load("french-advance")
    moves = "e2e4 e7e6 d2d4 d7d5 e4e5 c7c5 c2c3 b8c6 g1f3 d8b6 a2a3 c5d4 c3d4".split()
    got = course.reply("french-advance", moves)
    shares = course._as_often(c, course._board(moves).epd())
    assert got["source"] == "course" and "b6d4" not in shares, "nobody gives the queen for a pawn there"
    assert shares["g8e7"] == 61


def test_a_game_from_a_position():
    setup = '[SetUp "1"]\n[FEN "4k3/8/8/8/8/8/3P4/4K3 w - - 0 1"]\n\n'
    assert course._first_moves(f'{setup}1. d4 Kd7 *') == [("4k3/8/8/8/8/8/3P4/4K3 w - -", "d2d4"), ("4k3/8/8/8/3P4/8/8/4K3 b - -", "e8d7")]
    assert course._first_moves('[FEN "nonsense"]\n\n1. d4 d5 *') == []


def test_a_course_for_black():
    c = course.load("open-game")
    assert c["side"] == "b"
    assert all([s["uci"] for s in l["moves"][:2]] == ["e2e4", "e7e5"] for v in c["variations"] for l in v["lines"]), "a round starts there"
    assert all(v["key"] % 2 and v["piece"][0] == "w" for v in c["variations"]), "known by what White does"
    assert course.judge("open-game", ["e2e4", "e7e5", "g1f3"], None)["best"]["san"] == "Nc6"
    assert course.reply("open-game", ["e2e4", "e7e5"])["uci"]


def test_why(monkeypatch):
    from app import claude, explain
    on = {"claude_on": False, "there": False}
    monkeypatch.setattr(claude, "enabled", lambda asked=False: on["there"] and (asked or on["claude_on"]))
    r = course.why("london", ["d2d4", "d7d5", "c1f4"])
    assert "bishop" in r["template"]["why_not"] and r["facts"]["course"]["continues"][0] == "Nf6" and r["status"] == "facts"
    assert explain.by_key(r["key"])["template"] == r["template"]
    asked = []
    prose = {"why_not": "Bf4 brings the bishop out before e3.", "what_to_notice": "Nf6 is the usual answer.", "what_best_does": "", "line_notes": []}
    assert r["ask"] is None
    on["there"] = True                                      # switched off, but this one can be asked for
    line = ["d2d4", "d7d5", "c1f4"]
    assert course.why("london", line)["status"] == "facts" and course.why("london", line)["ask"]
    assert course.why("london", line, asked=True)["status"] == "queued" and explain.by_key(r["key"])["status"] == "queued"
    monkeypatch.setattr(claude, "run", lambda *a: asked.append(a) or prose)
    b = chess.Board()
    for u in ("d2d4", "d7d5"):
        b.push_uci(u)
    ctx = {"fen": b.fen(), "uci": "c1f4", "why": {"reader": "White", "course": r["facts"]["course"]}}
    assert explain.run_job(r["key"], ctx) == "defer"
    explain.run_job(r["key"], ctx | {"user": True, "asked": True})
    assert explain.by_key(r["key"])["prose"] == prose
    assert "their own move" in asked[0][0] and "why a move is played" in asked[0][1]
    # a move the course does not know, and one of the opponent's
    assert course.why("london", ["d2d4", "d7d5", "a2a3"])["facts"]["course"] is None
    assert course.why("london", ["d2d4", "d7d5"])["facts"]["side"] == "Black"
    assert explain.key(b.fen(), "c1f4") != r["key"]
    with pytest.raises(ValueError):
        course.why("london", [])
