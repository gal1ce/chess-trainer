"""How often a bot errs, beside how often people of that rating do in the chess.com games of the database.
Run from the project root on a copy of the data:
  CT_DATA=<copy> backend/.venv/bin/python tools/bot_fit.py [temperature:blind ...]"""
import json
import os
import random
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
import chess  # noqa: E402

from app import db, engine, play  # noqa: E402
from app.chesscore import wp  # noqa: E402

rnd = random.Random(4)
rows = [json.loads(r["data"]) for r in db.q("""SELECT data FROM moves WHERE ply>=8 AND json_extract(data,'$.wp_before') BETWEEN 10 AND 95
                                            ORDER BY (rowid * 7919) % 100003 LIMIT 300""")]
engine.INTERACTIVE = 14


def loss(row, m, best):
    top = {t["uci"]: t["wp"] for t in row["top"]}
    if m.uci() in top:
        return row["top"][0]["wp"] - top[m.uci()], row["top"][0]["uci"] == m.uci()
    with engine.interactive():
        return max(0, best - wp(engine.eval_move(chess.Board(row["fen"]), m, 200_000)["cp"])), False


def one(a):
    row, fit, seed = a
    m = play.choose(chess.Board(row["fen"]), 600, random.Random(seed), fit)
    return loss(row, m, row["wp_before"])


for s in sys.argv[1:] or [f"{t}:{b}" for _, t, b in play.FIT]:
    fit = tuple(float(x) for x in s.split(":"))
    with ThreadPoolExecutor(14) as ex:
        v = list(ex.map(one, [(r, fit, i) for i, r in enumerate(rows)]))
    n = len(v)
    print(s, "mean loss %.1f, best move %.2f" % (sum(x for x, _ in v) / n, sum(b for _, b in v) / n),
          *("over %d: %.2f" % (t, sum(x >= t for x, _ in v) / n) for t in (5, 10, 20, 30)), flush=True)
os._exit(0)
