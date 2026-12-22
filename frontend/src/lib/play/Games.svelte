<script lang="ts">
  import { dayName, history, how, timeControl } from '../history.svelte'

  /** What there has been between the player and a bot, the newest first. */
  let { bot, name, max = 6 }: { bot: string; name: string; max?: number } = $props()
  const all = $derived(history.games.filter(g => g.bot === bot))
  const n = (r: string) => all.filter(g => g.result === r).length
  const SAY = { win: 'Won', loss: 'Lost', draw: 'Draw' } as Record<string, string>
</script>

{#if all.length}
  <div class="top"><h2>You and {name}</h2><span class="muted">{[n('win') && `${n('win')} won`, n('draw') && `${n('draw')} drawn`, n('loss') && `${n('loss')} lost`].filter(Boolean).join(', ')}</span></div>
  <ul>{#each all.slice(0, max) as g (g.id)}<li><a href="#/game/{g.id}"><b class="res-{g.result}">{SAY[g.result]}</b><span class="muted clip">{how(g.termination)}</span><span class="spacer"></span><span class="muted small">{g.time_control ? `${timeControl(g.time_control)}, ` : ''}{dayName(g.end_time)}</span></a></li>{/each}</ul>
{/if}

<style>
  .top { display: flex; align-items: baseline; gap: var(--s-3); }
  ul { list-style: none; margin: calc(-1 * var(--s-2)) -0.75rem 0; padding: 0; }
  a { display: flex; align-items: center; gap: 0.5rem; min-height: 2.25rem; padding: 0 0.75rem; border-radius: 7px; color: inherit; text-decoration: none; transition: background-color var(--t-out) var(--soft); }
  a:hover { background: var(--tint); transition-duration: var(--t-in); } b { font-weight: 600; }
</style>
