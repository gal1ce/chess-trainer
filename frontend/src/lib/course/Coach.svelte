<script lang="ts">
  import type { Snippet } from 'svelte'
  import { animate } from 'motion'
  import Face from '../ui/Face.svelte'
  import { dur, rise } from '../motion.svelte'
  import Title from '../ui/Title.svelte'
  import Flag from '../ui/Flag.svelte'
  import { COACH, seat, type Person } from './cast'

  /** The coach and what she says. A new key is a new sentence; mood moves her head: a nod or a shake. */
  let { key, mood = '', who = COACH, children }: { key: unknown; mood?: 'yes' | 'no' | ''; who?: Person; children: Snippet } = $props()
  let head: HTMLElement | undefined = $state()
  $effect(() => {
    key
    if (!head || !mood || !dur(1)) return
    animate(head, mood === 'yes' ? { y: [0, 5, -2, 3, 0] } : { x: [0, -5, 5, -3, 0] }, { duration: dur(480) / 1000 })
  })
</script>

<div class="coach">
  <span class="head" bind:this={head}><Face player={seat(who, 'b')} size={3.25} /></span>
  <div class="bubble" class:no={mood === 'no'} class:yes={mood === 'yes'}><span class="who"><Title title={who.title} /><b>{who.name}</b><Flag country={who.country} /></span>{#key key}<div class="words" in:rise={{ y: 5, ms: 280 }}>{@render children()}</div>{/key}</div>
</div>

<style>
  .coach { display: flex; align-items: flex-start; gap: 0.875rem; max-width: 36rem; }
  .head { flex: none; }
  .bubble { position: relative; flex: 1; min-width: 0; padding: 0.625rem 0.9375rem 0.75rem; border-radius: 4px 14px 14px 14px; background: var(--tint-2); transition: background-color var(--t-out) var(--soft); }
  .bubble::before { content: ''; position: absolute; top: 0; left: -8px; width: 9px; height: 12px; background: inherit; clip-path: polygon(100% 0, 100% 100%, 0 0); }
  .bubble.no { background: var(--wash-bad); } .bubble.yes { background: var(--wash-ok); }
  .bubble.no::before, .bubble.yes::before { background: inherit; }
  .who { display: flex; align-items: center; gap: 0.4em; margin-bottom: 2px; font-size: var(--fs-sm); color: var(--muted); }
  .words { font-size: var(--fs-lg); line-height: 1.5; text-wrap: pretty; } .words :global(p) { margin: 0; } .words :global(p + p) { margin-top: var(--s-1); }
</style>
