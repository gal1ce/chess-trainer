<script lang="ts">
  import type { Look } from './explore.svelte'
  import { evalText, fmtSan } from '../format'
  import { prefs, setUi } from '../theme.svelte'
  import { unfold } from '../motion.svelte'
  import Icon from '../Icon.svelte'

  /** What Stockfish would play in the position on the board, whatever that is: a move of the game or one that was tried.
   *  Closed until the player opens it, and then it stays open; `wait` keeps it shut while a better move is looked for. */
  let { lines, turn, no = 1, mine, wait = false, over = false, err = '', locked = false, onplay, onpeek }: {
    lines: Look['lines'] | null; turn: 'w' | 'b'; no?: number; mine: 'w' | 'b'; wait?: boolean; over?: boolean; err?: string; locked?: boolean
    onplay: (san: string) => void; onpeek: (uci: string | null) => void
  } = $props()
  const fig = $derived(prefs.v.notation), open = $derived(prefs.v.lines)
  /** the lines written out in full, by their place: the second best stays open from one move to the next */
  let full = $state([false, false, false])
  const white = (cp: number) => (turn === 'w' ? cp : -cp)
  /** the line with its move numbers: "14. Bh6 Ng5 15. h4" */
  const parts = (san: string[]) => san.map((s, i) => { const k = i + (turn === 'b' ? 1 : 0); return { no: k % 2 === 0 ? `${no + k / 2}.` : i === 0 ? `${no}…` : '', san: fmtSan(s, fig) } })
</script>

<div class="best">
  <button class="hd" aria-expanded={open} onclick={() => { onpeek(null); setUi({ lines: !open }) }}><b>Best moves here</b><span class="spacer"></span><span class="turn" class:open><Icon name="down" size={14} /></span></button>
  {#if open}<div transition:unfold><div class="lines">
    {#if wait}<p class="muted">Shown once you have answered.</p>
    {:else if over}<p class="muted">The game is over here.</p>
    {:else if lines}
      {#each lines.slice(0, 3) as l, i (i)}
        <div class="row1" class:full={full[i]}>
          <button class="ln" disabled={locked} onclick={() => { onpeek(null); onplay(l.san[0]) }} onpointerenter={() => onpeek(l.uci)} onpointerleave={() => onpeek(null)}>
            <span class="ev" class:b={white(l.cp) < 0} title="{Math.round(turn === mine ? l.wp : 100 - l.wp)}% for you">{evalText(white(l.cp)).replace('-', '−')}</span>
            <span class="pv">{#each parts(l.san) as m, k}{#if m.no}<span class="no">{m.no}</span>{' '}{/if}{#if k}{m.san}{:else}<b>{m.san}</b>{/if}{' '}{/each}</span></button>
          <button class="quiet icon more" aria-expanded={full[i]} aria-label={full[i] ? 'Show less of this line' : 'Show the whole line'} onclick={() => (full[i] = !full[i])}><span class="turn" class:open={full[i]}><Icon name="down" size={13} /></span></button>
        </div>
      {/each}
    {:else if err}<p class="err">{err}</p>
    {:else}<p class="muted thinking">Stockfish is looking…</p>{/if}
  </div></div>{/if}
</div>

<style>
  .best { flex: none; padding: 0 var(--in) var(--s-2); }
  .hd { width: calc(100% + 1.2rem); margin: 0 -0.6rem; padding: 0 0.6rem; justify-content: flex-start; background: none; font-weight: 400; min-width: 0; min-height: 2rem; }
  .hd:hover:not(:disabled), .ln:hover:not(:disabled) { background: var(--tint-2); }
  .hd:active:not(:disabled), .ln:active:not(:disabled) { scale: 0.99; }
  .hd b, .pv b { font-weight: 650; color: var(--text); }
  .turn { display: flex; color: var(--muted); transition: rotate var(--t-out) var(--soft); } .turn.open { rotate: 180deg; }
  /* never lower than three moves, so the list under it stays where it is */
  .lines { min-height: 6.25rem; } .lines p { padding: 0.35rem 0; }
  .row1 { display: flex; align-items: flex-start; margin: 0 -0.35rem; }
  .ln { flex: 1; min-width: 0; align-items: flex-start; justify-content: flex-start; gap: 0.6rem; min-height: 2.0625rem; padding: 0.3rem 0.35rem; background: none; font-weight: 450; text-align: left; line-height: 1.4rem; }
  .pv { min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; color: var(--muted); } .full .pv { white-space: normal; }
  .no { opacity: 0.75; font-size: var(--fs-sm); }
  /* white where White stands better, black where Black does */
  .ev { flex: none; width: 3.1rem; height: 1.4rem; display: grid; place-items: center; border-radius: 5px; font-size: var(--fs-sm); font-weight: 680; background: #fff; color: #1d1d1f; } .ev.b { background: #3a3a3e; color: #fff; }
  :global([data-mode='light']) .ev:not(.b) { box-shadow: 0 0.5px 2px rgba(var(--shade-rgb), 0.35); }
  .more { flex: none; min-height: 2.0625rem; width: 1.9rem; }
</style>
