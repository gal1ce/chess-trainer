"""The server for a copy that runs from the source; run.sh starts it.
  python -m app.serve [--port 8765]             run it
  python -m app.serve --running [--open]        exit 0 when it is running already. With --open it also opens in the browser, and is
                                                started again first when the code has changed since"""
import argparse
import json
import os
import sys
import time
import urllib.request

from . import db, launch


def ask(port: int, path: str, post: bool = False):
    req = urllib.request.Request(f"http://127.0.0.1:{port}{path}", data=b"{}" if post else None, headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            return json.loads(r.read())
    except (OSError, ValueError):
        return None


def running(port: int, show: bool) -> bool:
    if "engine" not in (ask(port, "/api/setup") or {}):
        return False
    u = ask(port, "/api/update") or {}
    if show and u.get("changed") and u.get("can_restart") and ask(port, "/api/update/restart", post=True):
        print("The code has changed: starting again…")
        for _ in range(240):                    # it builds the pages first
            time.sleep(0.5)
            n = ask(port, "/api/update")
            if n and n.get("job", {}).get("phase") == "failed":
                print(*n["job"].get("log", [])[-15:], n["job"].get("error"), sep="\n", file=sys.stderr)
                break
            if n and n.get("started") != u.get("started"):
                break
    print(f"Lossless is running: http://127.0.0.1:{port}")
    if show:
        launch.show(port)
    return True


def serve(port: int) -> None:
    import uvicorn

    from . import updates
    server, again = uvicorn.Server(uvicorn.Config("app.main:app", host="127.0.0.1", port=port, log_level="warning")), []

    def restart():
        again.append(True)
        server.should_exit = True
    updates.restart = restart
    server.run()
    if again:                                   # the same process and terminal; run.sh builds what has changed
        sys.stdout.flush()
        os.execv(str(db.ROOT / "run.sh"), ["run.sh"])
    if not server.started:
        sys.exit(3)


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("--port", type=int, default=8765)
    a.add_argument("--running", action="store_true")
    a.add_argument("--open", action="store_true")
    a = a.parse_args()
    if a.running:
        sys.exit(0 if running(a.port, a.open) else 1)
    serve(a.port)
