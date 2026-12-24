<script lang="ts">
  import { onMount } from 'svelte'
  import { api } from '../api'
  import Title from '../ui/Title.svelte'
  import { online as o, type Friend } from './online.svelte'

  /** Whom to challenge: a name, or one of those the player follows on Lichess, who is there first. */
  let all = $state.raw<Friend[] | null>(null)
  onMount(() => {
    if (!o.s.more) return
    const get = () => api.get<Friend[]>('/api/online/friends').then(x => (all = x), () => (all ??= []))
    get()
    const t = setInterval(get, 30_000)
    return () => clearInterval(t)
  })
  const shown = $derived((all ?? []).filter(f => f.name.toLowerCase().includes(o.friend.trim().toLowerCase()) || f.name === o.friend))
</script>

<div class="who">
  <input bind:value={o.friend} placeholder="Name on Lichess" aria-label="Name on Lichess" maxlength="30" spellcheck="false" autocomplete="off" />
  {#if shown.length}<ul>{#each shown as f (f.name)}<li><button class="quiet" aria-pressed={f.name === o.friend} onclick={() => (o.friend = f.name)}><i class:on={f.online}></i><span class="clip"><Title title={f.title} /> {f.name}</span><span class="muted small">{f.rapid ?? ''}</span><span class="spacer"></span><span class="muted small">{f.playing ? 'Playing' : f.online ? 'Online' : ''}</span></button></li>{/each}</ul>
  {:else if o.s.more && all && !all.length}<p class="muted small">You follow nobody on Lichess yet. You can follow somebody from their profile.</p>{/if}
</div>

<style>
  .who { display: flex; flex-direction: column; gap: var(--s-2); } input { width: 100%; }
  ul { list-style: none; margin: 0 -0.5rem; padding: 0; max-height: 9.5rem; overflow: auto; } li button { width: 100%; justify-content: flex-start; gap: 0.55rem; padding-inline: 0.5rem; font-weight: 500; } li button[aria-pressed='true'] { background: var(--tint-2); }
  i { flex: none; width: 0.5rem; height: 0.5rem; border-radius: 50%; background: var(--tint-3); } i.on { background: var(--mark); }
</style>
