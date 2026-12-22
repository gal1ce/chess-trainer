# Chess Trainer

Learn from your own chess games: it fetches your chess.com games, finds your mistakes with Stockfish and turns them into
exercises. It also has puzzles, bots and a squares drill. Everything runs on your own computer.

## Install (64-bit Linux, Ubuntu 22.04 or newer, or similar)

```sh
curl -L https://github.com/gal1ce/chess-trainer/releases/latest/download/chess-trainer-linux-x86_64.tar.gz | tar xz
./chess-trainer/install.sh
```

Then open **Chess Trainer** from your application menu. The first start asks for your name, your chess.com username and how it should look.

## Clearer explanations with Gemini or Claude (optional)

Without this the app explains your mistakes in short sentences of its own. With a Google AI plan, Gemini can write them:

```sh
curl -fsSL https://antigravity.google/cli/install.sh | bash
agy
```

Sign in with Google when `agy` asks, close it, and start Chess Trainer again. Claude works the same way with Claude Code. You choose in Settings, Explanations.

## Update and remove

- **Update:** run the two install lines again. Your games and settings stay.
- **Remove:** `./chess-trainer/install.sh --remove`

Stockfish and python-chess are GPLv3; the puzzles are from the Lichess database (CC0). More in the package's `README.txt`.
