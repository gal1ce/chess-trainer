<script lang="ts">
  import { piece } from '../art.svelte'

  /** What a player has captured: plain filled shapes of the player's own set, light for white pieces and dark for black ones.
   *  At this size a drawn piece with its lines is only a tangle. */
  let { color, fen }: { color: 'w' | 'b'; fen: string } = $props()
  const HAVE: Record<string, number> = { p: 8, n: 2, b: 2, r: 2, q: 1 }
  const VALUE: Record<string, number> = { p: 1, n: 3, b: 3, r: 5, q: 9 }
  const ORDER = ['p', 'n', 'b', 'r', 'q']
  const white = $derived(color === 'w')
  const counts = $derived.by(() => {
    const c: Record<string, number> = {}
    for (const ch of fen.split(' ')[0]) if (/[pnbrq]/i.test(ch)) c[ch] = (c[ch] ?? 0) + 1
    return c
  })
  const taken = $derived(ORDER.map(k => ({ k, n: Math.max(0, HAVE[k] - (counts[white ? k : k.toUpperCase()] ?? 0)) })).filter(t => t.n))
  const many = $derived(taken.reduce((n, t) => n + t.n, 0))
  const ahead = $derived((white ? 1 : -1) * ORDER.reduce((m, k) => m + VALUE[k] * ((counts[k.toUpperCase()] ?? 0) - (counts[k] ?? 0)), 0))
  const shape = (k: string) => `url("${piece((white ? 'b' : 'w') + k.toUpperCase())}")`
</script>

<span class="fold" class:open={taken.length > 0 || ahead > 0}><span class="tray" class:light={!white} role="img" aria-label="{many} pieces captured{ahead > 0 ? `, ${ahead} ahead` : ''}">
  {#each taken as t (t.k)}<span class="kind">{#each { length: t.n } as _, i (i)}<i class={t.k} style:mask-image={shape(t.k)} style:-webkit-mask-image={shape(t.k)}></i>{/each}</span>{/each}
  {#if ahead > 0}<b>+{ahead}</b>{/if}
</span></span>

<style>
  .fold { display: grid; grid-template-rows: 0fr; transition: grid-template-rows var(--t-move) var(--out); } .fold.open { grid-template-rows: 1fr; }
  .tray { display: flex; flex-wrap: wrap; align-items: center; column-gap: 0.3125rem; min-height: 0; overflow: hidden; }
  i { flex: none; height: var(--tk, 1.25rem); background: #8b8b93; mask: center / var(--tk, 1.25rem) var(--tk, 1.25rem) no-repeat; -webkit-mask: center / var(--tk, 1.25rem) var(--tk, 1.25rem) no-repeat; animation: drop var(--t-move) var(--out); }
  i.p { width: calc(0.55 * var(--tk, 1.25rem)); } i:not(.p) { width: calc(0.75 * var(--tk, 1.25rem)); } .kind { display: flex; }
  .light i { background: #e9e9ea; }
  :global([data-mode='light']) i { background: #37373a; } :global([data-mode='light']) .light i { background: #b3b2ac; }
  @keyframes drop { from { translate: 0 -0.7rem; opacity: 0; } }
  b { margin-left: 0.1rem; font-size: var(--fs-sm); font-weight: 600; color: var(--muted); }
</style>
