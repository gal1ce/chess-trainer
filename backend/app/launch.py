"""One click: start the app and open it in the browser. When it is already running, only the browser opens."""
import fcntl
import os
import socket
import subprocess
import sys
import threading
import time
import urllib.request
import webbrowser

from . import db

FIRST_PORT = 8765


def _free_port() -> int:
    told = os.environ.pop("CT_PORT", "")                # after an update: where the open page is waiting
    for port in ([int(told)] if told.isdecimal() else []) + list(range(FIRST_PORT, FIRST_PORT + 50)):
        with socket.socket() as s:
            s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)      # as uvicorn does: a port just left is free
            try:
                s.bind(("127.0.0.1", port))
                return port
            except OSError:
                continue
    raise SystemExit("No free port for Chess Trainer.")


def show(port: int) -> None:
    if os.environ.get("NO_BROWSER") == "1":
        return
    url = f"http://127.0.0.1:{port}"
    try:
        subprocess.Popen(["xdg-open", url], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    except OSError:
        webbrowser.open(url)


def _open(port: int) -> None:
    url = f"http://127.0.0.1:{port}"
    for _ in range(300):
        try:
            urllib.request.urlopen(url + "/api/setup", timeout=5).close()
            break
        except OSError:
            time.sleep(0.2)
    else:
        print("Chess Trainer did not start.", file=sys.stderr)
        return
    show(port)


def main() -> None:
    db.DATA.mkdir(parents=True, exist_ok=True)
    lock = open(db.DATA / "running", "a+")              # held as long as the app runs; says where to find it
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        for _ in range(50):
            lock.seek(0)
            if len(told := lock.read().split()) == 2:
                return _open(int(told[1]))
            time.sleep(0.1)
        raise SystemExit("Chess Trainer is running but does not say where.")
    port = _free_port()
    lock.truncate(0)
    lock.write(f"{os.getpid()} {port}\n")
    lock.flush()
    os.environ.setdefault("CT_IDLE_MINUTES", "20")
    threading.Thread(target=_open, args=(port,), daemon=True).start()
    import uvicorn

    from . import updates
    updates.port = port
    try:
        uvicorn.run("app.main:app", host="127.0.0.1", port=port, log_level="warning")
    finally:
        lock.truncate(0)


if __name__ == "__main__":
    main()
