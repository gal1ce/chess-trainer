<script lang="ts">
  import LineChart, { type Pt } from '../ui/LineChart.svelte'
  import Num from '../ui/Num.svelte'
  import Pick from '../ui/Pick.svelte'
  import Seg from '../ui/Seg.svelte'
  import { go, route, setQuery } from '../router.svelte'
  import { DAY, aggregate, blunders, currentClass, fmt1, fmtPct, history, mainAccount, mistakes, myElo, opp, rolling, score, shortDate, terminationText, timeClasses, type Game } from '../history.svelte'
  import { resultLabel } from '../format'
  import { totals } from '../train/counts.svelte'

  /** Am I getting better? One measure at a time, over the games themselves. */
  const q = route.query
  let tc = $state(q.tc ?? ''), account = $state(q.a ?? ''), range = $state(q.r ?? '90'), metric = $state(q.m ?? 'rating')
  $effect(() => { setQuery({ tc, a: account, r: range === '90' ? '' : range, m: metric === 'rating' ? '' : metric }) })

  const acc = $derived(account || mainAccount(history.games))
  const accounts = $derived([...new Set(history.games.filter(g => !g.bot).map(g => g.account))])
  const ofAcc = $derived(history.games.filter(g => g.account === acc))
  const classes = $derived(timeClasses(ofAcc))
  const cls = $derived(tc || currentClass(ofAcc))
  const now = Date.now() / 1000
  const inClass = $derived(ofAcc.filter(g => g.time_class === cls))
  // oldest first for the charts
  const gs = $derived(inClass.filter(g => range === 'all' || g.end_time >= now - +range * DAY).reverse())
  const total = $derived(aggregate(gs))
  const before = $derived(range === 'all' ? null : aggregate(inClass.filter(g => g.end_time < now - +range * DAY && g.end_time >= now - 2 * +range * DAY)))
  const WIN = 20
  const f0 = (y: number) => y.toFixed(0), f1 = (y: number) => y.toFixed(1)
  type M = { v: string; l: string; f: (g: Game) => number | null; roll: boolean; fmt: (y: number) => string; up: boolean; about: string }
  const METRICS: M[] = [
    { v: 'rating', l: 'Rating', f: g => myElo(g), roll: false, fmt: f0, up: true, about: 'after each game' },
    { v: 'acc', l: 'Accuracy', f: g => g.stats?.me.accuracy ?? null, roll: true, fmt: f1, up: true, about: `average of the last ${WIN} games` },
    { v: 'bl', l: 'Blunders', f: g => (g.stats ? blunders(g) : null), roll: true, fmt: f1, up: false, about: `a game, average of the last ${WIN}` },
    { v: 'mi', l: 'Mistakes', f: g => (g.stats ? mistakes(g) : null), roll: true, fmt: f1, up: false, about: `a game, average of the last ${WIN}` },
    { v: 'score', l: 'Score', f: g => score(g) * 100, roll: true, fmt: y => `${y.toFixed(0)}%`, up: true, about: `average of the last ${WIN} games` },
  ]
  const m = $derived(METRICS.find(x => x.v === metric) ?? METRICS[0])
  const points = $derived.by((): Pt[] => {
    const use = gs.filter(g => m.f(g) != null)
    const raw = use.map(m.f)
    const ys = m.roll ? rolling(raw, WIN) : raw
    return use.map((g, i) => ({ y: m.roll && i < Math.min(4, use.length - 1) ? null : ys[i], dot: m.roll && m.v !== 'score' ? raw[i] : null, t: g.end_time, ref: g.id, res: g.result, title: resultLabel(g.result), sub: `against ${opp(g)}, ${shortDate(g.end_time)}` }))
  })
  const firstY = $derived(points.find(p => p.y != null)?.y ?? null)
  const lastY = $derived(points.findLast(p => p.y != null)?.y ?? null)
  const change = $derived(firstY != null && lastY != null ? lastY - firstY : 0)
  const better = $derived(m.up ? change > 0 : change < 0)
  const peak = $derived(Math.max(...inClass.map(g => myElo(g) ?? 0)))
  let chartH = $state(360)

  const weeks = $derived.by(() => {
    const by = new Map<number, Game[]>()
    for (const g of gs) {
      const d = new Date(g.end_time * 1000)
      const mon = new Date(d.getFullYear(), d.getMonth(), d.getDate() - ((d.getDay() + 6) % 7)).getTime() / 1000
      if (!by.has(mon)) by.set(mon, [])
      by.get(mon)!.push(g)
    }
    return [...by.entries()].sort((a, b) => b[0] - a[0]).map(([wk, games]) => {
      const e = games.filter(g => myElo(g) != null)
      return { wk, a: aggregate(games), end: e.length ? myElo(e[e.length - 1]) : null, d: e.length ? myElo(e[e.length - 1])! - myElo(e[0])! : null }
    })
  })
  const endings = $derived.by(() => {
    const by = new Map<string, { win: number; loss: number; draw: number }>()
    for (const g of gs) { const k = terminationText(g.termination) || 'unknown'; if (!by.has(k)) by.set(k, { win: 0, loss: 0, draw: 0 }); by.get(k)![g.result]++ }
    return [...by.entries()].map(([k, v]) => ({ k, ...v, n: v.win + v.loss + v.draw })).sort((a, b) => b.n - a.n)
  })
  const mostEnd = $derived(Math.max(1, ...endings.map(e => e.n)))
  const RANGES = [{ v: '30', l: '30 days' }, { v: '90', l: '90 days' }, { v: '365', l: 'Year' }, { v: 'all', l: 'All' }]
  const signed = (d: number, f: (y: number) => string) => (d > 0 ? '+' : d < 0 ? '−' : '') + f(Math.abs(d))
  const facts = $derived([
    { k: 'Score', a: total.score != null ? total.score * 100 : null, b: before?.score != null ? before.score * 100 : null, f: (y: number) => `${y.toFixed(0)}%`, up: true },
    { k: 'Accuracy', a: total.acc, b: before?.acc ?? null, f: f1, up: true },
    { k: 'Blunders a game', a: total.blunders, b: before?.blunders ?? null, f: f1, up: false },
    { k: 'Won games lost', a: total.analysed ? (100 * total.thrown) / total.analysed : null, b: before?.analysed ? (100 * before.thrown) / before.analysed : null, f: (y: number) => `${y.toFixed(0)}%`, up: false },
  ])
</script>

<div class="pg">
  <header>
    <h1>Progress</h1>
    <span class="spacer"></span>
    <Pick label="Time class" options={classes.map(c => ({ value: c, label: c[0].toUpperCase() + c.slice(1) }))} value={cls} onchange={(v) => (tc = v)} />
    {#if accounts.length > 1}<Pick label="Account" options={accounts.map(a => ({ value: a, label: a }))} value={acc} onchange={(v) => (account = v)} />{/if}
    <Seg label="Period" options={RANGES} value={range} onchange={(v) => (range = v)} />
  </header>

  {#if !history.loaded}<div class="sec hero"><div class="sec-head"><div class="skel" style="height:22rem"></div></div></div>
  {:else if gs.length < 2}<div class="sec hero"><div class="sec-head"><h2>Not enough games here</h2><p class="muted">Fewer than two {cls} games in this period. Pick a longer one or another speed.</p></div></div>
  {:else}
    <section class="sec hero" aria-label={m.l}>
      <div class="sec-head htop">
        <div class="now"><span class="big">{#if lastY != null}<Num value={lastY} digits={m.fmt === f1 ? 1 : 0} />{#if m.v === 'score'}%{/if}{:else}–{/if}</span>
          <p>{#if change}<b class={better ? 'res-win' : 'res-loss'}>{signed(change, m.fmt)}</b> since {shortDate(gs[0].end_time)}{:else}<b>{m.l}</b>{/if}<br /><span class="muted">{m.l}, {m.about}{#if m.v === 'rating'}. Best ever {peak}{/if}</span></p></div>
        <Seg label="Measure" options={METRICS.map(x => ({ v: x.v, l: x.l }))} value={metric} onchange={(v) => (metric = v)} />
      </div>
      <div class="plot" bind:clientHeight={chartH}><LineChart {points} smooth={m.roll} up={m.up} max={m.v === 'acc' || m.v === 'score' ? 100 : Infinity} fmt={m.fmt} label="{cls} {m.l}" height={Math.max(180, chartH)} onpick={(id) => go('/game/' + id)} /></div>
    </section>

    <div class="three">
    <section class="sec" aria-label="This period">
      <div class="sec-head"><h2>{total.n} games</h2><span class="wdl"><i class="w" style:flex-grow={total.w}></i><i class="d" style:flex-grow={total.d}></i><i class="l" style:flex-grow={total.l}></i></span><p class="muted">{total.w} won, {total.d} drawn, {total.l} lost</p></div>
      <div class="sec-body">
        <table><thead class:sr={!before?.n}><tr><th><span class="sr">Measure</span></th><th>Now</th>{#if before?.n}<th>Before</th>{/if}</tr></thead><tbody>
          {#each facts as f}<tr><td>{f.k}</td><td><b class={f.a != null && f.b != null && f.f(f.a) !== f.f(f.b) ? ((f.a > f.b) === f.up ? 'res-win' : 'res-loss') : ''}>{f.a != null ? f.f(f.a) : '–'}</b></td>{#if before?.n}<td class="muted">{f.b != null ? f.f(f.b) : '–'}</td>{/if}</tr>{/each}
        </tbody></table>
        <p class="muted small">{#if before?.n}Before is the {range === '365' ? 'year' : `${range} days`} leading up to this period, {before.n} games. {/if}You have learned {totals().learned} training position{totals().learned === 1 ? '' : 's'}.</p>
      </div>
    </section>

    <section class="sec" aria-label="By week">
      <div class="sec-head"><h2>Week by week</h2></div>
      <div class="sec-body"><table class="wk"><thead><tr><th>From</th><th>Games</th><th>Score</th><th>Accuracy</th><th>Blunders</th><th>Rating</th></tr></thead><tbody>
        {#each weeks as w (w.wk)}<tr><td>{shortDate(w.wk)}</td><td>{w.a.n}</td><td>{fmtPct(w.a.score)}%</td><td>{fmt1(w.a.acc)}</td><td>{fmt1(w.a.blunders)}</td><td><b>{w.end ?? ''}</b>{#if w.d != null} <span class="delta {w.d > 0 ? 'res-win' : w.d < 0 ? 'res-loss' : 'muted'}">{signed(w.d, f0)}</span>{/if}</td></tr>{/each}
      </tbody></table></div>
    </section>

    <section class="sec" aria-label="How games end">
      <div class="sec-head"><h2>How games end</h2></div>
      <div class="sec-body ends">{#each endings as e (e.k)}
        <div class="en"><span class="cap">{e.k}</span><span class="rail"><span class="wdl" style:width="{Math.max(3, (100 * e.n) / mostEnd)}%" aria-hidden="true"><i class="w" style:flex-grow={e.win}></i><i class="d" style:flex-grow={e.draw}></i><i class="l" style:flex-grow={e.loss}></i></span></span><span class="muted small">{[e.win && `${e.win} won`, e.draw && `${e.draw} drawn`, e.loss && `${e.loss} lost`].filter(Boolean).join(', ')}</span></div>
      {/each}</div>
    </section>
    </div>
  {/if}
</div>

<style>
  .pg { display: flex; flex-direction: column; min-height: 100%; }
  header { display: flex; flex-wrap: wrap; align-items: center; gap: var(--s-2); padding: var(--in) var(--in) 0; }
  .htop { flex-direction: row; flex-wrap: wrap; justify-content: space-between; align-items: flex-start; }
  .now { display: flex; align-items: center; gap: var(--s-4); }
  .big { font-size: var(--fs-3xl); font-weight: 700; font-stretch: 112%; letter-spacing: -0.03em; line-height: 1; }
  .plot { flex: 1; min-height: 16rem; margin: 0 var(--in) var(--in); }
  table { width: 100%; border-collapse: collapse; }
  th { font-weight: 500; font-size: var(--fs-sm); color: var(--muted); position: sticky; top: 0; background: var(--surface); padding-bottom: var(--s-2); }
  th, td { text-align: right; padding-inline: 0 0; } th:first-child, td:first-child { text-align: left; }
  td { padding-block: 0.4rem; border-top: var(--hair) solid var(--line); white-space: nowrap; }
  .wk :is(th, td):not(:first-child) { padding-left: var(--s-2); }
  @media (max-width: 480px) { .wk :is(th, td):nth-child(5) { display: none; } }
  .delta { display: inline-block; min-width: 2.6rem; font-size: var(--fs-sm); }
  .ends { gap: var(--s-3); } .en { display: grid; grid-template-columns: 6.25rem minmax(0, 1fr) 7.25rem; gap: var(--s-3); align-items: center; } .en > :last-child { text-align: right; }
  .en .wdl { transition: width var(--t-data) var(--out); }
  /* three parts of one table: hairlines between them, no boxes, and the longest one scrolls in itself */
  .three > .sec { position: relative; } .three > .sec::before { content: ''; position: absolute; top: 0; left: var(--in); right: var(--in); border: 0 solid var(--line); border-top-width: var(--hair); }
  @media (min-width: 1000px) and (min-aspect-ratio: 1/1) {
    .pg { height: 100%; } .hero { flex: 1.35; min-height: 0; }
    .three { flex: 1; min-height: 0; position: relative; display: grid; grid-template-columns: minmax(0, 1fr) minmax(0, 1.4fr) minmax(0, 1fr); grid-template-rows: minmax(0, 1fr); }
    .three > .sec::before { right: auto; left: 0; top: var(--in); bottom: var(--in); border-width: 0 0 0 var(--hair); } .three > .sec:first-child::before { display: none; }
    .three::before { content: ''; position: absolute; top: 0; left: var(--in); right: var(--in); border: 0 solid var(--line); border-top-width: var(--hair); }
  }
</style>
