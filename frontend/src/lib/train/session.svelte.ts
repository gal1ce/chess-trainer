import { Chess } from 'chess.js'
import { api } from '../api'
import type { Arrow, Badge, Mark } from '../board/Board.svelte'
import type { Bar } from '../stage.svelte'
import { play } from '../sound'
import { pace } from '../theme.svelte'
import { KINDS, loadTrain, train, type Rating } from './counts.svelte'

/** One training session, from the position waiting on the board to the recap. It lives outside the page, so
 *  leaving Practice to look at a game and coming back finds everything as it was, with the clock stopped. */

export type SlotState = 'todo' | 'clean' | 'helped' | 'skipped'
export type Slot = { key: number; id: number; state: SlotState; repeat: boolean; it: any }
type Phase = 'loading' | 'threat' | 'move' | 'busy' | 'why' | 'solved'
type Msg = { tone: 'ok' | 'bad' | 'info'; text: string }
/** a position on the way to the one in question, and the move that led to it */
export type Past = { fen: string; last: [string, string] | null; san: string; no: string }
type Move = { from: string; to: string; promotion?: string; san: string }

export const other = (c: 'w' | 'b') => (c === 'w' ? 'b' : 'w')
const clamp = (v: number) => Math.max(0, Math.min(100, v))
const pair = (u: string): [string, string] => [u.slice(0, 2), u.slice(2, 4)]

// items are fetched ahead, so the next position appears without a loading gap
const ahead = new Map<number, Promise<any>>()
function prefetch(id: number | undefined) {
  if (id != null && !ahead.has(id)) ahead.set(id, api.get(`/api/train/item/${id}`).catch(e => { ahead.delete(id); throw e }))
}
function take(id: number): Promise<any> {
  prefetch(id)
  const p = ahead.get(id)!
  ahead.delete(id)
  return p
}

/** A clock that only runs while the position is on screen. */
class Clock {
  private sum = 0
  private since: number | null = null
  start() { this.sum = 0; this.since = performance.now() }
  pause() { if (this.since != null) { this.sum += performance.now() - this.since; this.since = null } }
  resume() { this.since ??= performance.now() }
  get ms() { return Math.round(this.sum + (this.since != null ? performance.now() - this.since : 0)) }
}

const STORE = 'ct-session'
const stored = (() => { try { return JSON.parse(localStorage.getItem(STORE) ?? '{}') } catch { return {} } })()

class Session {
  // ---------------------------------------------------------------- the session
  phase = $state<'lobby' | 'run' | 'done'>('lobby')
  length = $state<number>([10, 20, 30].includes(stored.length) ? stored.length : 20)
  chosen = $state<Record<string, boolean>>({ ...Object.fromEntries(KINDS.map(k => [k.id, true])), ...(stored.chosen ?? {}) })
  slots = $state<Slot[]>([])
  at = $state(0)
  startRatings = $state<Record<string, Rating>>({})
  ready = $state(false)
  error = $state('')

  kinds = $derived(KINDS.filter(k => this.chosen[k.id]).map(k => k.id as string))
  available = $derived(this.kinds.reduce((a, k) => a + (train.counts[k]?.due ?? 0) + (train.counts[k]?.new ?? 0), 0))
  done = $derived(this.slots.filter(s => s.state !== 'todo').length)
  slot = $derived(this.slots[this.at] as Slot | undefined)

  // ---------------------------------------------------------------- the position being played
  it = $state.raw<any>(null)
  pz = $state<Phase>('loading')
  step = $state(0)
  fen = $state('')
  orientation = $state<'w' | 'b'>('w')
  lastMove = $state.raw<[string, string] | null>(null)
  arrows = $state.raw<Arrow[]>([])
  badges = $state.raw<Badge[]>([])
  flash = $state.raw<{ sq: string; kind: 'good' | 'bad' } | null>(null)
  bar = $state.raw<Bar>({ now: null })
  msg = $state.raw<Msg | null>(null)
  /** the last move that did not hold, with everything known about it. Nothing of it is shown until it is asked for */
  wrong = $state<any>(null)
  whySeen = $state(false)
  /** the last miss can still be called a slip of the hand */
  canSlip = $state(false)
  /** the position is being put back: no move, no sound */
  quiet = $state(false)
  threatFound = $state.raw<any>(null)
  hintLevel = $state(0)
  misses = $state(0)
  slowNote = $state(false)
  outcome = $state.raw<any>(null)
  gameEx = $state.raw<any>(null)
  preOk = $state(false)

  // ---------------------------------------------------------------- looking back
  /** the game up to here, move by move; the last entry is the position being played */
  past = $state.raw<Past[]>([])
  /** which of them is on the board; null = the live position */
  back = $state<number | null>(null)
  seen = $derived(this.back == null ? null : this.past[this.back] ?? null)
  canLook = $derived(this.past.length > 1 && ['threat', 'move', 'solved'].includes(this.pz))
  /** Go to a place in the game. Nothing about the task changes: the last place is the live position again. */
  look(i: number) {
    if (!this.canLook) return
    this.quiet = false
    this.back = i >= this.past.length - 1 ? null : Math.max(0, i)
  }
  private static walk(fen: string, moves: string[], onto: Past[] = [{ fen, last: null, san: '', no: '' }]): Past[] {
    const c = new Chess(fen), out = onto.slice()
    for (const u of moves) {
      const no = `${c.moveNumber()}${c.turn() === 'w' ? '.' : '…'}`
      const m = c.move({ from: u.slice(0, 2), to: u.slice(2, 4), promotion: u[4] })
      out.push({ fen: c.fen(), last: [m.from, m.to], san: m.san, no })
    }
    return out
  }
  private extend(uci: string) { const p = this.past.at(-1); if (p) try { this.past = Session.walk(p.fen, [uci], this.past) } catch { /* keep what is there */ } }
  private async loadPast(it: any, seq: number) {
    // the last move is known at once; the game before it follows
    const s = it.steps[0], intro = it.source?.intro
    try {
      this.past = intro ? Session.walk(intro.fen, [intro.uci]) : s.prev_fen && s.last ? Session.walk(s.prev_fen, [s.last]) : Session.walk(it.fen, [])
    } catch { this.past = [] }
    const known = this.past.length
    try {
      const h = await api.get(`/api/train/item/${it.id}/history`)
      if (seq !== this.seq || !h.moves?.length) return
      const all = Session.walk(h.fen, h.moves)
      // moves played, or a place chosen, while it was loading stay as they are
      if (this.back != null) this.back += all.length - known
      this.past = [...all, ...this.past.slice(known)]
    } catch { /* an old server, or no connection: the last move is still there */ }
  }

  private seq = 0
  private keys = 0
  private timers: ReturnType<typeof setTimeout>[] = []
  private poll: ReturnType<typeof setTimeout> | undefined
  private clock = new Clock()
  private tFirst: number | null = null
  /** the first position of a session has been on screen for an unknown time when it is played straight from the
   *  lobby: it is judged, but not timed */
  private timed = true

  private wait = (ms: number) => new Promise<void>(r => this.timers.push(setTimeout(r, pace(ms))))
  pause() { this.clock.pause() }
  resume() { if (this.phase === 'run') this.clock.resume() }

  private save() { try { localStorage.setItem(STORE, JSON.stringify({ length: this.length, chosen: this.chosen })) } catch { /* private mode */ } }
  setLength(n: number) { this.length = n; this.save(); this.fill() }
  toggle(kind: string) { this.chosen[kind] = !this.chosen[kind]; this.save(); this.fill() }

  // ---------------------------------------------------------------- lobby
  private filling = 0
  /** Fetch the queue for the current choice and put its first position on the board. */
  async fill() {
    if (this.phase !== 'lobby') return
    const me = ++this.filling
    if (!this.kinds.length) { this.slots = []; this.ready = true; return }
    try {
      const r = await api.get(`/api/train/queue?kinds=${this.kinds.join(',')}&limit=${this.length}`)
      if (me !== this.filling || this.phase !== 'lobby') return
      const first = this.slots[0]?.id
      this.slots = r.ids.map((id: number, i: number) => ({ key: ++this.keys, id, state: 'todo', repeat: false, it: i === 0 && id === first ? this.it : null }))
      this.at = 0
      this.error = ''
      if (this.slots.length && (this.slots[0].id !== first || !this.it)) await this.load()
      prefetch(this.slots[1]?.id)
    } catch (e: any) { this.error = e.message } finally { this.ready = true }
  }

  async start() {
    if (this.phase === 'run') return
    if (this.phase === 'done') { this.phase = 'lobby'; this.it = null; this.slots = []; await this.fill() }
    if (!this.slots.length || this.phase !== 'lobby') return
    this.begin(true)
  }
  private begin(timed: boolean) {
    this.startRatings = JSON.parse(JSON.stringify(train.ratings))
    this.phase = 'run'
    this.timed = timed
    this.tFirst = null
    this.clock.start()
  }
  end() {
    this.seq++
    this.timers.forEach(clearTimeout)
    clearTimeout(this.poll)
    this.clock.pause()
    // unplayed places are not part of the recap
    const played = this.slots.filter(s => s.state !== 'todo')
    this.phase = played.length ? 'done' : 'lobby'
    if (played.length) { this.slots = played; this.at = Math.max(0, played.findIndex(s => s.state !== 'clean')); play('done') }
    loadTrain()
    if (!played.length) { this.it = null; this.slots = []; this.fill() }
  }
  /** Back to the lobby with a fresh queue. */
  again() { this.phase = 'lobby'; this.it = null; this.slots = []; this.at = 0; this.fill() }

  next() {
    if (this.at + 1 >= this.slots.length) return this.end()
    this.at += 1
    this.load()
  }

  private finish(state: SlotState) {
    const s = this.slot
    if (!s) return
    s.state = state
    // missed or hinted: the position comes back in this session after 3 to 5 others (once)
    if (state !== 'clean' && !this.slots.some(x => x.id === s.id && x.repeat)) {
      const at = Math.min(this.slots.length, this.at + 4 + Math.floor(Math.random() * 3))
      this.slots.splice(at, 0, { key: ++this.keys, id: s.id, state: 'todo', repeat: true, it: null })
    }
  }

  // ---------------------------------------------------------------- one position
  private async load() {
    const slot = this.slot
    if (!slot) return
    const seq = ++this.seq
    this.timers.forEach(clearTimeout); this.timers = []; clearTimeout(this.poll)
    let it: any
    try { it = await take(slot.id) } catch (e: any) { if (seq === this.seq) { this.error = e.message; this.msg = { tone: 'bad', text: e.message } } return }
    if (seq !== this.seq) return
    this.pz = 'loading'; this.preOk = false; this.step = 0; this.arrows = []; this.flash = null; this.badges = []; this.msg = null
    this.slowNote = false; this.wrong = null; this.whySeen = false; this.canSlip = false; this.quiet = false; this.threatFound = null; this.hintLevel = 0; this.misses = 0; this.tFirst = null
    this.outcome = null; this.gameEx = null; this.lastMove = null; this.bar = { now: null }; this.error = ''
    this.back = null
    this.it = it
    this.loadPast(it, seq)
    const s = this.slots.find(x => x.key === slot.key)
    if (s) s.it = it
    prefetch(this.slots[this.at + 1]?.id)
    const intro = it.source?.intro
    if (intro && it.kind !== 'threat') {
      // a Lichess puzzle starts one move early: show the opponent's move being played
      this.pz = 'busy'
      this.fen = intro.fen
      this.orientation = it.side
      await this.wait(700)
      if (seq !== this.seq) return
    }
    this.timed = true
    this.clock.start()
    if (it.kind === 'threat') this.startThreat()
    else this.startMove(0)
  }

  private lastOf(k: number) { const u = this.it.steps[k]?.last; return u ? pair(u) : null }
  private startThreat() {
    this.badges = []; this.arrows = []
    this.pz = 'threat'
    this.fen = this.it.threat.fen
    // their move, but seen from my side of the board, like everything else
    this.orientation = this.it.side
    this.lastMove = this.lastOf(0)
  }
  private startMove(k: number) {
    this.badges = []
    this.step = k
    this.pz = 'move'
    this.fen = this.it.steps[k].fen
    this.orientation = this.it.side
    this.lastMove = this.lastOf(k)
    this.arrows = []
    this.bar = { now: null }
  }

  // ---------------------------------------------------------------- hints: a word, then a square, then the move
  private target = $derived(!this.it ? null : this.pz === 'threat' ? this.it.threat.accepted[0] : this.pz === 'move' ? this.it.steps[this.step]?.best : null)
  hintMarks = $derived<Mark[]>(this.hintLevel >= 2 && this.target ? [{ sq: this.target.slice(0, 2), kind: 'hint' }] : [])
  hintArrows = $derived<Arrow[]>(this.hintLevel >= 3 && this.target ? [{ from: this.target.slice(0, 2), to: this.target.slice(2, 4), kind: 'hint' }] : [])
  hintText = $derived.by(() => {
    if (!this.it || this.hintLevel < 1 || this.pz === 'solved') return null
    if (this.pz === 'threat') {
      const ls = this.lastSan()
      return ls ? `Look at what their last move, ${ls}, attacks or opens up.` : 'Look at what their pieces attack right now.'
    }
    return this.step === 0 ? this.it.hint.category as string : 'The line goes on: look for the most forcing move.'
  })
  private lastSan(): string | null {
    const s = this.it.steps[0]
    if (!s.last || !s.prev_fen) return null
    try { return new Chess(s.prev_fen).move({ from: s.last.slice(0, 2), to: s.last.slice(2, 4), promotion: s.last[4] }).san } catch { return null }
  }
  hint() {
    if ((this.pz === 'threat' || this.pz === 'move') && this.hintLevel < 3) {
      if (this.phase === 'lobby') this.begin(false)
      this.hintLevel += 1
      this.canSlip = false
      this.back = null
      play('hint')
    }
  }
  /** The answer appears as an arrow; it still has to be played, and counts as hinted. */
  show() { if (this.pz === 'threat' || this.pz === 'move') { this.back = null; this.hintLevel = 3; this.canSlip = false } }

  // ---------------------------------------------------------------- moves
  onmove = (m: Move) => {
    if (this.pz !== 'threat' && this.pz !== 'move') return false
    // the lobby's position is live: playing on it is the start of the session
    if (this.phase === 'lobby') this.begin(false)
    this.handle(m)
    return true
  }

  private async handle(m: Move) {
    const seq = this.seq
    const uci = m.from + m.to + (m.promotion ?? '')
    if (this.tFirst == null) this.tFirst = this.clock.ms
    const before = this.fen
    const c = new Chess(before)
    c.move(m.san)
    this.quiet = false
    this.fen = c.fen()
    this.lastMove = [m.from, m.to]
    const was = this.pz
    this.preOk = was === 'move'
    this.pz = 'busy'
    this.msg = null
    try {
      if (was === 'threat') await this.threatMove(uci, m, before, seq)
      else await this.solveMove(uci, m, before, seq)
    } catch (e: any) {
      if (seq !== this.seq) return
      this.preOk = false
      this.msg = { tone: 'bad', text: `Could not check that move: ${e.message}` }
      this.fen = before
      this.pz = was
    }
  }

  private verdict(sq: string, good: boolean) {
    this.flash = { sq, kind: good ? 'good' : 'bad' }
    this.badges = [{ sq, kind: good ? 'good' : 'bad' }]
    play(good ? 'correct' : 'wrong', 110)
  }

  private async threatMove(uci: string, m: Move, before: string, seq: number) {
    const r = await api.post(`/api/train/item/${this.it.id}/check`, { phase: 'threat', uci })
    if (seq !== this.seq) return
    const gain = Math.round(r.gain)
    if (r.ok) {
      this.verdict(m.to, true)
      this.threatFound = { uci, san: r.san, gain: r.gain, line: r.line }
      this.bar = { now: clamp((this.it.threat.my_wp ?? 50) - r.gain) }
      const then = r.follow_up?.length ? `, with ${r.follow_up[0]} next` : ''
      this.msg = { tone: 'ok', text: `${r.san}${then} is the threat. Ignored, it costs you ${gain}%.` }
      await this.wait(1900)
      if (seq !== this.seq) return
      this.hintLevel = 0
      this.msg = null
      this.bar = { now: null }
      this.startMove(0)
    } else {
      this.miss()
      this.verdict(m.to, false)
      this.msg = { tone: 'bad', text: `${r.san} is not what you should fear most.` }
      await this.wait(620)
      if (seq !== this.seq) return
      this.quiet = true
      this.fen = before
      this.lastMove = this.lastOf(0)
      this.badges = []
      this.pz = 'threat'
    }
  }

  private async solveMove(uci: string, m: Move, before: string, seq: number) {
    const top = this.it.steps[this.step].top?.[0]?.wp as number | undefined
    const r = await api.post(`/api/train/item/${this.it.id}/check`, { phase: 'move', step: this.step, uci })
    if (seq !== this.seq) return
    if (r.illegal) { this.preOk = false; this.quiet = true; this.fen = before; this.pz = 'move'; return }
    if (top != null && r.ok) this.bar = { now: clamp(top - (r.loss ?? 0)) }
    if (r.ok) {
      this.verdict(m.to, true)
      this.extend(uci)
      if (r.done) return this.solved(r, seq)
      this.msg = { tone: 'ok', text: `${r.san} works. The line goes on.` }
      await this.wait(600)
      if (seq !== this.seq) return
      const c = new Chess(this.fen)
      const rm = c.move({ from: r.reply.slice(0, 2), to: r.reply.slice(2, 4), promotion: r.reply[4] })
      this.badges = []
      this.fen = c.fen()
      this.lastMove = [rm.from, rm.to]
      this.extend(r.reply)
      await this.wait(220)
      if (seq !== this.seq) return
      this.step = r.next_step
      this.hintLevel = 0
      this.pz = 'move'
      this.arrows = []
      return
    }
    // not good. Say so and put the piece back; why it fails is only shown when asked (showWhy)
    this.preOk = false
    this.miss()
    if (this.timed && this.it.crit && this.misses === 1 && this.tFirst != null && this.tFirst < 5000) this.slowNote = true
    this.verdict(m.to, false)
    this.wrong = { ...r, after: this.fen, move: [m.from, m.to], top }
    this.pollExplain()
    this.msg = { tone: 'bad', text: r.class === 'good' ? `${r.san} is close, but not quite enough.` : `${r.san} is not it.` }
    await this.wait(620)
    if (seq !== this.seq) return
    this.quiet = true
    this.startMove(this.step)
  }

  private miss() {
    this.misses += 1
    this.whySeen = false
    this.canSlip = true
  }
  /** "I did not mean to play that": the miss is forgotten, as long as nothing was learned from it. */
  slip() {
    if (!this.canSlip || this.pz === 'busy') return
    this.canSlip = false
    this.misses = Math.max(0, this.misses - 1)
    this.wrong = null; this.slowNote = false
    this.msg = { tone: 'info', text: 'Taken back. It does not count.' }
  }

  // ---------------------------------------------------------------- why a move fails: played out on request, left with "Try again"
  async showWhy() {
    const w = this.wrong
    if (!w || this.pz !== 'move') return
    const seq = this.seq, here = () => seq === this.seq && this.pz === 'why'
    this.back = null
    this.pz = 'why'; this.whySeen = true; this.canSlip = false; this.quiet = false
    if (w.top != null) this.bar = { now: clamp(w.top - (w.loss ?? 0)), was: w.top }
    this.arrows = []; this.fen = w.after; this.lastMove = w.move; this.badges = [{ sq: w.move[1], kind: 'bad' }]
    const c = new Chess(w.after)
    for (const san of (w.refutation as string[]).slice(0, 4)) {
      await this.wait(950)
      if (!here()) return
      try {
        const mv = c.move(san)
        this.badges = []
        this.arrows = [{ from: mv.from, to: mv.to, kind: 'threat' }]
        this.fen = c.fen()
        this.lastMove = [mv.from, mv.to]
      } catch { break }
    }
  }
  closeWhy() {
    if (this.pz !== 'why') return
    this.quiet = true
    this.msg = null
    this.startMove(this.step)
  }

  private pollExplain() {
    clearTimeout(this.poll)
    const k = this.wrong?.explain?.key
    if (!k || this.wrong.explain.prose || ['ok', 'rejected', 'error'].includes(this.wrong.explain.status)) return
    this.poll = setTimeout(async () => {
      if (this.wrong?.explain?.key !== k) return
      try {
        const r = await api.get(`/api/explain/${k}`)
        if (this.wrong?.explain?.key === k) this.wrong.explain = r
      } catch { /* not built yet: keep polling */ }
      this.pollExplain()
    }, this.wrong.explain.template ? 2500 : 900)
  }

  private async solved(r: any, seq: number) {
    this.clock.pause()
    this.pz = 'solved'; this.canSlip = false
    const t = this.clock.ms
    const first = this.misses === 0
    const clean = first && this.hintLevel === 0
    const tries = this.misses ? `after ${this.misses} miss${this.misses === 1 ? '' : 'es'}` : ''
    const hints = this.hintLevel ? `${tries ? ' and' : 'with'} ${this.hintLevel} hint${this.hintLevel > 1 ? 's' : ''}` : ''
    const also = r.best ? '' : this.it.source?.lichess ? ` The puzzle's own line was ${r.best_san}.` : ` The engine slightly prefers ${r.best_san}.`
    this.msg = { tone: 'ok', text: (clean ? `${r.san} on the first try.` : `${r.san}, ${tries}${hints}.`) + also }
    this.finish(clean ? 'clean' : 'helped')
    try {
      const out = await api.post(`/api/train/item/${this.it.id}/attempt`, {
        solved: true, first_try: first, misses: this.misses, hints: this.hintLevel,
        t_first_ms: this.timed ? this.tFirst ?? t : null, t_solve_ms: this.timed ? t : null, fast_wrong: this.slowNote,
      })
      for (const rc of out?.ratings ?? []) if (train.ratings[rc.category]) train.ratings[rc.category].r = rc.after
      if (seq === this.seq) this.outcome = out
    } catch (e: any) { if (seq === this.seq) this.msg = { tone: 'bad', text: `Solved, but the result could not be saved: ${e.message}` } }
    if (seq === this.seq && this.it.game_id) {
      try { const g = await api.get(`/api/games/${this.it.game_id}/explain/${this.it.ply}`); if (seq === this.seq) this.gameEx = g } catch { /* nothing written for this move */ }
    }
  }

  async skip() {
    if (this.phase !== 'run' || this.pz === 'solved' || this.pz === 'busy' || this.pz === 'why' || this.pz === 'loading') return
    const id = this.it.id
    this.pz = 'busy'
    this.finish('skipped')
    try {
      await api.post(`/api/train/item/${id}/attempt`, {
        solved: false, first_try: false, misses: this.misses, hints: this.hintLevel, t_first_ms: this.timed ? this.tFirst : null, t_solve_ms: null,
      })
    } catch { /* the position simply stays due */ }
    this.next()
  }
}

export const session = new Session()
