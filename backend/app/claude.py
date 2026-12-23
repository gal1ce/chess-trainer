"""Prose from fact packs, written by Claude or by Gemini (gemini.py), whichever plan the player has. Claude runs via the `claude` CLI on the user's Pro/Max plan (same approach as Waymark's
backend/app/cli.py: print mode, no tools, no MCP, no settings, no session, --json-schema, API keys removed from
the environment so the plan is billed instead of an API account)."""
import json
import os
import re
import subprocess
import threading
import time

import chess

from . import db, gemini
from . import system as computer
from .gemini import WriterError as ClaudeError

API_AUTH = ("ANTHROPIC_API_KEY", "ANTHROPIC_API_KEYS", "ANTHROPIC_AUTH_TOKEN")

SCHEMA = {
    "type": "object",
    "additionalProperties": False,
    "required": ["why_not", "what_to_notice", "what_best_does", "line_notes"],
    "properties": {
        "why_not": {"type": "string", "description": "What goes wrong after the played move. 1-3 sentences."},
        "what_to_notice": {"type": "string", "description": "The cue in the position that points to a good move: "
                           "what the player should have looked at. 1-2 sentences."},
        "what_best_does": {"type": "string", "description": "What the better move achieves. 1-2 sentences."},
        "line_notes": {"type": "array", "maxItems": 6, "items": {
            "type": "object", "additionalProperties": False, "required": ["line", "ply", "note"],
            "properties": {"line": {"enum": ["refutation", "best"]}, "ply": {"type": "integer", "minimum": 0},
                           "note": {"type": "string"}}}},
    },
}

SYSTEM = """You explain chess moves to {who} who wants to understand why a move was not \
good and what they should have noticed to find a better one.

You receive a JSON fact pack computed by Stockfish and python-chess. Rules:
- Use ONLY the facts given. Do not add any move, square, piece, threat, plan or evaluation that is not in the facts. \
If a fact is missing, leave that point out rather than guessing.
- Name moves in standard algebraic notation exactly as they appear in the facts (for example Nf3, Qxh7+, O-O).
- When you mention a piece on a square, it must be a piece-on-square pair from the facts.
- Write plainly and concretely, in English, second person ("you"). No praise, no filler, no headings, no markdown.
- 'what_to_notice' is the most important field: describe the visible cue (an attacked piece, a loose piece, a check, \
what the opponent's last move changed) that would let the player find a good move next time.
- line_notes comment on single moves of the refutation line or the best line ('ply' is the 0-based index in that \
line). Only add a note where a fact supports it.
- Win chances in the facts are percentages; you may quote them."""

# the other question: not what went wrong, but what a move is for. The answer has the same fields, so it is checked and kept the same way
WHY_SCHEMA = json.loads(json.dumps(SCHEMA))
for _k, _d in (("why_not", "What the played move does and why it is played. 1-3 sentences."),
               ("what_to_notice", "The idea behind it: what it prepares or prevents, as far as the facts show it. 1-2 sentences."),
               ("what_best_does", "Only when the engine clearly prefers another move: which one, and what it does better. Else an empty string.")):
    WHY_SCHEMA["properties"][_k]["description"] = _d

WHY_SYSTEM = """You explain chess moves to {who} who is learning an opening and asks why a move is played.

You receive a JSON fact pack computed by Stockfish and python-chess; 'course' in it is what the opening course says about the move \
and how its line goes on. Rules:
- Use ONLY the facts given. Do not add any move, square, piece, threat, plan or evaluation that is not in the facts. \
If a fact is missing, leave that point out rather than guessing.
- Name moves in standard algebraic notation exactly as they appear in the facts (for example Nf3, Qxh7+, O-O).
- When you mention a piece on a square, it must be a piece-on-square pair from the facts.
- Say what the move does on the board, concretely. The player finds it strange, so do not only repeat the course's sentence.
- Be honest: when the move costs win chance, say so, and how much. A few percent do not matter in an opening.
- Write plainly, in English. No praise, no filler, no headings, no markdown.
- In the facts 'mine' and 'for_me' are those of the side that made the move. The prompt says who the reader is; "you" is always the reader.
- line_notes stays an empty list.
- Win chances in the facts are percentages; you may quote them."""

SAN_RE = re.compile(r"\b(O-O-O|O-O|[KQRBN][a-h]?[1-8]?x?[a-h][1-8][+#]?|[a-h]x[a-h][1-8](?:=[QRBN])?[+#]?|[a-h][1-8](?:=[QRBN])?[+#]?)")
SQ_RE = re.compile(r"\b([a-h][1-8])\b")
PIECE_ON_RE = re.compile(r"\b(king|queen|rook|bishop|knight|pawn)s?\s+(?:on|from|to)\s+([a-h][1-8])\b", re.I)
PCT_RE = re.compile(r"(\d{1,3})\s?%")
ATTACK_RE = re.compile(r"\b(attacks|attacking|forks|forking|hits|threatens to take)\b", re.I)


def _attack_claims_ok(clause: str, boards: list[chess.Board]) -> bool:
    """A clause that says something attacks/forks pieces on named squares must be true on some board of the lines:
    one of the named pieces (or the destination of the SAN move the clause starts with) attacks all the others."""
    targets = [chess.parse_square(s) for _, s in PIECE_ON_RE.findall(clause)]
    m = re.match(r"\s*(?:the\s+|then\s+|after\s+)?(" + SAN_RE.pattern[3:-1] + r")", clause)
    attackers = []
    if m:
        dest = re.findall(r"[a-h][1-8]", m.group(1))
        if dest:
            attackers = [chess.parse_square(dest[-1])]
    if not attackers:
        attackers = list(targets)
    if not targets or (len(targets) < 2 and not m):
        return True
    for b in boards:
        for a in attackers:
            if not b.piece_at(a):
                continue
            others = [t for t in targets if t != a]
            if others and all(t in b.attacks(a) for t in others):
                return True
    return False


WRITERS = ("claude", "gemini")


def available(who: str = "claude") -> bool:
    return gemini.find() is not None if who == "gemini" else computer.which("claude") is not None


def signed_in(who: str = "claude") -> bool | None:
    """Asks the program itself; what it says about the account goes nowhere."""
    exe = gemini.find() if who == "gemini" else computer.which("claude")
    if not exe:
        return None
    try:
        p = subprocess.run([exe, *(("login", "--status") if who == "gemini" else ("auth", "status"))], capture_output=True, timeout=20,
                           stdin=subprocess.DEVNULL, env=_env(), cwd=str(db.DATA), **computer.TEXT, **computer.HIDDEN)
        if who == "gemini":
            return p.returncode == 0
        return bool(json.loads(p.stdout)["loggedIn"])
    except (subprocess.TimeoutExpired, OSError, ValueError, KeyError, TypeError):
        return None


def writer() -> str:
    """Whose plan the explanations use: the player's choice, else the one that is installed."""
    chosen = db.get_setting("writer")
    return chosen if chosen in WRITERS else "gemini" if not available() and available("gemini") else "claude"


def model_key() -> str:
    """The writer as explanations are cached under it. Claude's is the bare model name, as it was before Gemini."""
    return db.get_setting("claude_model") if writer() == "claude" else f"gemini:{db.get_setting('gemini_model') or 'default'}"


def written_by(key: str | None) -> str:
    return "Gemini" if (key or "").startswith("gemini:") else "Claude"


def enabled(asked: bool = False) -> bool:
    """`asked`: the player pressed a button for this one explanation, which counts even when they are off otherwise.
    Off: the explanations are the ones made from the engine's facts. Games come in while the first questions are still
    being answered; nobody's plan is used before they were asked."""
    return bool(db.get_setting("setup_done") and (asked or db.get_setting("claude_on"))) and available(writer())


def system(text: str = SYSTEM) -> str:
    """The instructions, for a reader of the player's own strength (their latest rating on chess.com)."""
    r = db.one("""SELECT CASE my_color WHEN 'w' THEN white_elo ELSE black_elo END elo FROM games
                  WHERE source='chesscom' AND rated=1 AND time_class IN ('rapid', 'blitz', 'bullet')
                  ORDER BY account=? DESC, time_class='rapid' DESC, end_time DESC LIMIT 1""", db.get_setting("main_account"))
    elo = r["elo"] if r else None
    who = "a chess player" if not elo else \
        f"a {'club beginner' if elo < 1000 else 'club player' if elo < 1800 else 'strong club player'} (rated about {round(elo / 50) * 50})"
    return text.replace("{who}", who)


def calls_today() -> int:
    day = time.strftime("%Y-%m-%d")
    return db.one("SELECT COUNT(*) n FROM explanations WHERE status IN ('ok', 'rejected') AND date(created, 'unixepoch', 'localtime')=?",
                  day)["n"]


# ---------------------------------------------------------------- models
EFFORTS = ("low", "medium", "high", "xhigh", "max")          # weakest first
MODELS_TTL = 6 * 3600
_models: dict = {"at": 0.0, "list": []}
_gemini_models: dict = {"at": 0.0, "list": []}
_models_lock = threading.Lock()


def _env() -> dict:
    return {k: v for k, v in os.environ.items() if k not in API_AUTH}


def parse_models(raw: list[dict]) -> list[dict]:
    """The CLI's own list, one entry per real model. Entries are named by the full model id, not by an alias such as
    'opus': explanations are cached per model, and an alias changes its meaning when a new model comes out."""
    out, seen = [], set()
    for m in raw:
        mid = m.get("resolvedModel") or m.get("value")
        if not mid or m.get("value") == "default" or mid in seen:
            continue
        seen.add(mid)
        out.append({"id": mid, "name": m.get("displayName") or mid, "description": m.get("description") or "",
                    "efforts": [e for e in EFFORTS if e in (m.get("supportedEffortLevels") or [])] if m.get("supportsEffort") else [],
                    "older": bool(m.get("overflow"))})
    return out


def _ask_models(timeout: int = 20) -> list[dict]:
    """Start the CLI, read what it says about itself and stop it. No prompt is sent, so this costs nothing."""
    exe = computer.which("claude")
    if not exe:
        raise ClaudeError("The claude CLI is not installed or not on PATH.")
    argv = [exe, "-p", "--input-format", "stream-json", "--output-format", "stream-json", "--verbose", "--tools", "",
            "--strict-mcp-config", "--setting-sources", "", "--disable-slash-commands", "--no-session-persistence"]
    ask = json.dumps({"type": "control_request", "request_id": "models", "request": {"subtype": "initialize"}}) + "\n"
    try:
        p = subprocess.run(argv, input=ask, capture_output=True, **computer.TEXT, **computer.HIDDEN, timeout=timeout, env=_env(), cwd=str(db.DATA))
    except (subprocess.TimeoutExpired, OSError) as e:
        raise ClaudeError(f"claude did not answer: {e}")
    for line in p.stdout.splitlines():
        try:
            d = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(d, dict) and d.get("type") == "control_response":
            res = d.get("response") or {}
            found = parse_models((res.get("response") or {}).get("models") or [])
            if found:
                return found
    raise ClaudeError((p.stderr or "claude did not list its models").strip()[:300])


def models(fresh: bool = False, who: str = "claude") -> list[dict]:
    """The models this machine's claude (or agy) offers, with the effort levels each one takes. Kept for a few hours."""
    kept, ask = (_gemini_models, gemini.ask_models) if who == "gemini" else (_models, _ask_models)
    with _models_lock:
        if fresh or not kept["list"] or time.time() - kept["at"] > MODELS_TTL:
            try:
                kept["list"] = ask()
            except ClaudeError:
                if not kept["list"]:
                    raise
            kept["at"] = time.time()
        return kept["list"]


def fit_effort(model: str, effort: str | None, who: str = "claude") -> str | None:
    """The level to run a model at: the chosen one, else the nearest weaker one it has, else its weakest.
    None for a model without levels. An unknown model gets the choice as it is."""
    try:
        m = next((x for x in models(who=who) if x["id"] == model), None)
    except ClaudeError:
        m = None
    if m is None or not effort:
        return effort or None
    if not m["efforts"]:
        return None
    if effort in m["efforts"] or effort not in EFFORTS:
        return effort if effort in m["efforts"] else m["efforts"][0]
    weaker = [e for e in m["efforts"] if EFFORTS.index(e) < EFFORTS.index(effort)]
    return weaker[-1] if weaker else m["efforts"][0]


def check_setting(key: str, value) -> None:
    """Refuse a value the CLI could not run with (raises ValueError)."""
    if key == "claude_model" and not (isinstance(value, str) and re.fullmatch(r"[A-Za-z0-9][\w.:\-\[\]/@]*", value)):
        raise ValueError("That is not a model name.")
    if key == "gemini_model" and not (isinstance(value, str) and re.fullmatch(r"([A-Za-z0-9][\w.\-]*)?", value)):
        raise ValueError("That is not a model name.")
    if key == "writer" and value not in ("", *WRITERS):
        raise ValueError("The writer is claude or gemini.")
    if key in ("claude_effort", "gemini_effort") and value not in EFFORTS:
        raise ValueError("Effort is one of " + ", ".join(EFFORTS) + ".")
    if key == "claude_daily_cap" and not (isinstance(value, int) and not isinstance(value, bool) and value >= 0):
        raise ValueError("The daily limit is a whole number, 0 or more.")


def run(prompt: str, instructions: str | None = None, schema: dict = SCHEMA, timeout: int | None = None) -> dict:
    if writer() == "gemini":
        model = db.get_setting("gemini_model")
        effort = fit_effort(model, db.get_setting("gemini_effort"), "gemini")
        return gemini.run(prompt, instructions or system(), schema, model, effort, timeout or 300)
    exe = computer.which("claude")
    if not exe:
        raise ClaudeError("The claude CLI is not installed or not on PATH.")
    model = db.get_setting("claude_model")
    effort = fit_effort(model, db.get_setting("claude_effort"))
    timeout = timeout or {"xhigh": 600, "max": 900}.get(effort or "", 300)      # more effort thinks for longer
    argv = [exe, "-p", "--output-format", "json", "--tools", "", "--strict-mcp-config", "--setting-sources", "",
            "--disable-slash-commands", "--no-session-persistence", "--model", model,
            "--json-schema", json.dumps(schema, separators=(",", ":")), "--system-prompt", instructions or system()]
    if effort:
        argv += ["--effort", effort]
    try:
        p = subprocess.run(argv, input=prompt, capture_output=True, **computer.TEXT, **computer.HIDDEN, timeout=timeout, env=_env(),
                           cwd=str(db.DATA))
    except subprocess.TimeoutExpired:
        raise ClaudeError(f"Claude took longer than {timeout // 60} minutes.")
    try:
        out = json.loads(p.stdout)
    except json.JSONDecodeError:
        raise ClaudeError((p.stderr or p.stdout or "no output").strip()[:500])
    if out.get("is_error") or out.get("subtype") not in (None, "success"):
        raise ClaudeError(str(out.get("result") or out.get("errors") or out)[:500])
    data = out.get("structured_output")
    if data is None:
        try:
            data = json.loads(out.get("result") or "")
        except json.JSONDecodeError:
            raise ClaudeError("Claude returned no structured output.")
    return data


# ---------------------------------------------------------------- validation
def _all_strings(x, acc):
    if isinstance(x, str):
        acc.append(x)
    elif isinstance(x, dict):
        for v in x.values():
            _all_strings(v, acc)
    elif isinstance(x, list):
        for v in x:
            _all_strings(v, acc)
    return acc


def _numbers(x, acc):
    if isinstance(x, bool):
        return acc
    if isinstance(x, (int, float)):
        acc.add(round(x))
    elif isinstance(x, dict):
        for v in x.values():
            _numbers(v, acc)
    elif isinstance(x, list):
        for v in x:
            _numbers(v, acc)
    return acc


def _boards(fen: str, facts: dict) -> list[chess.Board]:
    """Every position along the lines in the facts, so piece-on-square claims can be checked against a real board."""
    start = chess.Board(fen)
    out = [start.copy()]
    after = start.copy()
    after.push_uci(facts["move"]["uci"])
    out.append(after.copy())
    for base, line in ((after, facts["refutation"]["line"]), (start, facts["best"]["line"])):
        b = base.copy()
        for s in line:
            try:
                b.push_san(s)
            except ValueError:
                break
            out.append(b.copy())
    b = after.copy()
    for s in (facts.get("course") or {}).get("continues", []):
        try:
            b.push_san(s)
        except ValueError:
            break
        out.append(b.copy())
    if facts.get("threat_before"):
        nb = start.copy()
        nb.push(chess.Move.null())
        for s in facts["threat_before"]["line"]:
            try:
                nb.push_san(s)
            except ValueError:
                break
            out.append(nb.copy())
    return out


def validate(fen: str, facts: dict, prose: dict) -> list[str]:
    """Problems found in the prose; empty when every move, square, piece placement and percentage is backed."""
    strings = _all_strings(facts, [])
    fact_text = " ".join(strings)
    sans = set(SAN_RE.findall(fact_text))
    squares = set(SQ_RE.findall(fact_text))
    nums = _numbers(facts, set())
    boards = _boards(fen, facts)
    problems = []
    texts = [prose["why_not"], prose["what_to_notice"], prose["what_best_does"]] + [n["note"] for n in prose.get("line_notes", [])]
    for t in texts:
        for s in SAN_RE.findall(t):
            if s not in sans and s.rstrip("+#") not in {x.rstrip("+#") for x in sans}:
                problems.append(f"move {s} is not in the facts")
        for s in SQ_RE.findall(t):
            if s not in squares:
                problems.append(f"square {s} is not in the facts")
        for piece, s in PIECE_ON_RE.findall(t):
            pt = chess.PIECE_NAMES.index(piece.lower())
            sqi = chess.parse_square(s)
            if not any(b.piece_type_at(sqi) == pt for b in boards):
                problems.append(f"no {piece} on {s} in any position of the lines")
        for clause in re.split(r"[,;:.]|\bbut\b|\bwhile\b", t):
            if ATTACK_RE.search(clause) and not _attack_claims_ok(clause, boards):
                problems.append(f"attack claim not true on the board: '{clause.strip()}'")
        for n in PCT_RE.findall(t):
            if not any(abs(int(n) - k) <= 1 for k in nums):
                problems.append(f"{n}% is not in the facts")
    for n in prose.get("line_notes", []):
        line = facts["refutation"]["line"] if n["line"] == "refutation" else facts["best"]["line"]
        if n["ply"] >= len(line):
            problems.append(f"line note at ply {n['ply']} is past the end of the {n['line']} line")
    return problems


def _prompt(facts: dict, reader: str | None = None) -> str:
    if reader:
        whose = "their own move" if reader == facts["side"] else "a move of their opponent"
        return (f"Fact pack (JSON). {facts['side']} made the move. The reader plays {reader}, so it is {whose}. "
                "Explain why the move is played.\n\n" + json.dumps(facts, ensure_ascii=False, separators=(",", ":")))
    slim = json.loads(json.dumps(facts))
    return ("Fact pack (JSON). The player is " + facts["side"] + ". Explain the played move.\n\n"
            + json.dumps(slim, ensure_ascii=False, separators=(",", ":")))


def explain(fen: str, facts: dict, reader: str | None = None) -> tuple[str, dict | None, list[str]]:
    """('ok', prose, []) or ('rejected', None, problems) after one retry. With a reader (the side they play) the question is
    why the move is played, not what is wrong with it."""
    prompt = _prompt(facts, reader)
    problems: list[str] = []
    for attempt in range(2):
        p = prompt if attempt == 0 else (prompt + "\n\nYour previous answer mentioned things that are not in the facts: "
                                         + "; ".join(problems) + ". Use only the facts.")
        prose = run(p, system(WHY_SYSTEM), WHY_SCHEMA) if reader else run(p)
        problems = validate(fen, facts, prose)
        if not problems:
            return "ok", prose, []
    return "rejected", None, problems
