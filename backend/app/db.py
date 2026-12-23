"""SQLite storage. One file, WAL mode; each thread gets its own connection."""
import json
import os
import sqlite3
import threading
import time
from contextlib import contextmanager
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATA = Path(os.environ.get("CT_DATA", ROOT / "data"))
DB_PATH = DATA / "trainer.db"

SCHEMA = """
CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT NOT NULL);

CREATE TABLE IF NOT EXISTS accounts (
  username TEXT PRIMARY KEY,
  is_main INTEGER NOT NULL DEFAULT 0,
  last_sync REAL,
  archives_done TEXT NOT NULL DEFAULT '[]'      -- monthly archive URLs fully imported (past months)
);

CREATE TABLE IF NOT EXISTS games (
  id TEXT PRIMARY KEY,                          -- chess.com game id, or 'pgn-<hash>'
  source TEXT NOT NULL,                         -- 'chesscom' | 'pgn'
  account TEXT,                                 -- my username in this game
  url TEXT,
  pgn TEXT NOT NULL,
  white TEXT, black TEXT, white_elo INTEGER, black_elo INTEGER,
  my_color TEXT NOT NULL,                       -- 'w' | 'b'
  result TEXT NOT NULL,                         -- 'win' | 'loss' | 'draw' (from my side)
  termination TEXT,                             -- checkmated, resigned, timeout, stalemate, agreed, ...
  time_control TEXT, base INTEGER, inc INTEGER,
  time_class TEXT, rated INTEGER NOT NULL DEFAULT 0,
  end_time INTEGER,                             -- unix seconds
  eco TEXT, opening TEXT,
  ply_count INTEGER,
  status TEXT NOT NULL DEFAULT 'pending',       -- pending | queued | analysing | done | error
  analysed_at REAL,
  stats TEXT                                    -- json, game-level facts after analysis
);
CREATE INDEX IF NOT EXISTS games_end ON games(end_time DESC);

-- engine cache, keyed by EPD (position without move counters) and search size
CREATE TABLE IF NOT EXISTS evals (
  epd TEXT NOT NULL, nodes INTEGER NOT NULL, multipv INTEGER NOT NULL,
  lines TEXT NOT NULL,                          -- json [{cp, mate, pv:[uci..]}], side-to-move POV
  PRIMARY KEY (epd, nodes, multipv)
);
CREATE TABLE IF NOT EXISTS threats (
  epd TEXT NOT NULL, nodes INTEGER NOT NULL,
  data TEXT NOT NULL,                           -- json {cp, mate, pv} of the null-move position (opponent POV) or null
  PRIMARY KEY (epd, nodes)
);

CREATE TABLE IF NOT EXISTS moves (
  game_id TEXT NOT NULL, ply INTEGER NOT NULL,
  data TEXT NOT NULL,                           -- json, see analysis.py
  PRIMARY KEY (game_id, ply)
);

CREATE TABLE IF NOT EXISTS jobs (
  id INTEGER PRIMARY KEY,
  kind TEXT NOT NULL, key TEXT NOT NULL,
  payload TEXT NOT NULL DEFAULT '{}',
  priority INTEGER NOT NULL DEFAULT 0,          -- higher first
  status TEXT NOT NULL DEFAULT 'queued',        -- queued | running | done | error
  attempts INTEGER NOT NULL DEFAULT 0,
  error TEXT,
  created REAL NOT NULL, updated REAL NOT NULL,
  UNIQUE (kind, key)
);

CREATE TABLE IF NOT EXISTS explanations (
  key TEXT PRIMARY KEY,                         -- hash of (fen, move, facts version, model)
  game_id TEXT, ply INTEGER,
  status TEXT NOT NULL,                         -- ok | rejected | error
  data TEXT,                                    -- json prose
  model TEXT, created REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS items (
  id INTEGER PRIMARY KEY,
  kind TEXT NOT NULL,
  fen TEXT NOT NULL,
  data TEXT NOT NULL,                           -- json: accepted answers, lines, prompts, source
  game_id TEXT, ply INTEGER,
  created REAL NOT NULL,
  UNIQUE (kind, fen)
);
CREATE TABLE IF NOT EXISTS cards (
  item_id INTEGER PRIMARY KEY REFERENCES items(id),
  box INTEGER NOT NULL DEFAULT 0,
  due REAL NOT NULL,
  streak INTEGER NOT NULL DEFAULT 0,            -- first-try solves in a row (on different days)
  last_day TEXT,
  learned INTEGER NOT NULL DEFAULT 0,
  suspended INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS attempts (
  id INTEGER PRIMARY KEY,
  item_id INTEGER, session_id INTEGER,
  ts REAL NOT NULL,
  solved INTEGER NOT NULL, first_try INTEGER NOT NULL,
  misses INTEGER NOT NULL DEFAULT 0, hints INTEGER NOT NULL DEFAULT 0,
  t_first_ms INTEGER, t_solve_ms INTEGER,
  data TEXT
);

CREATE TABLE IF NOT EXISTS coord_trials (
  id INTEGER PRIMARY KEY,
  ts REAL NOT NULL, mode TEXT NOT NULL, orientation TEXT NOT NULL,
  target TEXT NOT NULL, answer TEXT, correct INTEGER NOT NULL, ms INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS lichess_puzzles (
  id TEXT PRIMARY KEY, fen TEXT NOT NULL, moves TEXT NOT NULL,
  rating INTEGER NOT NULL, rd INTEGER, popularity INTEGER, plays INTEGER,
  themes TEXT NOT NULL, opening TEXT
);
CREATE INDEX IF NOT EXISTS lp_rating ON lichess_puzzles(rating);

CREATE TABLE IF NOT EXISTS sessions (
  id INTEGER PRIMARY KEY, created REAL NOT NULL, plan TEXT NOT NULL, finished REAL
);
CREATE TABLE IF NOT EXISTS ratings (
  category TEXT PRIMARY KEY, r REAL NOT NULL, rd REAL NOT NULL, vol REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS rating_log (
  id INTEGER PRIMARY KEY, ts REAL NOT NULL, category TEXT NOT NULL, item_id INTEGER,
  before REAL NOT NULL, after REAL NOT NULL, rd REAL NOT NULL, score REAL NOT NULL, opp REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS people (                 -- public chess.com profiles of the players met, see people.py
  name TEXT PRIMARY KEY, title TEXT, photo TEXT, fetched REAL NOT NULL, country TEXT
);
CREATE TABLE IF NOT EXISTS lands (                  -- where opponents come from, see profile.py; NULL: not known on chess.com
  name TEXT PRIMARY KEY, country TEXT
);
CREATE TABLE IF NOT EXISTS course_lines (           -- lines of the opening courses played from memory, see course.py
  course TEXT NOT NULL, variation TEXT NOT NULL, line TEXT NOT NULL,
  known INTEGER NOT NULL, box INTEGER NOT NULL, due REAL NOT NULL, seen REAL NOT NULL,
  PRIMARY KEY (course, variation, line)
);
CREATE TABLE IF NOT EXISTS explorer (               -- what is played in a position on Lichess: {san: games}
  key TEXT PRIMARY KEY, data TEXT NOT NULL, fetched REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS lp_used (                -- Lichess puzzles already turned into items (or rejected)
  id TEXT NOT NULL, kind TEXT NOT NULL, item_id INTEGER, PRIMARY KEY (id, kind)
);
"""

_local = threading.local()


def connect() -> sqlite3.Connection:
    con = getattr(_local, "con", None)
    if con is None:
        DATA.mkdir(parents=True, exist_ok=True)
        con = sqlite3.connect(DB_PATH, timeout=30, isolation_level=None, check_same_thread=False)
        con.row_factory = sqlite3.Row
        con.execute("PRAGMA journal_mode=WAL")
        con.execute("PRAGMA synchronous=NORMAL")
        con.execute("PRAGMA foreign_keys=ON")
        _local.con = con
    return con


def init() -> None:
    connect().executescript(SCHEMA)
    if "bot" not in {r["name"] for r in q("PRAGMA table_info(games)")}:
        ex("ALTER TABLE games ADD COLUMN bot TEXT")          # which bot a game was played against
    if "country" not in {r["name"] for r in q("PRAGMA table_info(people)")}:
        ex("ALTER TABLE people ADD COLUMN country TEXT")
        ex("UPDATE people SET fetched=0")                    # known without it: asked for again when next seen
    _adopt()
    _real_players()
    names, main = get_setting("accounts"), get_setting("main_account")
    if main in names[1:]:                                    # the first one is the main one; it was a choice of its own before
        set_setting("accounts", [main, *(n for n in names if n != main)])


def _real_players() -> None:
    """Someone whose list of bots is already their own gets the real players added to it, each once: one they delete stays away.
    bots_real holds the ids they have been given; it was just true when there were only the first three."""
    row = one("SELECT value FROM settings WHERE key='bots_real'")
    given = json.loads(row["value"]) if row else []
    given = list(REAL[:3]) if given is True else given
    if set(REAL) <= set(given):
        return
    if one("SELECT 1 FROM settings WHERE key='bots'"):
        have = get_setting("bots")
        ids = {b["id"] for b in have}
        set_setting("bots", (have + [b for b in DEFAULTS["bots"] if b["id"] in REAL and b["id"] not in ids and b["id"] not in given])[:24])
    set_setting("bots_real", list(REAL))


def _adopt() -> None:
    """A database from before the setup page: the accounts were not stored as a setting then, and there is nothing to ask."""
    saved = {r["key"] for r in q("SELECT key FROM settings")}
    if "setup_done" in saved or not one("SELECT 1 FROM games UNION ALL SELECT 1 FROM accounts LIMIT 1"):
        return
    names = [r["username"] for r in q("""SELECT a.username FROM accounts a LEFT JOIN games g ON g.account=a.username
                                         GROUP BY a.username ORDER BY COUNT(g.id) DESC""")]
    if "accounts" not in saved:
        set_setting("accounts", names)
    if "main_account" not in saved:
        set_setting("main_account", names[0] if names else "")
    set_setting("setup_done", True)


@contextmanager
def tx():
    con = connect()
    con.execute("BEGIN IMMEDIATE")
    try:
        yield con
        con.execute("COMMIT")
    except BaseException:
        con.execute("ROLLBACK")
        raise


def q(sql: str, *args) -> list[sqlite3.Row]:
    return connect().execute(sql, args).fetchall()


def one(sql: str, *args) -> sqlite3.Row | None:
    return connect().execute(sql, args).fetchone()


def ex(sql: str, *args) -> sqlite3.Cursor:
    return connect().execute(sql, args)


# ---------------------------------------------------------------- settings
DEFAULTS = {
    "setup_done": False,             # the first questions (who you are, which accounts) have been answered
    "player_name": "",               # what the app calls the player; empty: the main account
    "accounts": [],                  # chess.com usernames, the main one first
    "main_account": "",              # follows from accounts (player.accounts_changed)
    "country": "",                   # the player's flag: a two-letter code or none; empty: the one of the main account on chess.com
    "engine_path": "",               # empty: found by engine.find()
    "engine_workers": max(1, min(16, (os.cpu_count() or 4) - 2)),
    "analysis_nodes": 1_000_000,
    "threat_nodes": 500_000,
    "claude_on": True,               # explanations are written by the writer; only counts where its program is installed
    "writer": "",                    # claude | gemini; empty: the one that is installed
    "gemini_model": "",              # empty: the one Google picks
    "gemini_effort": "medium",
    "claude_model": "claude-opus-5-5",
    "claude_effort": "medium",
    "claude_daily_cap": 300,
    "auto_explain_recent": 30,
    "piece_set": "anvil",
    "board_theme": "blue",
    "ui": {},                        # appearance: theme, mode, colour overrides, sound, notation
    "coord_labels": "auto",          # auto | full | edge | off
    "session_minutes": 30,
    "motto": "",                     # the line under the player's name on their profile
    "puzzle_level": "normal",        # easier | normal | harder than the puzzle rating
    "primary_white": "london",       # london | vienna
    "kid_enabled": False,
    "met_max": 3500,                 # and at most this; 3500: no limit
    "met_min": 500,                  # courses: only opponents rated at least this count for what they play
    "update_check": True,            # the installed app asks GitHub for a newer version when it is opened
    "titles": {},                    # titles the player gave: "me", "u-<chess.com name>" or "n-<hash of a name>"
    "bots": [                        # who can be played against, see play.py
        {"id": "pip", "name": "Pip", "title": "", "elo": 400, "about": "Takes whatever is standing there."},
        {"id": "nora", "name": "Nora", "title": "", "elo": 650, "about": "Thinks for a moment, then hopes."},
        {"id": "viktor", "name": "Viktor", "title": "CM", "elo": 1000, "about": "Waits for a loose piece."},
        # real players: their openings and style are in play.py, their photos in frontend/public/players. The rating is their highest on a FIDE list
        # the three with black and white photos stand together
        {"id": "fischer", "name": "Bobby Fischer", "title": "GM", "elo": 2785, "country": "US",
         "about": "1.e4, the Najdorf, and always playing to win."},
        {"id": "tal", "name": "Mikhail Tal", "title": "GM", "elo": 2705, "country": "LV",
         "about": "Gives pieces away, and asks you to prove it was wrong."},
        {"id": "kasparov", "name": "Garry Kasparov", "title": "GM", "elo": 2851, "country": "RU",
         "about": "Takes the initiative and never hands it back."},
        {"id": "hikaru", "name": "Hikaru Nakamura", "title": "GM", "elo": 2816, "country": "US",
         "about": "Fast, tricky, and happiest in a messy position."},
        {"id": "carlsen", "name": "Magnus Carlsen", "title": "GM", "elo": 2882, "country": "NO",
         "about": "Any opening, then an endgame, then the squeeze."},
        {"id": "gotham", "name": "GothamChess", "title": "IM", "elo": 2421, "country": "US",
         "about": "Levy Rozman. Checks, captures, and a comment on everything."},
        {"id": "polgar", "name": "Judit Polgár", "title": "GM", "elo": 2735, "country": "HU",
         "about": "Friendly until your king is in the open."},
    ],
}
REAL = ("fischer", "hikaru", "carlsen", "tal", "gotham", "kasparov", "polgar")


def get_setting(key: str):
    row = one("SELECT value FROM settings WHERE key=?", key)
    return json.loads(row["value"]) if row else DEFAULTS.get(key)


def all_settings() -> dict:
    out = dict(DEFAULTS)
    for r in q("SELECT key, value FROM settings"):
        out[r["key"]] = json.loads(r["value"])
    return out


def set_setting(key: str, value) -> None:
    ex("INSERT INTO settings(key, value) VALUES(?, ?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
       key, json.dumps(value))


def now() -> float:
    return time.time()
