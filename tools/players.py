"""The opening books of the bots that are real players: what each of them played in their own games, by position.
The games are the collections of pgnmentor.com (players/Fischer.zip and so on); only the counts of moves are kept.
Online and bullet games are left out: they are full of openings played for fun. The exception is GothamChess, who is known for playing
online: Rozman.pgn is his rated blitz and rapid from the public chess.com API, against opponents of 2000 and more.
  backend/.venv/bin/python -I tools/players.py <folder with the .pgn files> [names, to make only those]"""
import json
import re
import sys
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import chess
import chess.polyglot

OUT = Path(__file__).resolve().parents[1] / "backend" / "app" / "players"
PLIES = 24
# file: (id, least number of games with a move, first year, how the name begins in the file)
WHO = {"Fischer": ("fischer", 2, 1957, "Fischer"), "Nakamura": ("hikaru", 3, 2008, "Nakamura"), "Carlsen": ("carlsen", 3, 2008, "Carlsen"),
       "Tal": ("tal", 3, 1953, "Tal,"), "Kasparov": ("kasparov", 3, 1980, ("Kasparov, Gary", "Kasparov,G")), "PolgarJ": ("polgar", 3, 1988, ("Polgar, Judit", "Polgar,Ju")),
       "Rozman": ("gotham", 12, 2020, "GothamChess")}
FUN = re.compile(r"chess\.com|speed ?chess|titled tue|bullet|banter|pro league|freestyle|960|lichess|simul|blindfold", re.I)
TAG = re.compile(r'^\[(\w+) "(.*)"\]', re.M)


def read(a) -> tuple[str, int, dict]:
    path, name = a
    who, least, since, begins = WHO[name]
    book = {"w": defaultdict(Counter), "b": defaultdict(Counter)}
    n = 0
    for game in re.split(r"(?=^\[Event )", path.read_text("latin-1").replace("\r", ""), flags=re.M):
        tags = dict(TAG.findall(game))
        if not tags or name != "Rozman" and FUN.search(tags.get("Event", "") + tags.get("Site", "")) or "FEN" in tags or "SetUp" in tags:
            continue
        if not (tags.get("Date", "")[:4].isdigit() and int(tags["Date"][:4]) >= since):
            continue
        mine = [c for c in ("White", "Black") if tags.get(c, "").startswith(begins) and "Georgy" not in tags[c]]
        if len(mine) != 1:
            continue
        side = "w" if mine[0] == "White" else "b"
        moves = re.sub(r"\{[^}]*\}|\d+\.+|\$\d+", " ", game.split("\n\n", 1)[-1]).split()
        b = chess.Board()
        for san in moves[:PLIES]:
            try:
                m = b.parse_san(san)
            except ValueError:
                break
            if b.turn == (side == "w"):
                book[side][chess.polyglot.zobrist_hash(b)][m.uci()] += 1
            b.push(m)
        n += 1
    out = {}
    for side, at in book.items():
        out[side] = {}
        for key, c in at.items():
            total = sum(c.values())
            keep = {u: k for u, k in c.most_common() if k >= least and k >= 0.04 * total}      # what they tried once or twice is not their opening
            if keep:
                out[side][f"{key:016x}"] = keep
    return who, n, out


if __name__ == "__main__":
    files = [(next(Path(sys.argv[1]).rglob(f"{n}.pgn")), n) for n in sys.argv[2:] or WHO]
    OUT.mkdir(exist_ok=True)
    with ProcessPoolExecutor(3) as ex:
        for who, n, out in ex.map(read, files):
            f = OUT / f"{who}.json"
            f.write_text(json.dumps(out, separators=(",", ":"), sort_keys=True) + "\n")
            print(who, n, "games,", len(out["w"]), "+", len(out["b"]), "positions,", f.stat().st_size // 1024, "kB")
