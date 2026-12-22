"""A small persistent job queue in SQLite."""
import json

from . import db


def enqueue(kind: str, key: str, payload: dict | None = None, priority: int = 0, retry: bool = False) -> None:
    t = db.now()
    db.ex("""INSERT INTO jobs(kind, key, payload, priority, status, created, updated) VALUES(?,?,?,?, 'queued', ?, ?)
             ON CONFLICT(kind, key) DO UPDATE SET
               priority = MAX(jobs.priority, excluded.priority),
               status = CASE WHEN jobs.status IN ('done', 'error') AND ? THEN 'queued' ELSE jobs.status END,
               payload = CASE WHEN jobs.status IN ('done', 'error') AND ? THEN excluded.payload ELSE jobs.payload END,
               updated = excluded.updated""",
          kind, key, json.dumps(payload or {}), priority, t, t, int(retry), int(retry))


def bump(kind: str, key: str, priority: int) -> None:
    db.ex("UPDATE jobs SET priority=MAX(priority, ?) WHERE kind=? AND key=? AND status='queued'", priority, kind, key)


def claim(kinds: tuple[str, ...]) -> dict | None:
    marks = ",".join("?" * len(kinds))
    with db.tx() as con:
        row = con.execute(f"SELECT * FROM jobs WHERE status='queued' AND kind IN ({marks}) "
                          "ORDER BY priority DESC, id LIMIT 1", kinds).fetchone()
        if not row:
            return None
        con.execute("UPDATE jobs SET status='running', attempts=attempts+1, updated=? WHERE id=?", (db.now(), row["id"]))
    d = dict(row)
    d["payload"] = json.loads(d["payload"])
    return d


def finish(job_id: int, error: str | None = None) -> None:
    db.ex("UPDATE jobs SET status=?, error=?, updated=? WHERE id=?", "error" if error else "done", error, db.now(), job_id)


def reset_running() -> None:
    """After a restart, jobs left 'running' go back to the queue."""
    db.ex("UPDATE jobs SET status='queued' WHERE status='running'")
    db.ex("UPDATE games SET status='queued' WHERE status='analysing'")


def counts() -> dict:
    out = {}
    for r in db.q("SELECT kind, status, COUNT(*) n FROM jobs GROUP BY kind, status"):
        out.setdefault(r["kind"], {})[r["status"]] = r["n"]
    return out
