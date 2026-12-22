<script lang="ts" module>
  export type Mode = 'find' | 'name' | 'play' | 'write'
  export type Trial = { mode: Mode; orientation: 'w' | 'b'; target: string; answer: string; correct: boolean; ms: number }
  /** Either limit can be 0, meaning none; with both, whichever comes first ends the run. A right answer gives `bonus` seconds
   *  back, only when it came within `within` seconds if that is set. */
  export type Run = { secs: number; n: number; bonus: number; within: number }
</script>

<script lang="ts">
  import { onDestroy, onMount, untrack } from 'svelte'
  import { Chess } from 'chess.js'
  import { api } from '../api'
  import type { Badge, Mark } from '../board/Board.svelte'
  import OnBoard from '../board/OnBoard.svelte'
  import { prefs } from '../theme.svelte'
  import { play } from '../sound'
  import { rise } from '../motion.svelte'

  let { mode, side, run, weights = {}, onfinish }: {
    mode: Mode; side: 'w' | 'b' | 'random'; run: Run
    weights?: Record<string, number>
    onfinish: (trials: Trial[]) => void
  } = $props()

  const FILES = 'abcdefgh'
  const ALL = [...FILES].flatMap(f => [1, 2, 3, 4, 5, 6, 7, 8].map(r => f + r))
  const EMPTY = '8/8/8/8/8/8/8/8 w - - 0 1'

  let trials: Trial[] = $state([])
  let orientation: 'w' | 'b' = $state('w')
  let target = $state('')                    // square (find/name) or SAN (play/write)
  let fen = $state(EMPTY)
  let lastMove: [string, string] | null = $state(null)
  let marks: Mark[] = $state([])
  let flash: { sq: string; kind: 'good' | 'bad' } | null = $state(null)
  let badges: Badge[] = $state([])
  let typed = $state('')
  let feedback: { ok: boolean; text: string } | null = $state(null)
  let shownAt = 0
  let busy = false
  let over = false
  // the clock runs only while a question is open: not while a position loads or a wrong answer is explained
  const R = untrack(() => ({ ...run }))      // a run's length is fixed when it starts
  let left = $state(R.secs), full = $state(R.secs), won = $state.raw<{ s: number } | null>(null)
  let asking = false, seen = 0, tick = 0
  let positions: { fen: string; uci: string; san: string }[] = []
  let inputEl: HTMLInputElement | undefined = $state()

  function pickSide(): 'w' | 'b' { return side === 'random' ? (Math.random() < 0.5 ? 'w' : 'b') : side }

  function pickSquare(): string {
    // weak squares come up more often; never the same square twice in a row
    const pool = ALL.filter(s => s !== target)
    const w = pool.map(s => weights[s] ?? 2)
    let r = Math.random() * w.reduce((a, b) => a + b, 0)
    for (let i = 0; i < pool.length; i++) { r -= w[i]; if (r <= 0) return pool[i] }
    return pool[pool.length - 1]
  }

  async function next() {
    if (over) return
    asking = false
    feedback = null
    typed = ''
    marks = []
    badges = []
    lastMove = null
    orientation = pickSide()
    if (mode === 'find' || mode === 'name') {
      fen = EMPTY
      target = pickSquare()
      if (mode === 'name') marks = [{ sq: target, kind: 'select' }]
      open()
    } else {
      if (positions.length < 3) positions.push(...await api.get('/api/coords/positions?n=40'))
      const p = positions.shift()!
      target = p.san
      fen = p.fen
      if (side === 'random') orientation = p.fen.split(' ')[1] as 'w' | 'b'   // seen from the side that moves
      if (mode === 'write') {
        const c = new Chess(p.fen)
        const m = c.move(p.san)
        busy = true
        await new Promise(r => setTimeout(r, 350))
        fen = c.fen()
        lastMove = [m.from, m.to]
        // the two squares are the question here, so they show even when the last move is not marked otherwise
        if (!prefs.v.showLast) marks = [{ sq: m.from, kind: 'select' }, { sq: m.to, kind: 'select' }]
        await new Promise(r => setTimeout(r, 250))
        busy = false
      }
      open()
    }
    setTimeout(() => inputEl?.focus(), 0)
  }

  function open() { shownAt = seen = performance.now(); asking = true }

  function record(answer: string, correct: boolean) {
    const ms = Math.round(performance.now() - shownAt)
    asking = false
    trials.push({ mode, orientation, target, answer, correct, ms })
    if (correct && R.secs && R.bonus && (!R.within || ms <= R.within * 1000)) {
      left += R.bonus
      full = Math.max(full, left)
      won = { s: R.bonus }
    }
  }

  function finish() {
    if (over) return
    over = true
    onfinish($state.snapshot(trials) as Trial[])
  }

  function after(ok: boolean, text: string, delay: number) {
    feedback = { ok, text }
    if (!ok) play('wrong')
    else if (mode === 'find' || mode === 'name') play('tick')
    busy = true
    // the last answer is shown like the others before the run ends
    setTimeout(() => { busy = false; if (R.n && trials.length >= R.n) finish(); else next() }, delay)
  }

  // find: click the named square
  function onsquare(sq: string) {
    if (mode !== 'find' || busy || !target) return
    const ok = sq === target
    record(sq, ok)
    flash = { sq, kind: ok ? 'good' : 'bad' }
    if (!ok) { marks = [{ sq: target, kind: 'good' }]; badges = [{ sq, kind: 'bad' }] }
    after(ok, ok ? '' : `That was ${sq}. ${target} is marked.`, ok ? 120 : 1100)
  }

  // name: type the highlighted square
  function onNameInput() {
    typed = typed.toLowerCase().replace(/[^a-h1-8]/g, '').slice(0, 2)
    if (typed.length === 2 && !busy) {
      const ok = typed === target
      record(typed, ok)
      flash = { sq: target, kind: ok ? 'good' : 'bad' }
      if (!ok) badges = [{ sq: target, kind: 'bad' }]
      after(ok, ok ? '' : `It is ${target}.`, ok ? 120 : 1100)
    }
  }

  // play: make the move that is written
  const strip = (s: string) => s.replace(/[+#!?]/g, '').replace(/0/g, 'O').trim()
  function onmove(m: { san: string; from: string; to: string }) {
    if (mode !== 'play' || busy) return false
    const ok = strip(m.san) === strip(target)
    record(m.san, ok)
    if (ok) {
      const c = new Chess(fen)
      c.move(m.san)
      fen = c.fen()
      lastMove = [m.from, m.to]
      after(true, '', 350)
    } else {
      const c = new Chess(fen)
      const t = c.move(target)
      marks = [{ sq: t.from, kind: 'good' }, { sq: t.to, kind: 'good' }]
      after(false, `You played ${m.san}. ${target} is ${t.from} → ${t.to}.`, 1600)
    }
    return true
  }

  // write: type the move that was played
  function submitWrite(e: Event) {
    e.preventDefault()
    if (busy || !typed.trim()) return
    const ok = strip(typed) === strip(target)
    record(typed.trim(), ok)
    after(ok, ok ? '' : `It was ${target}.`, ok ? 300 : 1600)
  }

  onMount(() => {
    next()
    if (!R.secs) return
    const run = () => {
      const now = performance.now()
      if (asking) { left = Math.max(0, left - (now - seen) / 1000); seen = now }
      if (left <= 0) finish(); else tick = requestAnimationFrame(run)
    }
    tick = requestAnimationFrame(run)
  })
  onDestroy(() => { over = true; cancelAnimationFrame(tick) })

  const correct = $derived(trials.filter(t => t.correct).length)
</script>

<OnBoard {fen} {orientation} {marks} {lastMove} {flash} {badges} labels="off" fixed sound={mode === 'play' || mode === 'write'} tray={false}
         movable={mode === 'play' ? 'both' : 'none'} {onmove} {onsquare} check={mode !== 'find' && mode !== 'name'} />

<div class="stack">
  <section class="sec" aria-label="Run">
    <div class="track" aria-hidden="true"><i class:data={!R.secs} style:scale="{R.secs ? left / full : R.n ? 1 - trials.length / R.n : 1} 1"></i></div>
    <div class="top">{#if R.secs}<span class="clock" class:low={left < 5}><b>{left < 10 ? left.toFixed(1) : Math.ceil(left)}</b> s{#each won ? [won] : [] as w (w)}<span class="won" aria-hidden="true">+{w.s}</span>{/each}</span>{/if}{#if R.n}<span><b>{Math.max(0, R.n - trials.length)}</b> to go</span>{/if}<span><b>{correct}</b> of {trials.length} right</span><span class="spacer"></span><button class="quiet small" onclick={finish}>Stop</button></div>
    <div class="ask">
      {#if mode === 'find'}
        <p class="muted">Click this square</p>
        {#key trials.length}<p class="target" in:rise={{ y: 0, ms: 200 }}>{target}</p>{/key}
      {:else if mode === 'name'}
        <p class="muted">Type the name of the marked square</p>
        <input class="sqin" bind:this={inputEl} bind:value={typed} oninput={onNameInput} maxlength="2" autocomplete="off" spellcheck="false" aria-label="Square" />
      {:else if mode === 'play'}
        <p class="muted">Play this move for {fen.split(' ')[1] === 'w' ? 'White' : 'Black'}</p>
        {#key trials.length}<p class="target" in:rise={{ y: 0, ms: 200 }}>{target}</p>{/key}
      {:else}
        <p class="muted">Write the move that was just played</p>
        <form onsubmit={submitWrite} class="row"><input class="sanin" bind:this={inputEl} bind:value={typed} autocomplete="off" spellcheck="false" placeholder="Nxe5" aria-label="Move" /><button class="primary" type="submit">Check</button></form>
      {/if}
      <p class="fb" aria-live="polite">{feedback?.text ?? ''}</p>
      <p class="muted small">You are sitting on {orientation === 'w' ? "White's" : "Black's"} side.</p>
    </div>
  </section>
  <section class="sec grow" aria-label="Answers">
    <div class="sec-head"><h2>Answers</h2>{#if !trials.length}<p class="muted">Each answer lands here with its time.</p>{/if}</div>
    <div class="sec-body">
      <ol class="ans">{#each trials.toReversed() as t, i (trials.length - i)}<li class:bad={!t.correct} in:rise={{ y: 8, ms: 260 }}><b>{t.target}</b><span class="muted small">{(t.ms / 1000).toFixed(1)} s</span></li>{/each}</ol>
    </div>
  </section>
</div>

<style>
  .track { height: 4px; background: var(--tint-2); } .track i { display: block; height: 100%; background: var(--mark); transform-origin: left; } .track i.data { transition: scale var(--t-move) var(--out); }
  .clock { position: relative; min-width: 3.4rem; } .low b { color: var(--c-blunder); }
  .won { position: absolute; left: 100%; top: 0; font-weight: 650; color: var(--c-best); opacity: 0; animation: won calc(900ms * var(--m)) var(--out); }
  @keyframes won { from { opacity: 0; translate: 0 0.6rem; } 25%, 60% { opacity: 1; translate: 0 0; } }
  .top { display: flex; align-items: center; gap: var(--s-5); padding: var(--s-3) var(--s-3) 0 var(--in); color: var(--muted); }
  .top b { color: var(--text); font-size: var(--fs-lg); }
  .ask { display: flex; flex-direction: column; align-items: center; text-align: center; gap: var(--s-3); padding: var(--s-7) var(--in); }
  .target { font-size: clamp(4rem, 6vw, 7rem); font-weight: 700; font-stretch: 115%; line-height: 1; letter-spacing: -0.03em; }
  .sqin { width: 2.4em; min-height: 1.5em; font-size: clamp(2.5rem, 4vw, 4rem); font-weight: 700; text-align: center; padding: 0; }
  .sanin { width: 10rem; font-size: var(--fs-xl); min-height: 2.5rem; font-weight: 600; } .row .primary { min-height: 2.5rem; }
  .fb { min-height: 1.6rem; font-size: var(--fs-lg); font-weight: 600; color: var(--c-blunder); }
  .ans { list-style: none; padding: 0; display: grid; grid-template-columns: repeat(auto-fill, minmax(5rem, 1fr)); gap: var(--s-2); }
  .ans li { display: flex; flex-direction: column; padding: 0.5rem 0.65rem; border-radius: 8px; background: var(--wash-ok); line-height: 1.35; }
  .ans li.bad { background: var(--wash-bad); } .ans li.bad b { color: var(--c-blunder); }
</style>
