<script lang="ts">
  import { untrack } from 'svelte'
  import { Chess } from 'chess.js'
  import { api } from '../api'
  import OnBoard from '../board/OnBoard.svelte'
  import GameRow from '../games/GameRow.svelte'
  import Icon from '../Icon.svelte'
  import Pick from '../ui/Pick.svelte'
  import Seg from '../ui/Seg.svelte'
  import Shape from '../ui/Shape.svelte'
  import { go, onControl, route, setQuery } from '../router.svelte'
  import { syncing, syncNow } from '../status.svelte'
  import { aggregate, blunders, dayName, fmt1, fmtPct, history, loadHistory, mistakes, opp, oppElo, shapes, how, ofSpeed, speedOptions, timeControl, type Game } from '../history.svelte'
  import { playerOf } from '../people.svelte'
  import { fmtSan, resultLabel } from '../format'
  import { prefs } from '../theme.svelte'
  import { rise, unfold } from '../motion.svelte'

  // filters live in the URL, so coming back from a review restores the same view
  const q = route.query
  let text = $state(q.q ?? ''), result = $state(q.r ?? ''), color = $state(q.c ?? ''), tc = $state(q.tc ?? ''), account = $state(q.a ?? '')
  let sort = $state(q.s ?? 'when')
  let selected = $state<string | null>(q.g ?? null)
  const STEP = 60
  let shown = $state(STEP)
  $effect(() => { setQuery({ q: text.trim(), r: result, c: color, tc, a: account, s: sort === 'when' ? '' : sort, g: selected }) })

  const speeds = $derived(speedOptions(history.games))
  const accounts = $derived([...new Set(history.games.map(g => g.account))])
  const filtered = $derived.by(() => {
    const t = text.trim().toLowerCase()
    return history.games.filter(g =>
      (!result || g.result === result) && (!color || g.my_color === color) && ofSpeed(g, tc) && (!account || g.account === account) &&
      (!t || opp(g).toLowerCase().includes(t) || (g.opening ?? '').toLowerCase().includes(t) || (g.eco ?? '').toLowerCase() === t))
  })
  const SORTS: { value: string; label: string; f: (g: Game) => number }[] = [
    { value: 'when', label: 'Newest first', f: g => g.end_time },
    { value: 'old', label: 'Oldest first', f: g => -g.end_time },
    { value: 'errors', label: 'Most blunders', f: g => blunders(g) * 100 + mistakes(g) },
    { value: 'acc', label: 'Most accurate', f: g => g.stats?.me.accuracy ?? -1 },
    { value: 'worst', label: 'Least accurate', f: g => -(g.stats?.me.accuracy ?? 101) },
    { value: 'oppElo', label: 'Strongest opponent', f: g => oppElo(g) ?? 0 },
  ]
  const sorted = $derived.by(() => { const f = (SORTS.find(s => s.value === sort) ?? SORTS[0]).f; return filtered.slice().sort((a, b) => f(b) - f(a) || b.end_time - a.end_time) })
  const agg = $derived(aggregate(filtered))
  const filtering = $derived(!!(text.trim() || result || color || tc || account))
  function reset() { text = ''; result = ''; color = ''; tc = ''; account = '' }
  $effect(() => { text; result; color; tc; account; sort; shown = STEP })
  // days as headings only while the list is in date order
  const groups = $derived.by(() => {
    const out: { day: string; games: Game[] }[] = []
    for (const g of sorted.slice(0, shown)) {
      const day = sort === 'when' || sort === 'old' ? dayName(g.end_time) : ''
      if (out.at(-1)?.day === day) out.at(-1)!.games.push(g)
      else out.push({ day, games: [g] })
    }
    return out
  })

  // ---------------------------------------------------------------- the selected game, on the board
  const mq = matchMedia('(max-width: 820px), (max-aspect-ratio: 1/1)')
  let phone = $state(mq.matches)
  $effect(() => { const f = () => (phone = mq.matches); mq.addEventListener('change', f); return () => mq.removeEventListener('change', f) })
  const sel = $derived(sorted.find(g => g.id === selected) ?? null)
  $effect(() => { if (!phone && sorted.length && !sel) selected = sorted[0].id })
  let pos: any = $state.raw(null)
  $effect(() => {
    const g = sel
    untrack(() => { if (pos && pos.game !== g?.id) pos = null })
    if (!g?.stats?.biggest || phone) return
    const t = setTimeout(() => api.get(`/api/games/${g.id}/position/${g.stats!.biggest!.ply}`).then(r => { if (selected === g.id) pos = { ...r, game: g.id } }).catch(() => {}), 60)
    return () => clearTimeout(t)
  })
  // the costliest move as it was played: the board after it, its two squares marked like any last move
  const after = $derived.by(() => {
    if (!pos) return null
    try { const c = new Chess(pos.fen); c.move({ from: pos.uci.slice(0, 2), to: pos.uci.slice(2, 4), promotion: pos.uci[4] }); return c.fen() } catch { return null }
  })
  const shape = $derived(sel ? shapes.v[sel.id] : undefined)
  const ply = $derived(sel?.stats?.biggest?.ply ?? null)
  const open = (g: Game) => go('/game/' + g.id)
  function pick(g: Game) { if (phone || selected === g.id) open(g); else selected = g.id }
  function onkey(e: KeyboardEvent) {
    const t = e.target as HTMLElement
    if (['INPUT', 'TEXTAREA', 'SELECT'].includes(t?.tagName) || e.ctrlKey || e.metaKey || document.querySelector('.jump, .menu') || phone || !sorted.length) return
    const i = sorted.findIndex(g => g.id === selected)
    const to = e.key === 'ArrowDown' || e.key === 'j' ? i + 1 : e.key === 'ArrowUp' || e.key === 'k' ? i - 1 : null
    if (to != null) {
      e.preventDefault()
      const k = Math.max(0, Math.min(sorted.length - 1, to))
      if (k >= shown) shown = k + STEP
      selected = sorted[k].id
      requestAnimationFrame(() => document.querySelector(`[data-game="${CSS.escape(selected!)}"]`)?.scrollIntoView({ block: 'nearest' }))
    } else if (e.key === 'Enter' && sel && (!onControl(e) || t.closest('.gr'))) { e.preventDefault(); open(sel) }
  }
  const more = (el: HTMLElement) => { const io = new IntersectionObserver(es => { if (es[0].isIntersecting) shown += STEP }, { rootMargin: '600px' }); io.observe(el); return () => io.disconnect() }

  // ---------------------------------------------------------------- import
  let pgnOpen = $state(false), pgnText = $state(''), pgnColor = $state(''), pgnErr = $state(''), importing = $state(false)
  let fileInput: HTMLInputElement | undefined = $state()
  async function importPgn(t: string) {
    pgnErr = ''; importing = true
    try {
      const r = await api.post('/api/import/pgn', { text: t, color: pgnColor || null })
      pgnOpen = false; pgnText = ''
      loadHistory()
      go('/game/' + r.ids[0])
    } catch (e: any) { pgnErr = e.message } finally { importing = false }
  }
  async function onFile(e: Event) { const f = (e.target as HTMLInputElement).files?.[0]; if (f) importPgn(await f.text()) }
  const fig = $derived(prefs.v.notation)
</script>

<svelte:window onkeydown={onkey} />

{#if sel}
  <OnBoard fen={after ?? shape?.fen ?? 'rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1'} orientation={sel.my_color} sound={false}
           lastMove={after ? [pos.uci.slice(0, 2), pos.uci.slice(2, 4)] : null}
           rating={after && prefs.v.showRating && pos.loss >= 3 ? pos.cls : null}
           bar={pos && shape && ply != null ? { now: shape.w[ply + 1], was: shape.w[ply] } : { now: null }}
           clocks={pos?.clocks && after ? { left: (c) => pos?.clocks?.[c] ?? null, turn: pos.color === 'w' ? 'b' : 'w' } : null}
           top={playerOf(sel, sel.my_color === 'w' ? 'b' : 'w')} bottom={playerOf(sel, sel.my_color)} />
{:else}<OnBoard fen="8/8/8/8/8/8/8/8 w - - 0 1" tray={false} />{/if}

<div class="stack">
  <section class="sec grow" aria-label="Games">
    <div class="sec-head">
      <div class="row"><h1>Games</h1><span class="spacer"></span>
        <button class="small quiet" onclick={() => syncNow()} disabled={syncing()}><span class:spin={syncing()} style="display:grid"><Icon name="sync" size={15} /></span> {syncing() ? 'Syncing' : 'Sync'}</button>
        <button class="small quiet" aria-expanded={pgnOpen} onclick={() => (pgnOpen = !pgnOpen)}><Icon name="upload" size={15} /> Import</button></div>
      {#if pgnOpen}
        <div class="imp" transition:unfold>
          <p class="muted small">Paste one or more games as PGN, or choose a file. On chess.com it is under Share, PGN.</p>
          <textarea rows="5" bind:value={pgnText} placeholder="1. e4 e5 2. Nf3 …" aria-label="PGN text"></textarea>
          <div class="row wrap"><span class="small muted">You played</span><Seg small label="Your colour in this game" options={[{ v: '', l: 'Find by name' }, { v: 'w', l: 'White' }, { v: 'b', l: 'Black' }]} value={pgnColor} onchange={(v) => (pgnColor = v)} /></div>
          <div class="row"><button class="primary small" disabled={!pgnText.trim() || importing} onclick={() => importPgn(pgnText)}>{importing ? 'Importing…' : 'Import and review'}</button>
            <input type="file" accept=".pgn,text/plain" bind:this={fileInput} onchange={onFile} hidden /><button class="small quiet" onclick={() => fileInput?.click()}>Choose a file</button></div>
          {#if pgnErr}<p class="err small" role="alert">{pgnErr}</p>{/if}
        </div>
      {/if}
      <div class="filters" role="search" aria-label="Filter games">
        <span class="search"><Icon name="search" size={17} /><input type="text" role="searchbox" bind:value={text} placeholder="Opponent or opening" aria-label="Opponent, opening or ECO code" /></span>
        <Seg small label="Result" options={[{ v: '', l: 'All' }, { v: 'win', l: 'Won' }, { v: 'loss', l: 'Lost' }, { v: 'draw', l: 'Drawn' }]} value={result} onchange={(v) => (result = v)} />
        <Pick small label="Your colour" options={[{ value: '', label: 'Both colours' }, { value: 'w', label: 'As White' }, { value: 'b', label: 'As Black' }]} value={color} onchange={(v) => (color = v)} />
        <Pick small label="Time control" options={speeds} value={tc} onchange={(v) => (tc = v)} />
        {#if accounts.length > 1}<Pick small label="Account" options={[{ value: '', label: 'All accounts' }, ...accounts.map(a => ({ value: a, label: a }))]} value={account} onchange={(v) => (account = v)} />{/if}
        {#if filtering}<button class="small quiet" onclick={reset}>Clear</button>{/if}
      </div>
      {#if history.loaded && agg.n}
        <div class="sumrow"><div class="sum small" aria-live="polite">
          <span class="wdl" aria-hidden="true"><i class="w" style:flex-grow={agg.w}></i><i class="d" style:flex-grow={agg.d}></i><i class="l" style:flex-grow={agg.l}></i></span>
          <span class="muted"><b>{agg.n}</b> games, {agg.w} won, {agg.d} drawn, {agg.l} lost. Score <b>{fmtPct(agg.score)}%</b>, accuracy <b>{fmt1(agg.acc)}</b>, <b>{fmt1(agg.blunders)}</b> blunders a game.</span>
        </div>
        <div class="order"><Pick small label="Order" options={SORTS} value={sort} onchange={(v) => (sort = v || 'when')} /></div></div>
      {/if}
    </div>
    <div class="sec-body list">
      {#if !history.loaded}{#each Array(9) as _}<div class="skel" style="height:3rem"></div>{/each}
      {:else if history.error}<p class="err">Could not load the games: {history.error}</p>
      {:else if !sorted.length}<p class="empty">{filtering ? 'No game matches.' : 'No games yet. They come from chess.com on their own, or import a PGN above.'} {#if filtering}<button class="text" onclick={reset}>Clear the filters</button>{/if}</p>
      {:else}
        {#each groups as gr (gr.day)}
          {#if gr.day}<h3 class="day">{gr.day}</h3>{/if}
          {#each gr.games as g (g.id)}<GameRow game={g} selected={!phone && selected === g.id} onpick={pick} />{/each}
        {/each}
        {#if sorted.length > shown}<div {@attach more} class="skel" style="height:3rem"></div>{/if}
      {/if}
    </div>
  </section>

  {#if !phone}
    <section class="sec pick" aria-label="Selected game" aria-live="polite">
      {#if sel}
        {@const s = sel.stats}
        <div class="who">
          <h2><span class="res-{sel.result}">{resultLabel(sel.result)}</span> against {opp(sel)}</h2>
          <p class="muted small clip">{[dayName(sel.end_time), timeControl(sel.time_control), how(sel.termination), sel.bot ? 'against a bot' : sel.rated ? '' : 'unrated'].filter(Boolean).join(', ')}</p>
          <p class="worst">{#if !s}<span class="muted">{sel.status === 'error' ? 'Analysis failed for this game.' : 'Waiting for Stockfish. Opening the game puts it first in line.'}</span>
            {:else if s.biggest && s.biggest.loss >= 3 && pos}{#key sel.id}<span in:rise={{ y: 4, ms: 260 }}>On the board: <b>{pos.move_no}{pos.color === 'w' ? '.' : '…'} {fmtSan(pos.san, fig)}</b>, your costliest move, <span class="cls-{pos.cls}">−{Math.round(s.biggest.loss)}%</span>.</span>{/key}
            {:else if s.biggest && s.biggest.loss < 3}<span class="muted">No move here cost you anything.</span>{/if}</p>
          <div class="acts"><button class="primary" onclick={() => open(sel)}>Review this game <kbd>↵</kbd></button>{#if sel.url}<a class="btn quiet" href={sel.url} target="_blank" rel="noreferrer">{sel.source === 'lichess' ? 'Lichess' : 'chess.com'} <Icon name="link" size={15} /></a>{/if}</div>
        </div>
        <div class="curve">{#if shape}{#key sel.id}<Shape w={shape.w} />{/key}{/if}</div>
        {#if s}<table class="cmp"><thead><tr><th><span class="sr">Measure</span></th><th>You</th><th>Them</th></tr></thead><tbody>
          <tr><td>Accuracy</td><td><b>{s.me.accuracy ?? '–'}</b></td><td>{s.opp.accuracy ?? '–'}</td></tr>
          <tr><td>Blunders</td><td><b>{s.me.classes.blunder ?? 0}</b></td><td>{s.opp.classes.blunder ?? 0}</td></tr>
          <tr><td>Mistakes</td><td><b>{s.me.classes.mistake ?? 0}</b></td><td>{s.opp.classes.mistake ?? 0}</td></tr>
        </tbody></table>{/if}
      {/if}
    </section>
  {/if}
</div>

<style>
  .filters { display: flex; flex-wrap: wrap; gap: var(--s-2); }
  .search { position: relative; flex: 1 1 12rem; display: flex; align-items: center; color: var(--muted); }
  .search :global(.icon) { position: absolute; left: 0.6rem; pointer-events: none; }
  .search input { width: 100%; min-height: 1.875rem; padding-left: 2rem; font-size: var(--fs-sm); border-radius: 7px; }
  .imp { display: flex; flex-direction: column; gap: var(--s-2); }
  .wrap { flex-wrap: wrap; }
  .sumrow { display: flex; align-items: flex-end; gap: var(--s-4); } .order { flex: none; }
  @container side (max-width: 400px) { .sumrow { flex-direction: column; align-items: stretch; gap: var(--s-2); } }
  .sum { flex: 1; min-width: 0; display: flex; flex-direction: column; gap: var(--s-2); } .sum b { color: var(--text); font-weight: 600; }
  .list { gap: 0; }
  .day { position: sticky; top: 0; z-index: 2; background: var(--surface); padding: var(--s-3) 0 var(--s-1); font-size: var(--fs-sm); color: var(--muted); }
  .day:first-child { padding-top: 0; }
  /* always the same height, so choosing another game never moves the list */
  .pick { display: grid; grid-template-columns: minmax(16rem, 1.15fr) minmax(8rem, 1fr) max-content; gap: var(--s-6); align-items: center; padding: var(--in); height: 11.75rem; flex: none; }
  .who { display: flex; flex-direction: column; gap: 3px; min-width: 0; } .who h2 { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .who .acts { flex-wrap: nowrap; }
  .worst { min-height: 1.5rem; margin-bottom: var(--s-2); }
  .curve { height: 6.5rem; min-width: 0; }
  .cmp { border-collapse: collapse; } .cmp :is(th, td) { text-align: right; padding: 0.3rem 0 0.3rem var(--s-5); } .cmp :is(th, td):first-child { text-align: left; padding-left: 0; color: var(--muted); }
  .cmp th { font-size: var(--fs-sm); font-weight: 500; color: var(--muted); } .cmp td { border-top: var(--hair) solid var(--line); }
  @container side (max-width: 739px) { .pick { grid-template-columns: minmax(0, 1fr) minmax(6rem, 0.6fr); gap: var(--s-4); } .cmp { display: none; } }
  @container side (max-width: 420px) { .pick { grid-template-columns: minmax(0, 1fr); } .curve { display: none; } }
</style>
