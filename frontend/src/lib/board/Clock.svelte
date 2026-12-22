<script lang="ts">
  import { clockText } from '../history.svelte'
  import type { Clocks } from '../stage.svelte'

  /** What a player has left. The one whose turn it is stands out; little time left is red. */
  let { clocks, color, big = '' }: { clocks: Clocks; color: 'w' | 'b'; big?: '' | 'up' | 'down' } = $props()
  const left = $derived(clocks.left(color)), on = $derived(clocks.turn === color)
</script>

{#if left != null}<span class="clk" class:big={!!big} class:down={big === 'down'} class:on class:low={on && left < (clocks.low ?? 0)} role="timer" aria-label="{color === 'w' ? 'White' : 'Black'} has {clockText(left)}"><span class="ds" aria-hidden="true">{#each clockText(left) as ch}<span class:d={ch >= '0' && ch <= '9'}>{ch}</span>{/each}</span>{#if big && clocks.base}<i style:scale="{Math.min(1, left / clocks.base)} 1"></i>{/if}</span>{/if}

<style>
  .clk { flex: none; min-width: 5.25rem; height: 2.125rem; padding: 0 0.7rem; display: grid; align-items: center; justify-items: end; border-radius: var(--r); background: var(--tint-2); color: var(--muted); font-size: 1.1875rem; font-weight: 640; transition: background-color var(--t-out) var(--soft), color var(--t-out) var(--soft); }
  .big { position: relative; overflow: hidden; min-width: 7rem; height: 3.25rem; justify-items: center; font-size: 1.75rem; border-radius: var(--r-lg); }
  /* how much of the time is left; both lie on the line between the clocks */
  .big i { position: absolute; left: 0; right: 0; bottom: 0; height: 3px; background: var(--c-best); transform-origin: left; opacity: 0.55; } .down i { bottom: auto; top: 0; } .on i { opacity: 1; } .low i { background: rgba(255, 255, 255, 0.75); }
  /* every digit in a place of the same width, so a running clock does not shake; the typeface's own tabular figures look like a typewriter's */
  .ds { display: flex; } .d { width: 0.645em; text-align: center; }
  .on { background: var(--text); color: var(--surface); transition-duration: var(--t-in); }
  .low { background: rgb(220, 54, 62); color: #fff; }
  @media (max-width: 820px) { .clk:not(.big) { min-width: 4.5rem; padding: 0 0.5rem; } }
</style>
