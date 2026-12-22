"""Explanations on a Google account and its Google AI plan, through Google's own program for it, the Antigravity CLI
(`agy`, signed in on this computer). It replaced the Gemini CLI, which no longer serves personal accounts. Google's terms
allow running the unmodified program in headless mode (antigravity.google/docs/faq); the sign-in stays its own business."""
import json
import os
import re
import shutil
import subprocess
from pathlib import Path

from . import db

LEVELS = ("low", "medium", "high", "xhigh", "max")
# with one of these the program would bill a key instead of the plan
API_AUTH = ("GEMINI_API_KEY", "GOOGLE_API_KEY", "GOOGLE_GENAI_USE_VERTEXAI", "GOOGLE_GENAI_USE_GCA")
# it is asked to write, nothing else: no commands, no files, no web
SETTINGS = {"permissions": {"deny": ["command(*)", "write_file(*)", "read_file(*)", "read_url(*)", "mcp(*)"]}}
TASK = "This is the whole task: no tools, no files, no web. Give the explanation itself in the fields of the structured output."
# what it runs when no model is named; Google changes the names of the others now and then
DEFAULT = {"id": "", "name": "Default", "description": "The one Google picks", "efforts": list(LEVELS[:3]), "older": False}
SIGN_IN = "Gemini is not signed in: type agy in a terminal once and sign in with Google"


class WriterError(RuntimeError):
    pass


def find() -> str | None:
    """The program: on PATH, or where its installer and the Antigravity app put it."""
    home = Path.home()
    return shutil.which("agy") or next((str(p) for p in (home / ".local/bin/agy", home / ".gemini/bin/agy") if os.access(p, os.X_OK)), None)


def _env() -> dict:
    return {k: v for k, v in os.environ.items() if k not in API_AUTH}


def _place() -> str:
    """An empty folder to run in: it takes the folder it is started in for the project."""
    d = db.DATA / "gemini"
    d.mkdir(parents=True, exist_ok=True)
    return str(d)


def _why(text: str) -> str:
    low = text.lower()
    if any(w in low for w in ("authentication required", "not signed in", "sign in", "log in", "unauthenticated")):
        return SIGN_IN
    if any(w in low for w in ("quota", "resource_exhausted", "rate limit", "429")):
        return "The Gemini plan's limit is used up for now"
    return text.strip()[:300] or "Gemini gave no answer"


def _exe() -> str:
    exe = find()
    if not exe:
        raise WriterError("The Antigravity CLI (agy) is not installed")
    return exe


def parse_models(text: str) -> list[dict]:
    """`agy models` has a line for every model and level: 'gemini-x-high<tab>Gemini X (High)'. One entry per model."""
    out: dict[str, dict] = {}
    for line in text.splitlines():
        slug, tab, name = line.strip().partition("\t")
        if not tab or not re.fullmatch(r"[A-Za-z0-9][\w.\-]*", slug):
            continue
        m = re.fullmatch(r"(.+)-(" + "|".join(LEVELS) + ")", slug)
        mid = m[1] if m else slug
        e = out.setdefault(mid, {"id": mid, "name": re.sub(r"\s*\([^)]*\)$", "", name) if m else name, "description": "", "efforts": [], "older": False})
        if m:
            e["efforts"].append(m[2])
    for e in out.values():
        e["efforts"].sort(key=LEVELS.index)
    return [DEFAULT, *out.values()] if out else []


def ask_models(timeout: int = 30) -> list[dict]:
    try:
        p = subprocess.run([_exe(), "models"], capture_output=True, text=True, timeout=timeout, stdin=subprocess.DEVNULL, env=_env(), cwd=_place())
    except (subprocess.TimeoutExpired, OSError) as e:
        raise WriterError(f"Gemini did not answer: {e}")
    found = parse_models(p.stdout)
    if not found:
        raise WriterError(_why(p.stderr or p.stdout))
    return found


def run(prompt: str, instructions: str, schema: dict, model: str, effort: str | None, timeout: int) -> dict:
    exe = _exe()
    argv = [exe, "--input-format", "stream-json", "--output-format", "stream-json", "--disable-slash-commands",
            "--settings", json.dumps(SETTINGS), "--json-schema", json.dumps(schema, separators=(",", ":"))]
    if model:
        argv += ["--model", f"{model}-{effort}" if effort else model]
    elif effort:
        argv += ["--effort", effort]
    ask = json.dumps({"event": "user", "message": {"role": "user", "content": f"{instructions}\n\n{TASK}\n\n{prompt}"}}) + "\n"
    try:
        p = subprocess.run(argv, input=ask, capture_output=True, text=True, timeout=timeout, env=_env(), cwd=_place())
    except subprocess.TimeoutExpired:
        raise WriterError(f"Gemini took longer than {timeout // 60} minutes.")
    except OSError as e:
        raise WriterError(f"Gemini could not be started: {e}")
    res, talk = None, None
    for line in p.stdout.splitlines():
        try:
            d = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(d, dict):
            talk = d.get("conversation_id") or talk
            if d.get("event") == "result":
                res = d.get("result") or {}
                talk = res.get("conversation_id") or talk
    if talk:
        _forget(exe, talk)
    if not res or res.get("status") != "SUCCESS":
        raise WriterError(_why(str((res or {}).get("error") or p.stderr or "")))
    data = res.get("structured_output")
    if not isinstance(data, dict) or any(k not in data for k in schema["required"]):
        raise WriterError("Gemini returned no structured output.")
    return data


def _forget(exe: str, talk: str) -> None:
    """Take this one conversation out of the program's history, or every explanation would stand among the player's own."""
    if not re.fullmatch(r"[0-9a-f-]{36}", talk):
        return
    try:
        subprocess.run([exe, "conversations", "clean", "--yes", talk], capture_output=True, timeout=30, stdin=subprocess.DEVNULL, env=_env(), cwd=_place())
    except (subprocess.TimeoutExpired, OSError):
        pass
