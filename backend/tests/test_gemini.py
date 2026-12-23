"""Gemini through the Antigravity CLI, without starting it (test_explain.py's live test does)."""
import json
from types import SimpleNamespace

import pytest

from app import claude, db, explain, gemini

LIST = """Fetching available models...
gemini-x-high\tGemini X (High)
gemini-x-low\tGemini X (Low)
plain-model\tPlain
"""
GOOD = {"why_not": "a", "what_to_notice": "b", "what_best_does": "c", "line_notes": []}
TALK = "5d6eb291-f26b-436d-af7d-4105677cc858"


@pytest.fixture
def on_gemini(monkeypatch):
    old = {k: db.get_setting(k) for k in ("writer", "gemini_model", "gemini_effort")}
    monkeypatch.setattr(gemini, "find", lambda: "/bin/agy")
    monkeypatch.setitem(claude._gemini_models, "list", gemini.parse_models(LIST))
    monkeypatch.setitem(claude._gemini_models, "at", claude.time.time())
    db.set_setting("writer", "gemini")
    yield
    for k, v in old.items():
        db.set_setting(k, v)


def answer(monkeypatch, result, stderr=""):
    calls = []

    def run(argv, **k):
        calls.append((argv, k))
        lines = [{"event": "init", "conversation_id": TALK}] + ([{"event": "result", "result": result}] if result else [])
        return SimpleNamespace(stdout="\n".join(map(json.dumps, lines)), stderr=stderr, returncode=0)
    monkeypatch.setattr(gemini.subprocess, "run", run)
    return calls


def test_models():
    default, x, plain = gemini.parse_models(LIST)
    assert default["id"] == "" and x["id"] == "gemini-x" and x["name"] == "Gemini X" and x["efforts"] == ["low", "high"]
    assert plain["id"] == "plain-model" and plain["efforts"] == []
    assert gemini.parse_models("Error: something") == []


@pytest.mark.parametrize("model,effort,flags", [("", "medium", ["--effort", "medium"]), ("gemini-x", "medium", ["--model", "gemini-x-low"]),
                                                ("plain-model", "high", ["--model", "plain-model"])])
def test_what_it_is_run_with(on_gemini, monkeypatch, model, effort, flags):
    db.set_setting("gemini_model", model); db.set_setting("gemini_effort", effort)
    monkeypatch.setenv("GEMINI_API_KEY", "x")
    calls = answer(monkeypatch, {"status": "SUCCESS", "structured_output": GOOD})
    assert claude.run("facts here") == GOOD
    argv, k = calls[0]
    assert argv[-2:] == flags and "GEMINI_API_KEY" not in k["env"]
    assert "command(*)" in argv[argv.index("--settings") + 1] and "facts here" in json.loads(k["input"])["message"]["content"]
    assert calls[1][0][1:] == ["conversations", "clean", "--yes", TALK]      # that conversation and no other


@pytest.mark.parametrize("result,stderr,says", [
    (None, "authentication required", "sign in with Google"), ({"status": "ERROR", "error": "RESOURCE_EXHAUSTED"}, "", "limit"),
    ({"status": "SUCCESS", "structured_output": {"why_not": "a"}}, "", "structured")])
def test_failures_are_said(on_gemini, monkeypatch, result, stderr, says):
    answer(monkeypatch, result, stderr)
    with pytest.raises(claude.ClaudeError, match=says):
        claude.run("x")


def test_who_writes(on_gemini, monkeypatch):
    assert explain.key("f", "e2e4") != (db.set_setting("writer", "claude") or explain.key("f", "e2e4"))
    assert claude.model_key() == db.get_setting("claude_model")                 # what Claude wrote before is still found
    db.set_setting("writer", "")
    monkeypatch.setattr(claude.computer, "which", lambda n: None)
    assert claude.writer() == "gemini" and claude.written_by(claude.model_key()) == "Gemini"
    monkeypatch.setattr(claude.computer, "which", lambda n: "/bin/claude")
    assert claude.writer() == "claude"
    for bad in (("writer", "gpt"), ("gemini_model", "--x"), ("gemini_effort", "extreme")):
        with pytest.raises(ValueError):
            claude.check_setting(*bad)
