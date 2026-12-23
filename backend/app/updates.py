"""A newer version, for the installed package; and new code, for a copy that runs from the source.

Installed (packaging/install.sh put it under ~/.local/share/lossless/program): when the app is opened, the page asks here
whether GitHub has a newer release, at most every CHECK_EVERY. Only latest.json is fetched (packaging/release.sh puts it on every
release; GitHub's API allows 60 requests an hour per network, so it is only the way out), nothing about the player goes along.
"Update now" downloads the package, checks its size and SHA-256, unpacks it, tries whether it runs, and hands over to the new
package's own install.sh: that stops this server, swaps the program and starts the new one on the same port. The open page waits
for it and loads itself again. The data folder is never touched.

What comes after a line <!-- install --> in the notes of a release is for GitHub's page only.

From the source there is no version and nothing is fetched: the page only learns whether the code has changed since the start,
and a restart (serve.py) builds and runs what is there now.

To try it: CT_UPDATE_CURRENT=<version> pretends to be that version, CT_UPDATE_FEED=<url> asks there instead of GitHub."""
import hashlib
import json
import logging
import os
import shutil
import subprocess
import threading
import time
import urllib.error
import urllib.request
from collections.abc import Callable
from pathlib import Path

from . import db, system

REPO = "gal1ce/lossless"
FEED_URL = f"https://github.com/{REPO}/releases/latest/download/latest.json"
API_URL = f"https://api.github.com/repos/{REPO}/releases/latest"
PAGE_URL = f"https://github.com/{REPO}/releases/latest"
CHECK_EVERY = 6 * 3600
RETRY_AFTER_FAIL = 30 * 60
TIMEOUT = 30
AGENT = "lossless-update-check"

log = logging.getLogger("updates")
STARTED = time.time()
port: int | None = None                         # launch.py: where this server listens
restart: Callable[[], None] | None = None       # serve.py: ends this server and starts what the source says now
_lock = threading.Lock()
_later: set[str] = set()                        # "Not now", until the app is started again
_job: dict = {"phase": "idle"}


# ------------------------------------------------------------------ versions
def current() -> str:
    """Written into the package by packaging/build.sh; empty from the source."""
    if v := os.environ.get("CT_UPDATE_CURRENT"):
        return v
    try:
        return (db.ROOT / "version.txt").read_text(encoding="utf-8").strip()
    except OSError:
        return ""


def parse(v: str) -> tuple[int, ...] | None:
    parts = (v or "").strip().lstrip("v").split(".")
    return tuple(int(p) for p in parts) if all(p.isdecimal() for p in parts) else None


def newer(latest: str, have: str) -> bool:
    a, b = parse(latest), parse(have)
    return bool(a and b and a > b)


def asset_for(assets: list[dict], machine: str | None = None) -> dict | None:
    name = system.package(machine or "")
    return next((a for a in assets if a["name"] == name), None)


def changed() -> bool:
    """From the source: something the app is made of is newer than this server."""
    newest = 0.0
    for part in (db.ROOT / "backend" / "app", db.ROOT / "frontend" / "src", db.ROOT / "frontend" / "public"):
        for folder, names, files in os.walk(part):
            names[:] = [n for n in names if n != "__pycache__"]
            for f in files:
                try:
                    newest = max(newest, os.stat(os.path.join(folder, f)).st_mtime)
                except OSError:             # an editor's file that is gone again
                    pass
    return newest > STARTED


# ------------------------------------------------------------------ where the program is
def base() -> Path:
    """The folder packaging/install.sh (Windows: packaging/windows/install.ps1) installs into."""
    return system.base()


def block() -> str:
    """Why this copy cannot replace itself; empty when it can."""
    program = base() / "program"
    if db.ROOT.resolve() != (program / "app").resolve() or db.DATA.resolve() != (base() / "data").resolve():
        return "This copy was not put here by install.sh, so it cannot replace itself."
    if not os.access(base(), os.W_OK) or not os.access(program, os.W_OK):
        return f"{base()} cannot be written to."
    return ""


# ------------------------------------------------------------------ what is remembered between starts
def _state() -> dict:
    try:
        s = json.loads((db.DATA / "update.json").read_text(encoding="utf-8"))
        return s if isinstance(s, dict) else {}
    except (OSError, ValueError):
        return {}


def _remember(**kw) -> dict:
    with _lock:
        s = _state() | kw
        new = db.DATA / "update.json.new"
        new.write_text(json.dumps(s), encoding="utf-8")
        new.replace(db.DATA / "update.json")
    return s


def skip(version: str) -> None:
    _remember(skipped=version)


def later(version: str) -> None:
    _later.add(version)


# ------------------------------------------------------------------ checking
def _get(url: str) -> dict:
    req = urllib.request.Request(url, headers={"User-Agent": AGENT, "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
        return json.loads(r.read())


def _fetch() -> dict:
    if url := os.environ.get("CT_UPDATE_FEED"):
        return _get(url)
    try:
        return _get(FEED_URL)
    except urllib.error.HTTPError as e:
        if e.code != 404:
            raise
    return _get(API_URL)                        # a release without the file


def _release(raw: dict) -> dict:
    """The same shape in latest.json and in GitHub's API."""
    return {"version": str(raw["tag_name"]).lstrip("v"), "notes": str(raw.get("body") or "").split("<!-- install -->")[0].strip()[:6000], "page": raw.get("html_url") or PAGE_URL,
            "assets": [{"name": str(a["name"]), "size": int(a["size"]), "url": str(a["browser_download_url"]), "digest": str(a.get("digest") or "")}
                       for a in raw.get("assets") or []]}


def check(force: bool = False, fetch: Callable[[], dict] | None = None) -> dict:
    """What the page needs to know. Quiet when offline: the last answer still counts."""
    have = current()
    out = {"current": have, "job": dict(_job), "available": False, "show": False, "latest": None, "error": None, "checked": None}
    if not have:
        return out | {"changed": changed(), "can_restart": restart is not None}
    if _job["phase"] not in ("idle", "failed"):
        return out                              # the page only follows the update now
    on = bool(db.get_setting("update_check"))
    if not (force or on):
        return out
    s, now = _state(), time.time()
    if force or now - s.get("checked", 0) > CHECK_EVERY and now > s.get("retry", 0):
        try:
            s = _remember(release=_release((fetch or _fetch)()), checked=now, retry=0)
        except Exception as e:                  # offline, GitHub is down, or an answer that makes no sense: the app goes on
            log.info("no answer about a new version: %r", e)
            limited = isinstance(e, urllib.error.HTTPError) and e.code in (403, 429)
            out["error"] = "GitHub takes no more questions from this network for now. Try again in an hour." if limited else "GitHub could not be reached."
            s = _remember(retry=now + RETRY_AFTER_FAIL)
    out["checked"] = s.get("checked")
    rel = s.get("release")
    if not rel or not newer(rel["version"], have):
        return out
    asset = asset_for(rel["assets"])
    why = block() if asset else "That version has no package for this computer."
    return out | {"available": True, "latest": {k: rel[k] for k in ("version", "notes", "page")}, "size": asset["size"] if asset else None,
                  "reason": why or None, "show": on and rel["version"] != s.get("skipped") and rel["version"] not in _later}


# ------------------------------------------------------------------ updating
def _download(asset: dict, to: Path) -> None:
    if not asset["digest"].startswith("sha256:"):
        raise RuntimeError("The release does not say what the file must be, so it was not downloaded.")
    h, done = hashlib.sha256(), 0
    req = urllib.request.Request(asset["url"], headers={"User-Agent": AGENT})
    with urllib.request.urlopen(req, timeout=TIMEOUT) as r, open(to, "wb") as f:
        while chunk := r.read(1 << 18):
            f.write(chunk)
            h.update(chunk)
            done += len(chunk)
            _job["done"] = done
    if done != asset["size"]:
        raise RuntimeError("The download was cut off.")
    if h.hexdigest() != asset["digest"][7:].lower():
        raise RuntimeError("The download is not the file the release names, so it was not installed.")


def _call(args: list, why: str, **kw) -> None:
    r = subprocess.run(args, capture_output=True, timeout=300, **system.TEXT, **system.HIDDEN, **kw)
    if r.returncode:
        log.error("%s: %s", why, r.stderr[-2000:])
        raise RuntimeError(why)


def _run(asset: dict) -> None:
    work = base() / "update"
    try:
        shutil.rmtree(work, ignore_errors=True)
        work.mkdir(parents=True)
        if shutil.disk_usage(work).free < asset["size"] * 4:
            raise RuntimeError(f"There is not enough free space: it needs about {asset['size'] * 4 // 10**6} MB.")
        file = work / "package.tar.gz"
        _download(asset, file)
        _job["phase"] = "installing"
        _call(["tar", "-xzf", str(file), "-C", str(work)], "The package could not be unpacked.")
        file.unlink()
        new = work / "lossless"
        env = {k: v for k, v in os.environ.items() if not k.startswith(("CT_", "PYTHON"))}
        _call([str(system.python(new)), "-s", "-c", "import app.launch, app.main"], "The new version does not run on this computer. Nothing was changed.",
              cwd=new / "app/backend", env=env | {"CT_DATA": str(work / "try")})
        _job["phase"] = "restarting"
        with open(db.DATA / "update.log", "w") as out:
            install = ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(new / "install.ps1"), "-Move"] if system.WINDOWS else ["sh", str(new / "install.sh")]
            p = subprocess.Popen(install, cwd=base(), stdin=subprocess.DEVNULL, stdout=out, stderr=out, start_new_session=True, **system.HIDDEN,
                                 env=env | {"CT_MOVE": "1", "NO_BROWSER": "1", "CT_PORT": str(port or "")})
        p.wait()                                # it stops this server; whoever comes back from here was not replaced
        raise RuntimeError("The new version could not be put in place. What went wrong is in update.log, beside your games.")
    except Exception as e:
        log.exception("update failed")
        shutil.rmtree(work, ignore_errors=True)
        _job.update(phase="failed", error=str(e))


def apply() -> dict:
    info = check()
    with _lock:
        if _job["phase"] not in ("idle", "failed"):
            return dict(_job)
        if not info["available"]:
            raise ValueError("There is no newer version.")
        if info["reason"]:
            raise ValueError(info["reason"])
        asset = asset_for(_state()["release"]["assets"])
        _job.clear()
        _job.update(phase="downloading", done=0, total=asset["size"])
        threading.Thread(target=_run, args=(asset,), daemon=True, name="update").start()
        return dict(_job)


def start_again() -> dict:
    if not restart:
        raise ValueError("This server cannot start itself again. Stop it and run ./run.sh.")
    threading.Timer(0.3, restart).start()       # after the answer is out
    return {"ok": True}


def cleanup() -> None:
    """At the start: what an update or install.sh left behind."""
    if current() and not block():
        shutil.rmtree(base() / "update", ignore_errors=True)
