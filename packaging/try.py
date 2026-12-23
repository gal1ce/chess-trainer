"""Asks a running app what a new player would need from it. try.py <file "running"> [analyse]"""
import json
import sys
import time
import urllib.request
from pathlib import Path

told = Path(sys.argv[1])
for _ in range(120):
    if told.exists() and len(t := told.read_text().split()) == 2:
        break
    time.sleep(0.5)
else:
    sys.exit("it does not say where it runs")
at = f"http://127.0.0.1:{t[1]}"


def ask(path, body=None, kind="application/json", method=None):
    r = urllib.request.Request(at + path, data=body if body is None or isinstance(body, bytes) else json.dumps(body).encode(), headers={"Content-Type": kind}, method=method)
    with urllib.request.urlopen(r, timeout=60) as a:
        return a.headers.get_content_type(), a.read()


for _ in range(120):
    try:
        setup = json.loads(ask("/api/setup")[1])
        break
    except OSError:
        time.sleep(0.5)
else:
    sys.exit("no answer")
print(at, setup)
assert setup["engine"], "no Stockfish"
page = ask("/")[1].decode()
js = page.split('src="/assets/')[1].split('"')[0]
assert ask("/assets/" + js)[0] == "text/javascript", "the page would stay empty"
assert len(json.loads(ask("/api/courses")[1])) >= 7
if "analyse" in sys.argv:
    # a move the course does not know: Stockfish has to judge it
    r = json.loads(ask("/api/courses/london/judge", {"moves": ["d2d4", "d7d5"], "uci": "g2g4"})[1])
    print(r)
    assert not r["ok"] and r["loss"] > 5
print("ok, process", t[0])
