<script module lang="ts">
  /** puts the cover that plays at its end: only one plays at a time */
  let ending: (() => void) | undefined
  /** The pictures of covers that were seen, so that coming back shows them at once, without building anything. */
  const seen = new Map<string, HTMLCanvasElement>()
  /** the opening plays by itself only the first time the page is opened */
  let greeted = false
</script>

<script lang="ts">
  import { onMount } from 'svelte'
  import { Chess } from 'chess.js'
  import { piece } from '../art.svelte'
  import { dur, motionOk } from '../motion.svelte'
  import type { Stage } from './stage'

  /** The cover of a course: its opening on a small board, seen from the player's corner, in three dimensions (stage.ts). `play` puts
   *  the pieces back and plays the opening through. A cover seen before is only a picture until it plays. Where the browser has no WebGL the same board is drawn flat, in the player's own set. */
  let { moves, side, colour, autoplay = false }: { moves: string[]; side: 'w' | 'b'; colour: string; autoplay?: boolean } = $props()
  type Spot = { x: number; y: number; z: number }
  // half a tile, the thickness of the board and where its far corner lies, in a field of 720 by 484
  const W = 40, H = 23, TOP = 62, MID = 360
  const spot = (sq: string): Spot => {
    const f = 'abcdefgh'.indexOf(sq[0]), r = +sq[1] - 1, u = side === 'w' ? f : 7 - f, w = side === 'w' ? 7 - r : r
    return { x: MID + (u - w) * W, y: TOP + H + (u + w) * H, z: u + w }
  }
  /** where every piece stands after each move; one that was taken stays where it fell and fades */
  const film = $derived.by(() => {
    const c = new Chess(), on = new Map<string, number>(), kinds: string[] = []
    for (const row of c.board()) for (const p of row) if (p) { on.set(p.square, kinds.length); kinds.push(p.color + p.type.toUpperCase()) }
    const at = [...on.keys()], gone = kinds.map(() => false)
    const frames = [{ at: [...at], gone: [...gone] }]
    const carry = (a: string, b: string) => { const i = on.get(a)!; on.delete(a); on.set(b, i); at[i] = b }
    for (const u of moves) {
      const m = c.move({ from: u.slice(0, 2), to: u.slice(2, 4), promotion: u[4] })
      const hit = m.isEnPassant() ? m.to[0] + m.from[1] : m.to
      if (on.has(hit)) { gone[on.get(hit)!] = true; on.delete(hit) }
      carry(m.from, m.to)
      if (m.isKingsideCastle()) carry('h' + m.to[1], 'f' + m.to[1])
      if (m.isQueensideCastle()) carry('a' + m.to[1], 'd' + m.to[1])
      frames.push({ at: [...at], gone: [...gone] })
    }
    return { kinds, frames }
  })
  // svelte-ignore state_referenced_locally
  const first = autoplay && !greeted && motionOk()
  // svelte-ignore state_referenced_locally
  let now = $state(first ? 0 : moves.length)
  const frame = $derived(film.frames[Math.min(now, moves.length)])
  const last = $derived(now ? moves[now - 1] : null)
  let timer: ReturnType<typeof setTimeout> | undefined
  const PACE = 440
  const step = (ms: number) => { timer = setTimeout(() => { now++; if (now < moves.length) step(PACE) }, dur(ms)) }
  const end = () => { clearTimeout(timer); now = moves.length }
  const start = (ms: number, back = 0) => { if (ending !== end) ending?.(); ending = end; clearTimeout(timer); now = 0; step(ms); stage?.swing(dur(ms + PACE * moves.length), dur(back)) }
  export async function play() {
    if (!motionOk() || now < moves.length) return                        // it is playing already
    if (!stage && !flat) await build()
    if (!off && on && now === moves.length) start(700, 600)
  }

  let view: HTMLDivElement, box: HTMLDivElement, canvas: HTMLCanvasElement
  let off = false, on = $state(false), kept = $state(false), making: Promise<void> | undefined
  let stage = $state.raw<Stage>(), flat = $state(false)
  const pose = () => ({ ...frame, last: last ? [last.slice(0, 2), last.slice(2, 4)] : [] })
  let shown: Stage | undefined
  $effect(() => { const p = pose(); if (stage && stage === shown) stage.show(p, ending === end ? dur(400) : 0); shown = stage })
  const fit = () => stage?.size(box.clientWidth, box.clientHeight)
  /** builds the board; the first time all covers in sight appear together, and only then the opening plays */
  const build = () => (making ??= (async () => {
    try {
      const m = await import('./stage')
      const s = off ? null : await m.Stage.on(canvas, film.kinds, side, colour, getComputedStyle(box).getPropertyValue('--mark'))
      if (!s) return
      if (off) return s.close()
      stage = s; s.show(pose(), 0); fit()
      if (!on) await m.settled()
    } catch (e) { if (off) return; console.warn('The covers are drawn flat:', e); if (!kept) flat = true }
    if (off || on) return
    on = true
    if (first) { greeted = true; start(700) }
  })())
  onMount(() => {
    let late: ReturnType<typeof setTimeout> | undefined
    const key = [moves.join(), side, colour, getComputedStyle(box).getPropertyValue('--mark')].join('|'), old = seen.get(key)
    canvas = old ?? document.createElement('canvas')
    seen.delete(key); view.append(canvas)
    if (old) on = kept = true
    // while the window is being resized the picture is only stretched
    const same = () => { const r = Math.max(2, Math.min(devicePixelRatio, 3)); return canvas.width === Math.round(box.clientWidth * r) && canvas.height === Math.round(box.clientHeight * r) }
    const ro = new ResizeObserver(() => { clearTimeout(late); late = setTimeout(() => { if (!box.clientWidth || same()) return; if (stage) fit(); else if (kept) build() }, 150) })
    ro.observe(box)
    // a cover is built when it is about to be seen
    const io = new IntersectionObserver(es => { if (es.some(e => e.isIntersecting)) { io.disconnect(); build() } }, { rootMargin: '300px', scrollMargin: '300px' } as IntersectionObserverInit)
    if (!old) io.observe(box)
    return () => {
      off = true; clearTimeout(timer); clearTimeout(late); io.disconnect(); ro.disconnect(); if (ending === end) ending = undefined
      if (stage) { const u = moves[moves.length - 1]; stage.rest({ ...film.frames[moves.length], last: [u.slice(0, 2), u.slice(2, 4)] }); stage.close() }
      if (on && !flat) seen.set(key, canvas)
    }
  })

  const tile = (s: Spot) => `M${s.x} ${s.y - H}l${W} ${H}l${-W} ${H}l${-W} ${-H}Z`
  const names = Array.from({ length: 64 }, (_, i) => 'abcdefgh'[i % 8] + (1 + (i >> 3)))
  const dark = $derived(names.filter((_, i) => ((i % 8) + (i >> 3)) % 2 === 0).map(n => tile(spot(n))).join(''))
  /** the frame round the tiles, with round corners like the blocks of the path */
  const RIM = (() => {
    const cy = TOP + 8 * H, w = 8 * W + 24, h = w * H / W, r = 26, p = [[MID, cy - h], [MID + w, cy], [MID, cy + h], [MID - w, cy]]
    const to = (a: number[], b: number[]) => { const l = Math.hypot(b[0] - a[0], b[1] - a[1]); return `${a[0] + (b[0] - a[0]) * r / l} ${a[1] + (b[1] - a[1]) * r / l}` }
    return p.map((c, i) => `${i ? 'L' : 'M'}${to(c, p[(i + 3) % 4])}Q${c[0]} ${c[1]} ${to(c, p[(i + 1) % 4])}`).join('') + 'Z'
  })()
  const FIELD = `M${MID} ${TOP}l${8 * W} ${8 * H}l${-8 * W} ${8 * H}l${-8 * W} ${-8 * H}Z`
</script>

<div class="scene" style:--c={colour} aria-hidden="true" bind:this={box}>
  <div class="view" class:on class:kept bind:this={view}></div>
  {#if flat}<div class="set">
    <svg viewBox="0 0 720 484">
      <ellipse class="floor" cx="360" cy="286" rx="352" ry="184" />
      {#each [22, 18, 14, 10, 6, 2] as d (d)}<path class="edge" d={RIM} transform="translate(0 {d})" />{/each}
      <path class="rim" d={RIM} /><path class="light" d={FIELD} /><path class="dark" d={dark} />
      {#if last}<path class="last" d={tile(spot(last.slice(0, 2))) + tile(spot(last.slice(2, 4)))} />{/if}
    </svg>
    {#each film.kinds as k, i (i)}{@const s = spot(frame.at[i])}<span class="man" class:gone={frame.gone[i]} style:--x={s.x} style:--y={s.y} style:z-index={s.z}><img src={piece(k)} alt="" draggable="false" /></span>{/each}
  </div>{/if}
</div>

<style>
  .scene { container-type: size; position: relative; overflow: hidden; width: 100%; height: 100%; display: grid; place-items: center;
    background: radial-gradient(120% 100% at 50% 20%, color-mix(in oklab, var(--c) 82%, #fff), color-mix(in oklab, var(--c) 92%, #17171a) 72%); }
  .view { position: absolute; inset: 0; opacity: 0; transition: opacity var(--t-page) var(--soft); } .view.on { opacity: 1; } .view.kept { transition: none; }
  .view > :global(canvas) { position: absolute; inset: 0; width: 100%; height: 100%; object-fit: cover; }
  .set { --u: min(100cqw / 720, 100cqh / 484); position: relative; isolation: isolate; width: calc(720 * var(--u)); height: calc(484 * var(--u)); flex: none; }
  svg { position: absolute; inset: 0; width: 100%; height: 100%; }
  .floor { fill: rgba(0, 0, 0, 0.2); filter: blur(14px); }
  .edge { fill: color-mix(in oklab, var(--c) 46%, #0c0b0a); } .rim { fill: color-mix(in oklab, var(--c) 66%, #14110f); }
  .light { fill: color-mix(in oklab, var(--c) 16%, #f7f0e2); } .dark { fill: color-mix(in oklab, var(--c) 62%, #b9aa95); } .last { fill: var(--mark); opacity: 0.72; }
  .man { position: absolute; left: 0; top: 0; width: calc(74 * var(--u)); height: calc(74 * var(--u));
    transform: translate(calc((var(--x) - 37) * var(--u)), calc((var(--y) - 60) * var(--u))); transition: transform calc(300ms * var(--m)) var(--out), opacity var(--t-in) var(--soft); }
  .man::before { content: ''; position: absolute; left: 20%; right: 14%; bottom: 7%; height: 20%; border-radius: 50%; background: rgba(0, 0, 0, 0.32); filter: blur(calc(2.5 * var(--u))); }
  .man img { position: relative; display: block; width: 100%; height: 100%; } .gone { opacity: 0; }
</style>
