<script lang="ts">
  /** On or off. The whole row it stands in may be its label. */
  let { on, onchange, label }: { on: boolean; onchange: (v: boolean) => void; label: string } = $props()
</script>

<button type="button" class="sw" role="switch" aria-checked={on} aria-label={label} onclick={() => onchange(!on)}><i></i></button>

<style>
  .sw { flex: none; width: 2.375rem; min-height: 1.375rem; height: 1.375rem; padding: 0 2px; border-radius: 1rem; justify-content: flex-start; background: var(--well); box-shadow: var(--sunk); }
  .sw:hover:not(:disabled) { background: var(--tint-3); }
  .sw[aria-checked='true'], .sw[aria-checked='true']:hover:not(:disabled) { background: var(--accent); box-shadow: none; }
  .sw:active:not(:disabled) { scale: 1; }
  i { width: 1.125rem; height: 1.125rem; border-radius: 50%; background: var(--faint); transition: translate var(--t-out) var(--out), background-color var(--t-out) var(--soft); }
  .sw[aria-checked='true'] i { translate: 1rem 0; background: var(--accent-ink); }
</style>
