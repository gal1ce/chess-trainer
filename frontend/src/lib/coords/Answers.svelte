<script lang="ts">
  import { rise } from '../motion.svelte'

  export type Answer = { target: string; answer: string | null; correct: boolean; ms: number; orientation: 'w' | 'b' }
  /** Answers with their times. `newest`: the last one first, as during a run. `full`: with what was said instead, and the side when a run had both. */
  let { trials, newest = false, full = false }: { trials: Answer[]; newest?: boolean; full?: boolean } = $props()
  const rows = $derived(trials.map((t, no) => ({ t, no })))
  const both = $derived(full && new Set(trials.map(t => t.orientation)).size > 1)
</script>

<ol class:full>
  {#each newest ? rows.toReversed() : rows as { t, no } (no)}
    <li class:bad={!t.correct} in:rise={{ y: 8, ms: 260 }}><b>{t.target}</b><span class="muted small">{(t.ms / 1000).toFixed(1)} s{#if both}, {t.orientation === 'w' ? 'White' : 'Black'}{/if}</span>{#if full && !t.correct}<span class="muted small">{t.answer ? `you: ${t.answer}` : 'missed'}</span>{/if}</li>
  {/each}
</ol>

<style>
  ol { list-style: none; padding: 0; display: grid; grid-template-columns: repeat(auto-fill, minmax(5rem, 1fr)); gap: var(--s-2); }
  .full { grid-template-columns: repeat(auto-fill, minmax(6.5rem, 1fr)); }
  li { display: flex; flex-direction: column; padding: 0.5rem 0.65rem; border-radius: 8px; background: var(--wash-ok); line-height: 1.35; }
  .bad { background: var(--wash-bad); } .bad b { color: var(--c-blunder); }
</style>
