# Chess Trainer

Learn from your own chess games: it fetches your chess.com games, finds your mistakes with Stockfish and turns them into
exercises. It also has puzzles, bots and a squares drill. Everything runs on your own computer.

## Install (64-bit Linux, Ubuntu 22.04 or newer, or similar)

```sh
curl -fsSL https://raw.githubusercontent.com/gal1ce/chess-trainer/main/install.sh | sh
```

It opens by itself. Later, open **Chess Trainer** from your application menu, or type `chess-trainer` in a terminal. The first start asks for your name, your chess.com username and how it should look.

## Clearer explanations with Gemini or Claude (optional)

Without this the app explains your mistakes in short sentences of its own. With a Google AI plan, Gemini can write them:

```sh
curl -fsSL https://antigravity.google/cli/install.sh | bash
agy
```

Sign in with Google when `agy` asks, close it, and start Chess Trainer again. Claude works the same way with Claude Code. You choose in Settings, Explanations.

## Update and remove

- **Update:** the app tells you when there is a new version; press *Update now*. Your games and settings stay. (0.1.7 and older: run the install line once more.)
- **Remove:** `~/.local/share/chess-trainer/program/install.sh --remove`

## Run it from the source

Needs [uv](https://docs.astral.sh/uv/) and Node.js.

```sh
git clone https://github.com/gal1ce/chess-trainer
cd chess-trainer
./run.sh
```

The first start fetches the dependencies and Stockfish. Then open http://127.0.0.1:8765, or start it with `./run.sh --open`. `./install.sh --source` puts this copy into the application menu. Python (FastAPI, SQLite) is in `backend/`, the pages (Svelte) are in `frontend/`. `packaging/build.sh` makes the Linux package.

Tests: `cd backend && uv run pytest`, and `cd frontend && npm run check`.

Stockfish and python-chess are GPLv3; the puzzles are from the Lichess database (CC0). More in the package's `README.txt`.
