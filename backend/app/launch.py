"""One click: start the app and open it in the browser. When it is already running, only the browser opens."""
import os
import socket
import sys
import threading
import time
import urllib.request

from . import db, system

FIRST_PORT = 8765


def _free_port() -> int:
    told = os.environ.pop("CT_PORT", "")                # after an update: where the open page is waiting
    for port in ([int(told)] if told.isdecimal() else []) + list(range(FIRST_PORT, FIRST_PORT + 50)):
        with socket.socket() as s:
            if not system.WINDOWS:                      # there it would call a port free that another program uses
                s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)      # as uvicorn does: a port just left is free
            try:
                s.bind(("127.0.0.1", port))
                return port
            except OSError:
                continue
    raise SystemExit("No free port for Lossless.")


def show(port: int) -> None:
    if os.environ.get("NO_BROWSER") == "1":
        return
    system.show(f"http://127.0.0.1:{port}")


def _open(port: int) -> None:
    url = f"http://127.0.0.1:{port}"
    for _ in range(300):
        try:
            urllib.request.urlopen(url + "/api/setup", timeout=5).close()
            break
        except OSError:
            time.sleep(0.2)
    else:
        print("Lossless did not start.", file=sys.stderr)
        return
    show(port)


def main() -> None:
    db.DATA.mkdir(parents=True, exist_ok=True)
    lock = open(db.DATA / "running", "a+")              # held as long as the app runs; says where to find it
    if not system.lock(lock):
        for _ in range(50):
            lock.seek(0)
            if len(told := lock.read().split()) == 2:
                return _open(int(told[1]))
            time.sleep(0.1)
        raise SystemExit("Lossless is running but does not say where.")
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
