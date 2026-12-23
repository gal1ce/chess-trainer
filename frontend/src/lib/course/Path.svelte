<script lang="ts">
  import { onMount } from 'svelte'
  import Icon from '../Icon.svelte'
  import { dur, unfold } from '../motion.svelte'
  import Face from '../ui/Face.svelte'
  import { mePlayer } from '../people.svelte'
  import { isDue, isKnown, knownLines, main, reach, run, side as replies, type Course, type Line, type Variation } from './course.svelte'
  import { SIGNS } from './signs'

  /** The course in chapters, one for each thing the opponent can do. One chapter lies open as a stairway of blocks, the others are one
   *  row each. Every variation has a sign of its own, every chapter a colour of its own; within a chapter the way goes from easy to hard.
   *  What lies further on is locked and grey; my own picture stands where I am. All sizes are in units of a field 660 wide. */
  let { course, at, onpick, locked = false }: { course: Course; at: string; onpick: (id: string) => void; locked?: boolean } = $props()

  const DX = 82, DY = 60, TOPROOM = 112, FOOT = 78
  // TOPROOM leaves room for my picture over the first block
  const SWAY = [0, 1, 0, -1]
  type Spot = { v: Variation; x: number; y: number; right: boolean; up: boolean; /** the one after it */ next?: string }
  const chapters = $derived(course.chapters.map((c, i) => {
    const vs = course.variations.filter(v => v.stage === i + 1)
    const spots: Spot[] = vs.map((v, k) => {
      const x = SWAY[k % 4], next = k + 1 < vs.length ? SWAY[(k + 1) % 4] - x : 0
      // the name stands on the side the way does not come from, a little higher when the way goes on there
      const right = k ? SWAY[(k - 1) % 4] < x : next < 0
      return { v, x: 330 + x * DX, y: TOPROOM + k * DY, right, up: next !== 0 && next > 0 === right, next: vs[k + 1]?.id }
    })
    return { ...c, n: i + 1, vs, spots, h: TOPROOM + (vs.length - 1) * DY + FOOT, known: vs.filter(isKnown).length }
  }))
  const mine = $derived(course.variations.find(v => v.id === at)?.stage ?? 1)
  /** the chapter that lies open: the one of the variation at hand, until another is asked for */
  let open_ = $derived<number>(mine)

  /** a rhombus with round corners about (80, 58) */
  function rhomb(w: number, h: number, r: number) {
    const p = [[80, 58 - h], [80 + w, 58], [80, 58 + h], [80 - w, 58]]
    const to = (a: number[], b: number[]) => { const l = Math.hypot(b[0] - a[0], b[1] - a[1]); return `${a[0] + (b[0] - a[0]) * r / l} ${a[1] + (b[1] - a[1]) * r / l}` }
    return p.map((c, i) => `${i ? 'L' : 'M'}${to(c, p[(i + 3) % 4])}Q${c[0]} ${c[1]} ${to(c, p[(i + 1) % 4])}`).join('') + 'Z'
  }
  /** the two faces in front: from the outermost points of the top straight down, and round the lower corner */
  const SIDE = (() => {
    const w = 77, h = 45, l = Math.hypot(w, h), a = w * 15 / l, b = h * 15 / l, x = 3 + a / 2, y = 80
    return `M${x} 58V${y}Q${3 + a / 2} ${y + b / 2} ${3 + a} ${y + b}L${80 - a} ${y + h - b}Q80 ${y + h} ${80 + a} ${y + h - b}L${157 - a} ${y + b}Q${157 - a / 2} ${y + b / 2} ${160 - x} ${y}V58Z`
  })()
  const TOP = rhomb(77, 45, 15), RIM = rhomb(74.5, 43.4, 14)

  let box: HTMLElement | undefined = $state()
  const target = () => box?.querySelector<HTMLElement>('.block[aria-current]')
  function show(smooth: boolean) {
    const t = target()
    if (!box || !t) return
    const y = (e: Element) => e.getBoundingClientRect().top - box!.getBoundingClientRect().top + box!.scrollTop
    // the first ones keep the heading of their chapter in sight
    const mid = y(t) + t.offsetHeight / 2 - box.clientHeight / 2, head = y(t.closest('section')!)
    box.scrollTo({ top: Math.min(mid, Math.max(head, y(t) + t.offsetHeight * 1.2 - box.clientHeight)), behavior: smooth && dur(1) ? 'smooth' : 'instant' })
  }
  let ready = false
  $effect(() => { at; chapters; show(ready); ready = true })
  onMount(() => {
    const ro = new ResizeObserver(() => show(false))
    ro.observe(box!)
    return () => ro.disconnect()
  })
  /** another chapter: its heading goes to the top, unless it is the one I am in */
  function unroll(n: number, e: MouseEvent) {
    open_ = open_ === n ? 0 : n
    const row = (e.currentTarget as HTMLElement).parentElement!
    if (open_ && open_ !== mine) setTimeout(() => row.scrollIntoView({ block: 'nearest', behavior: dur(1) ? 'smooth' : 'instant' }), dur(430))
  }
  function key(e: KeyboardEvent) {
    const d = { ArrowUp: -1, ArrowDown: 1 }[e.key]
    if (!d || locked || !(e.target as HTMLElement).matches('.block')) return
    e.preventDefault(); e.stopPropagation()
    const n = course.variations[course.variations.findIndex(v => v.id === at) + d]
    if (n) { onpick(n.id); requestAnimationFrame(() => target()?.focus({ preventScroll: true })) }
  }
  const open = $derived(reach(course)), order = $derived(new Map(course.variations.map((v, i) => [v.id, i])))
  const shut = (v: Variation) => order.get(v.id)! > open
  /** how full the dash of a line is: known, played through, or being played right now */
  const fill = (v: Variation, l: Line) => l.known ? 1 : run.task?.l.id === l.id && run.task.v.id === v.id && run.kind === 'learn' && !run.over ? Math.max(run.part, 0.08) : l.tried ? 0.5 : 0
  const left = (v: Variation) => replies(v).filter(l => !l.known).length
  const status = (v: Variation) => shut(v) ? (v.met.n ? `Met ${v.met.n} time${v.met.n === 1 ? '' : 's'}` : '') : isDue(v) ? 'Due again' : isKnown(v) ? (left(v) ? `Known, ${left(v)} side repl${left(v) === 1 ? 'y' : 'ies'} left` : 'Known') : v.lines.some(l => l.tried) ? `${knownLines(v)} of ${main(v).length} lines`
    : v.met.n ? `Met ${v.met.n} time${v.met.n === 1 ? '' : 's'}` : `${main(v).length} line${main(v).length === 1 ? '' : 's'}${replies(v).length ? `, ${replies(v).length} side repl${replies(v).length === 1 ? 'y' : 'ies'}` : ''}`
</script>

<!-- svelte-ignore a11y_no_static_element_interactions -->
<div class="scroll" bind:this={box} onkeydown={key}>
  <svg class="defs" aria-hidden="true"><defs>
    <linearGradient id="edge" gradientUnits="userSpaceOnUse" x1="0" x2="160" y1="0" y2="0"><stop offset="0.47" stop-color="#000" stop-opacity="0.12" /><stop offset="0.53" stop-color="#000" stop-opacity="0.34" /></linearGradient>
    <linearGradient id="lit" x1="0" x2="1" y1="0" y2="1"><stop offset="0" stop-color="#fff" stop-opacity="0.2" /><stop offset="0.6" stop-color="#fff" stop-opacity="0" /></linearGradient>
  </defs></svg>
  {#each chapters as c (c.n)}
    {@const far = shut(c.vs[0])}
    {@const unrolled = open_ === c.n}
    <section class="chapter s{c.n}" class:far class:unrolled>
      <button class="head" aria-expanded={unrolled} disabled={locked && c.n !== mine} onclick={(e) => unroll(c.n, e)}>
        <svg class="no" viewBox="0 0 160 132" aria-hidden="true"><path class="side" d={SIDE} /><path fill="url(#edge)" d={SIDE} /><path class="top" d={TOP} /><path fill="url(#lit)" d={TOP} /><path class="rim" d={RIM} /><text x="80" y="76">{c.n}</text></svg>
        <span class="what"><b>{c.name}</b>{#if c.how}<small>{c.how}</small>{/if}</span>
        <span class="much"><small>{c.known === c.vs.length ? 'Known' : c.known ? `${c.known} of ${c.vs.length} known` : `${c.vs.length} variation${c.vs.length === 1 ? '' : 's'}`}</small>
          <span class="dashes">{#each c.vs as v (v.id)}<i style:--f={isKnown(v) ? 1 : knownLines(v) / main(v).length || (v.lines.some(l => l.tried) ? 0.2 : 0)}></i>{/each}</span></span>
        <span class="turn"><Icon name="down" size={14} /></span>
      </button>
      {#if unrolled}<div transition:unfold onintroend={() => { if (c.n === mine) show(true) }}><div class="field" role="group" aria-label="{c.name}, the easiest first" style:--h={c.h}>
    {#each c.spots as s (s.v.id)}
      {@const v = s.v}
      {@const known = isKnown(v)}
      {@const locked_ = shut(v)}
      <button class="block" class:shut={locked_} class:next={order.get(v.id) === open && !run.kind && v.id !== at && !known} aria-current={v.id === at ? 'step' : undefined} disabled={locked && v.id !== at} style:--x={s.x} style:--y={s.y}
        onclick={() => onpick(v.id)} aria-label="{v.name}, {locked_ ? 'locked' : known ? 'known' : `${knownLines(v)} of ${v.lines.length} lines known`}">
        <svg viewBox="0 0 160 132" aria-hidden="true">
          {#snippet side()}<path class="side" d={SIDE} /><path fill="url(#edge)" d={SIDE} />{/snippet}
          {@render side()}
          <g class="lift">
            {@render side()}
            <path class="top" d={TOP} /><path fill="url(#lit)" d={TOP} /><path class="rim" d={RIM} />
            <ellipse class="shade" cx="80" cy="76" rx="27" ry="8" />
            <g class="sign">{#each [5, 4, 3, 2, 1, 0] as d (d)}<path class:face={!d} d={SIGNS[v.icon]} transform="translate(51 {20 + d}) scale(0.2266)" />{/each}</g>
          </g>
        </svg>
        {#if known}<span class="ok"><Icon name="check" size={11} /></span>{:else if locked_}<span class="ok lk"><Icon name="lock" size={11} /></span>{/if}
      </button>
      <span class="name" class:left={!s.right} class:up={s.up} class:aside={s.up && s.next === at} class:on={v.id === at} style:--x={s.x} style:--y={s.y} aria-hidden="true"><b>{v.name}</b>{#if !locked_ && !known}<span class="dashes">{#each main(v) as l (l.id)}<i style:--f={fill(v, l)}></i>{/each}</span>{/if}<small>{status(v)}</small></span>
    {/each}
    {#each c.spots.filter(s => s.v.id === at) as here (c.n)}<span class="me" style:--x={here.x} style:--y={here.y} aria-hidden="true"><Face player={mePlayer(course.side)} size={2} /></span>{/each}
      </div></div>{/if}
    </section>
  {/each}
</div>

<style>
  .scroll { position: relative; flex: 1; min-height: 0; overflow: auto; overscroll-behavior: contain; scrollbar-width: none; container-type: inline-size;
    mask-image: linear-gradient(transparent, #000 1.5rem, #000 calc(100% - 1.5rem), transparent); }
  .defs { position: absolute; width: 0; height: 0; }
  .field { --k: calc(min(100cqw, 46rem) / 660); position: relative; width: calc(660 * var(--k)); height: calc(var(--h) * var(--k)); margin: 0 auto; }
  /* one colour for each chapter */
  .s1 { --c: #35995f; } .s2 { --c: #2f93a6; } .s3 { --c: #dd7434; } .s4 { --c: #cb4460; } .s5 { --c: #9450ac; } .s6 { --c: #5b67c4; } .s7 { --c: #a07a3c; } .s8 { --c: #6c7d8c; }
  .chapter + .chapter .head::before { content: ''; position: absolute; top: 0; left: 0.75rem; right: 0.75rem; border-top: var(--hair) solid var(--line); }
  .head, .head:hover:not(:disabled), .head:active:not(:disabled) { background: none; box-shadow: none; scale: 1; }
  .head { position: relative; display: flex; align-items: center; gap: var(--s-3); width: 100%; padding: 0.55rem 0.75rem; min-height: 0; text-align: left; font-weight: 400; white-space: normal; border-radius: var(--r-2, 10px); }
  .head:disabled { opacity: 0.55; }
  .no { flex: none; width: 3.25rem; height: auto; overflow: visible; } .no text { font: 700 40px var(--font, inherit); fill: #fff; text-anchor: middle; }
  .what { flex: 1; min-width: 0; display: flex; flex-direction: column; gap: 1px; line-height: 1.3; } .what b { font-size: var(--fs-lg); font-weight: 640; text-wrap: balance; } .far .what b { color: var(--muted); }
  .much { flex: none; display: flex; flex-direction: column; align-items: flex-end; } .turn { flex: none; display: grid; color: var(--muted); transition: rotate var(--t-out) var(--out), color var(--t-out) var(--soft); } .unrolled .turn { rotate: 180deg; }
  .head:hover:not(:disabled) .turn { color: var(--text); } .no .top, .no .side { transition: fill var(--t-out) var(--soft); } .head:hover:not(:disabled) .rim { stroke: rgba(255, 255, 255, 0.5); }
  .far .no .top, .far .no .side { fill: color-mix(in oklab, var(--c) 34%, var(--stone)); } .far .no text { fill: color-mix(in oklab, var(--c) 20%, var(--stone-sign)); }
  .unrolled + .chapter .head::before { opacity: 0; }
  small { font-size: var(--fs-sm); font-weight: 400; letter-spacing: 0; color: var(--muted); }
  .block, .block:hover:not(:disabled), .block:active:not(:disabled) { background: none; box-shadow: none; scale: 1; }
  .block { position: absolute; left: calc((var(--x) - 80) * var(--k)); top: calc((var(--y) - 58) * var(--k)); width: calc(160 * var(--k)); height: calc(132 * var(--k)); min-height: 0; padding: 0; border-radius: 0;
    /* only the block itself takes the pointer, not the corners round it */
    clip-path: none; pointer-events: none; }
  .block:disabled { opacity: 1; } .block:focus-visible { outline: none; } .block:focus-visible .rim { stroke: #fff; stroke-width: 4; }
  .block svg { width: 100%; height: 100%; overflow: visible; }
  .block svg path { pointer-events: auto; } .block:disabled svg path { pointer-events: none; }
  .top, .side { fill: color-mix(in oklab, var(--c) 94%, #17171a); transition: fill var(--t-out) var(--soft); }
  .rim { fill: none; stroke: rgba(255, 255, 255, 0.16); stroke-width: 1.5; transition: stroke var(--t-out) var(--soft); }
  .shade { fill: rgba(0, 0, 0, 0.24); }
  .sign path { fill: color-mix(in oklab, var(--c) 62%, #000); transition: fill var(--t-out) var(--soft); }
  .sign .face { fill: color-mix(in oklab, var(--c) 14%, #fff); }
  .lift { transition: transform var(--t-out) var(--out); }
  .block:hover:not(:disabled) .lift { transform: translateY(-7px); transition-duration: var(--t-in); } .block:hover:not(:disabled) .rim { stroke: rgba(255, 255, 255, 0.5); }
  /* further on: the stone keeps a breath of its colour */
  .shut .top, .shut .side { fill: color-mix(in oklab, var(--c) 16%, var(--stone)); } .shut .sign path { fill: color-mix(in oklab, var(--stone) 70%, #000); } .shut .sign .face { fill: color-mix(in oklab, var(--c) 20%, var(--stone-sign)); }
  .scroll { --stone: #3a3a3f; --stone-sign: #77777e; } :global([data-mode='light']) .scroll { --stone: #c9c8c4; --stone-sign: #f4f3ef; }
  .shut + .name b { color: var(--muted); font-weight: 550; }
  /* the one to do next breathes */
  .next .lift { animation: breathe 2.6s var(--soft) infinite; } @keyframes breathe { 50% { transform: translateY(-6px); } }
  @media (prefers-reduced-motion: reduce) { .next .lift { animation: none; } } :global([data-anim='off']) .next .lift { animation: none; }
  /* you are here: the yellow of a move just made */
  .block[aria-current] .top, .block[aria-current] .side { fill: var(--mark); } .block[aria-current] .sign path { fill: color-mix(in oklab, var(--mark) 70%, #000); } .block[aria-current] .sign .face { fill: var(--mark-ink); }
  .block[aria-current] .lift, .block[aria-current]:hover:not(:disabled) .lift { transform: translateY(-12px); }
  .block:active:not(:disabled) .lift { transform: translateY(3px); }
  .ok { position: absolute; right: 14%; top: 14%; width: 1.375rem; height: 1.375rem; display: grid; place-items: center; border-radius: 50%; background: rgb(93, 168, 62); color: #fff; box-shadow: 0 0 0 2px var(--surface); }
  .lk { background: var(--text); color: var(--surface); } 
  .dashes { display: flex; gap: 3px; padding: 3px 0 1px; } .left .dashes { justify-content: flex-end; }
  .dashes i { width: 14px; height: 4px; border-radius: 2px; background: linear-gradient(to right, var(--c) calc(var(--f) * 100%), var(--tint-3) 0); }
  /* my own picture walks along */
  .me { position: absolute; z-index: 2; left: calc(var(--x) * var(--k)); top: calc((var(--y) - 60) * var(--k)); translate: -50% -100%; padding: 3px; border-radius: 9px; background: var(--mark); pointer-events: none;
    transition: left var(--t-page) var(--out), top var(--t-page) var(--out); }
  .me::after { content: ''; position: absolute; left: 50%; bottom: -6px; width: 14px; height: 7px; translate: -50% 0; background: inherit; clip-path: polygon(0 0, 100% 0, 50% 100%); }
  .name { position: absolute; top: calc(var(--y) * var(--k)); translate: 0 -50%; margin-top: calc(8 * var(--k)); display: flex; flex-direction: column; gap: 1px; line-height: 1.25; pointer-events: none;
    left: calc((var(--x) + 90) * var(--k)); width: calc((570 - var(--x)) * var(--k) - 0.25rem); }
  .name.left { left: 0.25rem; width: calc((var(--x) - 90) * var(--k) - 0.25rem); text-align: right; }
  .name.up { margin-top: calc(-14 * var(--k)); }
  /* my picture stands beside it, on the next block */
  .name { transition: transform var(--t-page) var(--out); } .name.aside { transform: translateX(calc(24 * var(--k))); } .name.left.aside { transform: translateX(calc(-24 * var(--k))); }
  .name b { font-weight: 600; text-wrap: balance; } .name.on b { font-weight: 680; }
  @container (max-width: 420px) { .me { scale: 0.65; transform-origin: 50% 100%; } .no { width: 2.5rem; } .what b { font-size: var(--fs-md); } .much small { display: none; } .dashes i { width: 8px; } .name { gap: 0; line-height: 1.15; } .name b { font-size: 0.72rem; } .name small { font-size: 0.68rem; } }
</style>
