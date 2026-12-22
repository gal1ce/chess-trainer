<script lang="ts">
  /** The shape of a game: your win chance from the first move to the last. Above the middle you were better. */
  let { w, title = '' }: { w: number[] | undefined; title?: string } = $props()
  const W = 100, H = 24
  const uid = $props.id()
  // one area against the middle, painted twice through a clip, so crossings come out exact
  const d = $derived(!w || w.length < 2 ? '' : `M0 ${H / 2}` + w.map((v, i) => `L${((i / (w.length - 1)) * W).toFixed(1)} ${(H - (v / 100) * H).toFixed(1)}`).join('') + `L${W} ${H / 2}Z`)
</script>

<svg viewBox="0 0 {W} {H}" preserveAspectRatio="none" role="img" aria-label={title || 'Win chance through the game'}>
  <clipPath id="{uid}u"><rect width={W} height={H / 2} /></clipPath><clipPath id="{uid}d"><rect y={H / 2} width={W} height={H / 2} /></clipPath>
  {#if d}<g><path {d} class="up" clip-path="url(#{uid}u)" /><path {d} class="down" clip-path="url(#{uid}d)" /></g>{/if}
  <line x1="0" x2={W} y1={H / 2} y2={H / 2} vector-effect="non-scaling-stroke" />
</svg>

<style>
  svg { display: block; width: 100%; height: 100%; overflow: visible; }
  .up { fill: var(--d-win); } .down { fill: var(--d-loss); }
  g { animation: grow var(--t-data) var(--out) backwards; transform-origin: 0 50%; transform-box: view-box; }
  @keyframes grow { from { transform: scaleY(0); } }
  line { stroke: var(--rim); vector-effect: non-scaling-stroke; shape-rendering: crispEdges; }
</style>
