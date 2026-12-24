<script lang="ts">
  /** A few words on the line that closes the head of a panel; the current one is underlined. `line`: draws that line itself, where
   *  there is no edge of a section under it. */
  let { tabs, value, onchange, label, line = false, wide = false }: { tabs: { v: string; l: string; /** something new behind it */ n?: number }[]; value: string; onchange: (v: string) => void; label: string; line?: boolean; wide?: boolean } = $props()
</script>

<div class="tabs" class:line class:wide role="group" aria-label={label}>
  {#each tabs as t (t.v)}<button type="button" aria-pressed={value === t.v} onclick={() => onchange(t.v)}>{t.l}{#if t.n}<span class="n" aria-label="{t.n} new">{t.n}</span>{/if}</button>{/each}
</div>

<style>
  .tabs { display: flex; gap: var(--s-5); min-width: 0; } .line { border-bottom: var(--hair) solid var(--line); } .wide { gap: 0; } .wide button { flex: 1; }
  button { position: relative; min-height: 2.75rem; padding: 0; background: none; border-radius: 0; color: var(--muted); font-size: var(--fs-lg); font-weight: 600; transition: color var(--t-out) var(--soft); } .wide button { font-size: var(--fs-md, 1rem); }
  button:hover:not(:disabled), button[aria-pressed='true'] { background: none; color: var(--text); }
  button::after { content: ''; position: absolute; inset: auto 0 -1px; height: 2px; border-radius: 1px; background: var(--mark); opacity: 0; scale: 0.6 1; transition: opacity var(--t-out) var(--soft), scale var(--t-out) var(--soft); } button[aria-pressed='true']::after { opacity: 1; scale: 1; }
  .n { display: inline-grid; place-items: center; min-width: 1.15rem; height: 1.15rem; margin-left: 0.4rem; padding: 0 0.3rem; border-radius: 1rem; background: var(--mark); color: var(--mark-ink); font-size: var(--fs-xs); font-weight: 700; }
</style>
