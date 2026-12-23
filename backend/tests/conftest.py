"""Each test session gets its own data dir (fresh DB). Fixtures are real games from two accounts."""
import gzip
import json
import os
import shutil
import tempfile
from pathlib import Path

import pytest

_tmp = tempfile.mkdtemp(prefix="ct-test-")
os.environ["CT_DATA"] = _tmp

from app import db  # noqa: E402

FIX = Path(__file__).parent / "fixtures"
REAL_DB = db.ROOT / "data" / "trainer.db"
ACCOUNTS = ["player_one", "player_two"]          # whose games the fixtures are


@pytest.fixture(scope="session", autouse=True)
def _db():
    db.init()
    db.set_setting("accounts", ACCOUNTS)
    db.set_setting("main_account", ACCOUNTS[0])
    db.set_setting("setup_done", True)
    # what Stockfish said about the positions of these games: some moves are so close that another search would call them differently
    for table, rows in json.loads(gzip.decompress((FIX / "evals.json.gz").read_bytes())).items():
        for r in rows:
            db.ex(f"INSERT OR IGNORE INTO {table} VALUES({','.join('?' * len(r))})", *r)
    # reuse the real engine cache when present, so tests don't re-run Stockfish on positions already analysed
    if REAL_DB.exists():
        con = db.connect()
        con.execute("ATTACH DATABASE ? AS real", (str(REAL_DB),))
        con.execute("INSERT OR IGNORE INTO evals SELECT * FROM real.evals")
        con.execute("INSERT OR IGNORE INTO threats SELECT * FROM real.threats")
        # and the same Stockfish, wherever this computer has it
        con.execute("INSERT OR IGNORE INTO settings SELECT * FROM real.settings WHERE key='engine_path'")
        con.execute("DETACH DATABASE real")
    yield
    from app import engine
    if engine._pool:
        engine._pool.close()
    shutil.rmtree(_tmp, ignore_errors=True)


@pytest.fixture(scope="session")
def games():
    data = json.load(open(FIX / "games.json"))
    cols = list(next(iter(data.values())).keys())
    for g in data.values():
        db.ex(f"INSERT OR IGNORE INTO games({','.join(cols)}) VALUES({','.join('?' * len(cols))})",
              *[g[c] for c in cols])
    return data


@pytest.fixture(scope="session")
def analysed(games):
    from app import analysis
    for gid in games:
        analysis.analyse_game(gid)
    return games


def moves(gid):
    return [json.loads(r["data"]) for r in db.q("SELECT data FROM moves WHERE game_id=? ORDER BY ply", gid)]
