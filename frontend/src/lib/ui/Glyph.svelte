<script lang="ts">
  /** !!, !, ?!, ? and ?? as drawn shapes: a font would give each its own height and never quite centre them. */
  let { text }: { text: string } = $props()
  const STEP = 6.3
  const at = $derived([...text].map((c, i) => ({ c, x: 12 + (i - (text.length - 1) / 2) * (text.includes('?') && text.length > 1 ? 7.6 : STEP) })))
  const two = $derived(text.length > 1)
</script>

<svg viewBox="0 0 24 24" aria-hidden="true">
  {#each at as g, i}
    <g class="g{i}" transform="translate({g.x} 12)">
      {#if g.c === '!'}<path d="M-1.5 -7.6H1.5A.75 .75 0 0 1 2.25 -6.8L1.85 1.7A.7 .7 0 0 1 1.15 2.4H-1.15A.7 .7 0 0 1 -1.85 1.7L-2.25 -6.8A.75 .75 0 0 1 -1.5 -7.6Z" /><rect x="-1.95" y="3.9" width="3.9" height="3.7" rx="0.75" />
      {:else}<g transform="scale({two ? 0.92 : 1.04} 1)"><path class="q" d="M-3.1 -3.7C-3 -5.3 -1.8 -6.1 0 -6.1C2 -6.1 3.2 -5 3.2 -3.4C3.2 -0.9 0.05 -1 0.05 2.3" stroke-width={two ? 3.1 : 3.3} /><rect x="-1.85" y="3.9" width="3.7" height="3.7" rx="0.75" /></g>{/if}
    </g>
  {/each}
</svg>

<style>
  svg { display: block; width: 100%; height: 100%; overflow: visible; fill: currentColor; }
  .q { fill: none; stroke: currentColor; stroke-linejoin: round; }
</style>
