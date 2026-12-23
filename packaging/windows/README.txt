LOSSLESS for Windows (64-bit, Windows 10 or newer)

Install: right-click install.ps1, Run with PowerShell. Or double-click Lossless-Setup.exe from the release page instead.
After that Lossless is in your start menu: one click starts it and opens it in your browser. The first time it asks who you
are, your chess.com username, and how it should look. You can delete this folder afterwards.

Everything it needs is inside; nothing is installed system-wide and no administrator is needed.
It ends by itself about 20 minutes after you close its last browser tab.

Your games and settings:  %LOCALAPPDATA%\Lossless\data   (nobody else can see them)
Update:                   the app tells you about a new version when you open it: Update now. Your data stays
Remove:                   Settings, Apps, Lossless

Clearer explanations are optional. They are written on your own plan, by one of (type it in PowerShell):
  Gemini   irm https://antigravity.google/cli/install.ps1 | iex     then type  agy  once and sign in with Google
  Claude   irm https://claude.ai/install.ps1 | iex                  then type  claude  once and sign in
The Antigravity or Claude desktop app alone is not enough.

Made with Stockfish (GPLv3, source: github.com/official-stockfish/Stockfish, licence in app/engine/Copying.txt),
puzzles from the Lichess database (CC0), python-chess and chessground (GPLv3). The licences of the pieces and sounds
are in app/frontend/dist/pieces/LICENSES.md and app/frontend/dist/sounds/LICENSES.md.
