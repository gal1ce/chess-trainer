<script lang="ts">
  import person from '@phosphor-icons/core/assets/fill/user-fill.svg?raw'
  import { lookUp, photoOf } from '../people.svelte'
  import type { Player } from '../stage.svelte'

  /** The picture of a player. Without one: a drawn face for a bot, an outline for a person. */
  let { player, size = 1.625 }: { player: Player; size?: number } = $props()
  const src = $derived(photoOf(player))
  let bad = $state('')
  // going down a list of games passes many names: only the one you stop at is looked up
  $effect(() => { const n = player?.site; if (!n) return; const t = setTimeout(() => lookUp(n), 180); return () => clearTimeout(t) })
  // the drawings are loaded with the first bot that needs one
  let drawn = $state('')
  $effect(() => { const s = player?.bot && !src ? player.face || player.bot : ''; if (!s) { drawn = ''; return } let on = true; import('./faces').then(m => { if (on) drawn = m.face(s) }, () => {}); return () => { on = false } })
</script>

<span class="face" style:width="{size}rem" style:height="{size}rem" style:border-radius="{Math.min(0.75, size * 0.17)}rem" aria-hidden="true">
  {#if src && bad !== src}{#key src}<img class="ph" {src} alt="" decoding="async" onerror={() => (bad = src)} />{/key}
  {:else if player?.bot}{#if drawn}<img class="ph" src={drawn} alt="" />{/if}
  {:else}<span class="no">{@html person}</span>{/if}
</span>

<style>
  .face { flex: none; display: block; overflow: hidden; background: var(--tint-2); }
  img { width: 100%; height: 100%; }
  .ph { object-fit: cover; animation: ph var(--t-out) var(--soft); }
  @keyframes ph { from { opacity: 0; } }
  .no { display: grid; place-items: end center; height: 100%; background: var(--tint-3); color: var(--muted); } .no :global(svg) { display: block; width: 86%; height: 86%; margin-bottom: -7%; fill: currentColor; }
</style>
