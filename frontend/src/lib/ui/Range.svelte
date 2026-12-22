<script lang="ts">
  import { Slider } from 'bits-ui'
  import { api } from '../api'

  /** From which rating to which: two handles under the opponents I have really met, each with a number that can be typed.
   *  At the far right there is no upper limit. */
  let { min, max, side = '', onchange }: { min: number; max: number; side?: 'w' | 'b' | ''; onchange: (min: number, max: number) => void } = $props()
  const STEP = 50, NONE = 3500

  let elos = $state.raw<number[]>([])
  $effect(() => { api.get(`/api/opponents${side ? `?side=${side}` : ''}`).then(x => (elos = x)).catch(() => (elos = [])) })
  // the scale covers all but the few highest; the last bar holds those
  const lo = $derived(elos.length ? Math.floor(elos[0] / 100) * 100 : 0)
  const hi = $derived(Math.max(lo + 1000, elos.length ? Math.ceil(elos[Math.floor(elos.length * 0.98)] / 100) * 100 : 2500))
  let live = $state.raw<[number, number] | null>(null)                  // while a handle is held
  const from = $derived(live?.[0] ?? min), to = $derived(live?.[1] ?? max)
  const clamp = (n: number) => Math.max(lo, Math.min(hi, n))
  const at = $derived([clamp(from), clamp(to)])
  const bars = $derived.by(() => {
    const n = Array<number>((hi - lo) / STEP).fill(0)
    for (const e of elos) n[Math.min(n.length - 1, Math.floor((e - lo) / STEP))]++
    const top = Math.max(1, ...n)
    return n.map((x, i) => ({ h: x / top, some: x > 0, on: lo + i * STEP >= at[0] && lo + i * STEP < at[1] }))
  })
  const games = $derived(elos.filter(e => e >= from && e <= to).length)
  /** a handle that did not move keeps its number, also one the scale does not reach */
  const read = ([a, b]: number[]): [number, number] => [a === clamp(min) ? min : a <= lo ? 0 : a, b === clamp(max) ? max : b >= hi ? NONE : b]
  function commit(v: number[]) { const [a, b] = read(v); live = null; if (a !== min || b !== max) onchange(a, b) }
  function typed(e: Event, which: 0 | 1) {
    const el = e.currentTarget as HTMLInputElement, raw = el.value.trim()
    let n = raw === '' || !/^\d+$/.test(raw) ? (which ? NONE : 0) : Math.min(NONE, +raw)
    n = which ? Math.max(min, n) : Math.min(max, n)
    el.value = show(n, which)
    if (n !== (which ? max : min)) which ? onchange(min, n) : onchange(n, max)
  }
  const show = (n: number, which: 0 | 1) => which && n >= NONE ? '' : String(n)
</script>

<div class="range">
  <div class="ends">
    <label><span>From</span><input inputmode="numeric" maxlength="4" value={show(from, 0)} onchange={(e) => typed(e, 0)} aria-label="Lowest rating" /></label>
    <span class="n" role="status">{games === 1 ? '1 game' : `${games} games`}</span>
    <label><span>To</span><input inputmode="numeric" maxlength="4" placeholder="No limit" value={show(to, 1)} onchange={(e) => typed(e, 1)} aria-label="Highest rating" /></label>
  </div>
  <div class="bars" aria-hidden="true">{#each bars as b, i (i)}<i class:on={b.on} class:some={b.some} style:--h={b.h}></i>{/each}</div>
  <Slider.Root type="multiple" class="two-ends" min={lo} max={hi} step={STEP} value={at} thumbPositioning="exact" onValueChange={(v) => (live = read(v))} onValueCommit={commit}>
    {#snippet children({ thumbItems })}
      <span class="track"><Slider.Range class="part" /></span>
      {#each thumbItems as t (t.index)}<Slider.Thumb index={t.index} class="grip" aria-label={t.index ? 'Highest rating' : 'Lowest rating'} aria-valuetext={t.index && to >= NONE ? 'No limit' : String(t.index ? to : from)} />{/each}
    {/snippet}
  </Slider.Root>
</div>

<style>
  .range { width: 100%; max-width: 30rem; }
  .ends { display: flex; align-items: center; justify-content: space-between; gap: var(--s-3); }
  label { display: flex; align-items: center; gap: var(--s-2); color: var(--muted); }
  input { width: 5.25rem; text-align: center; font-weight: 600; font-family: var(--font); } input::placeholder { font-weight: 500; color: var(--text); opacity: 1; }
  .n { color: var(--muted); font-size: var(--fs-sm); font-variant-numeric: tabular-nums; }
  /* half a handle of room on both sides, so that the bars stand exactly over the scale */
  .bars { display: flex; align-items: flex-end; gap: 2px; height: 3.5rem; margin: var(--s-3) 10px 0; }
  i { flex: 1; min-width: 0; height: calc(var(--h) * 100%); border-radius: 2px 2px 0 0; background: var(--tint-3); transition: background-color var(--t-out) var(--soft); }
  i.some { min-height: 3px; } i.on { background: var(--text); }
  .range :global(.two-ends) { position: relative; display: flex; align-items: center; height: 1.5rem; margin: -0.625rem 10px 0; touch-action: none; user-select: none; cursor: pointer; }
  .track { position: relative; width: 100%; height: 3px; border-radius: 2px; background: var(--tint-3); }
  .range :global(.part) { position: absolute; height: 100%; background: var(--text); }
  .range :global(.grip) { width: 20px; height: 20px; border-radius: 50%; background: var(--text); border: 4px solid var(--surface); cursor: grab; transition: scale var(--t-out) var(--out); }
  .range :global(.grip:hover) { scale: 1.15; } .range :global(.grip[data-active]) { scale: 1.25; cursor: grabbing; }
  .range :global(.grip:focus-visible) { outline: 2px solid rgba(var(--text-rgb), 0.6); outline-offset: 0; }
</style>
