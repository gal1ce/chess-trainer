<script lang="ts">
  import { onDestroy, onMount } from 'svelte'
  import { onControl } from '../router.svelte'
  import { ui } from '../stores.svelte'
  import { api } from '../api'
  import { labelState, loadLabelLevels } from '../labels.svelte'
  import OnBoard from '../board/OnBoard.svelte'
  import Seg from '../ui/Seg.svelte'
  import Step from '../ui/Step.svelte'
  import { prefs, setUi } from '../theme.svelte'
  import { rise } from '../motion.svelte'
  import { EMPTY, type Heat } from '../stage.svelte'
  import Icon from '../Icon.svelte'
  import { dayName } from '../history.svelte'
  import Answers, { type Answer } from '../coords/Answers.svelte'
  import Drill, { type Mode, type Run, type Trial } from '../coords/Drill.svelte'

  const MODES: { id: Mode; name: string; desc: string }[] = [
    { id: 'find', name: 'Find the square', desc: 'A square is named, you click it.' },
    { id: 'name', name: 'Name the square', desc: 'A square is marked, you type its name.' },
    { id: 'play', name: 'Play the move', desc: 'A move in notation, you play it on a real position.' },
    { id: 'write', name: 'Write the move', desc: 'A move is played, you write it in notation.' },
  ]
  const LEVEL_TEXT: Record<string, string> = {
    full: 'on every square', edge: 'on the edge', faint: 'faint, on the edge', off: 'gone',
  }

  let mode: Mode = $state('find')
  let side: 'w' | 'b' | 'random' = $state('random')
  const run = $derived<Run>({ ...prefs.v.drill, n: Math.round(prefs.v.drill.n) })
  const setRun = (p: Partial<Run>) => setUi({ drill: { ...prefs.v.drill, ...p } })
  const many = (n: number, w: string) => `${n} ${w}${n === 1 ? '' : 's'}`
  /** the run in words, so the four numbers never have to be worked out */
  const inWords = $derived.by(() => {
    const { secs, n, bonus, within } = run
    if (!secs && !n) return 'Runs until you stop it.'
    if (!secs) return `${many(n, 'question')}, as long as you need.`
    const extra = bonus ? ` Each right answer${within ? ` within ${many(within, 'second')}` : ''} gives ${bonus} back.` : ''
    return `${many(secs, 'second')}${n ? `, ${many(n, 'question')} at most` : ', as many questions as you manage'}.${extra}`
  })
  const sec = (ms: number) => `${(ms / 1000).toFixed(1)} s`
  let playing = $state(false)
  let result: { mode: Mode; trials: Trial[]; levels: any } | null = $state(null)
  let levels: any = $state(null)
  type Sum = { n: number; median_ms: number; accuracy: number }
  type Stats = { squares: Record<string, Sum>; pieces: Record<string, Sum>; total: (Sum & { right: number }) | null; other: number }
  let own = $state.raw<Stats | null>(null)            // of the exercise that is chosen, from the side that is shown
  const stats = $derived(own?.squares ?? {})
  let statsSide: 'w' | 'b' = $state('w')

  // the board shows one run, the last one unless an older one is chosen, or all of them together
  type Past = Sum & { ts: number; right: number; trials: (Answer & { square: string | null })[] }
  let view: 'run' | 'all' = $state('run')
  let runs = $state.raw<Past[] | null>(null)          // newest first
  let back = $state(0)
  const past = $derived(view === 'run' ? runs?.[back] : undefined)
  const pastSide = $derived(past && past.trials.filter(t => t.orientation === 'w').length * 2 >= past.n ? 'w' : 'b')
  const when = (ts: number) => `${dayName(ts)}, ${new Date(ts * 1000).toLocaleTimeString('en-GB', { hour: '2-digit', minute: '2-digit' })}`

  const ORDER = ['Pawn', 'Knight', 'Bishop', 'Rook', 'Queen', 'King', 'Castling']
  const pieces = $derived(ORDER.flatMap(k => (own?.pieces?.[k] ? [[k, own.pieces[k]] as const] : [])))

  const squareMode = $derived(mode === 'find' || mode === 'name')

  // weak squares come up more often in the next run: slow or missed squares get more weight
  const weights = $derived.by(() => {
    const w: Record<string, number> = {}
    for (const [sq, s] of Object.entries(stats)) {
      w[sq] = 1 + (1 - s.accuracy) * 6 + Math.min(3, Math.max(0, (s.median_ms - 1500) / 700))
    }
    return w
  })

  let asked = 0
  /** turn: show the other side when this exercise was only ever done from there */
  async function loadStats(turn = false) {
    const no = ++asked, m = mode, s = statsSide
    const list: Promise<Past[]> = api.get(`/api/coords/runs?mode=${m}`)
    const get = (o: 'w' | 'b'): Promise<Stats> => api.get(`/api/coords/stats?mode=${m}&orientation=${o}`)
    let r = await get(s), at = s
    if (turn && !r.total && r.other) r = await get((at = s === 'w' ? 'b' : 'w'))
    const l = await list
    if (no !== asked) return
    own = r
    runs = l
    statsSide = at
  }
  function choose(m: Mode) { if (m !== mode) { mode = m; own = runs = null; back = 0; loadStats(true) } }

  async function loadLevels() {
    levels = await api.get('/api/coords/levels')
  }

  onMount(() => { loadLevels(); loadStats(true) })
  $effect(() => { ui.session = playing })
  onDestroy(() => (ui.session = false))

  function start() {
    result = null
    playing = true
  }

  async function finished(trials: Trial[]) {
    playing = false
    let lv = levels
    if (trials.length) lv = await api.post('/api/coords/trials', { trials })
    const before = { w: labelState.w, b: labelState.b }
    levels = lv
    await loadLabelLevels()
    back = 0
    if (trials.length) view = 'run'
    result = { mode, trials, levels: { before, after: { w: lv.w, b: lv.b } } }
    if (trials.length) statsSide = trials.filter(t => t.orientation === 'w').length * 2 >= trials.length ? 'w' : 'b'
    loadStats()
  }

  const summary = $derived.by(() => {
    if (!result || result.mode !== mode || !result.trials.length) return null
    const t = result.trials
    const ms = t.map(x => x.ms).sort((a, b) => a - b)
    const med = ms[Math.floor(ms.length / 2)]
    const miss = t.filter(x => !x.correct)
    return { n: t.length, correct: t.length - miss.length, median: med, misses: miss.slice(0, 12) }
  })

  // green when fast and sure, through amber, to red when slow or missed; reading and playing a move takes longer than a square
  const quick = $derived(squareMode ? 1200 : 3000), slow = $derived(squareMode ? 4000 : 10000)
  /** the squares of one run; one that was asked twice counts with both answers */
  const pastSquares = $derived.by(() => {
    const by: Record<string, Answer[]> = {}
    for (const t of past?.trials ?? []) if (t.square) (by[t.square] ??= []).push(t)
    return Object.fromEntries(Object.entries(by).map(([sq, l]): [string, Sum] => {
      const ms = l.map(t => t.ms).sort((a, b) => a - b), h = ms.length >> 1
      return [sq, { n: l.length, median_ms: ms.length % 2 ? ms[h] : (ms[h - 1] + ms[h]) / 2, accuracy: l.filter(t => t.correct).length / l.length }]
    }))
  })
  const heat = $derived.by((): Heat => Object.fromEntries(Object.entries(view === 'run' ? pastSquares : stats).map(([sq, s]) => {
    const bad = Math.min(1, (1 - s.accuracy) * 2.5 + Math.max(0, (s.median_ms - quick) / (slow - quick)))
    const t = (s.median_ms / 1000).toFixed(1)
    return [sq, { color: `hsl(${140 - bad * 135} 58% ${70 - bad * 6}%)`, text: t, title: view === 'run' && s.n === 1 ? `${sq}: ${t} s, ${s.accuracy ? 'right' : 'missed'}` : `${sq}: ${t} s, ${Math.round(s.accuracy * 100)}% right over ${view === 'run' ? '' : 'the last '}${s.n}` }]
  })))

  function onkey(e: KeyboardEvent) {
    if (!playing && e.key === 'Enter' && !onControl(e) && !document.querySelector('.jump, .menu')) start()
  }
</script>

<svelte:window onkeydown={onkey} />

{#if playing}
  <Drill {mode} {side} {run} weights={squareMode ? weights : {}} onfinish={finished} />
{:else}
  <OnBoard fen={EMPTY} orientation={past ? pastSide : statsSide} labels="off" tray={false} {heat} />
  <div class="stack mid">
    <section class="sec" aria-label="Squares">
      {#if result && summary}
        <div class="sec-head top" in:rise aria-live="polite">
          <p class="score"><b>{summary.correct}</b><span class="muted">of {summary.n} right, {(summary.median / 1000).toFixed(1)} s each</span></p>
          {#if summary.misses.length}<p class="muted">Missed {summary.misses.map(m => (m.answer ? `${m.target} (you said ${m.answer})` : m.target)).join(', ')}.</p>{/if}
          {#each ['w', 'b'] as const as o}{#if result.levels.before[o] !== result.levels.after[o]}<p class="res-win"><b>From {o === 'w' ? "White's" : "Black's"} side the board labels are now {LEVEL_TEXT[result.levels.after[o]]}.</b></p>{/if}{/each}
        </div>
      {:else}<div class="sec-head top" in:rise={{ y: 8 }}><h1>Know the board by name.</h1><p class="muted">Short runs, until e5 and c3 need no thought.</p></div>{/if}
      <div class="set">
        <div class="modes" role="group" aria-label="Exercise">
          {#each MODES as m}<button class="mode" aria-pressed={mode === m.id} onclick={() => choose(m.id)}><b>{m.name}</b><span class="muted small">{m.desc}</span></button>{/each}
        </div>
        <div class="run">
          <div class="limits">
            <span class="f"><span class="small muted">Time</span><Step label="Time" unit="s" zero="No limit" step={5} max={3600} value={run.secs} onchange={(v) => setRun({ secs: v })} /></span>
            <span class="f"><span class="small muted">Questions</span><Step label="Questions" zero="No limit" step={5} max={500} value={run.n} onchange={(v) => setRun({ n: Math.round(v) })} /></span>
            <span class="f"><span class="small muted">Bonus for a right answer</span><Step label="Bonus for a right answer" unit="s" zero="None" max={60} disabled={!run.secs} value={run.bonus} onchange={(v) => setRun({ bonus: v })} /></span>
            <span class="f"><span class="small muted">If answered within</span><Step label="If answered within" unit="s" zero="Any time" max={60} disabled={!run.secs || !run.bonus} value={run.within} onchange={(v) => setRun({ within: v })} /></span>
          </div>
          <p class="muted" aria-live="polite">{inWords}</p>
        </div>
        <div class="acts">
          <button class="primary" onclick={start}>{result?.mode === mode ? 'Go again' : 'Start'} <kbd>↵</kbd></button>
          <span class="as"><span class="muted">sitting on</span><Seg label="Board side" options={[{ v: 'w', l: 'White' }, { v: 'b', l: 'Black' }, { v: 'random', l: 'Both' }]} value={side} onchange={(v) => (side = v as typeof side)} /></span>
        </div>
      </div>
    </section>

    <section class="sec" aria-label="How well you know it">
      <div class="sec-head">
        <div class="row"><h2>{MODES.find(m => m.id === mode)!.name}</h2><span class="spacer"></span><Seg small label="Times shown on the board" options={[{ v: 'run', l: 'One run' }, { v: 'all', l: 'All runs' }]} value={view} onchange={(v) => (view = v as typeof view)} /></div>
        {#if view === 'run'}
          {#if past && runs}
            <div class="row line"><p><b>{back ? when(past.ts) : 'Last run'}</b>{#if !back}<span class="muted">, {when(past.ts).replace(/^(Today|Yesterday)/, w => w.toLowerCase())}</span>{/if}</p><span class="spacer"></span>
              {#if runs.length > 1}<button class="quiet small icon" title="Older run" aria-label="Older run" disabled={back >= runs.length - 1} onclick={() => back++}><Icon name="prev" size={16} /></button><button class="quiet small icon" title="Newer run" aria-label="Newer run" disabled={!back} onclick={() => back--}><Icon name="next" size={16} /></button>{/if}</div>
            <p class="muted" aria-live="polite">{past.right} of {past.n} right, usually in {sec(past.median_ms)}. The board shows only this run.</p>
          {:else if runs}<p class="muted">No run yet. Finish one and the board shows your time for each answer.</p>{/if}
        {:else}
          <div class="row line">{#if own?.total}<p><b>{own.total.right} of {own.total.n}</b> right, usually in <b>{sec(own.total.median_ms)}</b>.</p>{/if}<span class="spacer"></span><Seg small label="Side shown on the board" options={[{ v: 'w', l: 'White' }, { v: 'b', l: 'Black' }]} value={statsSide} onchange={(v) => { statsSide = v as 'w' | 'b'; loadStats() }} /></div>
          <p class="muted">{!own ? '' : !own.total ? `Nothing from ${statsSide === 'w' ? "White's" : "Black's"} side yet. Finish a run and the board fills with your times.` : squareMode ? 'The board shows your usual time on each square, over its last 10 answers. Red means slow or missed; those come up more often.' : 'The board shows your usual time by the square a move lands on, over its last 10 answers. Red means slow or missed.'}</p>
        {/if}
      </div>
      {#if view === 'run'}
        {#if past}{#key past.ts}<div class="past"><Answers trials={past.trials} full /></div>{/key}{/if}
      {:else if !squareMode}
        {#if pieces.length}
          <table class="pc"><thead><tr><th scope="col">Piece</th><th scope="col">Answers</th><th scope="col">Right</th><th scope="col">Time</th></tr></thead>
            <tbody>{#each pieces as [k, p] (k)}<tr><th scope="row">{k}</th><td>{p.n}</td><td>{Math.round(p.accuracy * 100)}%</td><td>{sec(p.median_ms)}</td></tr>{/each}</tbody></table>
          <p class="muted small note">The last 10 answers for each piece.</p>
        {/if}
      {:else if levels}
        <p class="muted note">The labels on the board fade as you learn squares, by finding or by naming them: under 2 seconds at 95% right moves you to the next step.</p>
        <div class="lv">
          {#each ['w', 'b'] as const as o}
            {@const p = levels[o + '_progress']}
            <div class="l"><div class="row"><b>{o === 'w' ? "White's side" : "Black's side"}</b><span class="spacer"></span><span class="muted small">Labels {LEVEL_TEXT[levels[o]]}</span></div>
              {#if levels[o] !== 'off'}<span class="bar"><i style:scale="{Math.min(1, p.trials / p.needed)} 1"></i></span><p class="muted small">{p.trials} of {p.needed} squares{p.median_ms != null ? `, ${(p.median_ms / 1000).toFixed(1)} s` : ''}{p.accuracy != null ? `, ${Math.round(p.accuracy * 100)}% right` : ''}</p>{/if}</div>
          {/each}
        </div>
      {/if}
    </section>
  </div>
{/if}

<style>
  .mid > .sec { flex: none; }
  .mid > .sec:first-child { padding-bottom: var(--s-5); } .mid > .sec:last-child { padding-top: var(--s-3); }
  .set { padding: var(--s-2) var(--in) 0; display: flex; flex-direction: column; gap: var(--s-5); }
  .modes { display: grid; grid-template-columns: minmax(0, 1fr); gap: var(--s-2); }
  @container side (min-width: 440px) { .modes { grid-template-columns: repeat(2, minmax(0, 1fr)); } }
  @container side (min-width: 780px) { .modes { grid-template-columns: repeat(4, minmax(0, 1fr)); } }
  .mode { flex-direction: column; align-items: flex-start; justify-content: flex-start; text-align: left; white-space: normal; gap: 2px; padding: 0.7rem 0.85rem; font-weight: 400; line-height: 1.4; }
  .mode b { font-weight: 600; }
  .mode[aria-pressed='true'], .mode[aria-pressed='true']:hover:not(:disabled) { background: var(--mark-soft); }
  .run { display: flex; flex-direction: column; gap: var(--s-2); }
  .limits { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: var(--s-3); } .f { display: flex; flex-direction: column; gap: 4px; min-width: 0; }
  @container side (min-width: 640px) { .limits { grid-template-columns: repeat(4, minmax(0, 1fr)); } }
  .as { display: inline-flex; align-items: center; gap: var(--s-2); margin-left: var(--s-2); }
  .score { display: flex; align-items: baseline; gap: 0.6rem; font-size: var(--fs-lg); } .score b { font-size: var(--fs-3xl); line-height: 1; font-weight: 700; font-stretch: 112%; letter-spacing: -0.03em; }
  .top { min-height: 6.25rem; }
  .line { min-height: 1.875rem; } .past { padding: var(--s-2) var(--in) var(--in); }
  .note { padding: var(--s-2) var(--in) 0; }
  .pc { width: calc(100% - 2 * var(--in)); margin: var(--s-2) var(--in) 0; border-collapse: collapse; }
  .pc th, .pc td { padding: 0.45rem 0; text-align: right; font-weight: 400; } .pc th:first-child { text-align: left; } .pc thead th { color: var(--muted); font-size: var(--fs-sm); }
  .pc tbody th { font-weight: 600; } .pc tbody tr { border-top: 0.5px solid var(--line); }
  .lv { display: grid; grid-template-columns: repeat(auto-fit, minmax(16rem, 1fr)); gap: var(--s-4) var(--s-7); padding: var(--s-2) var(--in) var(--in); } .l { display: flex; flex-direction: column; gap: var(--s-2); }
</style>
