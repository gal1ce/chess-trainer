<script lang="ts">
  import { timeControl } from '../history.svelte'
  import { editPlayer } from '../people.svelte'
  import { rise } from '../motion.svelte'
  import Title from '../ui/Title.svelte'
  import { online as o, type Call } from './online.svelte'

  /** Who has sent the player a challenge on Lichess. A rematch comes the same way. */
  const what = (c: Call) => [c.base ? timeControl(c.inc ? `${c.base}+${c.inc}` : String(c.base)) : 'No clock', c.rated ? 'rated' : 'casual', c.color && `you play ${c.color === 'w' ? 'white' : 'black'}`].filter(Boolean).join(', ')
</script>

{#each o.s.inbox ?? [] as c (c.id)}
  <div class="call" in:rise={{ y: 4, ms: 260 }}>
    <span class="tx"><span class="clip"><Title title={c.title} /> <button class="text" onclick={() => editPlayer({ color: 'b', name: c.name, site: '@' + c.name, rating: c.rating })}>{c.name}</button>{c.rating ? ` (${c.rating})` : ''} {c.rematch ? 'wants a rematch' : 'challenges you'}</span>
      <span class="muted small">{c.fits ? what(c) : 'This kind of game can only be played on lichess.org'}</span></span>
    <button class="quiet" onclick={() => o.do('decline', { id: c.id })} disabled={o.busy}>Decline</button>{#if c.fits}<button class="primary" onclick={() => o.do('accept', { id: c.id })} disabled={o.busy}>Accept</button>{/if}
  </div>
{/each}

<style>
  .call { display: flex; align-items: center; gap: var(--s-2); min-width: 0; } .tx { flex: 1; min-width: 0; display: flex; flex-direction: column; gap: 2px; } .text { font-weight: 600; }
</style>
