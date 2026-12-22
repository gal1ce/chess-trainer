<script lang="ts" module>
  export type Drawn = { from: string; to: string; rgb: string; alpha?: number; late?: boolean }
</script>

<script lang="ts">
  import { fade } from 'svelte/transition'
  import { dur } from '../motion.svelte'

  /** Every arrow on the board, the app's and the player's own, in one style: one solid shape that starts at the edge of
   *  the square, clear of the piece on it, and ends in the middle of the square. A knight's move turns the corner the way the
   *  knight does: two squares, then one. */
  let { arrows, orientation }: { arrows: Drawn[]; orientation: 'w' | 'b' } = $props()

  const HALF = 0.105, WING = 0.26, HEAD = 0.38, GAP = 0.47       // in squares
  type P = [number, number]
  const at = (sq: string): P => {
    const f = 'abcdefgh'.indexOf(sq[0]), r = +sq[1] - 1
    return orientation === 'w' ? [f + 0.5, 7.5 - r] : [7.5 - f, r + 0.5]
  }
  function shape(from: string, to: string): string {
    const a = at(from), b = at(to), dx = b[0] - a[0], dy = b[1] - a[1], ax = Math.abs(dx), ay = Math.abs(dy)
    const knight = (ax === 1 && ay === 2) || (ax === 2 && ay === 1)
    const mid: P | null = knight ? (ay > ax ? [a[0], b[1]] : [b[0], a[1]]) : null
    const unit = (p: P, q: P): P => { const l = Math.hypot(q[0] - p[0], q[1] - p[1]); return [(q[0] - p[0]) / l, (q[1] - p[1]) / l] }
    const u = unit(a, mid ?? b), v = mid ? unit(mid, b) : u
    // a point `along` direction d from p, and `off` to its left (negative: right)
    const pt = (p: P, d: P, along: number, off: number): P => [p[0] + d[0] * along + d[1] * off, p[1] + d[1] * along - d[0] * off]
    // where the two legs' edges on one side meet
    const corner = (off: number): P[] => (mid ? [[mid[0] + (u[1] + v[1]) * off, mid[1] - (u[0] + v[0]) * off]] : [])
    const pts = [pt(a, u, GAP, HALF), ...corner(HALF), pt(b, v, -HEAD, HALF), pt(b, v, -HEAD, WING), b,
      pt(b, v, -HEAD, -WING), pt(b, v, -HEAD, -HALF), ...corner(-HALF), pt(a, u, GAP, -HALF)]
    return 'M' + pts.map(p => p.map(n => +n.toFixed(3)).join(' ')).join('L') + 'Z'
  }
  const list = $derived([...new Map(arrows.filter(a => a.from !== a.to).map(a => [a.from + a.to + a.rgb, a])).entries()])
</script>

<svg viewBox="0 0 8 8" aria-hidden="true">
  {#each list as [key, a] (key)}
    <g in:fade={{ duration: a.late ? dur(180) : 0, delay: a.late ? dur(120) : 0 }} out:fade={{ duration: a.late ? dur(90) : 0 }}>
      <path class="arrow" data-move={a.from + a.to} d={shape(a.from, a.to)} fill="rgb({a.rgb})" stroke="rgb({a.rgb})" style:opacity={a.alpha ?? 0.85} />
    </g>
  {/each}
</svg>

<style>
  svg { position: absolute; inset: 0; width: 100%; height: 100%; z-index: 5; pointer-events: none; }
  /* the thin round join takes the needle sharpness off the corners; opacity is on the whole shape, so nothing overlaps */
  path { stroke-width: 0.045; stroke-linejoin: round; transition: opacity 90ms var(--soft); }
</style>
