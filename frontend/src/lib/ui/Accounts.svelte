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
  const main = (n: string) => saveSetting('main_account', n).catch((e: any) => (err = e.message))
  const drop = (n: string) => saveSetting('accounts', list.filter(a => a !== n)).catch((e: any) => (err = e.message))
</script>

<div class="acc">
  {#each list as n (n)}
    <div class="a" transition:unfold><Face player={{ name: n, site: n, color: 'w' }} size={2.25} /><b class="clip">{n}</b><span class="spacer"></span>
      {#if list.length > 1}{#if n === settings.v.main_account}<span class="main"><Icon name="check" size={14} />Main</span>{:else}<button class="quiet" onclick={() => main(n)} aria-label="Make {n} the main account">Make main</button>{/if}{/if}
      <button class="quiet" onclick={() => drop(n)} aria-label="Remove {n}">Remove</button></div>
  {/each}
  <form class="a" onsubmit={(e) => { e.preventDefault(); add() }}>
    <span class="n">{list.length ? 'Add another account' : 'Add an account'}</span>
    <input bind:value={typed} oninput={() => (err = '')} placeholder="Username" aria-label="chess.com username" spellcheck="false" autocomplete="off" autocapitalize="off" />
    <button disabled={busy || !typed.trim()}>{#if busy}<span class="spin"><Icon name="sync" size={15} /></span>{/if}Add</button>
  </form>
  {#if err}<p class="err small" role="alert">{err}</p>{/if}
</div>

<style>
  /* rows as everywhere in Settings: names on the left edge, what can be done on the right one, hairlines between */
  .acc { display: flex; flex-direction: column; }
  .a { display: flex; align-items: center; gap: var(--s-2) var(--s-3); min-height: 3.25rem; padding: var(--s-2) 0; } .a + .a { border-top: var(--hair) solid var(--line); }
  .a > button { flex: none; } .a > .quiet:last-child { margin-right: -0.875rem; }
  .main { display: flex; align-items: center; gap: var(--s-1); flex: none; font-size: var(--fs-sm); font-weight: 550; padding: 0 0.875rem; }
  form { flex-wrap: wrap; } .n { flex: 1 1 9rem; font-weight: 550; } input { flex: 0 1 15rem; min-width: 8rem; }
  .spin { display: inline-flex; }
</style>
