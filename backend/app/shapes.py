"""The shape of every analysed game: my win% move by move, plus the position the opening led to.

Lists draw the first as a small curve; Openings follows the first moves to the position an opening is known by. Both are read from the
stored move rows; a game is read once and kept until it is analysed again."""
import threading

from . import db
from .chesscore import wp

OPENING_PLY = 8                                  # four moves each: enough to recognise an opening by sight
_cache: dict[str, tuple[float, dict]] = {}
_lock = threading.Lock()


def _read(game_ids: list[str], colors: dict[str, str]) -> dict[str, dict]:
    out: dict[str, dict] = {}
    for i in range(0, len(game_ids), 400):
        part = game_ids[i:i + 400]
        rows = db.q(f"""SELECT game_id, ply, json_extract(data, '$.eval_before') before,
                               json_extract(data, '$.eval_after') after,
                               CASE WHEN ply<=? THEN json_extract(data, '$.fen') END fen,
                               CASE WHEN ply<? THEN json_extract(data, '$.san') END san
                        FROM moves WHERE game_id IN ({",".join("?" * len(part))}) ORDER BY game_id, ply""",
                    OPENING_PLY, OPENING_PLY, *part)
        last: dict[str, int] = {}
        for r in rows:
            s = out.setdefault(r["game_id"], {"w": [], "fen": None, "line": []})
            sign = 1 if colors[r["game_id"]] == "w" else -1
            s["w"].append(round(wp(sign * (r["before"] or 0))))
            if r["fen"]:
                s["fen"] = r["fen"]
            if r["san"]:
                s["line"].append(r["san"])
            last[r["game_id"]] = round(wp(sign * (r["after"] or 0)))
        for gid, v in last.items():
            out[gid]["w"].append(v)
    return out


def all_shapes() -> dict[str, dict]:
    """{game id: {"w": [win% before each ply, …, after the last], "fen": position after OPENING_PLY plies,
    "line": the moves that led there}}"""
    with _lock:
        games = db.q("SELECT id, my_color, analysed_at FROM games WHERE status='done'")
        stale = [g["id"] for g in games if _cache.get(g["id"], (None,))[0] != g["analysed_at"]]
        if stale:
            fresh = _read(stale, {g["id"]: g["my_color"] for g in games})
            for g in games:
                if g["id"] in fresh:
                    _cache[g["id"]] = (g["analysed_at"], fresh[g["id"]])
        return {g["id"]: _cache[g["id"]][1] for g in games if g["id"] in _cache}
