# Lossless

Learn from every loss. Lossless fetches your chess.com games, finds your mistakes with Stockfish and turns them into exercises.
It also has opening courses, puzzles, bots and a squares drill. Free, no account, everything runs on your own computer.

## Install

**Windows** (10 or newer): download [Lossless-Setup.exe](https://github.com/gal1ce/lossless/releases/latest/download/Lossless-Setup.exe) and open it. Windows does not know the file yet, so it may
say "Windows protected your PC": *More info*, *Run anyway*. Or paste this in PowerShell, which does not ask:

```powershell
irm https://raw.githubusercontent.com/gal1ce/lossless/main/install.ps1 | iex
```

**macOS** (13 or newer) **and Linux** (Ubuntu 22.04, Debian 12, Fedora, Arch or similar; glibc 2.35): paste this in a terminal:

```sh
curl -fsSL https://raw.githubusercontent.com/gal1ce/lossless/main/install.sh | sh
```

It opens in your browser by itself. Later, open **Lossless** from the start menu or your applications. The first start asks for your name, your chess.com username and how it should look.

## What it does with your games

- **Practice** is made from your own games only: the mistakes you made, the chances you missed, the threats you did not see.
- **Courses** teach an opening move by move. The lines are the same for everyone; how often you met them, and what your opponents answer, comes from your games.
- Games from Lichess or anywhere else can be pasted as PGN.

## AI is optional

Stockfish finds the mistakes and the app explains them in short sentences. If you have a Claude (Pro or Max) or Google AI plan, it can write
longer explanations on that plan. The app shows the steps under *Settings, Explanations*. It uses the command line programs (`claude` or `agy`);
the Claude or Antigravity desktop app alone is not enough.

## Update and remove

- **Update:** the app tells you when there is a new version; press *Update now*. Your games and settings stay.
- **Remove:** Windows: *Settings, Apps, Lossless*. macOS and Linux: `~/.local/share/lossless/program/install.sh --remove`

## Run it from the source

Needs [uv](https://docs.astral.sh/uv/) and Node.js, on Linux or macOS.

```sh
git clone https://github.com/gal1ce/lossless
cd lossless
./run.sh --open
```

Python (FastAPI, SQLite) is in `backend/`, the pages (Svelte) are in `frontend/`. `packaging/build.sh` makes the packages for all systems and `.github/workflows/packages.yml` tries them.

Tests: `cd backend && uv run pytest`, and `cd frontend && npm run check`.

## License

The code is under the [GNU General Public License, version 3 or later](LICENSE).

Pieces, photos and sounds have their own licenses, and some piece sets are for non-commercial use only: see the lists for
[pieces](frontend/public/pieces/LICENSES.md), [photos](frontend/public/players/LICENSES.md) and [sounds](frontend/public/sounds/LICENSES.md).
Stockfish, python-chess and chessground are GPLv3; the puzzles are from the Lichess database (CC0).
