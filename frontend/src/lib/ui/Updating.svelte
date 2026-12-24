<script lang="ts">
  import { Dialog } from 'bits-ui'
  import { untrack } from 'svelte'
  import { piece } from '../art.svelte'
  import { motionOk, unfold } from '../motion.svelte'
  import { boardArt, palette } from '../theme.svelte'
  import type { Mate } from './mate'
  import { play } from '../sound'
  import Sign from '../board/Sign.svelte'
  import { back, FRESH, install, restart, update } from '../update.svelte'

  /** Over everything while the app replaces itself: the corner of a board, five squares by five, in three dimensions and the player's own
   *  colours (mate.ts). Where the browser has no WebGL the same is drawn flat, with their own pieces.
   *  A knight and a king go round in a perpetual check for as long as the work takes; when the new version answers, the queen gives
   *  herself up and the knight mates (Philidor's smothered mate, every move of it legal). Then the new version opens. */
  type Man = { id: string; code: string; sq: string; out?: boolean }
  type Ply = [id: string, to: string, takes?: string]
  const BRILLIANT = '#0fa896'
  const N = 5, FILES = 'defgh'
  const START: Man[] = [
    { id: 'r', code: 'bR', sq: 'e8' }, { id: 'k', code: 'bK', sq: 'g8' }, { id: 'p1', code: 'bP', sq: 'g7' }, { id: 'p2', code: 'bP', sq: 'h7' },
    { id: 'b', code: 'bB', sq: 'd5' }, { id: 'q', code: 'wQ', sq: 'f5' }, { id: 'n', code: 'wN', sq: 'g5' },
  ]
  const ROUND: Ply[] = [['n', 'f7'], ['k', 'g8'], ['n', 'h6'], ['k', 'h8']]
  const OPEN: Ply[] = [['q', 'd5', 'b'], ['k', 'h8'], ...ROUND]
  const col = (sq: string) => FILES.indexOf(sq[0]), row = (sq: string) => 8 - +sq[1]
  const TILES = Array.from({ length: N * N }, (_, i) => ({ c: i % N, r: Math.floor(i / N) }))
  const KING = { c: col('h8'), r: row('h8') }
  /** what flies off at the end: angle, distance in squares, size, turn, which of three colours */
  const BITS = Array.from({ length: 72 }, (_, i) => ({ a: 92 + ((i * 137.5) % 176), d: 1.6 + ((i * 7) % 11) / 2.6, s: 0.08 + ((i * 5) % 7) / 48, t: ((i * 97) % 720) - 360, k: i % 3 }))

  let men = $state<Man[]>(START.map(m => ({ ...m }))), last = $state<string[]>([]), check = $state(false), quick = $state(false), sign = $state(false)
  let mate = $state(false), gone = $state(false), prog = $state(0)
  const els: Record<string, HTMLElement> = {}
  const u = $derived(update.v), job = $derived(u?.job)
  const failed = $derived(job?.phase === 'failed' || !!update.err)
  const steps = $derived(job?.steps ?? [])
  const at = $derived(steps.findIndex(s => s.state === 'working'))
  const share = $derived(job?.total ? (job.done ?? 0) / job.total : null)
  const mb = (n = 0) => Math.round(n / 1e6)
  const SAY: Record<string, string> = { 'Building the pages': 'Putting the new version together', 'Unpacking': 'Unpacking', 'Trying the new code': 'Trying it out', 'Trying it': 'Trying it out', 'Starting the new version': 'Changing over' }
  const title = $derived(mate ? 'Checkmate' : failed ? 'The update did not work' : u?.current && u.latest ? `Updating to ${u.latest.version}` : 'Updating')
  const say = $derived(mate ? (u?.current && u.latest ? `Lossless ${u.latest.version} is ready` : 'The new version is ready') : failed ? update.err || job?.error : update.lost ? 'The new version has not answered yet. If nothing happens, start Lossless again.'
    : update.ready ? 'Changing over' : at === 0 && share !== null ? `Downloading, ${mb(job?.done)} of ${mb(job?.total)} MB` : SAY[steps[at]?.name] ?? 'Changing over')


  let fresh = $state(!!sessionStorage.getItem(FRESH))         // the page after an update opens out of the dark
  sessionStorage.removeItem(FRESH)
  /** The scene is fetched as soon as an update is offered: once it runs, the server that has the files is about to go. */
  let code: Promise<typeof import('./mate')> | undefined
  const warm = () => (code ??= import('./mate').then(async m => { await m.warm(); return m }))
  $effect(() => { if (update.open || update.page) warm().catch(() => {}) })
  let flat = $state(false), three = $state.raw<Mate | null>(null)
  function scene(box: HTMLElement) {
    let off = false, mine: Mate | undefined
    warm().then(m => {
      if (off) return
      const art = boardArt()
      mine = new m.Mate(box, { light: art.light, dark: art.dark, mark: palette().mark, brilliant: BRILLIANT }, motionOk())
      for (const x of START) mine.add(x.id, x.code, x.sq)
      three = mine
    }).catch(e => { console.warn('The update is drawn flat:', e); if (!off) flat = true })
    return { destroy() { off = true; three = null; mine?.close() } }
  }
  $effect(() => { three?.progress(prog) })
  const wait = (ms: number) => new Promise(r => setTimeout(r, ms))

  function make([id, to, takes]: Ply) {
    const man = men.find(m => m.id === id)!
    last = [man.sq, to]; man.sq = to
    if (takes) men.find(m => m.id === takes)!.out = true
    check = id !== 'k' && id !== 'r'
    three?.move(id, to, takes, check, quick ? 380 : 560)
    // a knight jumps, the others glide
    if (id === 'n' && motionOk()) els.n?.animate([{ transform: 'none' }, { transform: 'translateY(-20%) scale(1.13)', offset: 0.45 }, { transform: 'scale(1.03, 0.96)', offset: 0.86 }, { transform: 'none' }], { duration: quick ? 380 : 520, easing: 'cubic-bezier(0.35, 0, 0.35, 1)' })
  }
  async function game(on: () => boolean) {
    men = START.map(m => ({ ...m })); last = []; check = quick = sign = mate = gone = false; prog = 0
    for (let t = 0; on() && !three && !flat && t < 5000; t += 50) await wait(50)
    if (!on()) return
    if (!three) flat = true
    if (motionOk()) {
      await wait(1100)
      const rest = [...OPEN]
      // until the new version answers; it is let in only when the knight stands on h6 and the king in the corner
      while (on() && (rest.length || !update.ready)) {
        if (!rest.length) rest.push(...ROUND)
        make(rest.shift()!)
        for (let t = 0; on() && t < (update.ready ? 430 : 1250); t += 50) await wait(50)
        if (update.ready) quick = true
      }
    } else {
      for (const p of OPEN) make(p)
      while (on() && !update.ready) await wait(100)
    }
    if (!on()) return
    await wait(250)
    make(['q', 'g8']); play('move', 200); if (three) { three.brilliant('g8', 360); play('brilliant', 400) } sign = true                       // !!
    await wait(1750)
    make(['r', 'g8', 'q']); play('capture', 200); sign = false; three?.brilliant()
    await wait(620)
    make(['n', 'f7']); play('check', 260)
    await wait(300)
    mate = true; three?.mate(); play('done', 120)
    await wait(2500); gone = true
    await wait(420); sessionStorage.setItem(FRESH, '1'); location.reload()
  }
  $effect(() => { if (!update.page || failed) return; let on = true; untrack(() => game(() => on)); return () => { on = false } })
  // the line round the board: the steps that are done, and within one the share that is loaded or, unknown, the time it takes
  $effect(() => {
    if (!update.page || failed) return
    const n = steps.length || 1, i = at, s = share, from = performance.now()
    const tick = () => { const p = update.ready ? 1 : i < 0 ? 0 : (i + (i === 0 && s !== null ? s : 0.92 * (1 - Math.exp(-(performance.now() - from) / 9000)))) / n; if (p > untrack(() => prog)) prog = p }
    tick(); const t = setInterval(tick, 250)
    return () => clearInterval(t)
  })
  let why = $state(false)
</script>

{#if fresh}<div class="dark" onanimationend={() => (fresh = false)}></div>{/if}

<Dialog.Root open={update.page}>
  <Dialog.Portal>
    <Dialog.Content class="updating" escapeKeydownBehavior="ignore" interactOutsideBehavior="ignore">
      <div class="all" class:gone class:failed class:mate class:quick>
        {#if !flat}<div class="three" aria-hidden="true" use:scene></div>{:else}<div class="bd" aria-hidden="true">
          <div class="halo"></div>
          <svg class="ring"><rect class="way" pathLength="1" /><rect class="done" pathLength="1" style:stroke-dashoffset={1 - prog} /></svg>
          {#each TILES as t}
            {@const sq = FILES[t.c] + (8 - t.r)}
            <div class="tile" class:last={last.includes(sq)} style="--c:{t.c};--r:{t.r};--far:{Math.hypot(t.c - KING.c, t.r - KING.r).toFixed(2)};--in:{t.c + t.r}"><i></i></div>
          {/each}
          {#key check && last[1]}{#if check || mate}{@const k = men.find(m => m.id === 'k')!}<div class="check" style="--c:{col(k.sq)};--r:{row(k.sq)}"></div>{/if}{/key}
          {#each men as m, i (m.id)}
            <div class="man" class:out={m.out} class:king={m.id === 'k'} class:up={m.sq === last[1]} style="--c:{col(m.sq)};--r:{row(m.sq)};--i:{i}"><div class="in"><img bind:this={els[m.id]} src={piece(m.code)} alt="" /></div></div>
          {/each}
          <!-- the sign measures itself by a whole board: this one hangs out to the left and below -->
          {#if sign}<div class="whole"><Sign kind="brilliant" col={6} row={0} wait={260} /></div>{/if}
          {#if mate}
            <div class="wave"></div><div class="wave two"></div>
            {#if motionOk()}{#each BITS as b}<b class="bit k{b.k}" style="--a:{b.a}deg;--d:{b.d};--s:{b.s};--t:{b.t}deg"></b>{/each}{/if}
          {/if}
        </div>{/if}
        <div class="tx">
          <Dialog.Title class="up-h">{title}</Dialog.Title>
          <Dialog.Description class="up-s" role={failed ? 'alert' : 'status'}>{say}</Dialog.Description>
          {#if failed}
            <div class="row"><button class="primary" onclick={u?.current ? install : restart} disabled={update.busy}>Try again</button><button onclick={back}>Back to the app</button></div>
            {#if job?.log?.length}<div class="log"><button class="quiet small" aria-expanded={why} onclick={() => (why = !why)}>What went wrong</button>{#if why}<pre transition:unfold>{job.log.join('\n')}</pre>{/if}</div>{/if}
          {/if}
        </div>
      </div>
    </Dialog.Content>
  </Dialog.Portal>
</Dialog.Root>

<style>
  :global(.updating) { position: fixed; inset: 0; z-index: 100; overflow: hidden auto; background: var(--ground); outline: 0; animation: up-in var(--t-out) var(--soft); }
  @keyframes -global-up-in { from { opacity: 0; } }
  .dark { position: fixed; inset: 0; z-index: 100; background: var(--ground); pointer-events: none; animation: up-out 700ms 200ms var(--soft) both; } @keyframes up-out { to { opacity: 0; } }
  .all { --q: round(down, clamp(2.5rem, min(6.5dvh, 14vw), 5.5rem), 1px); --red: 226 62 54; min-height: 100%; display: flex; flex-direction: column; align-items: center; justify-content: center; gap: calc(var(--q) * 0.55); padding: var(--s-6) var(--s-4); overflow: hidden; transition: opacity 400ms var(--soft), scale 400ms var(--soft); }
  .all.gone { opacity: 0; scale: 1.05; }

  /* the canvas is larger than the room it takes, so what jumps and flies is not cut off */
  .three { position: relative; flex: none; width: min(80vw, 38dvh, 27rem); aspect-ratio: 1.3; transition: opacity var(--t-out) var(--soft), filter var(--t-out) var(--soft); }
  .three > :global(canvas) { position: absolute; left: -50%; top: -50%; width: 200%; height: 200%; pointer-events: none; animation: up-in 700ms var(--soft); }
  .bd { position: relative; flex: none; width: calc(5 * var(--q)); height: calc(5 * var(--q)); transition: opacity var(--t-out) var(--soft), filter var(--t-out) var(--soft); }
  .failed :is(.bd, .three) { opacity: 0.4; filter: grayscale(1); }
  .halo { position: absolute; inset: -30%; background: radial-gradient(closest-side, rgb(var(--sq-rgb) / 0.13), transparent); opacity: 0; animation: up-in 1200ms 500ms var(--soft) forwards; } @keyframes up-lit { to { opacity: 1; } }
  .halo { animation-name: up-lit; }
  .ring { position: absolute; inset: -0.75rem; width: calc(100% + 1.5rem); height: calc(100% + 1.5rem); overflow: visible; }
  .ring rect { x: 1px; y: 1px; width: calc(100% - 2px); height: calc(100% - 2px); rx: 0.9rem; fill: none; stroke-width: 2px; }
  .way { stroke: var(--text); opacity: 0.1; } .done { stroke: var(--mark); stroke-linecap: round; stroke-dasharray: 1; transition: stroke-dashoffset 500ms var(--soft); }

  /* every square is a window on the board in use, so stone and wood keep their grain */
  .tile { position: absolute; left: calc(var(--c) * var(--q)); top: calc(var(--r) * var(--q)); width: var(--q); height: var(--q); overflow: hidden; animation: tile 520ms calc(var(--in) * 45ms) var(--out) backwards; }
  @keyframes tile { from { opacity: 0; scale: 0.6; } }
  .tile i { position: absolute; left: calc((var(--c) + 3) * var(--q) * -1); top: calc(var(--r) * var(--q) * -1); width: calc(8 * var(--q)); height: calc(8 * var(--q)); background: var(--board); }
  .tile::after { content: ''; position: absolute; inset: 0; background: var(--sq-last); opacity: 0; transition: opacity 260ms var(--soft); } .tile.last::after { opacity: 1; }
  .check { position: absolute; left: calc(var(--c) * var(--q)); top: calc(var(--r) * var(--q)); width: var(--q); height: var(--q); background: radial-gradient(circle, rgb(var(--red) / 0.95), rgb(var(--red) / 0.55) 45%, transparent 74%); animation: up-in 260ms 240ms var(--soft) backwards; }
  .mate .check { background: rgb(var(--red)); animation: none; }

  .man { position: absolute; left: 0; top: 0; width: var(--q); height: var(--q); translate: calc(var(--c) * var(--q)) calc(var(--r) * var(--q)); transition: translate 520ms cubic-bezier(0.35, 0, 0.2, 1), opacity 160ms 220ms linear, scale 200ms 200ms var(--soft); will-change: translate; }
  .quick .man { transition-duration: 380ms, 140ms, 180ms; } .man.up { z-index: 2; } .man.out { opacity: 0; scale: 0.7; }
  .in { width: 100%; height: 100%; animation: drop 480ms calc(420ms + var(--i) * 60ms) cubic-bezier(0.3, 1.4, 0.5, 1) backwards; } @keyframes drop { from { opacity: 0; transform: translateY(-35%) scale(1.15); } }
  .man img { display: block; width: 100%; height: 100%; }
  .whole { position: absolute; z-index: 4; left: calc(-3 * var(--q)); top: 0; width: calc(8 * var(--q)); height: calc(8 * var(--q)); container-type: inline-size; pointer-events: none; }

  /* ------------------------------------------------ mate: the board jumps from the king outwards, and he falls */
  .mate .tile { animation: jump 620ms calc(var(--far) * 75ms) var(--soft); } @keyframes jump { 35% { translate: 0 -9%; filter: brightness(1.16); } 70% { translate: 0 2%; } }
  .mate .king { z-index: 3; } .mate .king .in { transform-origin: 50% 88%; animation: fall 760ms 120ms cubic-bezier(0.45, 0, 0.75, 1) forwards; }
  @keyframes fall { 18% { transform: rotate(-9deg); } 78% { transform: translate(-36%, -24%) rotate(84deg); } 88% { transform: translate(-36%, -24%) rotate(77deg); } 100% { transform: translate(-36%, -24%) rotate(84deg); } }
  .mate .ring { animation: flash 900ms var(--soft); } @keyframes flash { 25% { filter: drop-shadow(0 0 0.7rem var(--mark)) brightness(1.4); } }
  .mate .halo { animation: burst 1600ms var(--out) forwards; } @keyframes burst { from { opacity: 1; } 25% { opacity: 1; scale: 1.35; filter: brightness(2.6); } to { opacity: 1; scale: 1.2; } }
  .wave, .bit { position: absolute; left: calc(4.5 * var(--q)); top: calc(0.5 * var(--q)); pointer-events: none; }
  .wave { z-index: 4; width: calc(12 * var(--q)); height: calc(12 * var(--q)); margin: calc(-6 * var(--q)); border-radius: 50%; border: calc(var(--q) * 0.09) solid var(--mark); opacity: 0; animation: wave 1100ms var(--out); } .two { border-width: 1px; animation-delay: 150ms; }
  @keyframes wave { from { scale: 0.05; opacity: 0.95; } to { scale: 1; opacity: 0; } }
  .bit { z-index: 5; width: calc(var(--q) * var(--s)); height: calc(var(--q) * var(--s)); margin: calc(var(--q) * var(--s) / -2); border-radius: 18%; opacity: 0; background: var(--mark); animation: fly 1500ms cubic-bezier(0.12, 0.75, 0.3, 1); } .k1 { background: var(--sq-light); } .k2 { background: rgb(var(--red)); }
  @keyframes fly { from { opacity: 1; transform: none; } 65% { opacity: 1; } to { opacity: 0; transform: rotate(var(--a)) translateX(calc(var(--d) * var(--q))) rotate(var(--t)) scale(0.5); } }

  .tx { position: relative; z-index: 6; display: flex; flex-direction: column; align-items: center; gap: var(--s-2); text-align: center; }
  :global(.up-h) { margin: 0; font-size: clamp(1.5rem, 1.8vw, 2rem); font-weight: 680; line-height: 1.1; letter-spacing: -0.03em; }
  .mate :global(.up-h) { animation: word 620ms cubic-bezier(0.3, 1.5, 0.5, 1); } @keyframes word { from { scale: 0.7; opacity: 0; } }
  :global(.up-s) { margin: 0; min-height: 1.5em; font-size: var(--fs-lg); color: var(--muted); font-variant-numeric: tabular-nums; }
  @media (prefers-reduced-motion: reduce) { .tile, .in, .mate .tile, .wave { animation: none; } .mate .king .in { animation: none; transform: translate(-36%, -24%) rotate(84deg); } }
  .row { gap: var(--s-2); padding-top: var(--s-2); }
  .log { width: min(100%, 44rem); color: var(--muted); }
  pre { max-height: 24dvh; overflow: auto; margin-top: var(--s-3); padding: var(--s-4); border-radius: var(--r-lg); background: var(--tint); font: 0.8125rem/1.6 ui-monospace, monospace; text-align: left; white-space: pre-wrap; overflow-wrap: anywhere; }
</style>
