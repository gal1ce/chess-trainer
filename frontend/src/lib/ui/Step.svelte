<script lang="ts">
  import Icon from '../Icon.svelte'
  /** A number that can be typed or stepped. At 0 it says what 0 means ("No limit"). */
  let { value, onchange, label, unit = '', zero, step = 1, max = 999, disabled = false }: {
    value: number; onchange: (v: number) => void; label: string; unit?: string; zero: string; step?: number; max?: number; disabled?: boolean
  } = $props()
  let typing = $state<string | null>(null)
  const set = (v: number) => onchange(Math.max(0, Math.min(max, Math.round(v * 10) / 10)))
  // to the next round number: 12 goes to 15 or 10
  const by = (d: number) => { typing = null; set(d > 0 ? (Math.floor(value / step + 1e-6) + 1) * step : (Math.ceil(value / step - 1e-6) - 1) * step) }
  function type(t: string) { typing = t; const v = parseFloat(t.replace(',', '.')); set(Number.isFinite(v) ? v : 0) }
  function key(e: KeyboardEvent) {
    if (e.key !== 'ArrowUp' && e.key !== 'ArrowDown') return
    e.preventDefault(); by(e.key === 'ArrowUp' ? 1 : -1)
  }
</script>

<span class="step" class:disabled role="group" aria-label={label}>
  <button type="button" onclick={() => by(-1)} disabled={disabled || value <= 0} aria-label="{label}: less" tabindex="-1"><Icon name="minus" size={13} /></button>
  <input type="text" inputmode="decimal" {disabled} aria-label={label} value={typing ?? (value ? `${value}${unit && ` ${unit}`}` : zero)}
         onfocus={(e) => { typing = value ? String(value) : ''; const el = e.currentTarget; requestAnimationFrame(() => el.select()) }} onblur={() => (typing = null)} oninput={(e) => type(e.currentTarget.value)} onkeydown={key} />
  <button type="button" onclick={() => by(1)} disabled={disabled || value >= max} aria-label="{label}: more" tabindex="-1"><Icon name="plus" size={13} /></button>
</span>

<style>
  .step { display: grid; grid-template-columns: 2.125rem minmax(0, 1fr) 2.125rem; width: 100%; padding: 2px; border-radius: var(--r); background: var(--well); box-shadow: var(--sunk); transition: opacity var(--t-out) var(--soft); }
  .step:has(input:focus-visible) { outline: var(--hair) solid var(--rim-strong); }
  .disabled { opacity: 0.45; }
  button { min-height: calc(2.25rem - 4px); padding: 0; background: none; color: var(--muted); border-radius: calc(var(--r) - 2px); }
  button:hover:not(:disabled) { background: var(--tint-2); color: var(--text); }
  button:disabled { opacity: 0.35; } .disabled button { opacity: 1; }
  input { width: 100%; min-height: 0; padding: 0; background: none; box-shadow: none; text-align: center; font-weight: 600; } input:focus-visible { outline: 0; }
</style>
