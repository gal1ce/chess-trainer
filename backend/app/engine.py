"""Stockfish pool with a persistent cache.

All scores are stored from the side-to-move point of view as {cp, mate, pv}; cp already folds mates in
(mate in n = 10000 - n), which is what the win% formula expects.
"""
import json
import logging
import queue
import shutil
import threading
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from pathlib import Path

import chess
import chess.engine

from . import db, system

logging.getLogger("chess.engine").setLevel(logging.ERROR)

MATE = 10000


def epd(board: chess.Board) -> str:
    return board.epd()


def score_cp(score: chess.engine.PovScore) -> int:
    return score.relative.score(mate_score=MATE)


_tl = threading.local()
INTERACTIVE = 2          # engines kept apart for the person at the board, so training never waits on background analysis


@contextmanager
def interactive():
    """Engine calls inside this block use the reserved engines."""
    prev = getattr(_tl, "on", False)
    _tl.on = True
    try:
        yield
    finally:
        _tl.on = prev


class Pool:
    def __init__(self, path: str, size: int, hash_mb: int = 64):
        self.path, self.size, self.hash_mb = path, size, hash_mb
        self._free: queue.Queue = queue.Queue()
        self._made = 0
        self._ifree: queue.Queue = queue.Queue()
        self._imade = 0
        self._all: list[chess.engine.SimpleEngine] = []
        self.closed = False
        self._lock = threading.Lock()
        self.executor = ThreadPoolExecutor(size, thread_name_prefix="sf")

    @contextmanager
    def _interactive_engine(self):
        try:
            e = self._ifree.get_nowait()
        except queue.Empty:
            with self._lock:
                can_make = self._imade < INTERACTIVE
                if can_make:
                    self._imade += 1
            e = self._new() if can_make else self._ifree.get()
        ok = True
        try:
            yield e
        except (chess.engine.EngineError, chess.engine.EngineTerminatedError):
            ok = False
            raise
        finally:
            if not ok:
                try:
                    e.quit()
                except Exception:
                    pass
                e = self._new()
            self._ifree.put(e)

    def _new(self):
        if self.closed:
            raise RuntimeError("Lossless is closing.")
        e = chess.engine.SimpleEngine.popen_uci(self.path, **system.HIDDEN)
        self._all.append(e)
        e.configure({"Threads": 1, "Hash": self.hash_mb})
        return e

    @contextmanager
    def engine(self):
        if getattr(_tl, "on", False):
            with self._interactive_engine() as e:
                yield e
            return
        try:
            e = self._free.get_nowait()
        except queue.Empty:
            with self._lock:
                can_make = self._made < self.size
                if can_make:
                    self._made += 1
            e = self._new() if can_make else self._free.get()
        ok = True
        try:
            yield e
        except chess.engine.EngineError:
            ok = False
            raise
        except chess.engine.EngineTerminatedError:
            ok = False
            raise
        finally:
            if ok:
                self._free.put(e)
            else:
                try:
                    e.quit()
                except Exception:
                    pass
                e = self._new()
                self._free.put(e)

    def close(self):
        """All of them, also one that is thinking: an engine left behind would keep the app from ending."""
        self.closed = True
        for e in self._all:
            try:
                e.close()
            except Exception:
                pass


def find() -> str | None:
    """The Stockfish to use: the one in the settings, the one that came with the app, or the system's."""
    exe = "stockfish.exe" if system.WINDOWS else "stockfish"
    for p in (db.get_setting("engine_path"), db.ROOT / "engine" / exe, db.DATA / "engine" / exe):
        if p and Path(p).is_file():
            return str(p)
    return shutil.which("stockfish") or next((p for p in ("/opt/homebrew/bin/stockfish", "/usr/local/bin/stockfish") if Path(p).is_file()), None)


_pool: Pool | None = None
_pool_lock = threading.Lock()


def pool() -> Pool:
    global _pool
    with _pool_lock:
        if _pool is None or _pool.closed:
            path = find()
            if not path:
                raise RuntimeError("Stockfish was not found on this computer.")
            _pool = Pool(path, int(db.get_setting("engine_workers")))
        return _pool


def _lines(info: list[dict]) -> list[dict]:
    out = []
    for i in info:
        if "score" not in i:
            continue
        s = i["score"].relative
        out.append({"cp": s.score(mate_score=MATE), "mate": s.mate(), "pv": [m.uci() for m in i.get("pv", [])]})
    return out


def analyse(board: chess.Board, nodes: int, multipv: int = 1) -> list[dict]:
    """Top lines for the side to move. Terminal positions return [] (callers handle mate/stalemate)."""
    if board.is_game_over(claim_draw=False):
        return []
    key = epd(board)
    row = db.one("SELECT lines FROM evals WHERE epd=? AND nodes>=? AND multipv>=? ORDER BY nodes DESC LIMIT 1",
                 key, nodes, multipv)
    if row:
        return json.loads(row["lines"])[:multipv]
    with pool().engine() as e:
        info = e.analyse(board, chess.engine.Limit(nodes=nodes), multipv=multipv)
    lines = _lines(info)
    lines.sort(key=lambda l: -l["cp"])
    db.ex("INSERT OR REPLACE INTO evals(epd, nodes, multipv, lines) VALUES(?,?,?,?)", key, nodes, multipv,
          json.dumps(lines))
    return lines


def eval_move(board: chess.Board, move: chess.Move, nodes: int) -> dict:
    """Score of one specific move (side-to-move POV) via searchmoves; cached under a move-specific key."""
    key = epd(board) + " sm " + move.uci()
    row = db.one("SELECT lines FROM evals WHERE epd=? AND nodes>=? ORDER BY nodes DESC LIMIT 1", key, nodes)
    if row:
        return json.loads(row["lines"])[0]
    b = board.copy()
    b.push(move)
    if b.is_checkmate():
        line = {"cp": MATE - 1, "mate": 1, "pv": [move.uci()]}
    elif b.is_game_over(claim_draw=False):
        line = {"cp": 0, "mate": None, "pv": [move.uci()]}
    else:
        with pool().engine() as e:
            info = e.analyse(board, chess.engine.Limit(nodes=nodes), root_moves=[move])
        line = _lines([info])[0]
    db.ex("INSERT OR REPLACE INTO evals(epd, nodes, multipv, lines) VALUES(?,?,?,?)", key, nodes, 1, json.dumps([line]))
    return line


def threat(board: chess.Board, nodes: int) -> dict | None:
    """Null-move test: what would the opponent play if it were their move again?

    Returns {cp, mate, pv} from the OPPONENT's point of view in the null-move position, or None when the
    side to move is in check or the null move is illegal (e.g. it would leave a king en prise)."""
    if board.is_check():
        return None
    key = epd(board)
    row = db.one("SELECT data FROM threats WHERE epd=? AND nodes>=? ORDER BY nodes DESC LIMIT 1", key, nodes)
    if row:
        return json.loads(row["data"])
    nb = board.copy(stack=False)
    nb.push(chess.Move.null())
    data = None
    if nb.is_valid() and not nb.is_game_over(claim_draw=False):
        with pool().engine() as e:
            info = e.analyse(nb, chess.engine.Limit(nodes=nodes))
        lines = _lines([info])
        data = lines[0] if lines else None
    db.ex("INSERT OR REPLACE INTO threats(epd, nodes, data) VALUES(?,?,?)", key, nodes, json.dumps(data))
    return data


def map_parallel(fn, items):
    return list(pool().executor.map(fn, items))
