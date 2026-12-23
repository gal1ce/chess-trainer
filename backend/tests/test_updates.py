"""Updates: what is newer, what is said about it, and a whole update from a local "release" into a scratch home."""
import hashlib
import io
import json
import subprocess
import tarfile
import threading
import time
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

import pytest

from app import db, system, updates


@pytest.fixture(autouse=True)
def fresh(monkeypatch, tmp_path):
    monkeypatch.setattr(updates, "_job", {"phase": "idle"})
    monkeypatch.setattr(updates, "_later", set())
    monkeypatch.setattr(db, "DATA", tmp_path / "data")
    db.DATA.mkdir()
    monkeypatch.setenv("CT_UPDATE_CURRENT", "0.1.8")


def raw(v="0.1.10", digest="sha256:00", name=None):
    name = name or system.package()
    return {"tag_name": "v" + v, "body": "- Better\n<!-- install -->\ncurl …", "html_url": "https://x/page",
            "assets": [{"name": name, "size": 5, "digest": digest, "browser_download_url": "http://127.0.0.1:9/x"}]}


def test_versions():
    assert updates.newer("v0.1.10", "0.1.9") and updates.newer("0.2", "0.1.9")
    assert not updates.newer("0.1.9", "0.1.9") and not updates.newer("0.1.8", "0.1.9")
    assert not updates.newer("nightly", "0.1.9") and not updates.newer("", "0.1.9") and not updates.newer("0.2", "")


def test_check_remembers_and_can_be_put_off():
    asked = []
    fetch = lambda: asked.append(1) or raw()  # noqa: E731
    i = updates.check(fetch=fetch)
    assert i["available"] and i["show"] and i["latest"] == {"version": "0.1.10", "notes": "- Better", "page": "https://x/page"}
    assert updates.check(fetch=fetch)["show"] and len(asked) == 1          # not asked again
    updates.later("0.1.10")
    i = updates.check(fetch=fetch)
    assert i["available"] and not i["show"]
    updates._later.clear()
    updates.skip("0.1.10")
    assert not updates.check(fetch=fetch)["show"]
    assert updates.check(force=True, fetch=lambda: raw("0.1.11"))["show"]  # the next one is news again


def test_offline_is_quiet_and_not_asked_all_the_time():
    asked = []

    def fetch():
        asked.append(1)
        raise OSError("no network")
    i = updates.check(fetch=fetch)
    assert not i["available"] and i["error"]
    assert updates.check(fetch=fetch)["error"] is None and len(asked) == 1
    updates.check(force=True, fetch=fetch)
    assert len(asked) == 2


def test_no_package_for_this_computer_and_switched_off():
    i = updates.check(fetch=lambda: raw(name="lossless-linux-z80.tar.gz"))
    assert i["available"] and i["reason"]
    with pytest.raises(ValueError):
        updates.apply()
    db.set_setting("update_check", False)
    try:
        assert not updates.check(fetch=lambda: 1 / 0)["available"]
    finally:
        db.set_setting("update_check", True)


def test_source_says_when_it_has_changed(monkeypatch):
    monkeypatch.delenv("CT_UPDATE_CURRENT")
    monkeypatch.setattr(updates, "STARTED", 0)
    assert updates.check()["changed"] and not updates.check()["can_restart"]
    monkeypatch.setattr(updates, "STARTED", time.time() + 1e6)
    assert not updates.check()["changed"]
    with pytest.raises(ValueError):
        updates.start_again()


@pytest.mark.skipif(system.WINDOWS, reason="run.sh is for Linux and macOS")
@pytest.mark.parametrize("case", ["good", "pages do not build", "code does not start"])
def test_starting_again_keeps_the_old_one_until_the_new_one_works(case, monkeypatch, tmp_path):
    monkeypatch.delenv("CT_UPDATE_CURRENT")
    called = []
    for f in ("backend/app/main.py", "backend/app/serve.py", "backend/app/__init__.py", "frontend/index.html", "bin/npm"):
        (tmp_path / f).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / f).write_text("")
    (tmp_path / "frontend/node_modules").mkdir()
    (tmp_path / "bin/npm").write_text("#!/bin/sh\nprintf '\\033[32mbuilt in 3 s\\033[0m\\n'\nexit " + ("1" if case == "pages do not build" else "0"))
    (tmp_path / "bin/npm").chmod(0o755)
    if case == "code does not start":
        (tmp_path / "backend/app/main.py").write_text("raise SystemExit('half written')")
    monkeypatch.setenv("PATH", f"{tmp_path / 'bin'}:/usr/bin:/bin")
    monkeypatch.setattr(db, "ROOT", tmp_path)
    monkeypatch.setattr(updates, "restart", lambda: called.append(1))
    assert updates.start_again()["steps"][0]["name"] == "Building the pages"
    for _ in range(100):
        if called or updates._job["phase"] == "failed":
            break
        time.sleep(0.05)
    job = updates.check()["job"]
    assert "built in 3 s" in job["log"], "live, and without colour codes"
    states = [x["state"] for x in job["steps"]]
    if case == "good":
        assert called and job["phase"] == "restarting" and states == ["done", "done", "working"]
    else:
        assert not called and "as it was" in job["error"]
        assert states == (["failed", "waiting", "waiting"] if case == "pages do not build" else ["done", "failed", "waiting"])


@pytest.mark.skipif(system.WINDOWS, reason="there install.ps1 does it: .github/workflows/packages.yml")
@pytest.mark.parametrize("case", ["good", "wrong file", "does not run"])
def test_a_whole_update(case, monkeypatch, tmp_path):
    base = tmp_path / "share" / "lossless"
    (base / "program" / "app").mkdir(parents=True)
    (base / "data").mkdir()
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "share"))
    monkeypatch.setattr(db, "ROOT", base / "program" / "app")
    monkeypatch.setattr(db, "DATA", base / "data")
    monkeypatch.setattr(updates, "port", 8799)
    files = {"install.sh": 'echo "$CT_MOVE $NO_BROWSER $CT_PORT ${CT_DATA:-none}" >"$XDG_DATA_HOME/ran"\n',
             "python/bin/python3": "#!/bin/sh\nexit " + ("1" if case == "does not run" else "0"), "app/backend/x": ""}
    feed = tmp_path / "feed"
    feed.mkdir()
    f = feed / "p.tar.gz"
    with tarfile.open(f, "w:gz") as t:
        for name, text in files.items():
            m = tarfile.TarInfo("lossless/" + name)
            m.size, m.mode = len(text), 0o755
            t.addfile(m, io.BytesIO(text.encode()))

    class Quiet(SimpleHTTPRequestHandler):
        def log_message(self, *a):
            pass
    srv = ThreadingHTTPServer(("127.0.0.1", 0), partial(Quiet, directory=str(feed)))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    r = raw(digest="sha256:" + ("0" * 64 if case == "wrong file" else hashlib.sha256(f.read_bytes()).hexdigest()))
    r["assets"][0] |= {"size": f.stat().st_size, "browser_download_url": f"http://127.0.0.1:{srv.server_port}/p.tar.gz"}
    (feed / "latest.json").write_text(json.dumps(r))
    monkeypatch.setenv("CT_UPDATE_FEED", f"http://127.0.0.1:{srv.server_port}/latest.json")
    try:
        assert updates.check()["reason"] is None
        assert updates.apply()["steps"][0]["state"] == "working"
        for _ in range(100):
            if updates._job["phase"] == "failed":
                break
            time.sleep(0.05)
    finally:
        srv.shutdown()
    # the pretended install.sh comes back without having stopped us, which counts as a failure too
    ran = tmp_path / "share" / "ran"
    assert updates._job["phase"] == "failed" and not (base / "update").exists()
    if case == "good":
        assert ran.read_text() == "1 1 8799 none\n" and "update.log" in updates._job["error"]
    else:
        assert not ran.exists() and ("not the file" if case == "wrong file" else "Nothing was changed") in updates._job["error"]


@pytest.mark.skipif(system.WINDOWS, reason="shell scripts")
def test_scripts_are_well_formed():
    for f in ("install.sh", "packaging/install.sh", "packaging/lossless"):
        subprocess.run(["sh", "-n", str(db.ROOT / f)], check=True)
