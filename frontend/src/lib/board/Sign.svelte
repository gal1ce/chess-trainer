<script lang="ts">
  import { onDestroy, untrack } from 'svelte'
  import { motionOk } from '../motion.svelte'
  import { play } from '../sound'
  import { pace } from '../theme.svelte'
  import Glyph from '../ui/Glyph.svelte'
  import Mark from '../ui/Mark.svelte'

  /** The sign on the corner of a square. When the move has just been made (`wait`: ms until its piece lands; null when the
   *  position was only opened) a brilliant or great move is announced first: its name stands on the corner and closes into the
   *  sign, and a brilliant one takes over the whole square for a second. Everything runs on one clock, `--at` + n * `--m`. */
  let { kind, col, row, wait = null, sound = true }: { kind: string; col: number; row: number; wait?: number | null; sound?: boolean } = $props()
  const NAME: Record<string, string> = { brilliant: 'Brilliant!', great: 'Great!' }
  const at = untrack(() => wait ?? 0)
  const show = untrack(() => wait != null && !!NAME[kind] && motionOk())
  let full = $state(show && untrack(() => kind) === 'brilliant')      // the square is taken over
  const heard = untrack(() => (sound && wait != null && (kind === 'brilliant' || kind === 'great') ? play(kind, at + (show ? pace(70) : 0)) : null))
  // stepped on before it was over: the sound goes with the sign
  onDestroy(() => { heard?.then(stop => stop?.()) })
  // small four-pointed stars thrown off when the sign snaps shut: angle, distance and size in hundredths of the board
  const SPARKS = [[-168, 4.6, 1.3], [-122, 5.4, 1.7], [-78, 4.4, 1.1], [-34, 5.2, 1.5], [14, 4.5, 1.2], [62, 5, 1.4], [116, 4.2, 1]]
  // leave: the next move is on its way, so the sign is gone before the eye looks for it
  const gone = (_: Element) => ({ duration: motionOk() ? pace(110) : 0, css: (t: number) => `opacity: ${t}` })
</script>

<div class="sign q-{kind}" class:edge={col === 7} class:top={row === 0} class:show class:brilliant={kind === 'brilliant'} style="left:{col * 12.5}%;top:{row * 12.5}%;--at:{at}ms" out:gone>
  {#if show}
    {#if full}
      <span class="fill" onanimationend={(e) => { if (e.target === e.currentTarget && e.animationName.endsWith('clear')) full = false }}><i class="shine"></i></span>
    {/if}
    <span class="tag"><span class="spot"><span class="pill">{NAME[kind]}</span></span></span>
  {/if}
  <span class="badge {kind}"><Mark {kind} size="100%" /></span>
  {#if show && kind === 'brilliant'}
    <span class="big"><Glyph text="!!" /></span>
    <span class="sparks">{#each SPARKS as [a, d, s]}<i style="--a:{a}deg;--dist:{d}cqw;--s:{s}cqw"></i>{/each}</span>
  {/if}
</div>

<style>
  /* --cx, --cy: the middle of the sign, 5% of a square inside its corner, but never over the edge of the board */
  .sign { --s: 4.6cqw; --cx: 11.85cqw; --cy: 0.65cqw; position: absolute; width: 12.5%; height: 12.5%; pointer-events: none; z-index: 10; }
  .edge { --cx: 9.95cqw; } .top { --cy: 2.55cqw; }
  .badge { position: absolute; left: calc(var(--cx) - var(--s) / 2); top: calc(var(--cy) - var(--s) / 2); width: var(--s); height: var(--s); border-radius: 50%; box-shadow: 0 0.14cqw 0.16cqw rgba(0, 0, 0, 0.26), 0 0.2cqw 0.7cqw rgba(0, 0, 0, 0.16); }

  /* every other sign: there as the piece lands, with a little weight */
  .badge { animation: pop calc(0.26s * var(--m)) cubic-bezier(0.3, 1.5, 0.5, 1) var(--at) backwards; }
  @keyframes pop { from { scale: 0.35; opacity: 0; } 45% { opacity: 1; } }
  .badge.blunder, .badge.mistake { animation: pop calc(0.26s * var(--m)) cubic-bezier(0.3, 1.5, 0.5, 1) var(--at) backwards, nod calc(0.42s * var(--m)) ease-out calc(var(--at) + 0.1s * var(--m)); }
  @keyframes nod { 25% { rotate: -13deg; } 55% { rotate: 9deg; } 80% { rotate: -4deg; } }

  /* ------------------------------------------------ announced */
  .show { --close: 0.72s; } .show.brilliant { --close: 1.06s; }
  /* the sign itself takes over at the end, in the very place the name closed into */
  .show .badge { animation: snap calc(0.34s * var(--m)) ease-out calc(var(--at) + (var(--close) + 0.25s) * var(--m)) backwards; }
  @keyframes snap { from { opacity: 0; } 0.1% { opacity: 1; scale: 1; } 35% { scale: 1.17; } 70% { scale: 0.97; } }

  .tag { position: absolute; left: var(--cx); top: var(--cy); filter: drop-shadow(0 0.14cqw 0.1cqw rgba(0, 0, 0, 0.26)); animation: over 1ms linear calc(var(--at) + (var(--close) + 0.25s) * var(--m)) forwards; }
  @keyframes over { to { opacity: 0; } }
  /* where the name stands and how it arrives are two elements: the browser forgets a `translate` while `transform` is being
     animated on the same one, and the name would first show up beside its place */
  .spot { --shift: -50%; position: absolute; left: 0; top: 0; translate: var(--shift) -50%; animation: spot calc(0.23s * var(--m)) cubic-bezier(0.6, 0, 0.25, 1) calc(var(--at) + var(--close) * var(--m)) forwards; }
  @keyframes spot { to { translate: -50% -50%; } }
  /* clipped round its middle: closing it is one number, and the ends stay round all the way */
  .pill {
    height: var(--s); padding: 0 1.15cqw; border-radius: 99px; display: grid; place-items: center; white-space: nowrap;
    background: #fff; color: rgb(var(--q)); font: 780 2.2cqw/1 var(--font); letter-spacing: -0.01em; clip-path: inset(0 0 round 2.3cqw);
    animation: pill-in calc(0.34s * var(--m)) cubic-bezier(0.25, 1.35, 0.45, 1) calc(var(--at) + 0.03s * var(--m)) backwards, pill-close calc(0.23s * var(--m)) cubic-bezier(0.6, 0, 0.25, 1) calc(var(--at) + var(--close) * var(--m)) forwards;
  }
  /* on the last file the name ends at the edge of the board and moves over as it closes */
  .edge .spot { --shift: calc(-100% + 2.3cqw); }
  @keyframes pill-in { from { opacity: 0; transform: translateY(1.3cqw) scale(0.86); } 50% { opacity: 1; } }
  @keyframes pill-close { 70% { color: transparent; } to { clip-path: inset(0 calc(50% - 2.3cqw) round 2.3cqw); background: rgb(var(--q)); color: transparent; } }

  /* the colour pours out from under the piece, which stays visible as a shadow in it */
  .fill { position: absolute; inset: 0; overflow: hidden; background: rgb(var(--q)); opacity: 0.9; clip-path: circle(75% at 50% 55%);
    animation: pour calc(0.3s * var(--m)) cubic-bezier(0.2, 0.7, 0.3, 1) var(--at) backwards, clear calc(0.28s * var(--m)) ease-in-out calc(var(--at) + (var(--close) + 0.02s) * var(--m)) forwards; }
  @keyframes pour { from { clip-path: circle(4% at 50% 60%); opacity: 0; } 25% { opacity: 0.6; } }
  @keyframes clear { to { opacity: 0; } }
  .shine { position: absolute; inset: -30% -60%; background: linear-gradient(105deg, transparent 42%, rgba(255, 255, 255, 0.42) 50%, transparent 58%); translate: 45% 0; animation: shine calc(0.6s * var(--m)) cubic-bezier(0.4, 0, 0.3, 1) calc(var(--at) + 0.38s * var(--m)) backwards; }
  @keyframes shine { from { translate: -45% 0; } }

  .big { --g: 7.6cqw; position: absolute; left: 6.25cqw; top: 7.35cqw; width: var(--g); height: var(--g); margin: calc(var(--g) / -2); color: #fff; animation: fly calc(0.25s * var(--m)) cubic-bezier(0.55, 0, 0.3, 1) calc(var(--at) + var(--close) * var(--m)) forwards, over 1ms linear calc(var(--at) + (var(--close) + 0.25s) * var(--m)) forwards; }
  .big :global(svg) { filter: drop-shadow(0 0.12cqw 0.14cqw rgba(0, 0, 0, 0.22)); }
  .big :global(:is(.g0, .g1) > *) { animation: stamp calc(0.3s * var(--m)) cubic-bezier(0.25, 1.7, 0.45, 1) calc(var(--at) + 0.1s * var(--m)) backwards; }
  .big :global(.g1 > *) { animation-delay: calc(var(--at) + 0.18s * var(--m)); }
  @keyframes -global-stamp { from { opacity: 0; transform: translateY(5px) scale(0.6); } 45% { opacity: 1; } }
  @keyframes fly { to { left: var(--cx); top: var(--cy); scale: 0.605; } }

  .sparks { position: absolute; left: var(--cx); top: var(--cy); }
  .sparks i { position: absolute; width: var(--s); height: var(--s); margin: calc(var(--s) / -2); opacity: 0; background: #fff; clip-path: polygon(50% 0, 60% 40%, 100% 50%, 60% 60%, 50% 100%, 40% 60%, 0 50%, 40% 40%);
    animation: spark calc(0.52s * var(--m)) cubic-bezier(0.15, 0.7, 0.4, 1) calc(var(--at) + (var(--close) + 0.27s) * var(--m)); }
  .sparks i:nth-child(even) { background: rgb(var(--q)); }
  @keyframes spark { from { opacity: 1; transform: rotate(var(--a)) translateX(2cqw) scale(0.4); } 45% { opacity: 1; } to { opacity: 0; transform: rotate(var(--a)) translateX(var(--dist)) scale(1) rotate(45deg); } }
</style>
