<script lang="ts">
  import { piece } from '../art.svelte'
  import type { Player } from '../stage.svelte'
  import Face from '../ui/Face.svelte'
  import Title from '../ui/Title.svelte'
  import Flag from '../ui/Flag.svelte'
  import { canEdit, countryOf, editPlayer, titleOf } from '../people.svelte'

  /** A player beside the board: picture, title, name, rating and flag, and under them what they have captured. A new capture drops in. */
  let { player, fen, tray = true }: { player: Player; fen: string; tray?: boolean } = $props()

  const HAVE: Record<string, number> = { p: 8, n: 2, b: 2, r: 2, q: 1 }
  const VALUE: Record<string, number> = { p: 1, n: 3, b: 3, r: 5, q: 9 }
  const ORDER = ['p', 'n', 'b', 'r', 'q']
  const title = $derived(titleOf(player))
  const land = $derived(countryOf(player))
  const white = $derived(player.color === 'w')
  const counts = $derived.by(() => {
    const c: Record<string, number> = {}
    for (const ch of fen.split(' ')[0]) if (/[pnbrq]/i.test(ch)) c[ch] = (c[ch] ?? 0) + 1
    return c
  })
  const taken = $derived(ORDER.flatMap(k => Array(Math.max(0, HAVE[k] - (counts[white ? k : k.toUpperCase()] ?? 0))).fill(k) as string[]))
  const ahead = $derived((white ? 1 : -1) * ORDER.reduce((m, k) => m + VALUE[k] * ((counts[k.toUpperCase()] ?? 0) - (counts[k] ?? 0)), 0))
</script>

{#snippet id()}
  <Face {player} size={2.375} />
  <span class="who">
    <span class="line"><Title {title} /><span class="name clip">{player.name}</span>{#if player.rating}<span class="elo">{player.rating}</span>{/if}{#if land}<Flag country={land} />{/if}</span>
    {#if tray}<span class="fold" class:open={taken.length > 0 || ahead > 0}><span class="tray {player.color}" role="img" aria-label="{taken.length} pieces captured{ahead > 0 ? `, ${ahead} ahead` : ''}">
      {#each taken as k, i (k + i)}<img class:gap={i > 0 && taken[i - 1] !== k} src={piece((white ? 'b' : 'w') + k.toUpperCase())} alt="" />{/each}
      {#if ahead > 0}<b>+{ahead}</b>{/if}
    </span></span>{/if}
  </span>
{/snippet}
{#if canEdit(player)}<button class="id" onclick={() => editPlayer(player)} title="Title and photo">{@render id()}</button>{:else}<span class="id">{@render id()}</span>{/if}
{#if player.note}<span class="note muted small">{player.note}</span>{/if}

<style>
  /* the hover tone reaches a little past the words; the picture stays on the edge of the board */
  .id { display: flex; align-items: center; justify-content: flex-start; min-height: 0; min-width: 0; padding: 0 0.6rem 0 0; gap: 0.6rem; background: none; border-radius: 6.5px; font-weight: 400; text-align: left; }
  button.id:hover:not(:disabled) { background: var(--tint-2); } .id:active:not(:disabled) { scale: 1; }
  .who { display: flex; flex-direction: column; min-width: 0; }
  .line { display: flex; align-items: center; gap: 0.4rem; min-width: 0; font-size: var(--fs-lg); line-height: 1.25rem; }
  .name { font-weight: 650; } .elo { color: var(--muted); }
  /* nothing captured yet: the name stands in the middle of the picture, and moves up when the first piece falls */
  .fold { display: grid; grid-template-rows: 0fr; transition: grid-template-rows var(--t-move) var(--out); } .fold.open { grid-template-rows: 1fr; }
  .tray { display: flex; align-items: center; min-height: 0; overflow: hidden; }
  .tray img { width: 1.125rem; height: 1.125rem; margin-left: -0.5rem; animation: drop var(--t-move) var(--out); }
  .tray img:first-child { margin-left: -0.1rem; } .tray img.gap { margin-left: -0.1rem; }
  @keyframes drop { from { translate: 0 -0.7rem; opacity: 0; scale: 1.3; } }
  /* black pieces need an edge on a dark ground */
  :global([data-mode='dark']) .tray.w img { filter: drop-shadow(0 0 0.5px #fff) drop-shadow(0 0 0.5px #fff) drop-shadow(0 0 0.5px rgba(255, 255, 255, 0.7)); }
  .tray b { margin-left: 0.4rem; font-size: var(--fs-sm); font-weight: 600; color: var(--muted); }
  .note { margin-left: auto; }
</style>
