---
name: Lossless
description: A local chess trainer built around one board that never moves. Board and page share one surface, divided by hairlines.
colors:
  board-light: "#ccc3ab"
  board-dark: "#5d5752"
  mark: "#f4d64b"
  mark-ink: "#1f1b06"
  mono-light-ground: "#e9e9e7"
  mono-light-surface: "#ffffff"
  mono-light-text: "#19191b"
  mono-light-muted: "#56565a"
  mono-ground: "#131314"
  mono-surface: "#1d1d1f"
  mono-text: "#f2f2f0"
  mono-muted: "#adadb1"
  felt-light-ground: "#e6d8ce"
  felt-light-accent: "#7c2b30"
  felt-ground: "#1c1011"
  felt-accent: "#dfb468"
  book-light-ground: "#e7e0d2"
  book-light-accent: "#a8342a"
  book-ground: "#171512"
  book-accent: "#e8765b"
  best: "#4fcb8d"
  good: "#9dbdaa"
  imprecise: "#bfb596"
  inaccuracy: "#e8a94f"
  mistake: "#f0824c"
  blunder: "#f2666a"
  hint: "#dc98ca"
  light-best: "#0c7544"
  light-good: "#4a7059"
  light-imprecise: "#6d664b"
  light-inaccuracy: "#8f5406"
  light-mistake: "#ad420d"
  light-blunder: "#bb2630"
  light-hint: "#9c3a7d"
  data-win: "#4ab487"
  data-loss: "#d63f49"
  light-data-win: "#2fa872"
  light-data-loss: "#b3232d"
typography:
  figure:
    fontFamily: "Mona Sans Variable, ui-sans-serif, system-ui, sans-serif"
    fontSize: 2.5rem
    fontWeight: 700
    lineHeight: 1
    letterSpacing: -0.03em
  headline:
    fontFamily: "Mona Sans Variable, ui-sans-serif, system-ui, sans-serif"
    fontSize: 1.5rem
    fontWeight: 650
    lineHeight: 1.12
    letterSpacing: -0.022em
  title:
    fontFamily: "Mona Sans Variable, ui-sans-serif, system-ui, sans-serif"
    fontSize: 1.125rem
    fontWeight: 650
    lineHeight: 1.2
  body:
    fontFamily: "Mona Sans Variable, ui-sans-serif, system-ui, sans-serif"
    fontSize: 0.875rem
    fontWeight: 400
    lineHeight: 1.5
  prose-book-theme:
    fontFamily: "Literata Variable, Georgia, serif"
    fontSize: 0.875rem
rounded:
  sm: 5px
  md: 8px
  lg: 11px
  xl: 16px
spacing:
  s-1: 4px
  s-2: 8px
  s-3: 12px
  s-4: 16px
  s-5: 24px
  s-6: 32px
  s-7: 48px
  s-8: 64px
components:
  button-primary:
    backgroundColor: "{colors.mono-light-text}"
    textColor: "{colors.mono-light-surface}"
    rounded: "{rounded.md}"
  table:
    backgroundColor: "{colors.mono-light-surface}"
    rounded: "{rounded.xl}"
  nav-current:
    backgroundColor: "{colors.mark}"
    textColor: "{colors.mark-ink}"
    rounded: "{rounded.lg}"
---

# Design System: Your move

`frontend/src/app.css` is the source of truth for tokens, `frontend/src/lib/theme.svelte.ts` for the palettes.
This file records why they are what they are.

## Overview

The app has one board. The shell mounts it once and it keeps its place and size on every page. A page never draws a
board of its own: it puts a position on the shared one (`<OnBoard …/>`), and the pieces travel there. Board and page lie on
the same surface, the table. Progress and the overview of the courses have no single position, so there the board steps aside.

Opening the app puts a real training position on the board, and playing a move starts the session. There is no
dashboard in front of it.

Three rules carry the rest:

1. **Yellow means "you are here".** (The player may choose another colour for it in Settings, "Where you are"; the meaning stays.) It is the colour of a move just played on the board, so the current page, the
   selected game, the current move and the chosen drill use it too. Nothing else does.
2. **The bar shows what a move cost.** Win chance stands left of the board in the colour of your pieces. After a mistake
   the column drops and the lost part stays in red with its size. Before you have moved it shows "?", because the number
   would give the answer away.
3. **You try first.** A review stops at each costly move and asks for a better one. A try that fails is only called wrong and the
   piece goes back: it may have been a slip. What the move runs into is shown when the player asks ("Why not Bxc7"). "Stop asking" (or "Quiz me on my mistakes") switches this off: then the board only shows the game as it was played, and the better move and the explanation on request.

## Colors

Six themes, each light and dark, all with the same layout: **Mono** (neutral greys, the default), **Felt** (oxblood cloth, brass
on the button to press), **Book** (warm stock, red ink, explanations in Literata), **Ink** (pure black and white, the strongest contrast),
**Club** (tournament green and buff) and **Dusk** (plum and apricot). Text, muted and faint keep at least 4.5:1 on table and background in all of them. Every colour can be changed in Settings.

- The board has its own choice: Marble (default), Walnut, Ash and Jade are pictures made by `tools/boards.py`; seven flat pairs, two free
  colours, or the player's own picture. No control, link, hint or theme is blue.
- Every theme names a `shade` for shadows. It is never the rim colour, so an edge and its shadow read as two things.
- Move quality has its own text colours, tuned per mode to at least 4.5:1.
- Curves and bars use `--d-win` / `--d-loss`, not the text colours. The text pair was too close for colour-blind readers
  (ΔE 5.9); the data pair passes on both surfaces, and position above or below the middle repeats the meaning.

## Typography

One variable family, Mona Sans. Its width axis separates headings (104–112%) from text (100%) where another design would add
a second face. Two weights do most of the work: 400 and 650. Figures use the default numerals: this font's tabular set
is drawn like code, with slashed zeros, so columns are right-aligned instead.

The root is 16px, 18.5px from 3000px wide, times the text size chosen in Settings (small, normal, large). Body text is 14px.

## Layout

- The board's size comes from the window and the size setting, never from the page or the panel, and is a multiple of 8px, so
  squares are whole pixels. The default is the largest board that fits. The panel keeps at least `--side-min`.
- Settings keeps the width it has beside the largest board (`--side-w`) and stays at the right edge. A control must never move
  because of the value it sets: a slider that slides away under the pointer sets itself again.
- There are no boxes side by side, so there are no box heights to match. A page is one surface cut into sections:
  `.stack` (one under the other) or `.two` (two columns), each `.sec` separated by a hairline.
- In every arrangement **exactly one part is elastic** (`.grow`): a list that shows more rows when there is room. The rest is
  as tall as its content. Nothing is given a height to look even, and nothing is drawn to fill a gap.
- Buttons stand right under what they act on, not at the far end of the column.
- Settings has six parts by what the player came to change (Board and pieces, On the board, Sounds, App look, Games, Explanations),
  one on screen at a time; their names stand in a column beside the page, or in lines above it when it is narrow. Everything stands
  on two edges: names left, controls right, a hairline between rows. Pictures to choose from fill the width in full rows; the
  chosen one carries a small yellow tick, not a tinted box.
- Upright windows and phones: board on top, sections below, tabs at the bottom. Games, Openings and Settings start with their
  list there and leave the board out.
- Focus mode (`t`, or the button above the board) is a layout of the app, never the browser's full screen. Rail and margins
  go; the board becomes the largest square beside the panel. The way out has a line of its own above the panel; Escape works too,
  after it has closed whatever was open.
- In focus mode without room for the seats the names, captured pieces and clocks stand beside the board (opponent at the top of the page, the player at its foot), so the
  board keeps the full height; on phones they stay above and below it.
- Clocks (`board/Clock.svelte`) close both name lines: the side to move has the inverted tone, little time left is red, tenths under 20 s. Digits have
  places of one width; the typeface's own tabular figures are not used, they look like a typewriter's. `showClock` switches them off.
- **Seats** (`board/Seat.svelte`, class `arena`): where the panel beside a full-height board is wide enough, the two players sit in it: opponent at its top,
  the player at its foot, each with picture, name, rating, captured pieces and clock, the page between them. Always on Play, and in focus mode on every page
  with two players. A column of their own beside the board was tried twice (loose, and as two tall cards) and dropped: two players do not fill it, so it is
  mostly a hole. Without the room, the strips stay above and below the board.
- During a game against a bot: whose move it is, the opening, the moves, one row to step through them, Take back / Abort / Resign. Chances, the count of signs
  and earlier games come after the end only. Abort ends a game without a result and keeps nothing; Abort and Resign ask once more in place.
- Play has two kinds of opponent, bots and people on Lichess: two words on the line that heads the panel, the current one underlined in yellow. A boxed switch there was tried and looked lost. A game against a person shows no win chance, signs, hints or arrows
  from the engine, and every other page except Settings is closed until it is over: help is forbidden there. What the opponent asks (a draw, a move back) stands in the place of the
  Draw and Resign buttons, so nothing moves.
- A game on Lichess has three views in the panel (`ui/Tabs.svelte`): Moves, Chat, Info. A new message puts a yellow number on Chat and never opens it by itself; messages stand at the foot, next to
  the field. Ready-made ones are offered in the first moves and after the end. Chat can be switched off for good.
  While a message is unread it also stands in short under the title, in the place of the line there, with a dot on Play in the rail and a count in the window's title.
- After a rated game the rating beside each name counts to the new one, with the change behind it in green or red (`board/Rating.svelte`).
- A click on an opponent's name opens their profile (`play/Person.svelte`): ratings, results, the games between the two. Title and photo are one step further.
- A focus ring fades in from transparent, never from the colour of the text (`outline-color` in `app.css`): that was a flash.
- A list of moves is made of `ui/MoveCell.svelte` (sign before the move, move in its colour, only where there is something to say) and
  `ui/MoveTimes.svelte` (time as bars). The result closes the list as a quiet row, never a pill.
- The overview of a review is a report (`review/Report.svelte`): both players, the winner's picture with a green edge (the one outline on a picture,
  asked for), accuracy on tiles in the colour of the pieces, a row for each sign, "Played like", the parts of the game, time used. Right after a game
  against a bot it stands on Play too; accuracy and "Played like" show three quiet dots until the analysis has them.

The player may set the order (Settings, Layout): menu, board, win bar and the two columns of a page each change sides
(`menuAt`, `boardAt`, `barAt`, `colsAt`; classes on `.shell`). It is CSS order only, so no page knows about it. A new page
must not assume that the board is on its left. Upright windows only follow the win bar.

Every player has a face (`ui/Face.svelte`): their own file, else the chess.com picture, else one out of the folder the player has chosen for opponents (`backend/app/crowd.py`), else a drawn face for a bot (`ui/faces.ts`, DiceBear Lorelei, CC0) and a plain outline for a person. The face is always the
same one for a name. Beside the board stand picture, title, name, rating and flag, with the captured pieces under them; the name always
stands at the top, also while nothing is captured. A title is a small filled badge (`ui/Title.svelte`): one colour per rank, grey for anything made up.
During a game a bot speaks (`play/talk.ts` decides when, `play/voices.ts` and `voices-more.ts` have the lines, one voice per bot; a fork or pin of its own it mentions only once it has won the piece): only after its own move has landed, never naming a better move, at most every few moves; always in the same place, hanging right under its picture with a tip towards it, in room kept above the "Your move" line, with a soft sound of its own (`talk`); the words stay while the player thinks. Not on the board: a bubble that turns up somewhere else each time was tried and is unwanted. "Chat" beside the other aids switches it off.
Six bots are real players (`REAL` in `people.svelte.ts`): a real photo under a free licence (`public/players`, credited in their window), their highest FIDE rating, their own openings and a style.
Who someone is gets changed in a window (`play/PlayerCard.svelte`), opened from the name beside the board or a bot's pencil;
forms do not unfold inside a list. In a review any move can be tried for both sides (`review/explore.svelte.ts`). What was tried
stands in the move list under the move it replaces; there is no button for it, a move on the board starts it. Stockfish's best moves for whatever position is on the board
stand over the move list (`review/BestMoves.svelte`), closed until opened; they are words, and an arrow appears only while one is
pointed at.

## Elevation & Depth

Parts are told apart by tone. **Nothing that has a fill has an outline.** There are two materials:

- A **key** (`--key`) is something you press: a flat tone on the surface, stronger under the pointer.
- A **well** (`--well`, `--sunk`) is something that holds: a field, the track of a switch, an empty checkbox. It is darker than the
  surface in light *and* dark mode, with a barely visible shade inside. A lighter box with an inner shadow is not a well.

A line is drawn only where both sides have the same tone: between sections, in tables, round a colour swatch, round the white part of
the win bar. It is always a real `border` of 0.5px. A shadow spread of 0.5px looks the same in code but is smeared over two pixels on a
1x screen and comes out brighter on one side. A 1x screen cannot draw less than one pixel, so there the line is thinned by its
strength (`--line` 10%, `--rim` 18%); from 1.5x on it is really half a pixel and a little stronger.

Only what floats (menus, jump list, tooltips) has a clear shadow; the table has a very soft one.

Three ranks of button: `.primary` (one per screen), plain (a flat tone), `.quiet` (words only).

A piece at rest has no shadow. The moment it is pressed it is centred on the pointer, a tenth larger, and drops its own outline as a
small, sharp shadow to the lower right (6% of a square); the square under it is framed in white. It leans up to 8 degrees into its
movement without swinging and is on its square 50 ms after it is let go. No ghost stays behind. A gliding piece has half that shadow.
These values were measured from the player's recording of chess.com; blur, springs and delays are what make a piece feel like paper.

## Motion

| What | How |
|---|---|
| Hover, press, colour | 190 ms in, 340 ms out, soft ease, on every interactive element |
| Arriving (card content, messages) | 300–420 ms, decelerating, a few pixels of travel |
| Leaving | quick fade, no travel |
| Changing page | the old page fades in 90 ms; the new one arrives section by section over 440 ms, from below when going down the rail and from above when going up. CSS on opacity and transform only, no blur, no waiting |
| Things that travel (yellow mark, segment thumb, a finished position flying to the trail) | spring without bounce (`motion`) |
| Data (bar, curves) | 800 ms, decelerating |

On the board:
- It is always seen from the player's side, also when the question is what the opponent wants to play.
- No arrow without a request. Arrows come from a hint, "Show the answer" or "Show the better move", a line the player opened, a
  position picked in the recap, or the player's own right click. A move that was played is shown by the position after it and its
  two marked squares.
- Review shows the position after the selected move; while a better move is looked for or shown, the position before it.
- Every square answers to the mouse with the white frame of a carried piece, in 70 ms, with or without a piece, on every board. The
  open hand appears only over a piece that can be picked up. Touch has no hover.
- A question always says which side is the player's ("You are White"), above all when they are asked to play the other side's move.
- A colour dot beside a name is that person's colour, on the board and in every list.
- Arrows, the app's and the player's, share one shape (`Arrows.svelte`): solid, starting just inside the edge of its square, clear of the piece, tip in the middle of
  the square, and an L for a knight's move (two squares, then one).
- `f` or the button above the board turns it, on every board; names and win bar turn with it. The next position or page starts from
  the player's side again. In a squares drill the side is part of the question, so the button is absent.
- Every practice question can be traced back: the moves before it stand under the question, with ← → Home End, and stepping never
  changes the task. While an older position is on the board nothing can be played and no hint is drawn.
- A square a piece can go to has a dot a third of the square wide; a piece it can take has a ring 9% of the square wide that touches
  the square's edges, black at 10% (measured from chess.com).
- A rated move colours its own two squares and carries a sign on the corner of the second (`ui/Mark.svelte`, colours `q-…` in `app.css`): !! ! ★ ✓
  book ?! ? ??. A disc without a ring, inside the board on its edges. Only the last move has one. While the review asks for a better move there is none: the
  sign on the opponent's move would give away that there is something to take. Not rated yet, or the only legal move: the plain yellow.
- A sign arrives as the piece lands (`board/Sign.svelte`): it pops up in 260 ms, ? and ?? also shake their head once, and it fades in 110 ms when the
  position changes. A **brilliant** move takes over its square for 1.3 s: the colour pours out from under the piece, `!!` is stamped on it one after the
  other, a light passes over, the name stands on the corner; then the name closes into the sign, `!!` flies into it and a few small stars come off.
  A **great** move only has the name that closes. Both have their own sound. Only for a move just made (forwards), not for a position that was opened
  or stepped back to; stepping on ends picture and sound. All of it follows the animation setting, and with Off only the sign and the sound remain.
- What the board shows can be switched off piece by piece in Settings (last move, its rating, dots, mouse frame, check, both kinds of arrow, win
  chance, captured pieces). Nothing asked for may vanish with it: without arrows an answer marks its two squares.
- While a menu is open every key belongs to the menu.

The 190/340 pace is the player's own preference: don't make it faster. Settings has Normal, Fast and Off, and the
system's reduced-motion setting cuts everything to 1 ms.

## Components

- **Shape**: a game as a small curve of win chance, green above the middle, red below. The same drawing appears in every
  list, large for the selected game, and readable move by move in the review.
- **Taken** (captured pieces): filled one-colour shapes cut from the player's own set. Drawn pieces with their lines are a tangle at this size.
- **WinBar**, **Strip** (player, rating, captured pieces), **HeatMap** (seconds per square), all around the shared board.
- **Trail**: the finished positions of a session, each with its outcome. What is still to come is only counted.
- **Pieces**: Anvil (default, made here by `tools/anvil.py`), open sets, or the player's own twelve files.
- **Sounds**: six packs (wood, felt, stone, glass, keys, arcade) with the same events and melodies, mixed by `tools/sounds.py` from
  recorded hits (Kenney, CC0) and computed notes, each event brought to the loudness of the wood pack. One event can come from
  another pack or be silent. A move sounds when the piece lands.
- **LineChart**: a curve over games, with every game won or lost as a tick under it, the best value, and long breaks marked.
- **Squares runs**: seconds, questions, bonus seconds and "within" are four free numbers; 0 means none. The clock stands still while
  an answer is shown.
- **Squares times**: the board shows one run (the last, or an older one) with every answer listed beside it, or the usual time over all runs.
- **Updating** (`ui/Updating.svelte`): "Start again" and "Update now" cover the whole window with a small corner of a board in three dimensions (`ui/mate.ts`, the pieces of the course covers, the player's board colours), five squares by five. A knight and a king go round in a perpetual check while the work goes on, and a thin line in the frame of
  the board fills with it. Without WebGL the same is drawn flat. When the new version answers, the queen gives herself up (!!) and the knight mates: the king tips over the edge, the squares jump, bits fly, and the new version opens. Every move is legal. If a step fails the board goes grey and
  the buttons to try again or go back appear. A list of the output, and a pawn walking along one rank, were tried and are unwanted.
- **Jump list** (`Ctrl K` or `/`): any page or game by opponent or opening.
- **Openings** are recognised by position: the most played moves, followed for as long as 35% of the games go along.
- **Path** (`course/Path.svelte`): an opening course is a list of chapters, one for each thing the opponent can do, easy at the top, sharp at the bottom. A chapter is one row (number, name, their moves,
  progress); one is open at a time and shows its variations as a stairway of thick blocks. Every variation has a sign of its own (`[Icon]` in the
  course file, drawings in `course/signs.ts`), standing on the block; never the same sign twice in a course, and never a plain chess piece for all of them. Each chapter has
  its own colour (`--s1` to `--s8`): the only place where colour means "part". Yellow and raised is the variation at hand, a green check is known. A block rises under the pointer and sinks when pressed.
  What lies further on is grey with a lock and lights up when it opens; the next one to do breathes. The dashes under a name are its lines and fill while they are played, and the
  player's own picture stands on the block at hand. Each part has a person who plays the other side (`course/cast.ts`), and in a round the seat is taken by whoever really played the move.
- **Side replies**: under the lines of a variation stands "What if they play something else?", sorted by the position they come from, with how often people play it. They are extra: a variation counts as
  known without them, and they are learned at most eight at a time.
- The path can be put away (Hide, key P) and stays away until asked for again (`coursePath`); its button then stands in the head of what is left. Board and panel then stand
  in the middle as on Play (`.paired`): a narrow text never lies at the left of a wide empty side.
- **Shelf** (`course/Shelf.svelte`, `#/courses`): the courses are never a menu. The one learned last lies on top, large, with what comes next and the page's one primary button; the others are cards below it.
  The cover (`course/Diorama.svelte`) is the opening itself on a small board in three dimensions (`course/stage.ts`, three.js; the Staunton set in `course/set` is CC0), seen from the player's corner, in the colour of the course (`[Colour]`, `[Cover]`, `[Blurb]` in the first
  The first time the page is opened, all covers in sight appear together, and only then the opening plays, once. After that a cover is a kept picture that is there at once; it plays again only when the pointer rests on it (300 ms).
  game of the file). It plays the opening through once on arrival and again under the pointer, while the board turns into place; without WebGL it is drawn flat in the player's own pieces; with animation off it stands still. The arrow before the name of a course leads back here.
- **Coach** (`course/Coach.svelte`): everything a lesson has to say comes from one person in one bubble, right above the buttons: notes, hints, verdicts. She nods or shakes her head, the bubble
  turns green or red for a moment. Short, concrete sentences; no exclamation marks, no points or streaks.
- Libraries: chessground (board), bits-ui (menus, dialog, tooltip), motion (springs), d3-shape and d3-scale (curves),
  Phosphor (icons, copied into `Icon.svelte`), three (the covers of the courses, loaded only there).

**The player's picture** opens the profile from the top of the rail, without a word, apart from the pages. On it the yellow mark is a short line at its side:
a photo inside the yellow square looks pasted in. On a phone it stands in the row before Settings, with its word, the line above it.

**Profile.** One account at a time, the main one first, chosen at the end of the tab row; all of them together only when asked for. Practice belongs to
the player, not to an account. Who the player is and what they have done; how the play develops stays on Progress, which the rating cells open. The board shows the best move at hand with its
sign. Ratings stand in one line, told apart by hairlines. An award is a piece on a square of the player's own board: a pawn for the first step, a king for the last, faint
when nothing is reached yet. Countries never beaten are faint. Confetti belongs to a won game against a bot and to nothing else.

## Do's and Don'ts

- **Do** put the one next action right under the question, with its key shown.
- **Do** say what happened in plain words with the number: "f4 costs you 60%."
- **Do** leave out a result that never happened instead of drawing an empty segment.
- **Don't** give a page its own board, or change the board's size between pages.
- **Don't** use yellow for emphasis, warnings or decoration.
- **Don't** show the win chance or the best move while the player is still thinking.
- **Don't** play out the punishment of a wrong move unless asked.
- **Don't** leave an underline's thickness to the font: Mona Sans asks for 4 px. It is 1 px, set wherever a link is styled.
- **Don't** outline something that has a fill, or draw a line as a shadow.
- **Don't** put two boxes next to each other, or draw empty placeholders.
- **Don't** put small labels above headings, borders on one side of a box, or cards inside cards.

## Sources

- Linear, [How we redesigned the Linear UI](https://linear.app/now/how-we-redesigned-the-linear-ui) and
  [Behind the latest design refresh](https://linear.app/now/behind-the-latest-design-refresh): navigation recedes, structure is felt
  through tone rather than lines.
- Emil Kowalski, [Great animations](https://emilkowal.ski/ui/great-animations) and
  [7 practical animation tips](https://emilkowal.ski/ui/7-practical-animation-tips): decelerate on arrival, leave faster
  than you arrive, make animations interruptible.
- Duolingo, [Chess game review](https://blog.duolingo.com/chess-game-review/): a review that stops at a few moments and asks.
- In the 3D scene of an update nothing flat is laid over the board: the sign of the brilliant move is a medal in the scene itself (`Mate.brilliant`), and it rests turned a little, so its edge is seen.
- A move in advance puts the piece on its new square at once, both squares go dark, and the next one may start from there. A right click, or a click on an empty square, takes them all back; a pawn that arrives becomes a queen.
- Nothing of the browser's own look is used for a control: `Switch`, `Check`, `Seg`, `Pick`, `Step`, `Slider`, `Range`, `Color` and `Tip` in `lib/ui`; a `title` is shown by `hint.ts` in the look of `Tip`. Only the system's window for choosing a file stays.
- The colour of moves in advance can be chosen under On the board; without a choice both squares simply go dark.
- **The card after a game** (`play/End.svelte`) is the one thing that may lie over the board, because the game is over: score, new rating, at most three kinds of moves (the rarest good ones first, the worst slip last) and what the coach says. It comes after the last move has been seen, and goes with ×, Esc, a click beside it or a look back.
