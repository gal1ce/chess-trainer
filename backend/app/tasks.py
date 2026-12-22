"""Job handlers."""
from . import analysis, db, explain, importer, items, jobs, profile
from .worker import handler


@handler("sync")
def sync(account, payload, progress):
    importer.sync_account(account, lambda i, n: progress(i / n))
    importer.queue_pending_analysis()
    profile.find_lands()


@handler("analyse")
def analyse(game_id, payload, progress):
    db.ex("UPDATE games SET status='analysing' WHERE id=?", game_id)
    analysis.analyse_game(game_id, progress)
    after_analysis(game_id)


@handler("analyse:error")
def analyse_error(game_id, exc):
    db.ex("UPDATE games SET status='error' WHERE id=?", game_id)


def after_analysis(game_id: str) -> None:
    """Hooks run once a game is analysed (training items, explanations); filled in by later steps."""
    for fn in AFTER:
        fn(game_id)


AFTER: list = []


@handler("explain")
def explain_job(key, payload, progress):
    return explain.run_job(key, payload, progress)


def _auto_explain(game_id: str) -> None:
    """Prose in the background for the most recent games (SPEC §4)."""
    n = int(db.get_setting("auto_explain_recent"))
    recent = {r["id"] for r in db.q("SELECT id FROM games ORDER BY end_time DESC LIMIT ?", n)}
    if game_id in recent:
        explain.queue_game(game_id, explain.PRIO_BACKGROUND)


AFTER.append(_auto_explain)


ITEMS_PRIORITY = 1      # above queued analyses (≤ 0): a game's training items are built right after its analysis


@handler("items")
def items_job(game_id, payload, progress):
    items.extract_game(game_id)


def _queue_items(game_id: str) -> None:
    jobs.enqueue("items", game_id, priority=ITEMS_PRIORITY)


AFTER.append(_queue_items)


def queue_missing_items() -> None:
    """Analysed games whose items were never built (games analysed before step 5, or after a crash)."""
    for r in db.q("""SELECT g.id FROM games g WHERE g.status='done'
                     AND NOT EXISTS (SELECT 1 FROM jobs j WHERE j.kind='items' AND j.key=g.id
                                     AND j.status IN ('done', 'queued', 'running'))
                     ORDER BY g.end_time DESC"""):
        jobs.enqueue("items", r["id"], priority=ITEMS_PRIORITY, retry=True)


def queue_recent_explanations() -> None:
    n = int(db.get_setting("auto_explain_recent"))
    for r in db.q("SELECT id FROM games WHERE status='done' ORDER BY end_time DESC LIMIT ?", n):
        explain.queue_game(r["id"], explain.PRIO_BACKGROUND)


def sync_all() -> None:
    for a in db.get_setting("accounts"):
        jobs.enqueue("sync", a, priority=10_000, retry=True)
