<script lang="ts">
  import { scaleLinear } from 'd3-scale'
  import { area as mkArea, curveLinear, curveMonotoneX, line as mk } from 'd3-shape'
  import { animate } from 'motion'
  import { onDestroy, untrack } from 'svelte'
  import { dur } from '../motion.svelte'

  export type Pt = { y: number | null; dot?: number | null; t: number; ref: string; res: 'win' | 'loss' | 'draw'; title: string; sub: string }
  /** One measure over consecutive games. Games are evenly spaced, so a quiet month does not squeeze the busy ones: days are
   *  marked below, and a long break is a dashed line that says how long it was. Under the curve every game is a tick, up when
   *  it was won and down when it was lost. Changing the measure bends the curve into the new one. */
  let { points, smooth = false, up = true, max = Infinity, fmt, label, height = 320, onpick }: { points: Pt[]; smooth?: boolean; up?: boolean; max?: number; fmt: (y: number) => string; label: string; height?: number; onpick: (ref: string) => void } = $props()
  let width = $state(800)
  let hover = $state<number | null>(null)
  const uid = $props.id()
  const L = 46, R = 64, T = 30, AXIS = 24, FORM = 42
  const n = $derived(points.length)
  const floor = $derived(height - AXIS - FORM)          // where the plot ends
  const mid = $derived(floor + FORM / 2 + 5)            // the middle of the row of results
  const dom = $derived.by(() => {
    const v = points.flatMap(p => [p.y, p.dot]).filter((x): x is number => x != null)
    const lo = Math.min(...v), hi = Math.max(...v), pad = (hi - lo || 1) * 0.06
    const [a, b] = scaleLinear([lo >= 0 ? Math.max(0, lo - pad) : lo - pad, hi + pad], [0, 1]).nice(5).domain()
    return [a, Math.min(b, max)]
  })
  const x = $derived(scaleLinear([0, Math.max(1, n - 1)], [L, width - R]))
  const y = $derived(scaleLinear(dom, [floor, T]))

  // the curve as shares of the plot's height, so a new size redraws it at once and a new measure bends it
  const goal = $derived(points.map(p => (p.y == null ? null : (p.y - dom[0]) / (dom[1] - dom[0]))))
  const games = $derived(points.map(p => p.ref).join())
  let shown = $state.raw<(number | null)[]>([]), was = $state('')
  let run: { stop: () => void } | undefined
  $effect.pre(() => {
    const to = goal, g = games
    untrack(() => {
      run?.stop()
      const from = shown, ms = dur(520)
      if (g !== was || !ms) { shown = to; was = g; return }
      run = animate(0, 1, { duration: ms / 1000, ease: [0.16, 1, 0.3, 1], onUpdate: k => (shown = to.map((v, i) => (v == null || from[i] == null ? v : from[i]! + (v - from[i]!) * k))) })
    })
  })
  onDestroy(() => run?.stop())
  const py = (v: number) => floor - v * (floor - T)
  const curve = $derived(smooth ? curveMonotoneX : curveLinear)
  const d = $derived(mk<number | null>().defined(v => v != null).x((_, i) => x(i)).y(v => py(v!)).curve(curve)(shown) ?? '')
  const fill = $derived(mkArea<number | null>().defined(v => v != null).x((_, i) => x(i)).y0(floor).y1(v => py(v!)).curve(curve)(shown) ?? '')

  // the first game of a day or month, as many as fit
  const ticks = $derived.by(() => {
    if (!n) return []
    const span = (points[n - 1].t - points[0].t) / 86400, long = span > 150
    const day = (t: number) => { const q = new Date(t * 1000); return long ? `${q.getFullYear()}-${q.getMonth()}` : q.toDateString() }
    const starts = points.flatMap((p, i) => (i === 0 || day(p.t) !== day(points[i - 1].t) ? [i] : []))
    const out: { i: number; l: string }[] = []
    const name = (i: number) => { const q = new Date(points[i].t * 1000); return q.toLocaleDateString(undefined, long ? (q.getMonth() === 0 ? { month: 'short', year: '2-digit' } : { month: 'short' }) : { month: 'short', day: 'numeric' }) }
    const room = long ? 48 : Math.max(64, (width - L - R) / 14)
    for (const i of starts) {
      if (out.length && x(i) - x(out[out.length - 1].i) < room) { if (out.length === 1 && x(i) - x(0) < 20) out[0] = { i, l: name(i) }; continue }
      if (x(i) <= width - R - 4 || !out.length) out.push({ i, l: name(i) })
    }
    return out
  })
  const breaks = $derived(points.flatMap((p, i) => { const g = i ? (p.t - points[i - 1].t) / 86400 : 0; return g >= 14 ? [{ i, g }] : [] }).sort((a, b) => b.g - a.g).slice(0, 3)
    .map(b => ({ at: (x(b.i) + x(b.i - 1)) / 2, l: b.g >= 60 ? `${Math.round(b.g / 30)} months off` : `${Math.round(b.g / 7)} weeks off` })))
  const last = $derived(points.findLastIndex(p => p.y != null))
  const best = $derived.by(() => {
    let b = -1
    points.forEach((p, i) => { if (p.y != null && (b < 0 || (up ? p.y > points[b].y! : p.y < points[b].y!))) b = i })
    // at the end of the curve the current value already stands there
    return b < 0 || x(last) - x(b) < 60 ? -1 : b
  })
  const bar = $derived(Math.max(1, Math.min(5, ((width - L - R) / Math.max(1, n)) * 0.62)))
  const near = (e: MouseEvent) => Math.max(0, Math.min(n - 1, Math.round(x.invert(e.clientX - (e.currentTarget as Element).getBoundingClientRect().left))))
  const h = $derived(hover != null ? points[hover] ?? null : null)
  const step = $derived.by(() => { if (hover == null || !h || h.y == null || smooth) return null; const p = points[hover - 1]?.y; return p == null ? null : h.y - p })
  // beside the point, on the side that has room, so the curve ahead stays in view
  const tip = $derived(h && { x: x(hover!), y: Math.max(T, Math.min(floor - 70, h.y == null ? T : y(h.y) - 32)), left: x(hover!) > width - 260 })
  function onkey(e: KeyboardEvent) {
    if (e.key === 'ArrowRight' || e.key === 'ArrowLeft') { e.preventDefault(); e.stopPropagation(); hover = Math.max(0, Math.min(n - 1, (hover ?? last) + (e.key === 'ArrowRight' ? 1 : -1))) }
    else if (e.key === 'Enter' && h) onpick(h.ref)
  }
</script>

<div class="lc" bind:clientWidth={width} style:height="{height}px">
  <!-- svelte-ignore a11y_no_noninteractive_tabindex, a11y_no_noninteractive_element_interactions -->
  <svg {width} {height} role="img" aria-label="{label}. Arrow keys read each game, Enter opens it." tabindex="0" onkeydown={onkey} onblur={() => (hover = null)}
       onpointermove={(e) => (hover = near(e))} onpointerleave={() => (hover = null)} onclick={(e) => onpick(points[near(e)].ref)}>
    <defs>
      <linearGradient id="{uid}g" gradientUnits="userSpaceOnUse" x1="0" x2="0" y1={T} y2={floor}><stop offset="0" class="g0" /><stop offset="1" class="g1" /></linearGradient>
    </defs>
    {#each y.ticks(5) as t (t)}<g class="tick"><line x1={L} x2={width - R} y1={y(t)} y2={y(t)} class="grid" /><text x={L - 10} y={y(t)} dy="0.35em" text-anchor="end">{t}</text></g>{/each}
    {#each ticks as m, k (m.i)}<line x1={x(m.i)} x2={x(m.i)} y1={height - AXIS} y2={height - AXIS + 4} class="notch" /><text x={x(m.i)} y={height - 5} text-anchor={k === 0 && m.i === 0 ? 'start' : 'middle'}>{m.l}</text>{/each}
    {#each breaks as b (b.l + b.at)}<line x1={b.at} x2={b.at} y1={T - 3} y2={floor} class="gap" /><text x={b.at} y={T - 8} class="faint">{b.l}</text>{/each}
    {#key games}
      <path d={fill} fill="url(#{uid}g)" class="fill" />
      {#if points.some(p => p.dot != null)}{#key label}<g class="dots">{#each points as p, i}{#if p.dot != null}<circle cx={x(i)} cy={y(p.dot)} r="2" />{/if}{/each}</g>{/key}{/if}
      <path {d} pathLength="1" class="line" />
      <g class="form" class:reading={h}>
        {#each points as p, i}<rect x={x(i) - bar / 2} y={p.res === 'win' ? mid - 10 : p.res === 'loss' ? mid + 1 : mid - 1} width={bar} height={p.res === 'draw' ? 2 : 9} rx={Math.min(1.5, bar / 2)} class={p.res} class:on={i === hover} />{/each}
      </g>
    {/key}
    <text x={L - 10} y={mid - 5} dy="0.35em" text-anchor="end">Won</text><text x={L - 10} y={mid + 6} dy="0.35em" text-anchor="end">Lost</text>
    {#if best >= 0 && shown[best] != null}<g class="best"><circle cx={x(best)} cy={py(shown[best]!)} r="3.5" /><text x={x(best)} y={py(shown[best]!) + (up ? -11 : 19)} text-anchor={x(best) < L + 40 ? 'start' : 'middle'}>Best {fmt(points[best].y!)}</text></g>{/if}
    {#if last >= 0 && shown[last] != null}<circle cx={x(last)} cy={py(shown[last]!)} r="4.5" class="end" /><text x={x(last) + 12} y={py(shown[last]!)} dy="0.35em" class="val">{fmt(points[last].y!)}</text>{/if}
    {#if h}<line x1={x(hover!)} x2={x(hover!)} y1={T} y2={height - AXIS} class="hov" />{#if h.y != null}<circle cx={x(hover!)} cy={y(h.y)} r="4.5" class="end" />{/if}{/if}
  </svg>
  {#if h && tip}
    <div class="read" class:left={tip.left} style:left="{tip.x}px" style:top="{tip.y}px">
      <span class="v"><b>{h.dot != null ? fmt(h.dot) : h.y != null ? fmt(h.y) : '–'}</b>{#if step}<span class={step > 0 ? 'res-win' : 'res-loss'}>{step > 0 ? '+' : '−'}{fmt(Math.abs(step))}</span>{/if}{#if h.dot != null && h.y != null}<span class="muted">average {fmt(h.y)}</span>{/if}</span>
      <span class="muted"><span class="res-{h.res}">{h.title}</span> {h.sub}</span>
    </div>
  {/if}
</div>

<style>
  .lc { position: relative; min-width: 0; }
  svg { display: block; cursor: pointer; border-radius: var(--r); }
  text { font-size: var(--fs-xs); fill: var(--muted); } .faint { fill: var(--faint); }
  .val { font-size: var(--fs-lg); font-weight: 650; fill: var(--text); }
  .grid { stroke: var(--line); shape-rendering: crispEdges; } .notch { stroke: var(--rim-strong); shape-rendering: crispEdges; }
  .tick { animation: show var(--t-out) var(--soft); }
  .gap { stroke: var(--rim); stroke-dasharray: 2 4; }
  .g0 { stop-color: var(--text); stop-opacity: 0.16; } .g1 { stop-color: var(--text); stop-opacity: 0; }
  .fill { animation: show calc(var(--t-data) * 1.2) var(--soft) backwards; }
  .line { fill: none; stroke: var(--text); stroke-width: 2; stroke-linejoin: round; stroke-linecap: round; stroke-dasharray: 1; animation: draw calc(var(--t-data) * 1.3) var(--out); }
  @keyframes draw { from { stroke-dashoffset: 1; } } @keyframes show { from { opacity: 0; } }
  .dots circle { fill: var(--muted); opacity: 0.35; } .dots { animation: show var(--t-move) var(--soft); }
  .form { animation: show var(--t-data) var(--soft) backwards; } .form rect { transition: opacity var(--t-in) var(--soft); }
  .form.reading rect:not(.on) { opacity: 0.45; }
  .win { fill: var(--d-win); } .loss { fill: var(--d-loss); } .draw { fill: var(--faint); }
  .best circle { fill: var(--surface); stroke: var(--text); stroke-width: 1.5; } .best text { fill: var(--text); font-weight: 600; font-size: var(--fs-sm); }
  .best { animation: show var(--t-move) var(--soft) calc(var(--t-data) * 0.6) backwards; }
  .end { fill: var(--mark); stroke: var(--text); stroke-width: 1.5; }
  .hov { stroke: var(--rim-strong); shape-rendering: crispEdges; }
  .read { position: absolute; translate: 14px 0; pointer-events: none; display: flex; flex-direction: column; padding: 0.45rem 0.75rem 0.5rem; border-radius: 8px; background: var(--raised); box-shadow: var(--float); font-size: var(--fs-sm); white-space: nowrap; line-height: 1.45; }
  .read.left { translate: calc(-100% - 14px) 0; }
  .v { display: flex; align-items: baseline; gap: 0.45rem; } .v b { font-size: var(--fs-lg); font-weight: 650; }
</style>
