<script lang="ts" generics="T extends string | number">
  import { onMount, type Snippet } from 'svelte'
  import { glideTo } from '../motion.svelte'

  /** One choice out of a few. The thumb slides to the chosen one. */
  let { options, value, onchange, label, small = false, wide = false, item }: {
    options: { v: T; l: string }[]; value: T; onchange: (v: T) => void; label: string; small?: boolean; /** as wide as there is room, all parts alike */ wide?: boolean; item?: Snippet<[{ v: T; l: string }]>
  } = $props()
  let root: HTMLDivElement
  let thumb: HTMLSpanElement
  const place = (instant = false) => glideTo(thumb, root.querySelector<HTMLElement>('[aria-pressed="true"]'), instant)
  onMount(() => {
    const ro = new ResizeObserver(() => place(true))
    ro.observe(root)
    return () => ro.disconnect()
  })
  $effect(() => { value; options; place() })
</script>

<div class="seg" class:small class:wide bind:this={root} role="group" aria-label={label}>
  <span class="thumb" bind:this={thumb} aria-hidden="true"></span>
  {#each options as o (o.v)}
    <button type="button" aria-pressed={value === o.v} onclick={() => onchange(o.v)}>{#if item}{@render item(o)}{:else}{o.l}{/if}</button>
  {/each}
</div>

<style>
  .seg { position: relative; display: inline-flex; background: var(--well); border-radius: var(--r); padding: 2px; box-shadow: var(--sunk); max-width: 100%; overflow-x: auto; scrollbar-width: none; isolation: isolate; }
  .thumb { position: absolute; left: 0; top: 0; z-index: -1; opacity: 0; border-radius: calc(var(--r) - 2px); background: var(--surface); box-shadow: 0 1px 2px rgba(var(--shade-rgb), 0.16); }
  :global([data-mode='dark']) .thumb { background: color-mix(in oklab, var(--surface) 86%, var(--text)); }
  button { flex: none; background: none; min-height: calc(2.25rem - 4px); padding: 0 0.8rem; border-radius: calc(var(--r) - 2px); color: var(--muted); }
  button:hover:not(:disabled) { background: none; color: var(--text); }
  button[aria-pressed='true'] { color: var(--text); }
  @media (max-width: 480px) { button { padding: 0 0.6rem; font-size: var(--fs-sm); } }
  .wide { display: flex; } .wide button { flex: 1 1 auto; }
  .small button { min-height: calc(1.875rem - 4px); padding: 0 0.65rem; font-size: var(--fs-sm); }
</style>
