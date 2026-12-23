"""Starts Lossless on Windows and opens it in the browser; when it is running already, only the browser opens."""
import os
import sys
from pathlib import Path

here = Path(__file__).resolve().parent
data = Path(os.environ.get("CT_DATA") or Path(os.environ.get("LOCALAPPDATA") or Path.home() / "AppData" / "Local") / "Lossless" / "data")
data.mkdir(parents=True, exist_ok=True)
os.environ["CT_DATA"] = str(data)
if sys.stderr is None or os.environ.get("CT_LOG") == "1":           # without a console there is nowhere to write to
    sys.stdout = sys.stderr = open(data / "log.txt", "w", encoding="utf-8", errors="replace", buffering=1)
os.chdir(here / "app" / "backend")
sys.path.insert(0, str(here / "app" / "backend"))

from app.launch import main  # noqa: E402

main()
