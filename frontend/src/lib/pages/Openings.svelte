<script lang="ts">
  import { Chess } from 'chess.js'
  import { flip } from 'svelte/animate'
  import OnBoard from '../board/OnBoard.svelte'
  import GameRow from '../games/GameRow.svelte'
  import Mini from '../ui/Mini.svelte'
  import Pick from '../ui/Pick.svelte'
  import Seg from '../ui/Seg.svelte'
  import { route, setQuery } from '../router.svelte'
  import { dur, rise } from '../motion.svelte'
  import { aggregate, fmt1, fmtPct, history, mainAccount, openingParts, shapes, timeClasses, type Agg, type Game } from '../history.svelte'
  import { timeAgo } from '../format'
  import { START } from '../stage.svelte'

  /** Every opening you have played, recognised by its position, with how it goes for you. */
  const q = route.query
  let color = $state<'w' | 'b'>(q.c === 'b' ? 'b' : 'w')
  let tc = $state(q.tc ?? ''), account = $state(q.a ?? ''), sort = $state(q.s ?? 'n')
  let picked = $state<string | null>(q.o ?? null)
  let line = $state<string | null>(null)
  $effect(() => { setQuery({ c: color, tc, a: account, s: sort === 'n' ? '' : sort, o: picked }) })

  const acc = $derived(account || mainAccount(history.games))
  const accounts = $derived([...new Set(history.games.map(g => g.account))])
  const ofAcc = $derived(history.games.filter(g => g.account === acc))
  const classes = $derived(timeClasses(ofAcc))
  const side = $derived(ofAcc.filter(g => (!tc || g.time_class === tc) && g.my_color === color))
  const base = $derived(aggregate(side))

  /** The position these games are known by: follow the most played move for as long as a good share of them goes along. */
  function typical(gs: Game[]): string {
    let on = gs.map(g => shapes.v[g.id]?.line).filter((l): l is string[] => !!l?.length)
    const enough = Math.max(1, on.length * 0.35), c = new Chess()
    for (let i = 0; i < 8; i++) {
      const by = new Map<string, string[][]>()
      for (const l of on) if (l[i]) by.set(l[i], [...(by.get(l[i]) ?? []), l])
      const [san, next] = [...by.entries()].sort((a, b) => b[1].length - a[1].length)[0] ?? []
      if (!san || !next || next.length < enough) break
      try { c.move(san) } catch { break }
      on = next
    }
    return c.fen()
  }
  function group(gs: Game[], key: (g: Game) => string) {
    const m = new Map<string, Game[]>()
    for (const g of gs) { const k = key(g); if (!m.has(k)) m.set(k, []); m.get(k)!.push(g) }
    return [...m.entries()].map(([name, games]) => ({ name, games, a: aggregate(games), fen: typical(games) }))
  }
  type Row = { name: string; games: Game[]; a: Agg; fen: string }
  const SORTS: { value: string; label: string; f: (r: Row) => number }[] = [
    { value: 'n', label: 'Most played', f: r => r.a.n },
    { value: 'score', label: 'Best score', f: r => (r.a.n >= 3 ? 1 : 0) + (r.a.score ?? 0) },
    { value: 'low', label: 'Worst score', f: r => (r.a.n >= 3 ? 2 : 0) - (r.a.score ?? 0) },
    { value: 'last', label: 'Played last', f: r => Math.max(...r.games.map(g => g.end_time)) },
  ]
  const rows = $derived.by(() => { const f = (SORTS.find(s => s.value === sort) ?? SORTS[0]).f; return group(side, g => openingParts(g.opening).family).sort((a, b) => f(b) - f(a) || b.a.n - a.a.n) })
  const sel = $derived(rows.find(r => r.name === picked) ?? rows[0] ?? null)
  const lines = $derived(sel ? group(sel.games, g => openingParts(g.opening).variation || 'Main line').sort((a, b) => b.a.n - a.a.n) : [])
  const onLine = $derived(lines.find(l => l.name === line) ?? null)
  function choose(name: string) { picked = name; line = null }
  function onkey(e: KeyboardEvent) {
    const t = e.target as HTMLElement
    if (['INPUT', 'TEXTAREA', 'SELECT'].includes(t?.tagName) || document.querySelector('.jump, .menu') || !rows.length || !['ArrowDown', 'ArrowUp'].includes(e.key)) return
    e.preventDefault()
    const i = rows.findIndex(r => r.name === sel?.name)
    choose(rows[Math.max(0, Math.min(rows.length - 1, i + (e.key === 'ArrowDown' ? 1 : -1)))].name)
    requestAnimationFrame(() => document.querySelector('.op[aria-pressed="true"]')?.scrollIntoView({ block: 'nearest' }))
  }
  const diff = $derived(sel && base.score != null && sel.a.score != null ? Math.round((sel.a.score - base.score) * 100) : 0)
</script>

<svelte:window onkeydown={onkey} />
<OnBoard fen={onLine?.fen ?? sel?.fen ?? START} orientation={color} sound={false} />

<div class="two even">
  <section class="sec" aria-label="Openings">
    <div class="sec-head">
      <div class="row"><h1>Openings</h1><span class="spacer"></span><Pick small label="Order" options={SORTS} value={sort} onchange={(v) => (sort = v || 'n')} /></div>
      <div class="filters">
        <Seg small label="Your colour" options={[{ v: 'w', l: 'As White' }, { v: 'b', l: 'As Black' }]} value={color} onchange={(v) => { color = v; picked = null; line = null }} />
        <Pick small label="Time class" options={[{ value: '', label: 'Any speed' }, ...classes.map(c => ({ value: c, label: c[0].toUpperCase() + c.slice(1) }))]} value={tc} onchange={(v) => (tc = v)} />
        {#if accounts.length > 1}<Pick small label="Account" options={accounts.map(a => ({ value: a, label: a }))} value={acc} onchange={(v) => (account = v)} />{/if}
      </div>
    </div>
    <div class="sec-body list">
      {#if !history.loaded}{#each Array(7) as _}<div class="skel" style="height:4rem"></div>{/each}
      {:else if !rows.length}<p class="empty">No games as {color === 'w' ? 'White' : 'Black'} at this speed.</p>
      {:else}
        {#each rows as r (r.name)}
          <button class="op" aria-pressed={sel?.name === r.name} onclick={() => choose(r.name)} animate:flip={{ duration: dur(360) }}>
            <span class="pic"><Mini fen={r.fen} orientation={color} /></span>
            <span class="t"><b class="clip">{r.name}</b><span class="wdl" aria-label="{r.a.w} won, {r.a.d} drawn, {r.a.l} lost"><i class="w" style:flex-grow={r.a.w}></i><i class="d" style:flex-grow={r.a.d}></i><i class="l" style:flex-grow={r.a.l}></i></span></span>
            <span class="n"><b>{fmtPct(r.a.score)}%</b><span class="muted small">{r.a.n} game{r.a.n === 1 ? '' : 's'}</span></span>
          </button>
        {/each}
      {/if}
    </div>
  </section>

  <section class="sec" aria-label="Selected opening" aria-live="polite">
    {#if sel}{#key color + sel.name}
      <div class="sec-head" in:rise={{ y: 8, ms: 320 }}>
        <h2>{sel.name}</h2>
        <p class="muted">You score <b>{fmtPct(sel.a.score)}%</b>{#if Math.abs(diff) >= 3 && sel.a.n >= 5}, <span class={diff > 0 ? 'res-win' : 'res-loss'}>{Math.abs(diff)} points {diff > 0 ? 'better' : 'worse'}</span> than your other games as {color === 'w' ? 'White' : 'Black'}{/if}. Accuracy {fmt1(sel.a.acc)}, {fmt1(sel.a.blunders)} blunders a game.</p>
      </div>
      <div class="sec-body" in:rise={{ y: 8, ms: 320, delay: 40 }}>
        {#if lines.length > 1}
          <div><h3>Lines</h3>
            <div class="lines">{#each lines.slice(0, 9) as l (l.name)}
              <button class="ln" aria-pressed={line === l.name} onclick={() => (line = line === l.name ? null : l.name)}><Mini fen={l.fen} orientation={color} /><span class="lname">{l.name}</span><span class="muted small">{l.a.n} game{l.a.n === 1 ? '' : 's'}, {fmtPct(l.a.score)}%</span></button>
            {/each}</div>
            {#if lines.length > 9}<p class="muted small">And {lines.length - 9} played less often.</p>{/if}
          </div>
        {/if}
        <div><h3>{onLine ? `Games in the ${onLine.name}` : 'Last games'}</h3><div class="gl">{#each (onLine ?? sel).games.slice(0, 60) as g (g.id)}<GameRow game={g} when={timeAgo(g.end_time)} />{/each}</div></div>
      </div>
    {/key}{/if}
  </section>
</div>

<style>
  .filters { display: flex; flex-wrap: wrap; gap: var(--s-2); }
  .list { gap: 2px; }
  .op { display: grid; grid-template-columns: 3.5rem minmax(0, 1fr) 4.5rem; gap: var(--s-4); text-align: left; background: none; box-shadow: none; padding: 0.4rem 0.625rem; margin: 0 -0.625rem; font-weight: 400; flex: none; }
  .op:hover:not(:disabled) { background: var(--tint); }
  .op:active:not(:disabled) { scale: 0.99; }
  .op[aria-pressed='true'] { background: var(--mark-soft); }
  .t { display: flex; flex-direction: column; gap: 0.5rem; min-width: 0; } .op b { font-weight: 600; }
  .n { display: flex; flex-direction: column; align-items: flex-end; line-height: 1.4; }
  .sec-head b { color: var(--text); }
  .lines { display: grid; grid-template-columns: repeat(auto-fill, minmax(6.5rem, 1fr)); gap: var(--s-4) var(--s-3); margin-top: var(--s-3); }
  .ln { flex-direction: column; align-items: stretch; justify-content: flex-start; gap: 3px; padding: 5px 5px 8px; background: none; box-shadow: none; white-space: normal; text-align: left; font-weight: 400; min-height: 0; line-height: 1.35; }
  .ln:hover:not(:disabled) { background: var(--tint); } .ln[aria-pressed='true'] { background: var(--mark-soft); }
  .lname { margin-top: 4px; font-size: var(--fs-sm); font-weight: 600; }
  .gl { margin-top: var(--s-2); }
</style>
