<script lang="ts">
  import { Popover } from 'bits-ui'
  import { untrack } from 'svelte'

  /** A colour: a small square of it, which opens a field for how strong and how light, a strip for the hue, the number, and a few to take. */
  let { value, onchange, label, onopen }: { value: string; onchange: (hex: string) => void; label: string; onopen?: () => void } = $props()
  const SOME = ['#f2d649', '#e08a2e', '#d8433b', '#c2549a', '#7d62c9', '#3f7fc4', '#2f9e8f', '#4f9d54', '#8a7a63', '#ececd7', '#8b8b8b', '#181614']
  let open = $state(false), h = $state(0), s = $state(0), v = $state(0), text = $state('')
  const hex = (n: number) => Math.round(n * 255).toString(16).padStart(2, '0')
  function rgb(h: number, s: number, v: number) { const f = (n: number) => { const k = (n + h / 60) % 6; return v - v * s * Math.max(0, Math.min(k, 4 - k, 1)) }; return '#' + hex(f(5)) + hex(f(3)) + hex(f(1)) }
  function read(c: string) {
    const m = c.replace('#', ''), n = parseInt(m.length === 3 ? [...m].map(x => x + x).join('') : m, 16)
    const [r, g, b] = [(n >> 16) & 255, (n >> 8) & 255, n & 255].map(x => x / 255), top = Math.max(r, g, b), d = top - Math.min(r, g, b)
    // a grey has no hue: the strip stays where it was
    if (d) h = 60 * (top === r ? ((g - b) / d + 6) % 6 : top === g ? (b - r) / d + 2 : (r - g) / d + 4)
    if (top) s = d / top
    v = top
  }
  const now = $derived(rgb(h, s, v))
  $effect(() => { const c = value; untrack(() => { if (c.toLowerCase() !== now) read(c); text = c }) })
  const set = () => { text = now; onchange(now) }
  const cut = (n: number) => Math.max(0, Math.min(1, n))
  function drag(e: PointerEvent, f: (x: number, y: number) => void) {
    const el = e.currentTarget as HTMLElement
    const at = (ev: PointerEvent) => { const b = el.getBoundingClientRect(); f(cut((ev.clientX - b.left) / b.width), cut((ev.clientY - b.top) / b.height)); set() }
    el.setPointerCapture(e.pointerId); at(e)
    const end = () => { el.removeEventListener('pointermove', at); el.removeEventListener('pointerup', end); el.removeEventListener('pointercancel', end) }
    el.addEventListener('pointermove', at); el.addEventListener('pointerup', end); el.addEventListener('pointercancel', end)
  }
  function arrows(e: KeyboardEvent, f: (dx: number, dy: number) => void) {
    const d = e.shiftKey ? 10 : 1, k = { ArrowLeft: [-d, 0], ArrowRight: [d, 0], ArrowUp: [0, d], ArrowDown: [0, -d] }[e.key]
    if (k) { e.preventDefault(); f(k[0], k[1]); set() }
  }
  function typed(t: string) { text = t; const c = t.trim().replace(/^#?/, '#').toLowerCase(); if (/^#([\da-f]{3}|[\da-f]{6})$/.test(c)) { read(c); onchange(now) } }
  const keep = (e: KeyboardEvent) => { if (e.key !== 'Escape') e.stopPropagation() }
</script>

<Popover.Root bind:open onOpenChange={(o) => { if (o) onopen?.() }}>
  <Popover.Trigger>{#snippet child({ props })}<button {...props} type="button" class="chip" aria-label="{label}, {value}" style:--c={value}></button>{/snippet}</Popover.Trigger>
  <Popover.Portal><Popover.Content class="menu" align="end" sideOffset={6} collisionPadding={12} onkeydown={keep}>
    <div class="all" style:--hue={rgb(h, 1, 1)} style:--c={now}>
      <div class="field" role="slider" tabindex="0" aria-label="How strong and how light" aria-valuenow={Math.round(s * 100)} aria-valuetext="{Math.round(s * 100)}% strong, {Math.round(v * 100)}% light"
           onpointerdown={(e) => drag(e, (x, y) => { s = x; v = 1 - y })} onkeydown={(e) => arrows(e, (x, y) => { s = cut(s + x / 100); v = cut(v + y / 100) })}><i style:left="{s * 100}%" style:top="{(1 - v) * 100}%"></i></div>
      <div class="hue" role="slider" tabindex="0" aria-label="Hue" aria-valuemin={0} aria-valuemax={360} aria-valuenow={Math.round(h)}
           onpointerdown={(e) => drag(e, (x) => { h = x * 359.9 })} onkeydown={(e) => arrows(e, (x, y) => { h = Math.max(0, Math.min(359.9, h + 2 * (x + y))) })}><i style:left="{(h / 360) * 100}%"></i></div>
      <div class="some">{#each SOME as c (c)}<button type="button" style:--c={c} aria-label={c} aria-pressed={now === c} onclick={() => { read(c); set() }}></button>{/each}</div>
      <label><span class="muted">Number</span><input value={text} spellcheck="false" autocomplete="off" maxlength="7" oninput={(e) => typed(e.currentTarget.value)} onblur={() => (text = now)} /></label>
    </div>
  </Popover.Content></Popover.Portal>
</Popover.Root>

<style>
  .chip { flex: none; width: 1.75rem; height: 1.75rem; min-height: 0; padding: 0; border-radius: 7px; background: var(--c) !important; box-shadow: inset 0 0 0 1px rgba(var(--rim-rgb), 0.28); } .chip:hover { scale: 1.08; } .chip[aria-expanded='true'] { scale: 1.08; }
  .all { width: 15rem; padding: var(--s-3); display: flex; flex-direction: column; gap: var(--s-3); }
  .field { position: relative; height: 9rem; border-radius: 8px; background: linear-gradient(transparent, #000), linear-gradient(to right, #fff, var(--hue)); cursor: crosshair; touch-action: none; }
  .hue { position: relative; height: 0.75rem; border-radius: 1rem; background: linear-gradient(to right, #f00, #ff0 16.67%, #0f0 33.33%, #0ff 50%, #00f 66.67%, #f0f 83.33%, #f00); cursor: pointer; touch-action: none; }
  i { position: absolute; width: 1rem; height: 1rem; margin: -0.5rem; border-radius: 50%; border: 2px solid #fff; box-shadow: 0 0 0 1px rgba(0, 0, 0, 0.35), 0 1px 4px rgba(0, 0, 0, 0.35); pointer-events: none; } .field i { background: var(--c); } .hue i { top: 50%; background: var(--hue); }
  .some { display: grid; grid-template-columns: repeat(6, 1fr); gap: 6px; } .some button { height: 1.75rem; min-height: 0; padding: 0; border-radius: 6px; background: var(--c) !important; box-shadow: inset 0 0 0 1px rgba(var(--rim-rgb), 0.2); } .some button:hover { scale: 1.08; } .some button[aria-pressed='true'] { outline: 2px solid var(--text); outline-offset: 2px; }
  label { display: flex; align-items: center; justify-content: space-between; gap: var(--s-3); } input { width: 7rem; text-align: center; }
</style>
