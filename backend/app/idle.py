"""Started from the desktop there is no window to close and no terminal to stop, so the app ends by itself some time after its
last tab was closed: an open page asks for the status every few seconds (at least once a minute in the background).
CT_IDLE_MINUTES switches this on (launch.py sets it). Work that was not finished goes on at the next start."""
import logging
import os
import signal
import threading
import time

log = logging.getLogger("idle")
_seen = time.monotonic()


def touch() -> None:
    global _seen
    _seen = time.monotonic()


def start() -> None:
    minutes = float(os.environ.get("CT_IDLE_MINUTES") or 0)
    if minutes <= 0:
        return
    touch()

    def watch():
        while time.monotonic() - _seen < minutes * 60:
            time.sleep(min(15, minutes * 20))
        log.info("no page open for %g minutes, stopping", minutes)
        if os.name == "nt":
            signal.raise_signal(signal.SIGTERM)             # os.kill would cut it off there, without closing anything
        else:
            os.kill(os.getpid(), signal.SIGTERM)
    threading.Thread(target=watch, daemon=True, name="idle").start()
