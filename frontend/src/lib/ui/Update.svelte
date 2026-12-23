<script lang="ts">
  import { Dialog } from 'bits-ui'
  import { onMount } from 'svelte'
  import { close, greet, install, update } from '../update.svelte'

  /** A newer version, told when the app is opened: update, not now, or never this one. */
  onMount(() => { greet() })
  const u = $derived(update.v)
  /** the notes of the release are Markdown: list items, headings and lines are enough */
  const notes = $derived((u?.latest?.notes ?? '').split('\n').map(l => l.trim()).filter(Boolean).map(l => {
    const m = /^(#{1,6}|[-*+])\s+(.*)$/.exec(l)
    return { kind: !m ? 'p' : m[1][0] === '#' ? 'h' : 'li', text: (m?.[2] ?? l).replace(/\*\*|`/g, '').replace(/\[([^\]]+)\]\([^)]+\)/g, '$1') }
  }))
</script>

<Dialog.Root bind:open={() => update.open && !update.page && !!u?.latest, (v) => { if (!v) close('later') }}>
  <Dialog.Portal>
    <Dialog.Overlay class="jump-veil" />
    <Dialog.Content class="card" onOpenAutoFocus={(e) => { e.preventDefault(); document.querySelector<HTMLElement>('.up .primary')?.focus() }}>
      {#if u?.latest}
        <div class="up">
          <header><Dialog.Title class="card-h">Lossless {u.latest.version}</Dialog.Title><Dialog.Description class="muted">A new version is ready. You have {u.current}.</Dialog.Description></header>
          {#if notes.length}<div class="notes">{#each notes as n}{#if n.kind === 'h'}<h3>{n.text}</h3>{:else}<p class:li={n.kind === 'li'}>{n.text}</p>{/if}{/each}</div>{/if}
          {#if update.err}<p class="err" role="alert">{update.err}</p>{/if}
            {#if u.reason}<p class="muted">{u.reason}</p>{/if}
            <div class="row foot">
              <button class="quiet skip" onclick={() => close('skip')}>Skip this version</button><span class="spacer"></span>
              <button onclick={() => close('later')}>Not now</button>
              {#if u.reason}<a class="btn primary" href={u.latest.page} target="_blank" rel="noreferrer">Download page</a>
              {:else}<button class="primary" disabled={update.busy} onclick={install}>{update.err ? 'Try again' : 'Update now'}</button>{/if}
            </div>
        </div>
      {/if}
    </Dialog.Content>
  </Dialog.Portal>
</Dialog.Root>

<style>
  .up { display: flex; flex-direction: column; gap: var(--s-4); padding: var(--s-5); }
  header { display: flex; flex-direction: column; gap: var(--s-1); }
  .notes { display: flex; flex-direction: column; gap: var(--s-2); max-height: 40dvh; overflow: auto; line-height: 1.5; }
  h3 { font-size: 1em; font-weight: 640; } .li { padding-left: 1rem; text-indent: -1rem; } .li::before { content: '•'; display: inline-block; width: 1rem; text-indent: 0; color: var(--muted); }
  .foot { gap: var(--s-2); } .skip { margin-left: -0.875rem; }
</style>
