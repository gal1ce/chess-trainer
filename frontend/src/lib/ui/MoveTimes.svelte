<script lang="ts">
  import { clockText } from '../history.svelte'

  /** The time of both moves of a row, White's above: a bar as long as the thinking, against the longest of the game. */
  let { each, longest }: { each: (number | null | undefined)[]; longest: number } = $props()
</script>

<span class="ts">{#each each as t}<span class="t">{#if t != null}<i style:width="{Math.max(1.5, (t / Math.max(1, longest)) * 26)}px"></i><span>{t < 60 ? `${t.toFixed(1)}s` : clockText(t)}</span>{/if}</span>{/each}</span>

<style>
  .ts { width: 4.6rem; display: grid; }
  .t { height: 0.75rem; display: grid; grid-template-columns: 1fr 2.4rem; align-items: center; justify-items: end; gap: 5px; font-size: var(--fs-xs); color: var(--muted); }
  .t > span { justify-self: start; } i { height: 7px; border-radius: 1.5px; background: var(--text); } .t:last-child i { background: color-mix(in oklab, var(--muted) 62%, var(--surface)); }
</style>
