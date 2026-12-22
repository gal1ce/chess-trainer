<script lang="ts" module>
  /** Phosphor icons (MIT), only the ones in use. The filled drawing marks the active item. */
  import practiceR from '@phosphor-icons/core/assets/regular/target.svg?raw'
  import gamesR from '@phosphor-icons/core/assets/regular/rows.svg?raw'
  import openingsR from '@phosphor-icons/core/assets/regular/book-open.svg?raw'
  import progressR from '@phosphor-icons/core/assets/regular/chart-line-up.svg?raw'
  import squaresR from '@phosphor-icons/core/assets/regular/checkerboard.svg?raw'
  import settingsR from '@phosphor-icons/core/assets/regular/gear-six.svg?raw'
  import firstR from '@phosphor-icons/core/assets/regular/caret-line-left.svg?raw'
  import prevR from '@phosphor-icons/core/assets/regular/caret-left.svg?raw'
  import nextR from '@phosphor-icons/core/assets/regular/caret-right.svg?raw'
  import lastR from '@phosphor-icons/core/assets/regular/caret-line-right.svg?raw'
  import upR from '@phosphor-icons/core/assets/regular/caret-up.svg?raw'
  import downR from '@phosphor-icons/core/assets/regular/caret-down.svg?raw'
  import flipR from '@phosphor-icons/core/assets/regular/arrows-down-up.svg?raw'
  import focusR from '@phosphor-icons/core/assets/regular/corners-out.svg?raw'
  import closeR from '@phosphor-icons/core/assets/bold/x-bold.svg?raw'
  import checkR from '@phosphor-icons/core/assets/bold/check-bold.svg?raw'
  import hintR from '@phosphor-icons/core/assets/regular/lightbulb.svg?raw'
  import eyeR from '@phosphor-icons/core/assets/regular/eye.svg?raw'
  import playR from '@phosphor-icons/core/assets/fill/play-fill.svg?raw'
  import pauseR from '@phosphor-icons/core/assets/fill/pause-fill.svg?raw'
  import syncR from '@phosphor-icons/core/assets/regular/arrows-clockwise.svg?raw'
  import uploadR from '@phosphor-icons/core/assets/regular/upload-simple.svg?raw'
  import arrowR from '@phosphor-icons/core/assets/regular/arrow-right.svg?raw'
  import soundR from '@phosphor-icons/core/assets/regular/speaker-high.svg?raw'
  import muteR from '@phosphor-icons/core/assets/regular/speaker-slash.svg?raw'
  import sunR from '@phosphor-icons/core/assets/regular/sun.svg?raw'
  import moonR from '@phosphor-icons/core/assets/regular/moon.svg?raw'
  import linkR from '@phosphor-icons/core/assets/regular/arrow-square-out.svg?raw'
  import resetR from '@phosphor-icons/core/assets/regular/arrow-counter-clockwise.svg?raw'
  import clockR from '@phosphor-icons/core/assets/regular/clock.svg?raw'
  import searchR from '@phosphor-icons/core/assets/regular/magnifying-glass.svg?raw'
  import retryR from '@phosphor-icons/core/assets/regular/arrow-u-up-left.svg?raw'
  import warningR from '@phosphor-icons/core/assets/regular/warning.svg?raw'
  import playbotR from '@phosphor-icons/core/assets/regular/robot.svg?raw'
  import playbotF from '@phosphor-icons/core/assets/fill/robot-fill.svg?raw'
  import editR from '@phosphor-icons/core/assets/regular/pencil-simple.svg?raw'
  import flagR from '@phosphor-icons/core/assets/regular/flag.svg?raw'
  import branchR from '@phosphor-icons/core/assets/regular/git-branch.svg?raw'
  import plusR from '@phosphor-icons/core/assets/bold/plus-bold.svg?raw'
  import minusR from '@phosphor-icons/core/assets/bold/minus-bold.svg?raw'
  import personR from '@phosphor-icons/core/assets/regular/user-circle.svg?raw'
  import personF from '@phosphor-icons/core/assets/fill/user-circle-fill.svg?raw'
  import practiceF from '@phosphor-icons/core/assets/fill/target-fill.svg?raw'
  import gamesF from '@phosphor-icons/core/assets/fill/rows-fill.svg?raw'
  import openingsF from '@phosphor-icons/core/assets/fill/book-open-fill.svg?raw'
  import progressF from '@phosphor-icons/core/assets/fill/chart-line-up-fill.svg?raw'
  import squaresF from '@phosphor-icons/core/assets/fill/checkerboard-fill.svg?raw'
  import settingsF from '@phosphor-icons/core/assets/fill/gear-six-fill.svg?raw'
  import hintF from '@phosphor-icons/core/assets/fill/lightbulb-fill.svg?raw'
  import clockF from '@phosphor-icons/core/assets/fill/clock-fill.svg?raw'
  import gripR from '@phosphor-icons/core/assets/bold/dots-six-vertical-bold.svg?raw'
  import crownF from '@phosphor-icons/core/assets/fill/crown-fill.svg?raw'
  import warningF from '@phosphor-icons/core/assets/fill/warning-fill.svg?raw'
  import pathR from '@phosphor-icons/core/assets/regular/path.svg?raw'
  import pathF from '@phosphor-icons/core/assets/fill/path-fill.svg?raw'
  import lockF from '@phosphor-icons/core/assets/fill/lock-simple-fill.svg?raw'
  const ICONS = { lock: lockF, path: pathR, grip: gripR, crown: crownF, person: personR, practice: practiceR, games: gamesR, openings: openingsR, progress: progressR, squares: squaresR, settings: settingsR, first: firstR, prev: prevR, next: nextR, last: lastR, up: upR, down: downR, flip: flipR, focus: focusR, close: closeR, check: checkR, hint: hintR, eye: eyeR, play: playR, pause: pauseR, sync: syncR, upload: uploadR, arrow: arrowR, sound: soundR, mute: muteR, sun: sunR, moon: moonR, link: linkR, reset: resetR, clock: clockR, search: searchR, retry: retryR, warning: warningR, bot: playbotR, edit: editR, flag: flagR, branch: branchR, plus: plusR, minus: minusR }
  const FILLED: Partial<Record<IconName, string>> = { path: pathF, person: personF, practice: practiceF, games: gamesF, openings: openingsF, progress: progressF, squares: squaresF, settings: settingsF, bot: playbotF, hint: hintF, clock: clockF, warning: warningF }
  export type IconName = keyof typeof ICONS
</script>

<script lang="ts">
  let { name, size = 20, filled = false }: { name: IconName; size?: number; filled?: boolean } = $props()
</script>

<span class="icon" style:width="{size / 16}rem" style:height="{size / 16}rem" aria-hidden="true">{@html (filled && FILLED[name]) || ICONS[name]}</span>

<style>
  .icon { display: inline-block; flex: none; }
  .icon :global(svg) { display: block; width: 100%; height: 100%; }
</style>
