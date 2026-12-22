<script lang="ts">
  import type { Player } from '../stage.svelte'
  import Taken from './Taken.svelte'
  import Face from '../ui/Face.svelte'
  import Title from '../ui/Title.svelte'
  import Flag from '../ui/Flag.svelte'
  import { canEdit, countryOf, editPlayer, titleOf } from '../people.svelte'

  /** A player beside the board: picture, title, name, rating and flag, and under them what they have captured. A new capture drops in. */
  let { player, fen, tray = true }: { player: Player; fen: string; tray?: boolean } = $props()

  const title = $derived(titleOf(player))
  const land = $derived(countryOf(player))
</script>

{#snippet id()}
  <Face {player} size={2.375} />
  <span class="who">
    <span class="line"><Title {title} /><span class="name clip">{player.name}</span>{#if player.rating}<span class="elo">{player.rating}</span>{/if}{#if land}<Flag country={land} />{/if}</span>
    {#if tray}<Taken color={player.color} {fen} />{/if}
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
  .note { margin-left: auto; }
</style>
