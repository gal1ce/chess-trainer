"""Spaced repetition (SPEC §7): boxes new → 1 → 3 → 7 → 16 → 35 days → 90 days (learned check)."""
import json
import time
from datetime import datetime

from . import db
from . import lichess

DAY = 86400
INTERVAL = [0, 1, 3, 7, 16, 35, 90]           # days, by box
LEARNED_STREAK = 3


def _today(ts: float | None = None) -> str:
    return (datetime.fromtimestamp(ts) if ts else datetime.now()).date().isoformat()


def record(item_id: int, solved: bool, first_try: bool, misses: int, hints: int, t_first_ms: int | None,
           t_solve_ms: int | None, session_id: int | None = None, extra: dict | None = None,
           now: float | None = None) -> dict:
    """Store the attempt and move the card. A second attempt on the same day (the in-session repeat after a miss)
    is logged but does not move the card again."""
    now = now or time.time()
    item = db.one("SELECT kind, data FROM items WHERE id=?", item_id)
    if not item:
        raise KeyError(item_id)
    data = json.loads(item["data"])
    target = data.get("speed_target", 20)
    src = data.get("source") or {}
    first_attempt = db.one("SELECT 1 FROM attempts WHERE item_id=? LIMIT 1", item_id) is None
    db.ex("""INSERT INTO attempts(item_id, session_id, ts, solved, first_try, misses, hints, t_first_ms, t_solve_ms, data)
             VALUES(?,?,?,?,?,?,?,?,?,?)""", item_id, session_id, now, int(solved), int(first_try), misses, hints,
          t_first_ms, t_solve_ms, json.dumps(extra or {}))
    rated = []
    if src.get("lichess") and first_attempt:
        # rated once, on the first attempt (as Lichess does): a win only when solved first try without hints
        score = 1.0 if (solved and first_try and hints == 0) else 0.0
        rated.append(lichess.update_rating("overall", src["rating"], src.get("rd") or 80, score, item_id, now))
        if item["kind"] == "threat":
            rated.append(lichess.update_rating("threat", src["rating"], src.get("rd") or 80, score, item_id, now))
    c = db.one("SELECT * FROM cards WHERE item_id=?", item_id)
    if c is None:
        db.ex("INSERT INTO cards(item_id, box, due) VALUES(?, 0, ?)", item_id, now)
        c = db.one("SELECT * FROM cards WHERE item_id=?", item_id)
    today = _today(now)
    if c["last_day"] == today:
        return dict(c) | {"moved": False, "ratings": rated}
    box, streak, learned = c["box"], c["streak"], c["learned"]
    clean = solved and first_try and hints == 0
    if clean and t_solve_ms is not None and t_solve_ms > target * 1000:
        box = max(box, 1)                       # right but slow: stay in the box
        streak += 1
    elif clean:
        box = min(box + 1, len(INTERVAL) - 1)
        streak += 1
    else:
        box, streak = 1, 0
    if streak >= LEARNED_STREAK:
        learned = 1
    elif not clean:
        learned = 0
    due = now + INTERVAL[box] * DAY
    if src.get("lichess") and clean:
        due, learned = now + 3650 * DAY, 1        # SPEC §7: Lichess puzzles solved first try are not scheduled again
    db.ex("UPDATE cards SET box=?, due=?, streak=?, last_day=?, learned=? WHERE item_id=?",
          box, due, streak, today, learned, item_id)
    return {"item_id": item_id, "box": box, "due": due, "streak": streak, "learned": learned, "moved": True,
            "interval_days": INTERVAL[box], "ratings": rated, "retired": bool(src.get("lichess") and clean)}


def queue(kinds: list[str] | None = None, limit: int = 20, exclude: list[int] | None = None,
          now: float | None = None, new_limit: int | None = None) -> list[int]:
    """Due reviews first (oldest due first), then new items from the most recent games."""
    now = now or time.time()
    kinds = kinds or ["own_mistake", "missed_chance", "threat", "quiet"]
    ph = ",".join("?" * len(kinds))
    ex = exclude or [0]
    eph = ",".join("?" * len(ex))
    due = [r["id"] for r in db.q(f"""SELECT i.id FROM items i JOIN cards c ON c.item_id=i.id
                                     WHERE i.kind IN ({ph}) AND c.box>0 AND c.due<=? AND c.suspended=0
                                       AND i.id NOT IN ({eph})
                                     ORDER BY c.due LIMIT ?""", *kinds, now, *ex, limit)]
    n_new = limit - len(due) if new_limit is None else min(new_limit, limit - len(due))
    if n_new <= 0:
        return due
    # new items: from my games (newest first), Lichess puzzles and Lichess threat drills (nearest my rating first),
    # mixed in the ratio 2 : 1 : 1 over whichever groups are chosen
    games = [r["id"] for r in db.q(f"""SELECT i.id FROM items i JOIN cards c ON c.item_id=i.id
                                       WHERE i.kind IN ({ph}) AND i.game_id IS NOT NULL AND c.box=0 AND c.suspended=0
                                         AND i.id NOT IN ({eph})
                                       ORDER BY i.created DESC, i.ply LIMIT ?""", *kinds, *ex, n_new)]
    groups = [(2, games)]
    for k, cat in (("puzzle", "overall"), ("threat", "threat")):
        if k not in kinds:
            continue
        r = lichess.rating(cat)["r"]
        groups.append((1, [x["id"] for x in db.q("""SELECT i.id FROM items i JOIN cards c ON c.item_id=i.id
                                   WHERE i.kind=? AND i.game_id IS NULL AND c.box=0 AND c.suspended=0
                                     AND NOT EXISTS (SELECT 1 FROM attempts a WHERE a.item_id=i.id)
                                     AND i.id NOT IN (""" + eph + """)
                                   ORDER BY abs(json_extract(i.data, '$.source.rating') - ?) LIMIT ?""",
                                   k, *ex, r, n_new)]))
    new: list[int] = []
    groups = [(w, list(ids)) for w, ids in groups if ids]
    while len(new) < n_new and groups:
        for w, ids in groups:
            for _ in range(w):
                if ids and len(new) < n_new:
                    new.append(ids.pop(0))
        groups = [(w, ids) for w, ids in groups if ids]
    return due + new


def counts(now: float | None = None) -> dict:
    now = now or time.time()
    out = {}
    for r in db.q("""SELECT i.kind, COUNT(*) total, SUM(c.box=0) new, SUM(c.box>0 AND c.due<=?) due,
                            SUM(c.learned) learned
                     FROM items i JOIN cards c ON c.item_id=i.id WHERE c.suspended=0 GROUP BY i.kind""", now):
        out[r["kind"]] = {"total": r["total"], "new": r["new"] or 0, "due": r["due"] or 0, "learned": r["learned"] or 0}
    return out
