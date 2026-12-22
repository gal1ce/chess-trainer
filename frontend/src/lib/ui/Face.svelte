<script lang="ts">
  import { piece } from '../art.svelte'
  import { lookUp, photoOf } from '../people.svelte'
  import type { Player } from '../stage.svelte'

  /** The picture of a player. Without one: a piece on a square of the board, always the same for the same name. */
  let { player, size = 1.625 }: { player: Player; size?: number } = $props()
  const src = $derived(photoOf(player))
  let bad = $state('')
  // going down a list of games passes many names: only the one you stop at is looked up
  $effect(() => { const n = player?.site; if (!n) return; const t = setTimeout(() => lookUp(n), 180); return () => clearTimeout(t) })
  const stand = $derived.by(() => {
    let h = 7
    for (const c of player.bot ?? player.name.toLowerCase()) h = (h * 31 + c.charCodeAt(0)) >>> 0
    return player.color + 'NBRQKP'[h % 6]
  })
</script>

<span class="face" style:width="{size}rem" style:height="{size}rem" style:border-radius="{Math.min(0.75, size * 0.17)}rem" aria-hidden="true">
  {#if src && bad !== src}{#key src}<img class="ph" {src} alt="" onerror={() => (bad = src)} />{/key}
  {:else}<img class="pc {player.color}" src={piece(stand)} alt="" />{/if}
</span>

<style>
  .face { flex: none; display: block; overflow: hidden; background: var(--tint-2); }
  img { width: 100%; height: 100%; }
  .ph { object-fit: cover; animation: ph var(--t-out) var(--soft); }
  @keyframes ph { from { opacity: 0; } }
  .pc { padding: 5%; background: var(--sq-dark); } .pc.b { background: var(--sq-light); }
</style>
