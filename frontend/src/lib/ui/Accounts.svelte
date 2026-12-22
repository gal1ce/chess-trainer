<script lang="ts">
  import { api } from '../api'
  import { saveSetting, settings } from '../stores.svelte'
  import { unfold } from '../motion.svelte'
  import Face from './Face.svelte'
  import Icon from '../Icon.svelte'

  /** The player's chess.com accounts. A name is looked up before it is taken, so a typo is noticed here and not as
   *  "no games" later. `add` can be called from outside: a name that was typed but not added yet still counts. */
  let { typed = $bindable('') }: { typed?: string } = $props()
  const list = $derived(settings.v.accounts as string[])
  let busy = $state(false), err = $state('')

  export async function add(): Promise<boolean> {
    const n = typed.trim().replace(/^.*\/member\//i, '').replace(/[/@\s]+/g, '')      // the address of a profile is fine too
    if (!n || busy) return !n
    err = ''
    if (list.some(a => a.toLowerCase() === n.toLowerCase())) { typed = ''; return true }
    busy = true
    try {
      if (!(await api.get(`/api/people/${encodeURIComponent(n)}/exists`)).exists) { err = `chess.com has no player called ${n}.`; return false }
      await saveSetting('accounts', [...list, n])
      typed = ''
      return true
    } catch (e: any) { err = e.message; return false } finally { busy = false }
  }
  const drop = (n: string) => saveSetting('accounts', list.filter(a => a !== n)).catch((e: any) => (err = e.message))
</script>

<div class="acc">
  {#each list as n (n)}
    <div class="a" transition:unfold><Face player={{ name: n, site: n, color: 'w' }} size={2.25} /><b class="clip">{n}</b><span class="spacer"></span>
      <button class="quiet" onclick={() => drop(n)} aria-label="Remove {n}">Remove</button></div>
  {/each}
  <form onsubmit={(e) => { e.preventDefault(); add() }}>
    <input bind:value={typed} oninput={() => (err = '')} placeholder={list.length ? 'Another username' : 'Username'} aria-label="chess.com username" spellcheck="false" autocomplete="off" autocapitalize="off" />
    <button disabled={busy || !typed.trim()}>{#if busy}<span class="spin"><Icon name="sync" size={15} /></span>{/if}Add</button>
  </form>
  {#if err}<p class="err small" role="alert">{err}</p>{/if}
</div>

<style>
  .acc { display: flex; flex-direction: column; gap: var(--s-2); }
  .a { display: flex; align-items: center; gap: var(--s-3); min-height: 2.75rem; }
  form { display: flex; gap: var(--s-2); } input { flex: 1; min-width: 0; max-width: 22rem; }
  .spin { display: inline-flex; }
</style>
