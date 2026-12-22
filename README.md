# Chess Trainer

Learn from your own chess games: it fetches your chess.com games, finds your mistakes with Stockfish and turns them into
exercises. It also has puzzles, bots and a squares drill. Everything runs on your own computer.

## Install (64-bit Linux, Ubuntu 22.04 or newer, or similar)

```sh
curl -L https://github.com/gal1ce/chess-trainer/releases/latest/download/chess-trainer-linux-x86_64.tar.gz | tar xz
./chess-trainer/install.sh
```

Then open **Chess Trainer** from your application menu. The first start asks for your name, your chess.com username and how it should look.

- **Update:** run the same two lines again. Your games and settings stay.
- **Remove:** `./chess-trainer/install.sh --remove`

Stockfish and python-chess are GPLv3; the puzzles are from the Lichess database (CC0). More in the package's `README.txt`.
