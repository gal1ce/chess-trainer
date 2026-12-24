<script lang="ts">
  import { api } from '../api'
  import { crowd, type Crowd } from '../art.svelte'

  /** A folder on this computer: opponents without a picture of their own get one out of it. */
  let err = $state(''), busy = $state(false), text = $state('')
  const c = $derived(crowd.v)
  async function set(what: 'ask' | 'mix' | 'folder', dir?: string) {
    err = ''; busy = true
    try { crowd.v = await api.post<Crowd>(`/api/crowd/${what}`, { dir }); text = '' } catch (e: any) { err = e.message }
    busy = false
  }
  const SOME = ['a1', 'b2', 'c3', 'd4', 'e5', 'f6', 'a7']
</script>

<div class="top"><span class="n">A folder of your own<span class="help">{c.dir ? c.n ? `${c.n.toLocaleString('en')} ${c.n === 1 ? 'picture' : 'pictures'} in ${c.dir}` : `Nothing can be read in ${c.dir} right now.` : 'Opponents without a picture get a random one out of it. Without a folder they have a plain outline.'}</span></span>
  <span class="row">{#if c.dir}<button class="quiet" onclick={() => set('folder', '')} disabled={busy}>Remove</button>{/if}{#if c.ask}<button onclick={() => set('ask')} disabled={busy}>{c.dir ? 'Another folder' : 'Choose a folder'}</button>{/if}</span></div>
{#if !c.ask}<form class="row" onsubmit={(e) => { e.preventDefault(); set('folder', text) }}><input aria-label="Where the folder is" placeholder="~/Pictures/faces" spellcheck="false" autocomplete="off" bind:value={text} /><button disabled={busy || !text.trim()}>Use it</button></form>{/if}
{#if c.v}<div class="some"><span class="pics" aria-hidden="true">{#each SOME as s (s + c.v)}<img src="/api/crowd/n-{s}?v={c.v}" alt="" />{/each}</span><button onclick={() => set('mix')} disabled={busy}>Mix again</button></div>
  <p class="help">Everybody keeps the same picture until you mix again. Those with a photo on chess.com, or one from you, keep that.</p>{/if}
{#if err}<p class="err small" role="alert">{err}</p>{/if}

<style>
  .top, .some { display: flex; align-items: center; flex-wrap: wrap; gap: var(--s-2) var(--s-4); min-height: 3.25rem; padding: var(--s-2) 0; } .some { justify-content: space-between; }
  .n { flex: 1 1 9rem; min-width: 0; font-weight: 550; line-height: 1.4; overflow-wrap: anywhere; }
  .help { display: block; font-size: var(--fs-sm); font-weight: 400; line-height: 1.45; color: var(--muted); max-width: 72ch; }
  .pics { display: flex; flex-wrap: wrap; gap: 6px; } img { width: 3rem; height: 3rem; border-radius: 0.5rem; object-fit: cover; background: var(--tint-2); }
  form input { flex: 1 1 14rem; min-width: 0; }
</style>
