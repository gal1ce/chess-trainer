"""Playing against a bot, and looking into a position by hand.

Stockfish cannot be set weaker than about 1320, and its own strength limit does not fit in with the steps below that (its
2300 lost to the bot's 1400 here). So the bot always chooses for itself: every legal move is scored by a short search and
one is drawn, better moves and moves a person sees first (captures, recaptures, checks) being likelier. How often it errs at
400 to 650 is fitted to the chess.com games in the database (tools/bot_fit.py); outside that the steps were set by letting
the bots play each other, so a higher number is always stronger, but not measured against people.

Fischer, Nakamura and Carlsen are bots too. They open as they did in their own games (players/*.json, made by tools/players.py),
and after that, among moves that are about equally good, they take the one that is more like them (_like)."""
import json
import math
import random
import re
import time
from functools import lru_cache
from pathlib import Path

import chess
import chess.engine
import chess.pgn
import chess.polyglot

from . import db, engine, jobs, shapes
from .chesscore import VALUE, pv_san, wp

ACCOUNT = "Bots"                 # what these games are filed under, apart from the rated ones
LOOK_NODES = 40_000              # what the bot sees of a position
ELO = (200, 3600)
HUMAN = 2800                     # above this it is Stockfish itself, given more and more to look at
# rating: (temperature, share of moves made without looking). At a temperature of 9 a move that costs 9% is e times rarer
FIT = [(200, 22.0, 0.24), (400, 13.0, 0.17), (650, 9.0, 0.12), (1000, 4.0, 0.04), (1400, 2.2, 0.015), (2000, 1.0, 0.003), (2800, 0.15, 0.0)]
BOOK_PLIES = 6
PLAYERS = ("fischer", "hikaru", "carlsen", "tal", "gotham", "kasparov", "polgar")      # the ids of the bots that are real players


def check_bots(v) -> None:
    ok = isinstance(v, list) and 0 < len(v) <= 24 and all(isinstance(b, dict) for b in v)
    if not ok:
        raise ValueError("There has to be at least one bot.")
    for b in v:
        if not re.fullmatch(r"[a-z0-9]{1,16}", str(b.get("id", ""))):
            raise ValueError("A bot has no valid id.")
        if not isinstance(b.get("name"), str) or not 0 < len(b["name"].strip()) <= 30:
            raise ValueError("A bot needs a name of up to 30 letters.")
        if not isinstance(b.get("title", ""), str) or len(b.get("title", "")) > 8:
            raise ValueError("A title has up to 8 letters.")
        if not isinstance(b.get("about", ""), str) or len(b.get("about", "")) > 120:
            raise ValueError("The line about a bot has up to 120 letters.")
        if not re.fullmatch(r"[a-z0-9]{0,16}", str(b.get("face", ""))):
            raise ValueError("That is no face.")
        if not re.fullmatch(r"|[A-Z]{2}", str(b.get("country", ""))):
            raise ValueError("A country is a code of two letters.")
        if type(b.get("elo")) is not int or not ELO[0] <= b["elo"] <= ELO[1]:
            raise ValueError(f"A bot's rating is between {ELO[0]} and {ELO[1]}.")
    if len({b["id"] for b in v}) != len(v):
        raise ValueError("Two bots have the same id.")


def _fit(elo: int) -> tuple[float, float]:
    if elo <= FIT[0][0]:
        return FIT[0][1:]
    for (a, t0, s0), (b, t1, s1) in zip(FIT, FIT[1:]):
        if elo <= b:
            k = (elo - a) / (b - a)
            return t0 + (t1 - t0) * k, s0 + (s1 - s0) * k
    return FIT[-1][1:]


def _board(moves: list[str]) -> chess.Board:
    b = chess.Board()
    for u in moves:
        try:
            b.push_uci(u)
        except ValueError:
            raise ValueError(f"{u} is not a legal move here.")
    return b


def _book(board: chess.Board, rnd: random.Random) -> chess.Move | None:
    """In the first moves it plays what the player's own opponents play there, as often as they do."""
    n = len(board.move_stack)
    if n >= BOOK_PLIES:
        return None
    b, sans = chess.Board(), []
    for m in board.move_stack:
        sans.append(b.san(m))
        b.push(m)
    side = "w" if board.turn else "b"
    mine = {r["id"]: r["my_color"] for r in db.q("SELECT id, my_color FROM games WHERE status='done' AND source='chesscom'")}
    seen = [s["line"][n] for g, s in shapes.all_shapes().items()
            if g in mine and mine[g] != side and len(s["line"]) > n and s["line"][:n] == sans]
    if len(seen) < 5:
        return None
    try:
        return board.parse_san(rnd.choice(seen))
    except ValueError:
        return None


def _noticed(board: chess.Board, m: chess.Move) -> float:
    """How readily a person thinks of this move, apart from whether it is good."""
    w = 1.0
    piece = board.piece_at(m.from_square)
    if board.is_capture(m):
        victim = board.piece_type_at(m.to_square) or chess.PAWN
        w *= 2.2 if VALUE[victim] >= VALUE[piece.piece_type] or not board.attackers(not board.turn, m.to_square) else 1.2
        if board.move_stack and board.peek().to_square == m.to_square:
            w *= 2.5
    if board.gives_check(m):
        w *= 1.6
    if board.is_castling(m):
        w *= 3
    elif piece.piece_type == chess.KING and board.fullmove_number < 25 and not board.is_check():
        w *= 0.25
    if m.promotion and m.promotion != chess.QUEEN:
        w *= 0.02
    if board.fullmove_number <= 12:
        home = chess.square_rank(m.from_square) == (0 if board.turn else 7)
        if piece.piece_type in (chess.KNIGHT, chess.BISHOP) and home:
            w *= 1.8
        if piece.piece_type == chess.PAWN and chess.square_file(m.from_square) in (0, 7):
            w *= 0.5
    return w


@lru_cache
def _games_of(who: str) -> dict:
    return json.loads((Path(__file__).parent / "players" / f"{who}.json").read_text())


def _own_book(board: chess.Board, who: str, rnd: random.Random) -> chess.Move | None:
    """What this player did here in their own games, as often as they did it."""
    seen = _games_of(who)["w" if board.turn else "b"].get(f"{chess.polyglot.zobrist_hash(board):016x}")
    if not seen:
        return None
    m = chess.Move.from_uci(rnd.choices(list(seen), list(seen.values()))[0])
    return m if m in board.legal_moves else None


def _like(board: chess.Board, m: chess.Move, who: str) -> float:
    """How much a move is like this player, apart from whether it is good. Set by hand, from what they are
    known for. Measured on 390 middlegame positions: Carlsen trades a piece on 12 of 100 moves and Hikaru on 5; Tal puts a piece
    where a cheaper one can take it three times as often as plain play; Kasparov moves into the other half on 37 of 100, others on about
    29; Polgar goes next to the king most, GothamChess gives most checks."""
    w, piece = 1.0, board.piece_type_at(m.from_square)
    victim = board.piece_type_at(m.to_square)
    trade = victim not in (None, chess.PAWN) and VALUE[victim] == VALUE[piece]
    row = chess.square_rank(m.to_square)
    ahead = (row if board.turn else 7 - row) >= 4
    near = chess.square_distance(m.to_square, board.king(not board.turn)) <= 2
    if who == "fischer":           # clear and direct: active pieces, bishops above knights, and straight at it
        w *= 1.6 if piece == chess.BISHOP and not victim else 1
        w *= 0.5 if piece == chess.BISHOP and victim == chess.KNIGHT else 1.8 if piece == chess.KNIGHT and victim == chess.BISHOP else 1
        w *= 1.5 if ahead and piece != chess.PAWN else 1
        w *= 1.4 if near else 1
    elif who == "hikaru":          # keeps the pieces on and the position a mess
        w *= 0.35 if trade else 1
        w *= 1.8 if board.gives_check(m) else 1
        w *= 1.7 if near else 1
        w *= 1.4 if ahead and piece == chess.PAWN else 1
    elif who == "carlsen":         # trades into an endgame and goes on from there
        w *= 3.0 if trade and piece == chess.QUEEN else 1.7 if trade else 1
        w *= 0.6 if near and not victim else 1
        w *= 1.8 if piece == chess.KING and _ending(board) else 1
    elif who == "tal":             # puts pieces where they can be taken, and all of them near the king
        offers = piece not in (chess.PAWN, chess.KING) and VALUE.get(victim, 0) < VALUE[piece] and any(
            VALUE[board.piece_type_at(s)] < VALUE[piece] for s in board.attackers(not board.turn, m.to_square) if board.piece_type_at(s) != chess.KING)
        w *= 7.0 if offers else 1       # worth up to about four percent to him
        w *= 0.4 if trade else 1
        w *= 2.0 if near else 1
        w *= 1.5 if board.gives_check(m) else 1
    elif who == "gotham":          # what he tells his viewers to look at first: checks, then captures, then attacks
        w *= 2.0 if board.gives_check(m) else 1
        w *= 1.5 if victim else 1
        w *= 1.3 if near else 1
    elif who == "kasparov":        # space and activity: pieces forward, pawns through the middle, no easing of the tension
        w *= 2.2 if ahead and piece != chess.PAWN else 1
        w *= 2.2 if piece == chess.PAWN and ahead and chess.square_file(m.to_square) in (2, 3, 4, 5) else 1
        w *= 0.55 if trade else 1
        w *= 1.4 if near else 1
    elif who == "polgar":          # everything towards the king: knights forward, and pawns on its side of the board
        w *= 2.6 if near else 1
        w *= 2.0 if piece == chess.KNIGHT and ahead else 1
        w *= 1.8 if piece == chess.PAWN and abs(chess.square_file(m.to_square) - chess.square_file(board.king(not board.turn))) <= 1 else 1
        w *= 0.6 if trade else 1
    return w


def _ending(board: chess.Board) -> bool:
    return sum(VALUE[p.piece_type] for p in board.piece_map().values() if p.piece_type not in (chess.PAWN, chess.KING)) <= 2 * (VALUE[chess.ROOK] + VALUE[chess.BISHOP])


def _worth(score: chess.engine.Score) -> int:
    """Centipawns; a mate in two is worth clearly more than one in six, or the bot would never get round to it."""
    n = score.mate()
    return score.score() if n is None else (engine.MATE - 100 * n if n > 0 else -engine.MATE - 100 * n)


def _again(board: chess.Board, m: chess.Move) -> bool:
    board.push(m)
    seen = board.is_repetition(2)
    board.pop()
    return seen


def _strongest(board: chess.Board, elo: int, think: float | None) -> tuple[chess.Move, float | None]:
    nodes = int(250_000 * 2 ** ((elo - HUMAN) / 200))          # 4 million at 3600, a few seconds
    with engine.interactive(), engine.pool().engine() as e:
        r = e.play(board, chess.engine.Limit(nodes=nodes, time=min(8.0, max(0.15, think or 8.0))), info=chess.engine.INFO_SCORE)
    return r.move, wp(_worth(r.info["score"].relative)) if "score" in r.info else None


def choose(board: chess.Board, elo: int, rnd: random.Random | None = None, fit: tuple[float, float] | None = None,
           who: str = "", think: float | None = None) -> chess.Move:
    return _choose(board, elo, rnd, fit, who, think)[0]


def _choose(board: chess.Board, elo: int, rnd: random.Random | None = None, fit: tuple[float, float] | None = None,
            who: str = "", think: float | None = None) -> tuple[chess.Move, float | None]:
    """The move, and the win% it saw for itself before making it; None when there was nothing to look at."""
    rnd = rnd or random.Random()
    legal = list(board.legal_moves)
    if len(legal) == 1:
        return legal[0], None
    temp, blind = fit or _fit(elo)
    limit, lines = chess.engine.Limit(nodes=LOOK_NODES * (1 if elo < 1700 else 5)), len(legal)
    if who and elo >= 2000:      # a few good moves looked at properly, and room to choose among those that are about equal
        temp, blind, lines = 0.5 * 2 ** ((HUMAN - elo) / 800), 0.0, min(8, lines)
        limit = chess.engine.Limit(nodes=int(250_000 * 2 ** (max(0, elo - HUMAN) / 200)), time=min(8.0, max(0.15, think or 8.0)))
    own = min(4.0, 2 / temp)      # a move that is very much like the player may cost one or two percent; a weaker one is not all style
    with engine.interactive(), engine.pool().engine() as e:
        info = e.analyse(board, limit, multipv=lines)
    rows = [(i["pv"][0], _worth(i["score"].relative)) for i in info if i.get("pv") and "score" in i]
    best = max(cp for _, cp in rows)
    won = wp(best) > 92
    if won:                      # with a won game people err less, and they do bring it home
        temp, blind = temp / 3, blind / 3
    if rnd.random() < blind:
        return rnd.choices(legal, [_noticed(board, m) for m in legal])[0], wp(best)
    # win% alone says nothing in a won or lost position: the pawns count too, so it makes progress there
    cost = [wp(best) - wp(cp) + min(25.0 if won else 8.0, (best - cp) / 80) + (12 if won and _again(board, m) else 0) for m, cp in rows]
    if who and not won and wp(best) > 45:      # none of them is glad of a draw
        cost = [c + (4 if _again(board, m) else 0) for (m, _), c in zip(rows, cost)]
    like = [_noticed(board, m) * (_like(board, m, who) ** own if who else 1) for m, _ in rows]
    return rnd.choices([m for m, _ in rows], [n * math.exp(-c / temp) + 1e-12 for n, c in zip(like, cost)])[0], wp(best)


def reply(moves: list[str], elo: int, think: float | None = None, who: str = "") -> dict:
    b = _board(moves)
    if b.is_game_over(claim_draw=False):
        raise ValueError("The game is over.")
    elo = max(ELO[0], min(ELO[1], int(elo)))
    if who in PLAYERS:
        known = _own_book(b, who, random.Random())
        m, chance = (known, None) if known else _choose(b, elo, who=who, think=think)
    else:
        known = _book(b, random.Random())
        m, chance = (known, None) if known else _strongest(b, elo, think) if elo > HUMAN else _choose(b, elo)
    # the name grows more exact while the opening lasts; after that the last one stays
    name = _opening([*moves, m.uci()])[1] if len(moves) < shapes.OPENING_PLY else None
    return {"uci": m.uci(), "san": b.san(m), "opening": name, "wp": None if chance is None else round(chance, 1)}


def _clock(tc, clocks, plies: int) -> tuple[int, int, list[float]] | None:
    """Base and increment in seconds, and what was left after each move."""
    if not tc:
        return None
    m = re.fullmatch(r"(\d{1,5})(?:\+(\d{1,3}))?", str(tc))
    if not m or not 10 <= int(m[1]) <= 10800 or int(m[2] or 0) > 180:
        raise ValueError("That is not a time control.")
    if not isinstance(clocks, list) or len(clocks) != plies or not all(type(c) in (int, float) and 0 <= c < 100_000 for c in clocks):
        raise ValueError("The clock times do not fit the moves.")
    return int(m[1]), int(m[2] or 0), clocks


def speed(base: int, inc: int) -> str:
    """chess.com's classes, by the length of a game of 40 moves."""
    s = base + 40 * inc
    return "bullet" if s < 180 else "blitz" if s < 600 else "rapid"


def _can_win(b: chess.Board, side: bool) -> bool:
    """Enough left to win on time; a king alone or with one minor piece is not (Play decides it the same way)."""
    left = [p.piece_type for p in b.piece_map().values() if p.color == side and p.piece_type != chess.KING]
    return not (not left or left in ([chess.KNIGHT], [chess.BISHOP]))


def finish(moves: list[str], color: str, bot_id: str, resigned: bool, tc=None, clocks=None, flag: str | None = None) -> str:
    """Files a finished game among the others, to be analysed and reviewed like them. Returns its id.
    `flag` is the side that ran out of time."""
    if color not in ("w", "b"):
        raise ValueError("The colour is w or b.")
    bot = next((b for b in db.get_setting("bots") if b["id"] == bot_id), None)
    if not bot:
        raise ValueError("That bot is gone.")
    b = _board(moves)
    if len(moves) < 2:
        raise ValueError("A game needs a move from both sides.")
    over = b.outcome(claim_draw=True)
    timed = _clock(tc, clocks, len(moves))
    if flag is not None and (flag not in ("w", "b") or not timed):
        raise ValueError("Nobody can run out of time here.")
    if over is None and not resigned and not flag:
        raise ValueError("The game is not over yet.")
    if over is None and flag:
        result, term = ("loss" if flag == color else "win", "timeout") if _can_win(b, flag == "b") else ("draw", "timevsinsufficient")
    elif over is None:
        result, term = "loss", "resigned"
    elif over.winner is None:
        result = "draw"
        term = {chess.Termination.STALEMATE: "stalemate", chess.Termination.INSUFFICIENT_MATERIAL: "insufficient",
                chess.Termination.THREEFOLD_REPETITION: "repetition", chess.Termination.FIVEFOLD_REPETITION: "repetition"}.get(over.termination, "50move")
    else:
        result, term = "win" if over.winner == (color == "w") else "loss", "checkmated"
    me = db.get_setting("player_name") or db.get_setting("main_account") or "You"
    white, black = (me, bot["name"]) if color == "w" else (bot["name"], me)
    now = time.time()
    g = chess.pgn.Game.from_board(b)
    score = "1/2-1/2" if result == "draw" else "1-0" if (result == "win") == (color == "w") else "0-1"
    g.headers.update({"Event": "Against a bot", "Site": "Lossless", "Date": time.strftime("%Y.%m.%d", time.localtime(now)),
                      "White": white, "Black": black, "Result": score})
    if timed:
        g.headers["TimeControl"] = f"{timed[0]}+{timed[1]}" if timed[1] else str(timed[0])
        for node, left in zip(g.mainline(), timed[2]):
            node.set_clock(left)
    eco, opening = _opening(moves)
    gid = f"bot-{int(now * 1000):x}"
    db.ex("""INSERT INTO games(id, source, account, pgn, white, black, white_elo, black_elo, my_color, result, termination,
             rated, end_time, eco, opening, ply_count, status, bot, time_control, base, inc, time_class)
             VALUES(?,?,?,?,?,?,?,?,?,?,?,0,?,?,?,?,'queued',?,?,?,?,?)""",
          gid, "bot", ACCOUNT, str(g), white, black, None if color == "w" else bot["elo"], bot["elo"] if color == "w" else None,
          color, result, term, int(now), eco, opening, len(moves), bot_id,
          *((g.headers["TimeControl"], timed[0], timed[1], speed(timed[0], timed[1])) if timed else (None, None, None, None)))
    jobs.enqueue("analyse", gid, priority=100_000)
    return gid


def _opening(moves: list[str]) -> tuple[str | None, str | None]:
    """The name chess.com gave the same first moves in the player's other games: the longest start any of them shares."""
    b, sans = chess.Board(), []
    for u in moves[:shapes.OPENING_PLY]:
        m = chess.Move.from_uci(u)
        sans.append(b.san(m))
        b.push(m)
    best, ids = 1, []
    for gid, s in shapes.all_shapes().items():
        n = next((i for i, (x, y) in enumerate(zip(s["line"], sans)) if x != y), min(len(s["line"]), len(sans)))
        if n > best:
            best, ids = n, [gid]
        elif n == best:
            ids.append(gid)
    if not ids:
        return None, None
    ids = ids[:400]
    r = db.one(f"""SELECT eco, opening FROM games WHERE opening IS NOT NULL AND source='chesscom' AND id IN ({','.join('?' * len(ids))})
                   GROUP BY opening ORDER BY COUNT(*) DESC, LENGTH(opening) LIMIT 1""", *ids)
    return (r["eco"], r["opening"]) if r else (None, None)


def look(fen: str, deep: bool) -> dict:
    """Any position: the engine's best lines and the win% of the side to move."""
    try:
        b = chess.Board(fen)
    except ValueError:
        raise ValueError("That is not a position.")
    if not b.is_valid():
        raise ValueError("That is not a possible position.")
    if b.is_checkmate():
        return {"wp": 0.0, "lines": [], "over": "checkmate"}
    if b.is_game_over(claim_draw=False):
        return {"wp": 50.0, "lines": [], "over": "stalemate" if b.is_stalemate() else "draw"}
    with engine.interactive():
        lines = engine.analyse(b, int(db.get_setting("analysis_nodes")) if deep else 120_000, 3)
    return {"wp": round(wp(lines[0]["cp"]), 1), "over": None, "deep": deep, "lines": [
        {"uci": l["pv"][0], "cp": l["cp"], "mate": l["mate"], "wp": round(wp(l["cp"]), 1), "san": pv_san(b, l["pv"], 16)}
        for l in lines if l["pv"]]}
