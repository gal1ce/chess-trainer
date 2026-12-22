"""Import the Lichess puzzle database (data/lichess/lichess_db_puzzle.csv.zst), filtered. The server also does this
by itself on its first start after the file is downloaded."""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app import db, lichess  # noqa: E402

db.init()
if lichess.count() and "--force" not in sys.argv:
    print(f"already imported: {lichess.count()} puzzles (use --force to re-run)", flush=True)
else:
    print(f"imported {lichess.import_file()} puzzles", flush=True)
os._exit(0)
