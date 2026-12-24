<script lang="ts">
  import type { Player } from '../stage.svelte'
  import { rise } from '../motion.svelte'
  import Num from '../ui/Num.svelte'

  /** The rating beside a name. When a game has changed it, it counts to the new one, and what was won or lost stands behind it. */
  let { player }: { player: Player } = $props()
  const was = $derived(parseInt(String(player.rating))), unsure = $derived(String(player.rating).endsWith('?') ? '?' : '')
</script>

{#if player.gain != null}
  <span><Num from={was} value={was + player.gain} />{unsure}</span>
  <b class:up={player.gain > 0} class:down={player.gain < 0} in:rise={{ y: 4, ms: 300 }}>{player.gain < 0 ? '−' : '+'}{Math.abs(player.gain)}</b>
{:else}<span>{player.rating}</span>{/if}

<style>
  span { font-variant-numeric: tabular-nums; } b { font-weight: 650; font-variant-numeric: tabular-nums; }
  .up { color: var(--c-win); } .down { color: var(--c-loss); }
</style>
