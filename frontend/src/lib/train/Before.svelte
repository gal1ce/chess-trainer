<script lang="ts">
  import Icon, { type IconName } from '../Icon.svelte'
  import Tip from '../ui/Tip.svelte'
  import { fmtSan } from '../format'
  import { prefs } from '../theme.svelte'
  import { session as s } from './session.svelte'

  /** The moves that led to the position in question, to step through or pick. The mark is on the move whose position is
   *  on the board; at the last one the position is live again. */
  const SHOW = 6
  const end = $derived(s.past.length - 1)
  const at = $derived(s.back ?? end)
  const to = $derived(Math.max(Math.min(end, SHOW), Math.min(end, at + 2)))
  const moves = $derived(s.past.map((p, i) => ({ ...p, i })).slice(Math.max(1, to - SHOW + 1), to + 1))
  const fig = $derived(prefs.v.notation)
  const NAV = $derived<[IconName, string, string, number, boolean][]>([
    ['first', 'Start of the game', 'Home', 0, at <= 0], ['prev', 'Move before', '←', at - 1, at <= 0],
    ['next', 'Move after', '→', at + 1, at >= end], ['last', 'Back to the question', 'End', end, at >= end],
  ])
</script>

{#if end >= 1}
  <div class="before" role="group" aria-label="Moves before this position">
    <span class="nav">{#each NAV as [icon, text, keys, i, off] (icon)}
      <Tip {text} {keys}>{#snippet children(props)}<button {...props} class="quiet small icon" disabled={off || !s.canLook} onclick={() => s.look(i)} aria-label={text}><Icon name={icon} size={17} /></button>{/snippet}</Tip>{/each}</span>
    <span class="mvs">{#each moves as m, k (m.i)}
      <button class="mv" aria-current={m.i === at ? 'true' : undefined} disabled={!s.canLook} onclick={() => s.look(m.i)}>{#if k === 0 || m.no.endsWith('.')}<span class="no">{m.no}</span>{/if}{fmtSan(m.san, fig)}</button>{/each}</span>
  </div>
{/if}

<style>
  .before { display: flex; align-items: center; flex-wrap: wrap; gap: var(--s-1) var(--s-3); min-height: 2rem; margin-left: -0.4rem; }
  .nav { display: flex; }
  .mvs { display: flex; flex-wrap: wrap; gap: 2px; }
  .mv { min-height: 1.75rem; padding: 0 0.45rem; gap: 0.35em; background: transparent; border-radius: 6px; font-weight: 550; font-size: var(--fs-sm); }
  .mv:hover:not(:disabled) { background: var(--tint-2); }
  .mv[aria-current] { background: var(--mark); color: var(--mark-ink); }
  .mv:disabled { opacity: 1; }
  .no { color: var(--faint); font-weight: 450; } .mv[aria-current] .no { color: inherit; opacity: 0.65; }
</style>
