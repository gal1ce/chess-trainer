<script lang="ts">
  import type { Snippet } from 'svelte'
  import Face from '../ui/Face.svelte'
  import { prefs } from '../theme.svelte'
  import type { Player, StageProps } from '../stage.svelte'
  import Clock from './Clock.svelte'
  import Name from './Name.svelte'
  import Taken from './Taken.svelte'

  /** A player at their end of the panel beside the board: picture, name, rating, what they have captured, and the clock.
   *  Used where the panel is as high as the board; elsewhere the names stand above and below the board (Strip). */
  let { p, at, tools }: { p: StageProps; at: 'top' | 'bottom'; tools?: Snippet } = $props()
  const x = $derived(p[at])
</script>

{#snippet id(x: Player)}
  <Face player={x} size={4.25} />
  <span class="tx">
    <span class="line"><Name player={x} /></span>
    {#if x.rating}<span class="line sub">{x.rating}</span>{/if}
    {#if p.tray !== false && prefs.v.showTaken}<Taken color={x.color} fen={p.fen} />{/if}
  </span>
{/snippet}

<div class="seat {at}">
  {#if x}
    <span class="id">{@render id(x)}</span>
    <span class="spacer"></span>
    {@render tools?.()}
    {#if p.clocks && prefs.v.showClock}<Clock clocks={p.clocks} color={x.color} big={at === 'top' ? 'up' : 'down'} />{/if}
  {/if}
</div>

<style>
  .seat { display: flex; align-items: center; gap: var(--s-2); min-width: 0; padding: calc(var(--in) - 0.375rem) var(--in) calc(var(--in) - 0.375rem) calc(var(--in) - 0.375rem); }
  .id { flex: 0 1 auto; min-width: 0; display: flex; align-items: center; gap: 0.875rem; padding: 0.375rem; }
  /* from the top edge of the picture down, so both names stand alike whatever is under them */
  .tx { --tk: 1.25rem; align-self: flex-start; display: flex; flex-direction: column; min-width: 0; }
  .line { display: flex; align-items: center; gap: 0.45rem; min-width: 0; font-size: var(--fs-lg); line-height: 1.45rem; }
  .sub { color: var(--muted); }
</style>
