<script lang="ts">
  import { Slider } from 'bits-ui'

  /** One value on a line. `say`: the value in words, for those who hear it. */
  let { value, min, max, step = 1, onchange, oncommit, label, say, wide = false, disabled = false }: {
    value: number; min: number; max: number; step?: number; onchange: (v: number) => void; /** once it is let go */ oncommit?: () => void; disabled?: boolean; label: string; say?: string; /** as wide as there is room */ wide?: boolean
  } = $props()
</script>

<Slider.Root type="single" class="slide{wide ? ' wide' : ''}" {min} {max} {step} {disabled} {value} onValueCommit={() => oncommit?.()} onValueChange={(v) => { if (v !== value) onchange(v) }}>
  <span class="way"><Slider.Range class="done" /></span>
  <Slider.Thumb index={0} class="knob" aria-label={label} aria-valuetext={say} />
</Slider.Root>

<style>
  :global(.slide) { position: relative; display: flex; align-items: center; flex: none; width: 11rem; max-width: 100%; height: 1.5rem; touch-action: none; user-select: none; cursor: pointer; } :global(.slide.wide) { width: 100%; }
  .way { position: relative; width: 100%; height: 4px; border-radius: 2px; background: var(--tint-3); overflow: hidden; }
  :global(.slide .done) { position: absolute; height: 100%; background: var(--text); }
  :global(.slide .knob) { width: 14px; height: 14px; border-radius: 50%; background: var(--text); cursor: grab; outline: 0; transition: scale var(--t-out) var(--out); }
  :global(.slide:hover .knob) { scale: 1.15; } :global(.slide .knob[data-active]) { scale: 1.3; cursor: grabbing; }
  :global(.slide .knob:focus-visible) { outline: 2px solid rgba(var(--text-rgb), 0.6); outline-offset: 3px; }
</style>
