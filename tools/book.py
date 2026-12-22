"""Builds frontend/src/lib/book.ts: every position of the named openings in lichess-org/chess-openings (CC0).

    backend/.venv/bin/python tools/book.py <folder with a.tsv … e.tsv>

A position is kept as a 32-bit FNV-1a hash of its pieces and the side to move, so transpositions count as well."""
import base64
import csv
import io
import struct
import sys
from pathlib import Path

import chess
import chess.pgn


def fnv(s: str) -> int:
    h = 0x811C9DC5
    for c in s.encode():
        h = ((h ^ c) * 0x01000193) & 0xFFFFFFFF
    return h


seen = set()
for f in sorted(Path(sys.argv[1]).glob("?.tsv")):
    for r in csv.DictReader(f.open(), delimiter="\t"):
        b = chess.Board()
        for m in chess.pgn.read_game(io.StringIO(r["pgn"])).mainline_moves():
            b.push(m)
            seen.add(fnv(" ".join(b.fen().split()[:2])))
data = base64.b64encode(struct.pack(f"<{len(seen)}I", *sorted(seen))).decode()
out = Path(__file__).resolve().parents[1] / "frontend/src/lib/book.ts"
out.write_text(f"""/** Made by tools/book.py from lichess-org/chess-openings (CC0): {len(seen)} positions of named openings, as hashes. */
const DATA = '{data}'
let book: Set<number> | null = null
function read() {{
  const raw = atob(DATA), v = new DataView(Uint8Array.from(raw, c => c.charCodeAt(0)).buffer), s = new Set<number>()
  for (let i = 0; i < v.byteLength; i += 4) s.add(v.getUint32(i, true))
  return s
}}
/** the position is part of a known opening */
export function inBook(fen: string): boolean {{
  let h = 0x811c9dc5
  for (const c of fen.split(' ', 2).join(' ')) h = Math.imul(h ^ c.charCodeAt(0), 0x01000193)
  return (book ??= read()).has(h >>> 0)
}}
""")
print(len(seen), "positions,", out.stat().st_size // 1024, "KB")
