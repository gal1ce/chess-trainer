"""The model and effort chosen in Settings: what is offered, what is accepted, and what the CLI is really started with."""
import json
from types import SimpleNamespace

import pytest

from app import claude, db

RAW = [
    {"value": "default", "resolvedModel": "claude-big-2", "displayName": "Default", "supportsEffort": True, "supportedEffortLevels": ["low", "max"]},
    {"value": "big", "resolvedModel": "claude-big-2", "displayName": "Big 2", "description": "Hard things", "supportsEffort": True,
     "supportedEffortLevels": ["low", "medium", "high", "xhigh", "max"]},
    {"value": "claude-big-1", "resolvedModel": "claude-big-1", "displayName": "Big 1", "overflow": True, "supportsEffort": True,
     "supportedEffortLevels": ["low", "medium", "high", "max"]},
    {"value": "claude-small-1", "resolvedModel": "claude-small-1", "displayName": "Small 1", "overflow": True},
]


@pytest.fixture
def listed(monkeypatch):
    monkeypatch.setitem(claude._models, "list", claude.parse_models(RAW))
    monkeypatch.setitem(claude._models, "at", claude.time.time())


def test_one_entry_per_real_model():
    got = claude.parse_models(RAW)
    assert [m["id"] for m in got] == ["claude-big-2", "claude-big-1", "claude-small-1"]
    assert got[0]["efforts"] == ["low", "medium", "high", "xhigh", "max"] and not got[0]["older"]
    assert got[2]["efforts"] == [] and got[2]["older"]


@pytest.mark.parametrize("model,effort,runs", [
    ("claude-big-2", "xhigh", "xhigh"), ("claude-big-1", "xhigh", "high"), ("claude-big-1", "max", "max"),
    ("claude-small-1", "max", None), ("claude-unlisted", "max", "max")])
def test_effort_fits_the_model(listed, model, effort, runs):
    assert claude.fit_effort(model, effort) == runs


@pytest.mark.parametrize("model,effort,flag", [("claude-big-2", "max", "max"), ("claude-big-2", "low", "low"), ("claude-small-1", "high", None)])
def test_cli_is_started_with_the_choice(listed, monkeypatch, model, effort, flag):
    seen = {}
    monkeypatch.setattr(claude.computer, "which", lambda n: "/bin/claude")
    monkeypatch.setattr(claude.subprocess, "run", lambda argv, **k: seen.update(argv=argv) or SimpleNamespace(
        stdout=json.dumps({"structured_output": {"a": 1}}), stderr=""))
    old = db.get_setting("claude_model"), db.get_setting("claude_effort")
    db.set_setting("claude_model", model); db.set_setting("claude_effort", effort)
    try:
        claude.run("x")
    finally:
        db.set_setting("claude_model", old[0]); db.set_setting("claude_effort", old[1])
    a = seen["argv"]
    assert a[a.index("--model") + 1] == model
    assert (a[a.index("--effort") + 1] if "--effort" in a else None) == flag


@pytest.mark.parametrize("key,bad", [("claude_model", ""), ("claude_model", "--tools"), ("claude_model", None),
                                     ("claude_effort", "extreme"), ("claude_daily_cap", -1), ("claude_daily_cap", "9")])
def test_bad_values_are_refused(key, bad):
    with pytest.raises(ValueError):
        claude.check_setting(key, bad)
    for ok in (("claude_effort", "max"), ("claude_model", "claude-opus-5-5"), ("claude_daily_cap", 0)):
        claude.check_setting(*ok)
