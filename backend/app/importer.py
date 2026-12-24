"""Game import: chess.com public API (every account of the player) and pasted/uploaded PGN."""
import hashlib
import io
import json
import re
import time

import chess.pgn
import httpx

from . import db, jobs

API = "https://api.chess.com/pub/player/{user}/games/archives"
UA = {"User-Agent": "lossless/0.1"}

DRAW_CODES = {"agreed", "repetition", "stalemate", "insufficient", "50move", "timevsinsufficient"}


def _get(url: str) -> dict:
    for attempt in range(4):
        r = httpx.get(url, headers=UA, timeout=30, follow_redirects=True)
        if r.status_code == 429:
            time.sleep(2 + attempt * 3)
            continue
        r.raise_for_status()
        return r.json()
    raise RuntimeError(f"chess.com rate limit: {url}")


def _header(pgn: str, name: str) -> str | None:
    m = re.search(rf'^\[{name} "([^"]*)"\]', pgn, re.M)
    return m.group(1) if m else None


def _tc(tc: str | None) -> tuple[int | None, int]:
    if not tc or tc in ("-", "?"):
        return None, 0
    if "/" in tc:          # daily, e.g. 1/86400
        return None, 0
    base, _, inc = tc.partition("+")
    try:
        return int(base), int(inc or 0)
    except ValueError:
        return None, 0


def _result_for(me: str, white_res: str, black_res: str, my_color: str) -> tuple[str, str]:
    mine = white_res if my_color == "w" else black_res
    theirs = black_res if my_color == "w" else white_res
    if mine == "win":
        return "win", theirs
    if mine in DRAW_CODES:
        return "draw", mine
    return "loss", mine


def mainline(pgn: str) -> list[chess.Move]:
    g = chess.pgn.read_game(io.StringIO(pgn))
    return list(g.mainline_moves()) if g else []


def _ply_count(pgn: str) -> int:
    return len(mainline(pgn))


def store_chesscom_game(g: dict, account: str) -> bool:
    """Insert one game from an archive; returns True when it was new."""
    if g.get("rules") != "chess" or not g.get("pgn"):
        return False
    gid = g["url"].rstrip("/").rsplit("/", 1)[-1]
    if db.one("SELECT 1 FROM games WHERE id=?", gid):
        return False
    w, b = g["white"], g["black"]
    my_color = "w" if w["username"].lower() == account.lower() else "b"
    result, term = _result_for(account, w["result"], b["result"], my_color)
    base, inc = _tc(g.get("time_control"))
    pgn = g["pgn"]
    eco_url = _header(pgn, "ECOUrl") or ""
    opening = eco_url.rsplit("/", 1)[-1].replace("-", " ") if eco_url else None
    plies = _ply_count(pgn)
    db.ex("""INSERT INTO games(id, source, account, url, pgn, white, black, white_elo, black_elo, my_color, result,
             termination, time_control, base, inc, time_class, rated, end_time, eco, opening, ply_count, status)
             VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
          gid, "chesscom", account, g["url"], pgn, w["username"], b["username"], w.get("rating"), b.get("rating"),
          my_color, result, term, g.get("time_control"), base, inc, g.get("time_class"), int(bool(g.get("rated"))),
          g.get("end_time"), _header(pgn, "ECO"), opening, plies, "pending" if plies >= 2 else "done")
    return True


def sync_account(account: str, progress=None) -> int:
    """Fetch all archives not yet complete. Past months are fetched once; the current month every time."""
    row = db.one("SELECT archives_done FROM accounts WHERE username=?", account)
    if row is None:
        db.ex("INSERT INTO accounts(username) VALUES(?)", account)
        done = set()
    else:
        done = set(json.loads(row["archives_done"]))
    archives = _get(API.format(user=account.lower()))["archives"]
    current = time.strftime("%Y/%m", time.gmtime())
    new = 0
    for i, url in enumerate(archives):
        if url in done:
            continue
        games = _get(url).get("games", [])
        for g in games:
            new += store_chesscom_game(g, account)
        if not url.endswith(current):
            done.add(url)
        if progress:
            progress(i + 1, len(archives))
    db.ex("UPDATE accounts SET archives_done=?, last_sync=? WHERE username=?",
          json.dumps(sorted(done)), time.time(), account)
    return new


def import_pgn_text(text: str, my_name: str | None = None, my_color: str | None = None) -> list[str]:
    """Import one or more games from PGN text (bot games, OTB, other sites). Returns the stored ids."""
    accounts = [a.lower() for a in (*db.get_setting("accounts"), db.get_setting("player_name")) if a]
    ids = []
    stream = io.StringIO(text)
    while True:
        game = chess.pgn.read_game(stream)
        if game is None:
            break
        moves = list(game.mainline_moves())
        if not moves:
            continue
        exporter = chess.pgn.StringExporter(headers=True, variations=False, comments=True)
        pgn = game.accept(exporter)
        h = game.headers
        white, black = h.get("White", "?"), h.get("Black", "?")
        color = my_color
        if color is None:
            names = [n.lower() for n in ([my_name] if my_name else accounts)]
            if white.lower() in names:
                color = "w"
            elif black.lower() in names:
                color = "b"
            else:
                raise ValueError(f"Can't tell which side is yours ({white} vs {black}). Choose your colour.")
        res = h.get("Result", "*")
        result = {"1-0": "win" if color == "w" else "loss", "0-1": "win" if color == "b" else "loss",
                  "1/2-1/2": "draw"}.get(res, "draw")
        term = (h.get("Termination") or "").lower()
        termination = ("checkmated" if "checkmate" in term else "resigned" if "resign" in term
                       else "timeout" if "time" in term else "stalemate" if "stalemate" in term else term or None)
        if termination is None and game.end().board().is_checkmate():
            termination = "checkmated"
        base, inc = _tc(h.get("TimeControl"))
        gid = "pgn-" + hashlib.sha1(" ".join(m.uci() for m in moves).encode() + white.encode() + black.encode()
                                    + h.get("Date", "").encode()).hexdigest()[:12]
        if db.one("SELECT 1 FROM games WHERE id=?", gid):
            ids.append(gid)
            continue
        date = h.get("UTCDate") or h.get("Date") or ""
        end_time = None
        try:
            end_time = int(time.mktime(time.strptime(date + " " + (h.get("EndTime") or h.get("UTCTime") or "12:00:00")[:8],
                                                     "%Y.%m.%d %H:%M:%S")))
        except ValueError:
            end_time = int(time.time())
        acct = white if color == "w" else black
        db.ex("""INSERT INTO games(id, source, account, url, pgn, white, black, white_elo, black_elo, my_color, result,
                 termination, time_control, base, inc, time_class, rated, end_time, eco, opening, ply_count, status)
                 VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
              gid, "pgn", acct, h.get("Link"), pgn, white, black, _int(h.get("WhiteElo")), _int(h.get("BlackElo")),
              color, result, termination, h.get("TimeControl"), base, inc, None, 0, end_time, h.get("ECO"),
              h.get("Opening"), len(moves), "pending")
        ids.append(gid)
    if not ids:
        raise ValueError("No games found in the PGN.")
    return ids


def _int(s):
    try:
        return int(s)
    except (TypeError, ValueError):
        return None


def queue_pending_analysis() -> int:
    """Queue analysis for all pending games, newest first (priority by end_time)."""
    rows = db.q("SELECT id, end_time FROM games WHERE status='pending' ORDER BY end_time DESC")
    for i, r in enumerate(rows):
        jobs.enqueue("analyse", r["id"], priority=-i)
        db.ex("UPDATE games SET status='queued' WHERE id=?", r["id"])
    return len(rows)
