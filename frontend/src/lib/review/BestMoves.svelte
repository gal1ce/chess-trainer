<script lang="ts">
  import type { Look } from './explore.svelte'
  import { evalText, fmtSan } from '../format'
  import { prefs, setUi } from '../theme.svelte'
  import { unfold } from '../motion.svelte'
  import Icon from '../Icon.svelte'

  /** What Stockfish would play in the position on the board, whatever that is: a move of the game or one that was tried.
   *  Closed until the player opens it, and then it stays open; `wait` keeps it shut while a better move is looked for. */
  let { lines, turn, mine, wait = false, over = false, err = '', locked = false, onplay, onpeek }: {
    lines: Look['lines'] | null; turn: 'w' | 'b'; mine: 'w' | 'b'; wait?: boolean; over?: boolean; err?: string; locked?: boolean
    onplay: (san: string) => void; onpeek: (uci: string | null) => void
  } = $props()
  const fig = $derived(prefs.v.notation), open = $derived(prefs.v.lines)
</script>

<div class="best">
  <button class="hd" aria-expanded={open} onclick={() => { onpeek(null); setUi({ lines: !open }) }}><b>Best moves here</b><span class="spacer"></span><span class="turn" class:open><Icon name="down" size={14} /></span></button>
  {#if open}<div transition:unfold><div class="lines">
    {#if wait}<p class="muted">Shown once you have answered.</p>
    {:else if over}<p class="muted">The game is over here.</p>
    {:else if lines}
      {#each lines.slice(0, 3) as l (l.uci)}
        <button class="ln" disabled={locked} onclick={() => { onpeek(null); onplay(l.san[0]) }} onpointerenter={() => onpeek(l.uci)} onpointerleave={() => onpeek(null)}>
          <span class="ev" title="Your chances. {evalText(turn === 'w' ? l.cp : -l.cp)} for White">{Math.round(turn === mine ? l.wp : 100 - l.wp)}%</span><b>{fmtSan(l.san[0], fig)}</b><span class="muted clip">{l.san.slice(1).map(s => fmtSan(s, fig)).join(' ')}</span></button>
      {/each}
    {:else if err}<p class="err">{err}</p>
    {:else}<p class="muted thinking">Stockfish is looking…</p>{/if}
  </div></div>{/if}
</div>

<style>
  .best { flex: none; padding: 0 var(--in) var(--s-2); }
  .hd, .ln { width: calc(100% + 1.2rem); margin: 0 -0.6rem; padding: 0 0.6rem; justify-content: flex-start; background: none; font-weight: 400; min-width: 0; min-height: 2rem; }
  .hd:hover:not(:disabled), .ln:hover:not(:disabled) { background: var(--tint-2); }
  .hd:active:not(:disabled), .ln:active:not(:disabled) { scale: 0.99; }
  .hd b, .ln b { font-weight: 600; }
  .turn { display: flex; color: var(--muted); transition: rotate var(--t-out) var(--soft); } .turn.open { rotate: 180deg; }
  /* always as high as three moves, so the list under it stays where it is */
  .lines { height: 6rem; } .lines p { padding: 0.35rem 0; }
  .ln { gap: var(--s-3); }
  .ev { width: 2.3rem; text-align: left; font-weight: 550; }
</style>
