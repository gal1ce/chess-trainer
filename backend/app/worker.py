"""Background workers: one thread for chess.com sync (network only, never waits behind analysis), one for engine work
(analysis, item generation, puzzle import), one for Claude prose; plus a timer that syncs every few minutes."""
import logging
import threading
import time
import traceback

from . import db, jobs

log = logging.getLogger("worker")

SYNC_KINDS = ("sync",)
ENGINE_KINDS = ("analyse", "items", "lichess")
SYNC_EVERY = 180          # seconds between automatic syncs while the app runs
CLAUDE_KINDS = ("explain",)

state = {"sync": None, "engine": None, "claude": None}     # what each worker is doing now, for the status bar
_stop = threading.Event()
_handlers: dict = {}


def handler(kind: str):
    def deco(fn):
        _handlers[kind] = fn
        return fn
    return deco


def _loop(name: str, kinds: tuple[str, ...]):
    while not _stop.is_set():
        try:
            job = jobs.claim(kinds)
        except Exception:
            log.exception("claim failed")
            time.sleep(2)
            continue
        if job is None:
            state[name] = None
            _stop.wait(1.0)
            continue
        state[name] = {"kind": job["kind"], "key": job["key"], "started": time.time(), "progress": None}

        def progress(p, _job=job):
            if state[name]:
                state[name]["progress"] = p
        try:
            fn = _handlers[job["kind"]]
            if fn(job["key"], job["payload"], progress) == "defer":
                db.ex("UPDATE jobs SET status='queued', priority=MIN(priority, -1000000) WHERE id=?", job["id"])
                state[name] = None
                _stop.wait(30)
                continue
            jobs.finish(job["id"])
        except Exception as e:
            if _stop.is_set():                               # the app is closing: the job goes on at the next start
                return
            log.error("job %s %s failed: %s", job["kind"], job["key"], traceback.format_exc())
            jobs.finish(job["id"], f"{type(e).__name__}: {e}")
            on_error = _handlers.get(job["kind"] + ":error")
            if on_error:
                try:
                    on_error(job["key"], e)
                except Exception:
                    pass
        state[name] = None


def start():
    from . import tasks  # noqa: F401  (registers handlers)
    jobs.reset_running()
    threading.Thread(target=_loop, args=("sync", SYNC_KINDS), daemon=True, name="sync-worker").start()
    threading.Thread(target=_loop, args=("engine", ENGINE_KINDS), daemon=True, name="engine-worker").start()
    threading.Thread(target=_auto_sync, daemon=True, name="sync-timer").start()
    threading.Thread(target=_loop, args=("claude", CLAUDE_KINDS), daemon=True, name="claude-worker").start()


def _auto_sync():
    from . import tasks
    while not _stop.wait(SYNC_EVERY):
        try:
            tasks.sync_all()
        except Exception:
            log.exception("auto sync failed")


def stop():
    _stop.set()
    from . import engine
    if engine._pool:
        engine._pool.close()
