"""Only the puzzles the app imports (lichess.keep), without the columns it does not read: 300 MB become a file that can be
packed with the app. usage: python scripts/trim_puzzles.py IN.csv.zst OUT.csv.zst"""
import csv
import io
import sys
from pathlib import Path

import zstandard

sys.path.insert(0, str(Path(__file__).parents[1]))
from app.lichess import keep  # noqa: E402

src, out = Path(sys.argv[1]), Path(sys.argv[2])
part = out.with_suffix(".part")
n = 0
with src.open("rb") as f, part.open("wb") as g:
    rows = csv.reader(io.TextIOWrapper(zstandard.ZstdDecompressor().stream_reader(f, read_across_frames=True), encoding="utf-8", newline=""))
    with zstandard.ZstdCompressor(level=12, threads=4).stream_writer(g) as z:
        w = csv.writer(t := io.TextIOWrapper(z, encoding="utf-8", newline="", write_through=False))
        w.writerow(next(rows))
        for r in rows:
            if keep(r):
                r[8] = ""          # the game's address
                w.writerow(r)
                n += 1
        t.flush()
        t.detach()
part.rename(out)
print(f"{n} puzzles, {out.stat().st_size / 1e6:.0f} MB")
