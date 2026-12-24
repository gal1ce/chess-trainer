<script lang="ts">
  import { Chess } from 'chess.js'
  import { onDestroy } from 'svelte'
  import { api } from '../api'
  import type { Arrow, Badge, Mark } from '../board/Board.svelte'
  import OnBoard from '../board/OnBoard.svelte'
  import Explain from '../review/Explain.svelte'
  import MoveCell from '../ui/MoveCell.svelte'
  import MoveTimes from '../ui/MoveTimes.svelte'
  import Report from '../review/Report.svelte'
  import GameChart from '../review/GameChart.svelte'
  import Icon from '../Icon.svelte'
  import Tip from '../ui/Tip.svelte'
  import { pace, prefs, setUi } from '../theme.svelte'
  import { CLS_LABEL, CLS_SYMBOL, fmtSan, resultLabel, secs, wpWhite } from '../format'
  import { onControl, route } from '../router.svelte'
  import { dayName, openingParts, how, timeControl } from '../history.svelte'
  import { rise, unfold } from '../motion.svelte'
  import { play } from '../sound'
  import { playerOf } from '../people.svelte'
  import Face from '../ui/Face.svelte'
  import BestMoves from '../review/BestMoves.svelte'
  import ExplorePanel from '../review/ExplorePanel.svelte'
  import { exploreOf, label, type Node } from '../review/explore.svelte'
  import { START } from '../stage.svelte'
  import { rate, type Rating } from '../rating'
  import MarkSign from '../ui/Mark.svelte'

  let { id }: { id: string } = $props()

  let game: any = $state.raw(null)
  let err = $state('')
  // the selected move. The board shows the position after it, as it was played; only while a better one is looked for (or
  // shown) it goes back to the position before. -1 = the start, n = the game as a whole
  let cur = $state(-1)
  let opened = false
  let timer: ReturnType<typeof setTimeout> | undefined
  async function load() {
    try {
      game = await api.get('/api/games/' + id)
      if (game.status !== 'done') timer = setTimeout(load, 3000)
    } catch (e: any) { err = e.message }
  }
  load()
  onDestroy(() => { clearTimeout(timer); stopPlay(); tries++ })

  // positions from the PGN (works before analysis too)
  const hist = $derived.by(() => {
    if (!game) return null
    const c = new Chess()
    try { c.loadPgn(game.pgn) } catch { return null }
    const h = c.history({ verbose: true })
    return { fens: [h[0]?.before ?? c.fen(), ...h.map(m => m.after)], moves: h.map(m => ({ from: m.from, to: m.to, san: m.san })) }
  })
  const n = $derived(hist?.moves.length ?? 0)
  const moves = $derived(game?.moves ?? [])
  const analysed = $derived(game?.status === 'done' && moves.length === n && n > 0)
  const row = $derived(analysed && cur >= 0 && cur < n ? moves[cur] : null)
  /** every move with its rating; the good ones are told apart here, the others keep the class they were given */
  const taken = (i: number) => (moves[i - 1]?.capture ? moves[i - 1].uci.slice(2, 4) : null)
  const rateAs = (i: number, san: string, cls: string, loss: number) => rate({ fen: moves[i].fen, san, cls, loss, options: moves[i].top, before: taken(i), gift: i ? 100 - moves[i - 1].wp_before : null })
  const rated = $derived<Rating[]>(analysed ? moves.map((m: any, i: number) => rateAs(i, m.san, m.cls, m.loss)) : [])
  const mine = $derived((game?.my_color ?? 'w') as 'w' | 'b')
  const orientation = $derived(mine)

  // ?ply=N opens on that move; otherwise the review starts with the game as a whole
  $effect(() => {
    if (!hist || opened) return
    opened = true
    const p = route.query.ply != null ? +route.query.ply : NaN
    cur = Number.isFinite(p) ? Math.max(0, Math.min(n, p)) : n
  })
  // a link to another move of the same game while it is open
  let ply = route.query.ply
  $effect(() => { const p = route.query.ply; if (p !== ply) { ply = p; if (p != null) go(Math.max(0, Math.min(n, +p))) } })

  // ---------------------------------------------------------------- moments: my moves worth another look
  const moments = $derived(moves.flatMap((m: any, i: number) => (m.mine && m.explain && rated[i] !== 'book' ? [i] : [])) as number[])
  const mi = $derived(moments.indexOf(cur))
  type Seen = { how: 'found' | 'shown'; san?: string; loss?: number }
  let seen = $state<Record<number, Seen>>({})
  /** the player walked on past the question, or came back to it from behind: the move stands on the board as it was played */
  let past = $state(false)
  const asking = $derived(!!row && mi >= 0 && prefs.v.ask && !seen[cur] && !past)
  const found = $derived(moments.filter(i => seen[i]?.how === 'found').length)

  // ---------------------------------------------------------------- looking for something better
  let tries = 0                     // cancels what is still running when the move changes
  let tryFen = $state<string | null>(null)
  let tryLast = $state.raw<[string, string] | null>(null)
  let tryBar = $state<number | null>(null)
  let badges = $state.raw<Badge[]>([])
  let flash = $state.raw<{ sq: string; kind: 'good' | 'bad' } | null>(null)
  let said = $state.raw<{ ok: boolean; text: string } | null>(null)
  let hinted = $state(false)
  let checking = $state(false)
  /** questions are off: the game just goes on, and the better move is drawn only for the move it was asked for */
  let revealed = $state(false)
  /** nothing is explained and no better move is named before the player asks: with a button, or by answering the question */
  let explained = $state(false)
  const told = $derived(explained || (prefs.v.ask && !past && !!seen[cur]))
  const wait = (ms: number) => new Promise<void>(r => setTimeout(r, pace(ms)))
  function clearTry() { tries++; tryFen = null; tryLast = null; tryBar = null; badges = []; said = null; failed = null; quiet = false; hinted = false; revealed = false; explained = false; checking = false; flash = null }

  /** Judge a try on the server; an older server without that route still knows the engine's first four moves. */
  async function judge(uci: string, r: any) {
    try { return await api.post(`/api/games/${id}/try/${r.ply}`, { uci }) } catch { /* fall through */ }
    const k = r.top.findIndex((t: any) => t.uci === uci)
    if (k < 0) return null
    const loss = Math.max(0, r.top[0].wp - r.top[k].wp)
    return { ok: loss <= (k < 3 ? 5 : 3), loss, class: loss <= 5 ? 'good' : loss < 20 ? 'inaccuracy' : loss < 30 ? 'mistake' : 'blunder', refutation: r.top[k].line.slice(1), wp: r.top[k].wp }
  }
  function onmove(m: { from: string; to: string; promotion?: string; san: string }) {
    if (checking || !hist) return false
    if (!asking) return branch(m.san)
    attempt(m)
    return true
  }
  async function attempt(m: { from: string; to: string; promotion?: string; san: string }) {
    const me = ++tries, r = row, at = cur
    checking = true; quiet = false; failed = null
    said = null
    const c = new Chess(hist!.fens[at])
    c.move(m.san)
    tryFen = c.fen(); tryLast = [m.from, m.to];
    const v = await judge(m.from + m.to + (m.promotion ?? ''), r)
    if (me !== tries) return
    const san = fmtSan(m.san, prefs.v.notation)
    if (v?.ok) {
      flash = { sq: m.to, kind: 'good' }; badges = [{ sq: m.to, kind: 'good' }]; tryBar = v.wp ?? r.wp_before
      play('correct', 110)
      await wait(850)
      if (me !== tries) return
      seen[at] = { how: 'found', san: m.san, loss: v.loss }
      const keep = m.san
      clearTry()
      said = { ok: true, text: keep === r.top[0]?.san ? `${san} is the best move.` : `${san} works too. The engine's first choice is ${fmtSan(r.top[0].san, prefs.v.notation)}.` }
      return
    }
    // not good. Say so and put the piece back; what it runs into is only shown when asked (why)
    flash = { sq: m.to, kind: 'bad' }; badges = [{ sq: m.to, kind: 'bad' }]
    play('wrong', 110)
    failed = v ? { san: m.san, v } : null
    said = { ok: false, text: m.san === r.san ? `${san} is what you played.` : !v ? `${san} is not one of the engine's first four moves here.` : v.loss < r.loss - 3 ? `${san} is closer, but there is better.` : `${san} is not it.` }
    await wait(620)
    if (me !== tries) return
    quiet = true
    tryFen = null; tryLast = null; badges = []; checking = false
  }
  /** the move that did not hold; its price and what happens after it stay out of sight until asked for */
  let failed = $state.raw<{ san: string; v: any } | null>(null)
  let quiet = $state(false)
  function why() {
    if (!failed || checking) return
    said = { ok: false, text: `${fmtSan(failed.san, prefs.v.notation)} costs you ${Math.round(failed.v.loss)}%.` }
    playLine([failed.san, ...(failed.v.refutation ?? []).slice(0, 5)], `Why not ${fmtSan(failed.san, prefs.v.notation)}`, 'refutation')
  }
  function setAsk(on: boolean) { closeLine(); clearTry(); quiet = true; setUi({ ask: on }) }
  function show() { if (asking) { const at = cur; clearTry(); seen[at] = { how: 'shown' } } }

  // ---------------------------------------------------------------- what if: any other move, for both sides
  // svelte-ignore state_referenced_locally
  const ex = exploreOf(id)
  ex.open(null)
  let peek = $state<string | null>(null)
  const asks = (i: number) => moments.includes(i) && prefs.v.ask && !seen[i]
  /** the position on the board as a place in the tree; null where the game has no such position (the threat of a passed move) */
  function here(): Node | null {
    if (ex.at) return ex.at
    if (line) {
      const at = hist!.fens.indexOf(line.fens[0])
      let x: Node | null = at < 0 ? null : ex.root(at, line.fens[0], cur)
      for (const m of line.moves.slice(0, line.idx)) x = x && ex.add(x, m.san)
      return x
    }
    const r = ex.root(pos, hist!.fens[pos], cur)
    return better ? ex.add(r, seen[cur].san!) : r
  }
  function branch(san: string) {
    // the move of the game itself just goes on in it
    if (!ex.at && !line && !better && hist!.moves[pos]?.san === san && !asks(pos)) { go(pos, true); return true }
    const up = here(), n = up && ex.add(up, san)
    if (!n) return false
    visit(n)
    return true
  }
  function visit(n: Node) {
    let r = n
    while (r.up) r = r.up
    stopPlay(); line = null; clearTry(); peek = null
    if (r.cur != null && r.cur !== cur) { cur = r.cur; past = false }
    ex.open(n)
  }
  function endExplore() { quiet = true; peek = null; ex.open(null) }
  function dropLine() { const up = ex.at && ex.drop(ex.at); if (up?.up) visit(up); else endExplore() }

  // ---------------------------------------------------------------- playing a line through
  type Line = { title: string; kind: 'refutation' | 'best' | 'threat'; fens: string[]; moves: { from: string; to: string; san: string }[]; idx: number; notes?: Record<number, string> }
  let line = $state<Line | null>(null)
  let playTimer = $state<ReturnType<typeof setInterval> | undefined>()
  function playLine(sans: string[], title: string, kind: Line['kind'], fromFen?: string, notes?: Record<number, string>) {
    if (!hist) return
    stopPlay()
    const fen = fromFen ?? hist.fens[cur], c = new Chess(fen), fens = [fen], mv: Line['moves'] = []
    for (const s of sans) { try { const m = c.move(s); mv.push({ from: m.from, to: m.to, san: m.san }); fens.push(c.fen()) } catch { break } }
    quiet = false
    if (mv.length) { line = { title, kind, fens, moves: mv, idx: 0, notes }; startPlay() }
  }
  function startPlay() {
    stopPlay()
    if (line && line.idx >= line.moves.length) line.idx = 0
    playTimer = setInterval(() => { if (line && line.idx < line.moves.length) line.idx++; else stopPlay() }, pace(1300))
  }
  function stopPlay() { clearInterval(playTimer); playTimer = undefined }
  function closeLine() { if (line) quiet = true; stopPlay(); line = null }

  // ---------------------------------------------------------------- the board
  /** what is on the board for the selected move: the question, the answer the player asked for, the better move they
   *  found, or simply the move as it was played */
  const view = $derived.by((): 'ask' | 'answer' | 'found' | 'played' => {
    if (asking) return 'ask'
    if (!row || mi < 0 || (past && !revealed)) return 'played'
    if (prefs.v.ask && seen[cur]?.how === 'found' && seen[cur].san) return 'found'
    return (prefs.v.ask && !past ? seen[cur]?.how === 'shown' : revealed) ? 'answer' : 'played'
  })
  const better = $derived.by(() => {
    if (view !== 'found' || !hist) return null
    try { const c = new Chess(hist.fens[cur]), m = c.move(seen[cur].san!); return { fen: c.fen(), last: [m.from, m.to] as [string, string] } } catch { return null }
  })
  /** which position of the game that is: 0 = the start, i = after i moves */
  const pos = $derived(cur >= n ? n : view === 'played' ? cur + 1 : cur)
  const fen = $derived(ex.at ? ex.at.fen : line ? line.fens[line.idx] : tryFen ?? better?.fen ?? hist?.fens[pos] ?? START)
  const lastMove = $derived.by((): [string, string] | null => {
    if (ex.at?.up) return [ex.at.from, ex.at.to]
    if (ex.at) { const m = hist?.moves[ex.at.ply - 1]; return m ? [m.from, m.to] : null }
    if (line && line.idx > 0) { const m = line.moves[line.idx - 1]; return [m.from, m.to] }
    if (tryLast) return tryLast
    if (better) return better.last
    if (!hist || pos <= 0) return null
    const m = hist.moves[pos - 1]
    return [m.from, m.to]
  })
  /** the rating of the move on the board. While a better one is looked for nothing is said about the move before it: a
   *  blunder there would give away that there is something to take */
  const rating = $derived.by((): Rating | null => {
    if (!analysed || !prefs.v.showRating) return null
    if (ex.at?.up) return ex.cost(ex.at)?.rated ?? null
    if (ex.at) return rated[ex.at.ply - 1] ?? null
    if (line || tryFen || asking) return null
    if (better) { const s = seen[cur], first = row.top[0]?.san === s.san; return rateAs(cur, s.san!, first ? 'best' : 'good', s.loss ?? 0) }
    return rated[pos - 1] ?? null
  })
  const uci = (u: string, kind: Arrow['kind']): Arrow => ({ from: u.slice(0, 2), to: u.slice(2, 4), kind })
  const arrows = $derived.by((): Arrow[] => {
    // one of Stockfish's moves under the pointer
    if (peek) return [uci(peek, 'best')]
    if (ex.at) return []
    if (line) { const m = line.moves[line.idx]; return m ? [{ from: m.from, to: m.to, kind: line.kind === 'best' ? 'best' : line.kind === 'threat' ? 'threat' : 'line' }] : [] }
    // the best move is drawn when the player asked for the answer, and at no other time
    return view === 'answer' && !tryFen && row.top[0] ? [uci(row.top[0].uci, 'best')] : []
  })
  // what Stockfish would play in the position on the board; those of the game are known since its analysis
  const known = $derived(analysed && !ex.at && !line && !better && pos < n)
  const bestHere = $derived(known ? moves[pos].top.map((t: any) => ({ ...t, san: t.line })) : ex.seen[fen]?.lines ?? null)
  const waiting = $derived(asking && !ex.at)
  $effect(() => { if (prefs.v.lines && hist && !known && !waiting && !tryFen) ex.see(fen) })
  const marks = $derived.by((): Mark[] => {
    if (line || ex.at || !row?.mine) return []
    if (asking) return hinted && !tryFen ? [{ sq: row.top[0].uci.slice(0, 2), kind: 'hint' }] : []
    return view !== 'answer' ? [] : (row.hang_mine_before ?? []).map((h: any) => ({ sq: h.square, kind: 'hanging' as const }))
  })

  // win chance through the game, from my side of the board
  const w = $derived.by((): number[] => {
    if (!analysed) return []
    const v = (cp: number) => (mine === 'w' ? wpWhite(cp) : 100 - wpWhite(cp))
    return [...moves.map((m: any) => v(m.eval_before)), v(moves[n - 1].eval_after)]
  })
  const bar = $derived.by(() => {
    if (ex.at) {
      // until Stockfish has seen it the bar stays where it was
      const known: Node | null = ex.seen[ex.at.fen] ? ex.at : ex.at.up && ex.seen[ex.at.up.fen] ? ex.at.up : null
      if (!known) return { now: w[pos] ?? null }
      const side = known.fen.split(' ')[1], c = known.up ? ex.cost(known) : null, v = ex.seen[known.fen].wp
      return { now: side === mine ? v : 100 - v, was: c && c.loss >= 1 && side !== mine ? c.before : null }
    }
    if (!analysed) return null
    const was = row ? w[cur] : null
    if (tryBar != null) return { now: tryBar, was }
    if (view === 'found') return { now: Math.max(0, w[cur] - (seen[cur].loss ?? 0)) }
    if (view === 'played' && !line && row?.mine && row.loss >= 1) return { now: w[pos], was }
    return { now: w[line ? Math.max(0, Math.min(n, cur)) : pos] }
  })

  // ---------------------------------------------------------------- navigation
  function go(i: number, walked = false) { const back = !!line || !!ex.at; ex.at = null; peek = null; closeLine(); clearTry(); quiet = back; cur = i; past = walked }
  function step(d: number) {
    peek = null
    if (ex.at) {
      const to = d < 0 ? ex.at.up : ex.at.kids[0]
      if (to?.up) visit(to); else if (d < 0) endExplore()
      return
    }
    if (line) { stopPlay(); line.idx = Math.max(0, Math.min(line.moves.length, line.idx + d)); return }
    // one press is one move on the board, never two. A question (or its answer) stands before the move it is about, so the
    // next step from there is that move itself, and a step back is the one before
    const before = row && pos === cur
    if (before) return d > 0 ? go(cur, true) : go(Math.max(-1, cur - 2), true)
    go(Math.max(-1, Math.min(n, cur + d)), d < 0)
  }
  const nextMoment = $derived(moments.find(i => i > cur) ?? null)
  const prevMoment = $derived(moments.findLast((i: number) => i < cur) ?? null)
  const first = $derived(moments.find(i => !seen[i]) ?? moments[0] ?? null)
  function forward() { if (cur === n) { if (first != null) go(first) } else go(nextMoment ?? n) }
  function onkey(e: KeyboardEvent) {
    const t = e.target as HTMLElement
    if (['INPUT', 'TEXTAREA', 'SELECT'].includes(t?.tagName) || e.ctrlKey || e.metaKey || e.altKey || document.querySelector('.jump')) return
    const k = e.key
    if (k === 'ArrowRight') step(1)
    else if (k === 'ArrowLeft') step(-1)
    else if (k === 'ArrowDown') forward()
    else if (k === 'ArrowUp') go(prevMoment ?? -1)
    else if (k === 'Home') go(-1)
    else if (k === 'End') go(n)
    else if (k === 'h' && asking && !ex.at) hinted = true
    else if ((k === 'Escape' || (k === 'Enter' && !onControl(e))) && ex.at) endExplore()
    else if (k === 'w' && asking && failed && !line && !ex.at) why()
    else if (k === 'Escape' && line) closeLine()
    else if (k === 'Enter' && !onControl(e)) { if (line) closeLine(); else if (!asking) forward() }
    else return
    e.preventDefault()
  }

  let sheet: HTMLDivElement | undefined = $state()
  $effect(() => {
    cur; ex.at
    const el = sheet?.querySelector<HTMLElement>('[aria-current]')
    if (!el || !sheet) return
    const top = el.offsetTop - sheet.clientHeight / 2 + el.offsetHeight / 2
    if (el.offsetTop < sheet.scrollTop + 30 || el.offsetTop + el.offsetHeight > sheet.scrollTop + sheet.clientHeight - 30) sheet.scrollTo({ top, behavior: Math.abs(top - sheet.scrollTop) < 400 && pace(1) ? 'smooth' : 'auto' })
  })

  const timed = $derived(moves.some((m: any) => m.spent != null))
  const longest = $derived(Math.max(1, ...moves.map((m: any) => m.spent ?? 0)))
  /** what both clocks showed after every move, out of the PGN, so it is there before the analysis */
  const clocks = $derived.by(() => {
    if (!hist || !/%clk/.test(game.pgn)) return null
    const c = new Chess(), by = new Map<string, number>()
    try { c.loadPgn(game.pgn) } catch { return null }
    for (const x of c.getComments()) { const m = x.comment?.match(/%clk (\d+):(\d+):([\d.]+)/); if (m) by.set(x.fen, +m[1] * 3600 + +m[2] * 60 + +m[3]) }
    let now: Record<'w' | 'b', number | null> = { w: game.base ?? null, b: game.base ?? null }
    const all = hist.fens.map((f, i) => { if (i && by.has(f)) now = { ...now, [f.split(' ')[1] === 'w' ? 'b' : 'w']: by.get(f)! }; return now })
    // whoever ran out of time had none left, whatever their last move showed
    if (game.termination === 'timeout' && all.length) all[all.length - 1] = { ...now, [(game.result === 'loss') === (mine === 'w') ? 'w' : 'b']: 0 }
    return all
  })
  const pairs = $derived.by(() => {
    if (!hist) return []
    const out: { no: number; w?: number; b?: number }[] = []
    let i = 0, no = +hist.fens[0].split(' ')[5] || 1
    if (hist.fens[0].split(' ')[1] === 'b' && n) { out.push({ no: no++, b: 0 }); i = 1 }
    for (; i < n; i += 2) out.push({ no: no++, w: i, b: i + 1 < n ? i + 1 : undefined })
    return out
  })
  const fig = $derived(prefs.v.notation)
  const them = $derived(game ? (mine === 'w' ? game.black : game.white) : '')
  const num = (i: number) => (moves[i] ? `${moves[i].move_no}${moves[i].color === 'w' ? '.' : '…'}` : '')
  const player = (c: 'w' | 'b') => playerOf(game, c)
  const name = (i: number) => (i <= 0 ? 'Start of the game' : i >= n ? 'End of the game' : `After ${num(i - 1)} ${fmtSan(hist!.moves[i - 1].san, fig)}`)
  // a dot on the curve is a question, any other place is the move that led there
  const jump = (i: number) => go(i >= n || moments.includes(i) ? i : i - 1)
  const st = $derived(game?.stats)
  const verdict = $derived.by(() => {
    if (!st) return ''
    const lo = Math.round(Math.min(...w)), hi = Math.round(Math.max(...w))
    if (st.thrown) return `You were at ${hi}% and lost it.`
    if (game.result === 'win') return lo < 30 ? `You were down to ${lo}% and still won.` : 'You were never in trouble.'
    if (game.result === 'draw') return hi > 80 ? `You had ${hi}% at one point.` : 'Neither side got far ahead.'
    return hi < 60 ? 'You were never ahead in this one.' : `At your best you had ${hi}%.`
  })
</script>

<svelte:window onkeydown={onkey} />

{#if game && hist}
  <OnBoard {fen} {orientation} {arrows} {marks} {lastMove} {rating} {badges} {flash} {bar} {onmove} sound={!quiet} movable={checking || (line && !hist.fens.includes(line.fens[0])) ? 'none' : asking && !line && !ex.at ? mine : 'both'}
           clocks={clocks ? { left: (c) => clocks[ex.at || line ? Math.min(n, pos) : pos]?.[c] ?? null, turn: cur >= n && pos >= n ? null : (fen.split(' ')[1] as 'w' | 'b') } : null}
           top={player(orientation === 'w' ? 'b' : 'w')} bottom={player(orientation)} />
{/if}

{#if err}
  <div class="sec"><div class="sec-head"><h1>This game could not be opened</h1><p class="muted">{err}. <a href="#/games">Back to your games</a></p></div></div>
{:else if !game || !hist}
  <div class="two even"><div class="sec"><div class="sec-head"><div class="skel" style="width:35%"></div><div class="skel" style="height:2rem;width:80%"></div><div class="skel" style="height:6rem"></div></div></div><div class="sec"></div></div>
{:else}
  <div class="two even" class:tall={prefs.v.lines}>
    <div class="stack left" class:over={cur >= n || cur < 0}>
    <section class="sec now" aria-label="Review">
      {#if ex.at}
        <ExplorePanel {ex} {mine} from={pos <= 0 ? 'from the start' : pos >= n ? 'after the last move' : name(pos).replace('After', 'after')} onback={endExplore} ondrop={dropLine} />

      {:else if line}
        <div class="sec-head" in:rise={{ y: 8 }}><h1>{line.title}</h1></div>
        <div class="sec-body">
          <div class="lmoves">{#each line.moves as m, i}<button class="small" aria-current={line.idx === i + 1 ? 'step' : undefined} onclick={() => { stopPlay(); line!.idx = i + 1 }}>{fmtSan(m.san, fig)}</button>{/each}</div>
          {#if line.notes?.[line.idx - 1]}{#key line.idx}<p class="prose" in:rise={{ y: 6, ms: 300 }}>{line.notes[line.idx - 1]}</p>{/key}{/if}
        </div>
        <div class="sec-foot acts">
          <span class="trio"><button class="icon" onclick={() => step(-1)} aria-label="Back"><Icon name="prev" /></button>
          <button class="icon" onclick={() => (playTimer ? stopPlay() : startPlay())} aria-label={playTimer ? 'Pause' : 'Play'}><Icon name={playTimer ? 'pause' : 'play'} /></button>
          <button class="icon" onclick={() => step(1)} aria-label="Forward"><Icon name="next" /></button></span>
          <button class="primary" onclick={closeLine}>{asking ? 'Try again' : 'Back to the game'} <kbd>↵</kbd></button>
        </div>

      {:else if cur >= n || cur < 0 || !analysed}
        <div class="sec-head" in:rise={{ y: 10 }}>
          <p class="muted small">{[game.end_time ? dayName(game.end_time) : 'Imported', timeControl(game.time_control), how(game.termination)].filter(Boolean).join(', ')}</p>
          <h1><span class="res-{game.result}">{resultLabel(game.result)}</span> against {them}</h1>
          <p class="muted">{openingParts(game.opening).family}{#if openingParts(game.opening).variation}, {openingParts(game.opening).variation}{/if}</p>
        </div>
        <div class="sec-body" in:rise={{ y: 10, delay: 50 }}>
          {#if !analysed}
            {#if game.status === 'error'}<p class="err">Stockfish could not analyse this game.</p>
            {:else}<p class="wait"><span class="spin"><Icon name="sync" /></span><span><b>Stockfish is looking at every position.</b><br /><span class="muted">It takes 5 to 15 seconds. You can already step through the moves.</span></span></p>{/if}
          {:else}
            <p class="lg">{verdict}{#if st?.missed_chances}{' '}{st.missed_chances} chance{st.missed_chances > 1 ? 's' : ''} went by.{/if}</p>
            {#if !moments.length}<p class="muted">Nothing here cost you much. A clean game.</p>{/if}
          {/if}
        </div>
        <div class="sec-foot acts">
          {#if moments.length}<button class="primary" onclick={forward}>{!prefs.v.ask ? 'Go through the mistakes' : Object.keys(seen).length >= moments.length ? 'Go through them again' : `Find better move${moments.length > 1 ? 's' : ''}`} <kbd>↵</kbd></button>{/if}
          {#if game.url}<a class="btn quiet" href={game.url} target="_blank" rel="noreferrer">{game.source === 'lichess' ? 'Lichess' : 'chess.com'} <Icon name="link" size={16} /></a>{/if}
        </div>
        {#if analysed && st}<div class="sec-body num" in:rise={{ y: 10, delay: 90 }}><Report {game} {moves} {rated} {mine} {player} {cur} onjump={(i) => go(i)} /></div>{/if}

      {:else if row}
        {#key cur}
          <div class="sec-head" in:rise={{ y: 8, ms: 320 }}>
            <p class="row small muted">{#if mi >= 0}<b class="which">{mi + 1} of {moments.length}</b>{/if}<span>Move {row.move_no}, {row.mine ? 'you' : them}{row.spent != null ? `, after ${secs(row.spent)}` : ''}</span>{#if row.crit === 'critical'}<span class="tag warn">Only one good move</span>{/if}</p>
            {#if asking}<h1>You played {fmtSan(row.san, fig)}. Find something better.</h1>
            {:else}<h1>{fmtSan(row.san, fig)} <span class="cls-{rated[cur]}">{CLS_LABEL[rated[cur]].toLowerCase()}</span></h1>{/if}
          </div>
        {/key}
        <div class="sec-body" aria-live="polite">
          {#if said}{#key said}<p class="msg {said.ok ? 'ok' : 'bad'}" in:rise={{ y: 5, ms: 300 }}><Icon name={said.ok ? 'check' : 'close'} size={17} /><span>{said.text}</span></p>{/key}{/if}
          {#if asking}
            {#if !said}<p class="muted">You had {Math.round(w[cur])}% before it and {Math.round(w[cur + 1])}% after. Play your idea on the board.</p>{/if}
          {:else if row.mine && row.loss >= 1}<p>Your chances went from {Math.round(w[cur])}% to <b class="cls-{row.cls}">{Math.round(w[cur + 1])}%</b>.{#if (told || revealed) && row.top[0] && row.top[0].uci !== row.uci}{' '}Best was <b>{fmtSan(row.top[0].san, fig)}</b>.{/if}</p>
          {:else if !row.mine && row.loss >= 10}<p>Your opponent gave you {Math.round(row.loss)}% here.</p>{/if}
          {#if !asking && rated[cur] === 'brilliant'}<p>It gives up material, and it works.</p>
          {:else if !asking && rated[cur] === 'great'}<p>The only move that keeps {row.mine ? 'your' : 'their'} chances. The next best one gives away {Math.round(row.gap)}%.</p>{/if}
          {#if asking || told || !row.explain}<Explain {row} gameId={id} open={!asking} onplay={playLine} />{/if}
        </div>
        <div class="sec-foot acts">
          {#if asking}
            {#if failed}<button onclick={why}><Icon name="eye" size={16} /> Why not {fmtSan(failed.san, fig)} <kbd>W</kbd></button>{/if}
            <button onclick={() => (hinted = true)} disabled={hinted}><Icon name="hint" size={16} /> Hint <kbd>H</kbd></button>
            <button class="quiet" onclick={show}>Show the answer</button>
            <button class="quiet" onclick={forward}>Skip <kbd>↓</kbd></button>
            <button class="quiet" onclick={() => setAsk(false)} title="Go through games without questions. The switch under the moves brings them back.">Stop asking</button>
          {:else}
            <button class="primary" onclick={forward}>{nextMoment != null ? 'Next moment' : 'Back to the overview'} <kbd>↵</kbd></button>
            {#if row.explain && !told}<button onclick={() => (explained = true)}><Icon name="hint" size={16} /> Explain</button>{/if}
            {#if (!prefs.v.ask || past) && mi >= 0 && row.top[0]}<button onclick={() => { quiet = true; revealed = !revealed }}><Icon name="eye" size={16} /> {revealed ? 'Back to the move played' : 'Show the better move'}</button>{/if}
          {/if}
        </div>
      {/if}
    </section>
    {#if analysed && moments.length}<section class="sec grow list" class:over={cur >= n || cur < 0} aria-label="Moves worth another look">
      <div class="sec-head"><h2>{prefs.v.ask && Object.keys(seen).length ? `${found} of ${moments.length} found` : 'Moves worth another look'}</h2></div>
      <div class="sec-body"><ul class="mom">
        {#each moments as i}
          <li><button aria-current={cur === i ? 'step' : undefined} onclick={() => go(i)}><MarkSign kind={rated[i]} size="1.25rem" /><b>{num(i)} {fmtSan(moves[i].san, fig)}</b><span class="muted">{CLS_LABEL[rated[i]]}</span><span class="spacer"></span>
            {#if prefs.v.ask && seen[i]}<span class="small" class:res-win={seen[i].how === 'found'} class:muted={seen[i].how !== 'found'}>{seen[i].how === 'found' ? 'Found' : 'Shown'}</span>{/if}<span class="cost">−{Math.round(moves[i].loss)}%</span></button></li>
        {/each}
      </ul></div>
    </section>{/if}
    </div>

    <section class="sec" aria-label="Moves">
      {#if analysed}<div class="graph"><GameChart {w} {cur} {pos} moments={moments.map(i => ({ i, done: seen[i]?.how === 'found' }))} onjump={jump} {name} /></div>{/if}
      <BestMoves lines={bestHere} turn={fen.split(' ')[1] as 'w' | 'b'} no={+fen.split(' ')[5] || 1} {mine} wait={waiting} over={!!ex.seen[fen]?.over} err={ex.err}
                 locked={checking || (!!line && !hist.fens.includes(line.fens[0]))} onplay={branch} onpeek={(u) => (peek = u)} />
      <div class="moves" bind:this={sheet}>
        {#snippet tried(i: number | undefined)}{#if i !== undefined}{#each ex.lines(i) as l (l.nodes[0].id)}
          <div class="var" style:--d={l.depth} in:unfold={{ ms: 260 }}>{#each l.nodes as x, k (x.id)}{@const c = ex.cost(x)}<button aria-current={ex.at === x ? 'step' : undefined} onclick={() => visit(x)}>{#if !k || x.up!.fen.split(' ')[1] === 'w'}<span class="vn">{label(x)}</span>{/if}{fmtSan(x.san, fig)}{#if c && c.rated !== 'best' && CLS_SYMBOL[c.rated]}<b class="cls-{c.rated}">{CLS_SYMBOL[c.rated]}</b>{/if}</button>{/each}</div>
        {/each}{/if}{/snippet}
        {#each pairs as p}
          <div class="pair"><span class="no muted small">{p.no}</span>
            {#each [p.w, p.b] as i}{#if i !== undefined}
              <MoveCell san={hist.moves[i].san} kind={rated[i]} me={moves[i]?.mine} on={cur === i && !line && !ex.at} onclick={() => go(i)} />
            {:else}<span></span>{/if}{/each}
            {#if timed && prefs.v.listTimes}<MoveTimes each={[p.w, p.b].map(i => (i === undefined ? null : moves[i]?.spent))} {longest} />{/if}
          </div>
          {@render tried(p.w)}{@render tried(p.b)}
        {/each}
        {@render tried(n)}
        <button class="fin" aria-current={cur === n && !line && !ex.at ? 'step' : undefined} onclick={() => go(n)}><b>{game.result === 'draw' ? '½–½' : (game.result === 'win') === (mine === 'w') ? '1–0' : '0–1'}</b><span>{game.result === 'draw' ? 'A draw' : game.result === 'win' ? 'You won' : `${them} won`}{how(game.termination) ? ` ${how(game.termination)}` : ''}</span></button>
      </div>
      <div class="sec-foot acts navs">
        {#each [['first', 'Start', 'Home', () => go(-1)], ['prev', 'Back', '←', () => step(-1)], ['next', 'Forward', '→', () => step(1)], ['last', 'Overview', 'End', () => go(n)]] as [ic, tx, ky, f]}
          <Tip text={tx as string} keys={ky as string}>{#snippet children(props)}<button {...props} class="quiet icon" onclick={f as () => void} aria-label={tx as string}><Icon name={ic as any} /></button>{/snippet}</Tip>
        {/each}
        <span class="spacer"></span>
        <label class="askme small"><input type="checkbox" checked={prefs.v.ask} onchange={(e) => setAsk(e.currentTarget.checked)} /> Quiz me on my mistakes</label>
      </div>
    </section>
  </div>
{/if}

<style>
  h1 { overflow-wrap: anywhere; }
  .wait { display: flex; gap: var(--s-3); align-items: flex-start; }
  .mom { list-style: none; padding: 0; margin: 0 -0.75rem; }
  .mom button { width: 100%; justify-content: flex-start; background: none; box-shadow: none; font-weight: 400; padding: 0 0.75rem; min-height: 2.25rem; }
  .mom button[aria-current] { background: var(--mark-soft); }
  /* what you are looking at takes the room it needs, its buttons right under it; the list of moments takes the rest and stays put */
  .now { flex: 0 1 auto; }
  /* the overview is one page to scroll through */
  .left.over { overflow: auto; overscroll-behavior: contain; } .left.over > .sec { flex: none; } .left.over .sec-body { flex: none; overflow: visible; }
  .list { min-height: 9rem; }
  @container side (max-width: 739px) { .list:not(.over) { flex: 1 1 0; min-height: 0; overflow: hidden; } }
  .mom button:not([aria-current]):hover { background: var(--tint); }
  .mom button:active:not(:disabled) { scale: 0.99; }
  .mom b { font-weight: 600; }
  .dot { width: 8px; height: 8px; border-radius: 50%; background: currentColor; flex: none; }
  .cost { min-width: 3.2rem; text-align: right; font-weight: 550; }
  .which { color: var(--text); font-weight: 600; }
  .trio { display: flex; gap: 1px; margin-right: var(--s-2); }
  .trio button { border-radius: 0; } .trio button:first-child { border-radius: var(--r) 0 0 var(--r); } .trio button:last-child { border-radius: 0 var(--r) var(--r) 0; }
  .lmoves { display: flex; flex-wrap: wrap; gap: var(--s-2); }
  .lmoves [aria-current] { background: var(--mark); color: var(--mark-ink); }

  /* one above the other: with Stockfish's moves open the lower part needs more of the height */
  @container side (max-width: 739px) { .two.even.tall { grid-template-rows: minmax(0, 1fr) minmax(0, 1.2fr); } :global(.cols-r) .two.even.tall { grid-template-rows: minmax(0, 1.2fr) minmax(0, 1fr); } }
  .graph { padding: var(--in) var(--in) var(--s-3); }
  .moves { position: relative; flex: 1; min-height: 0; overflow: auto; padding: var(--s-2) var(--in); overscroll-behavior: contain; }
  .pair { display: grid; grid-template-columns: 2.2rem minmax(0, 1fr) minmax(0, 1fr) auto; align-items: center; gap: 2px; }
  /* what was tried stands under the move it was tried instead of */
  .var { display: flex; flex-wrap: wrap; gap: 1px; margin: 2px 0 4px calc(2.2rem + 0.35rem + var(--d) * 0.9rem); }
  .var button { background: none; min-height: 1.5rem; padding: 0 0.3rem; gap: 0.2rem; border-radius: 5px; font-size: var(--fs-sm); font-weight: 500; color: var(--muted); }
  .var button:hover:not(:disabled) { background: var(--tint-2); color: var(--text); }
  .var button[aria-current], .var button[aria-current]:hover:not(:disabled) { background: var(--mark); color: var(--mark-ink); } .var [aria-current] :is(b, .vn) { color: inherit; }
  .vn { font-weight: 400; } .var b { margin-left: -0.15rem; }
  /* how it ended closes the list like a last line of it */
  .fin { width: 100%; justify-content: flex-start; gap: 0.6rem; margin-top: var(--s-2); padding: 0 0.6rem; min-height: 2.25rem; background: var(--tint); border-radius: 7px; font-weight: 450; color: var(--muted); }
  .fin b { font-weight: 680; color: var(--text); } .fin:hover:not(:disabled) { background: var(--tint-2); } .fin[aria-current], .fin[aria-current]:hover:not(:disabled) { background: var(--mark-soft); color: var(--text); }
  .navs { gap: 2px; padding-left: calc(var(--in) - 0.5rem); }
  @media (max-width: 820px), (max-aspect-ratio: 1/1) { .moves { max-height: 24rem; } }
</style>
