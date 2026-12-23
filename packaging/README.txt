LOSSLESS for Linux and macOS (64-bit)

Install: open a terminal in this folder and type

    ./install.sh

After that Lossless is in your application menu (macOS: the Applications folder of your home folder): one click starts it and opens it in your browser. The first
time it asks who you are, your chess.com username, and how it should look. You can delete this folder afterwards.

Everything it needs is inside; nothing is installed system-wide and no password is needed.
It ends by itself about 20 minutes after you close its last browser tab.

Your games and settings:  ~/.local/share/lossless/data   (nobody else can see them)
Update:                   the app tells you about a new version when you open it: Update now. Your data stays
Remove:                   ./install.sh --remove

Clearer explanations are optional. They are written on your own plan, by one of:
  Gemini   Google's Antigravity CLI (the Antigravity app alone is not enough):  curl -fsSL https://antigravity.google/cli/install.sh | bash
           then type  agy  once and sign in with the Google account that has the plan
  Claude   Claude Code (the Claude desktop app alone is not enough):  curl -fsSL https://claude.ai/install.sh | bash
           then type  claude  once and sign in

Made with Stockfish (GPLv3, source: github.com/official-stockfish/Stockfish, licence in app/engine/Copying.txt),
puzzles from the Lichess database (CC0), python-chess and chessground (GPLv3). The licences of the pieces and sounds
are in app/frontend/dist/pieces/LICENSES.md and app/frontend/dist/sounds/LICENSES.md.
