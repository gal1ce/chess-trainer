<script lang="ts">
  import Flag from '../ui/Flag.svelte'
  import Title from '../ui/Title.svelte'
  import { canEdit, countryOf, editPlayer, hasProfile, titleOf } from '../people.svelte'
  import type { Player } from '../stage.svelte'

  /** Title, name and flag of a player at the board. Only the name answers the pointer: the player's own opens their profile,
   *  another one their profile, or the window with their title and photo. */
  let { player }: { player: Player } = $props()
  const land = $derived(countryOf(player))
</script>

<Title title={titleOf(player)} />
{#if player.me && !player.anon}<a class="name clip" href="#/profile" title="Your profile">{player.name}</a>
{:else if canEdit(player)}<button class="name clip" onclick={() => editPlayer(player)} title={hasProfile(player) ? 'See the profile' : 'Title and photo'}>{player.name}</button>
{:else}<span class="name clip">{player.name}</span>{/if}
{#if land}<Flag country={land} />{/if}

<style>
  .name { display: block; min-width: 0; min-height: 0; padding: 0; background: none; border-radius: 3px; color: inherit; font: inherit; font-weight: 650; text-align: left; }
  a, button { text-decoration: underline transparent 1.5px; text-underline-offset: 0.2em; transition: text-decoration-color var(--t-out) var(--soft); }
  a:hover, button.name:hover:not(:disabled) { background: none; text-decoration-color: currentColor; transition-duration: var(--t-in); } button.name:active:not(:disabled) { scale: 1; }
</style>
