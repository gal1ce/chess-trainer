<script lang="ts">
  import type { Player } from '../stage.svelte'
  import Taken from './Taken.svelte'
  import Face from '../ui/Face.svelte'
  import Name from './Name.svelte'
  import Rating from './Rating.svelte'

  /** A player beside the board: picture, title, name, flag and rating, and under them what they have captured. A new capture drops in. */
  let { player, fen, tray = true }: { player: Player; fen: string; tray?: boolean } = $props()
</script>

{#snippet id()}
  <Face {player} size={2.375} />
  <span class="who" class:kept={tray}>
    <span class="line"><Name {player} />{#if player.rating}<span class="elo"><Rating {player} /></span>{/if}</span>
    {#if tray}<Taken color={player.color} {fen} />{/if}
  </span>
{/snippet}
<span class="id">{@render id()}</span>
{#if player.note}<span class="note muted small">{player.note}</span>{/if}

<style>
  .id { display: flex; align-items: center; min-width: 0; gap: 0.6rem; }
  .who { display: flex; flex-direction: column; min-width: 0; }
  .line { display: flex; align-items: center; gap: 0.4rem; min-width: 0; font-size: var(--fs-lg); line-height: 1.25rem; }
  .elo { display: flex; gap: 0.35rem; color: var(--muted); }
  /* the name always stands at the top: the line under it is kept for captured pieces, also while there are none */
  .kept { min-height: 2.5rem; }
  /* on a phone the captured pieces stay in one line, closer together */
  @media (max-width: 480px) { .who { --tk: 0.8rem; } .who :global(.tray) { flex-wrap: nowrap; column-gap: 0.15rem; } .who :global(.tray i + i) { margin-left: -0.15rem; } }
  .note { margin-left: auto; }
</style>
