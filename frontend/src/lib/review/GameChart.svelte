<script lang="ts">
  import { scaleLinear } from 'd3-scale'
  import { area, line } from 'd3-shape'

  /** The game as my win chance: above the middle I was better. Dots are the moves to learn from.
   *  Pointing reads a move, clicking goes there. */
  let { w, cur, pos, moments = [], onjump, name }: {
    w: number[]; cur: number; pos: number; moments?: { i: number; done: boolean }[]; onjump: (i: number) => void
    name: (i: number) => string
  } = $props()
  // cur is the chosen move, pos the position on the board: before or after it
  let width = $state(400), height = $state(120)
  let hover = $state<number | null>(null)
  const n = $derived(w.length - 1)
  const x = $derived(scaleLinear([0, Math.max(1, n)], [5, width - 5]))
  const y = $derived(scaleLinear([0, 100], [height - 5, 5]))
  const pts = $derived(w.map((v, i) => [i, v] as [number, number]))
  // one area against the middle, painted twice through a clip, so crossings come out exact
  const fill = $derived(area<[number, number]>().x(d => x(d[0])).y0(y(50)).y1(d => y(d[1]))(pts) ?? '')
  const uid = $props.id()
  const top = $derived(line<[number, number]>().x(d => x(d[0])).y(d => y(d[1]))(pts) ?? '')
  const at = $derived(hover ?? Math.max(0, Math.min(pos, n)))
  const near = (e: PointerEvent | MouseEvent) => {
    const r = (e.currentTarget as Element).getBoundingClientRect()
    return Math.max(0, Math.min(n, Math.round(x.invert(e.clientX - r.left))))
  }
</script>

<div class="gc">
  <div class="plot" bind:clientWidth={width} bind:clientHeight={height}>
  <!-- the move list beside it offers the same jumps to the keyboard -->
  <!-- svelte-ignore a11y_click_events_have_key_events, a11y_no_noninteractive_element_interactions -->
  <svg {width} {height} role="img" aria-label="Your win chance through the game" onpointermove={(e) => (hover = near(e))} onpointerleave={() => (hover = null)} onclick={(e) => onjump(near(e))}>
    <clipPath id="{uid}u"><rect {width} height={y(50)} /></clipPath><clipPath id="{uid}d"><rect y={y(50)} {width} height={height - y(50)} /></clipPath>
    <path d={fill} class="up" clip-path="url(#{uid}u)" /><path d={fill} class="down" clip-path="url(#{uid}d)" />
    <line x1="0" x2={width} y1={y(50)} y2={y(50)} class="mid" />
    <path d={top} class="edge" />
    <line x1={x(Math.max(0, Math.min(pos, n)))} x2={x(Math.max(0, Math.min(pos, n)))} y1="0" y2={height} class="cur" />
    {#if hover != null}<line x1={x(hover)} x2={x(hover)} y1="0" y2={height} class="hov" />{/if}
    {#each moments as m}<circle cx={x(m.i)} cy={y(w[m.i])} r={m.i === cur ? 5.5 : 4} class:done={m.done} class:on={m.i === cur} />{/each}
  </svg>
  </div>
  <p class="read small"><span class="muted">{name(at)}</span><b>{Math.round(w[at] ?? 50)}%</b></p>
</div>

<style>
  .gc { display: flex; flex-direction: column; gap: var(--s-1); min-width: 0; }
  .plot { height: 7.5rem; min-width: 0; overflow: hidden; }
  @container side (max-width: 739px) { .plot { height: 4.75rem; } }
  svg { display: block; cursor: pointer; touch-action: pan-y; }
  .up { fill: var(--d-win); opacity: 0.32; } .down { fill: var(--d-loss); opacity: 0.32; }
  .edge { fill: none; stroke: var(--text); stroke-width: 1.5; stroke-linejoin: round; }
  .mid { stroke: var(--rim); shape-rendering: crispEdges; }
  .cur { stroke: var(--mark); stroke-width: 5; opacity: 0.8; }
  .hov { stroke: var(--rim-strong); shape-rendering: crispEdges; }
  circle { fill: var(--d-loss); stroke: var(--surface); stroke-width: 1.5; transition: r var(--t-in) var(--out), fill var(--t-out) var(--soft); }
  circle.done { fill: var(--d-win); }
  .read { display: flex; justify-content: space-between; }
</style>
