<script lang="ts">
  import { api } from '../api'
  import { saveSetting, settings } from '../stores.svelte'
  import { flip } from 'svelte/animate'
  import { dndzone, TRIGGERS } from 'svelte-dnd-action'
  import Face from './Face.svelte'
  import Icon from '../Icon.svelte'

  /** The player's chess.com accounts. A name is looked up before it is taken, so a typo is noticed here and not as
   *  "no games" later. They are dragged into order (or moved with Space and the arrow keys); the first is the main one. `add` can be called from outside: a name that was typed but not added yet still counts. */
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
  // while a row is held the order on screen is its own; it is saved when the row is put down
  const FLIP = 190
  type Row = { id: string; n: string }
  let rows = $state.raw<Row[]>([]), dragging = $state(false)
  $effect(() => { const l = list; if (!dragging) rows = l.map(n => ({ id: n, n })) })
  async function order() {
    const now = rows.map(r => r.n)
    err = ''
    try { if (now.join() !== list.join()) await saveSetting('accounts', now) } catch (e: any) { err = e.message } finally { if (now.join() === rows.map(r => r.n).join()) dragging = false }
  }
  const lift = (el?: HTMLElement) => el?.classList.add('held')
  const drop = (n: string) => saveSetting('accounts', list.filter(a => a !== n)).catch((e: any) => (err = e.message))
</script>

<div class="acc">
  <div class="zone" aria-label="Your accounts, the main one first" use:dndzone={{ items: rows, flipDurationMs: FLIP, dragDisabled: list.length < 2, dropTargetStyle: {}, delayTouchStart: true, transformDraggedElement: lift }} onconsider={(e) => { dragging = e.detail.info.trigger !== TRIGGERS.DRAG_STOPPED; rows = e.detail.items }} onfinalize={(e) => { rows = e.detail.items; order() }}>
    {#each rows as r, i (r.id)}
      <div class="a" class:many={list.length > 1} aria-label={r.n} animate:flip={{ duration: FLIP }}>
        {#if list.length > 1}<span class="grip"><Icon name="grip" size={18} /></span>{/if}<Face player={{ name: r.n, site: r.n, color: 'w' }} size={2.25} /><b class="clip">{r.n}</b>
        {#if i === 0 && list.length > 1}<span class="main" role="img" aria-label="Main account" title="Main account"><Icon name="crown" size={18} /></span>{/if}<span class="spacer"></span>
        <button class="quiet" onclick={() => drop(r.n)} aria-label="Remove {r.n}">Remove</button></div>
    {/each}
  </div>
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
  .zone { display: flex; flex-direction: column; } .zone:empty { display: none; } .zone + form { border-top: var(--hair) solid var(--line); } .zone:empty + form { border-top: 0; }
  .many { cursor: grab; outline: 0; } .many:focus-visible { outline: 2px solid var(--focus, currentColor); outline-offset: 2px; }
  .grip { display: grid; flex: none; margin: 0 -0.35rem 0 -0.3rem; color: var(--muted); opacity: 0.6; transition: opacity var(--t-out) var(--soft); } .many:hover .grip { opacity: 1; }
  .main { display: grid; flex: none; color: var(--c-inaccuracy); animation: pop-in var(--t-out) var(--out); }
  /* the row in the hand lies over the others */
  :global(.a.held) { cursor: grabbing; background: var(--raised); border-top-color: transparent !important; border-radius: var(--r); box-shadow: var(--float); outline: 0 !important; }
  form { flex-wrap: wrap; } .n { flex: 1 1 9rem; font-weight: 550; } input { flex: 0 1 15rem; min-width: 8rem; }
  .spin { display: inline-flex; }
</style>
