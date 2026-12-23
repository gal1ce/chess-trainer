"""What differs between Linux, macOS and Windows: where things are, what the packages are called, how programs are started."""
import mimetypes
import os
import platform
import shutil
import subprocess
import sys
from pathlib import Path

WINDOWS, MAC = os.name == "nt", sys.platform == "darwin"
NAME = "windows" if WINDOWS else "macos" if MAC else "linux"
# a program without a window of its own would get a black one when the app was started from the desktop
HIDDEN: dict = {"creationflags": 0x08000000} if WINDOWS else {}
TEXT: dict = {"text": True, "encoding": "utf-8", "errors": "replace"}      # Windows would read what a program prints as cp1252

# Windows asks its registry what a .js file is, and other programs change the answer: the page would stay empty
for ext, kind in ((".js", "text/javascript"), (".css", "text/css"), (".svg", "image/svg+xml"), (".webp", "image/webp"),
                  (".woff2", "font/woff2"), (".wasm", "application/wasm"), (".glb", "model/gltf-binary")):
    mimetypes.add_type(kind, ext)


def machine(name: str = "") -> str:
    m = (name or platform.machine()).lower()
    if WINDOWS:
        return "x86_64"                         # Windows on ARM runs it too
    return {"amd64": "x86_64", "arm64": "arm64" if MAC else "aarch64"}.get(m, m)


def package(name: str = "") -> str:
    return f"lossless-{NAME}-{machine(name)}.tar.gz"


def base() -> Path:
    """The folder the installers use: the program and, beside it, the data."""
    if WINDOWS:
        return Path(os.environ.get("LOCALAPPDATA") or Path.home() / "AppData" / "Local") / "Lossless"
    return Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local" / "share") / "lossless"


def python(program: Path) -> Path:
    return program / ("python/python.exe" if WINDOWS else "python/bin/python3")


def _places() -> list[Path]:
    """Where installers put the programs of Claude and Google. An app started from the desktop does not get the terminal's PATH,
    and one that is installed while the app runs is not on it yet."""
    h = Path.home()
    p = [h / ".local/bin", h / ".claude/local", h / ".gemini/bin", h / ".npm-global/bin", h / ".bun/bin"]
    if WINDOWS:
        local, roaming = (Path(os.environ.get(k) or h / "AppData" / d) for k, d in (("LOCALAPPDATA", "Local"), ("APPDATA", "Roaming")))
        return [*p, local / "agy/bin", local / "Microsoft/WinGet/Links", roaming / "npm"]
    return [*p, Path("/opt/homebrew/bin"), Path("/usr/local/bin")]


def which(name: str) -> str | None:
    found = shutil.which(name)
    if WINDOWS:
        # the .cmd that npm writes goes through cmd.exe, which breaks our arguments; the program itself lies behind it
        for f in ([Path(found)] if found else []) + [d / f"{name}.exe" for d in _places()]:
            if f.suffix.lower() in (".cmd", ".bat", ".ps1", ""):
                f = f.parent / "node_modules/@anthropic-ai/claude-code/bin/claude.exe"
            # the Claude desktop app has an alias of the same name in WindowsApps; it opens the app
            if f.is_file() and "windowsapps" not in str(f).lower():
                return str(f)
        return None
    return found or next((str(d / name) for d in _places() if os.access(d / name, os.X_OK) and (d / name).is_file()), None)


def show(url: str) -> None:
    """Opens the browser."""
    if not WINDOWS:
        try:
            subprocess.Popen(["open" if MAC else "xdg-open", url], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
            return
        except OSError:
            pass
    import webbrowser
    webbrowser.open(url)


def lock(f) -> bool:
    """Holds the open file for as long as the program runs; False when another one holds it. It can still be read."""
    try:
        if WINDOWS:
            import msvcrt
            f.seek(1 << 30)                     # Windows locks bytes for reading too, so one far behind the text
            try:
                msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
            finally:
                f.seek(0)
        else:
            import fcntl
            fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        return False
    return True
