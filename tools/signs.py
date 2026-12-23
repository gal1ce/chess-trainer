"""Write frontend/src/lib/course/signs.ts from the [Icon] lines of the course files. Run after adding a course: python3 tools/signs.py"""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FILL = ROOT / "frontend/node_modules/@phosphor-icons/core/assets/fill"
names = sorted({n for f in (ROOT / "backend/app/courses").glob("*.pgn") for n in re.findall(r'^\[Icon "([^"]+)"\]', f.read_text(), re.M)})
missing = [n for n in names if not (FILL / f"{n}-fill.svg").is_file()]
if missing:
    raise SystemExit(f"Phosphor has no such icon: {', '.join(missing)}")
var = lambda n: re.sub(r"-(\w)", lambda m: m[1].upper(), n)
key = lambda n: var(n) if var(n) == n else f"'{n}': {var(n)}"
rows = [", ".join(key(n) for n in names[i:i + 12]) for i in range(0, len(names), 12)]
(ROOT / "frontend/src/lib/course/signs.ts").write_text(
    "/** The sign of every variation on the path (Phosphor, MIT). Written by tools/signs.py from the [Icon] lines of the course files. */\n"
    + "".join(f"import {var(n)} from '@phosphor-icons/core/assets/fill/{n}-fill.svg?raw'\n" for n in names)
    + "\nconst RAW: Record<string, string> = {\n" + "".join(f"  {r},\n" for r in rows) + "}\n"
    + """/** the drawing alone, on a field of 256 */
export const SIGNS = Object.fromEntries(Object.entries(RAW).map(([k, s]) => [k, [...s.matchAll(/ d="([^"]+)"/g)].map(m => m[1]).join('')]))
""")
print(len(names), "signs")
