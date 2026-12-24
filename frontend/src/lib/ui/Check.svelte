<script lang="ts">
  import Icon from '../Icon.svelte'
  /** A box to tick, with its words. */
  let { on, onchange, label }: { on: boolean; onchange: (v: boolean) => void; label: string } = $props()
</script>

<button type="button" class="check small" role="checkbox" aria-checked={on} onclick={() => onchange(!on)}><i><Icon name="check" size={12} /></i>{label}</button>

<style>
  .check { gap: 0.5rem; padding-inline: 0.5rem; background: none; color: var(--muted); font-weight: 500; } .check:hover:not(:disabled) { background: none; color: var(--text); }
  i { display: grid; place-items: center; flex: none; width: 1.05rem; height: 1.05rem; border-radius: 5px; background: var(--well); box-shadow: var(--sunk); color: var(--accent-ink); transition: background-color var(--t-out) var(--soft); } i :global(.icon) { opacity: 0; scale: 0.6; transition: opacity var(--t-out) var(--soft), scale var(--t-out) var(--out); }
  .check[aria-checked='true'] i { background: var(--accent); box-shadow: none; } .check[aria-checked='true'] i :global(.icon) { opacity: 1; scale: 1; }
</style>
