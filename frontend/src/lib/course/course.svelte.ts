import { Chess } from 'chess.js'
import { api } from '../api'
import { play } from '../sound'
import { celebrate } from '../play/celebrate'
import { START } from '../stage.svelte'
import { ui } from '../stores.svelte'
import { pace } from '../theme.svelte'

/** An opening course and the lesson in progress. The files and the bookkeeping are in backend/app/course.py. */
export type Step = { uci: string; san: string; note: string; /** a side reply: how many of 100 games go this way */ also?: number }
export type Line = { id: string; fen: string; moves: Step[]; /** where a side reply is played; null on a main line */ also: number | null; known: boolean; due: boolean; tried: boolean }
export type Met = { n: number; w: number; d: number; l: number }
export type Variation = { id: string; name: string; icon: string; about: string; stage: number; key: number; other: boolean; fen: string; last: string; piece: string; lines: Line[]; met: Met }
export type Course = { id: string; name: string; side: 'w' | 'b'; chapters: { name: string; /** what the opponent does in it */ how: string }[]; variations: Variation[]; min: number; max: number; lichess: boolean; opened: string[] }
export type Listed = { id: string; name: string; side: 'w' | 'b'; lines: number; known: number; due: number; variations: number
  blurb: string; colour: string; cover: string[]; met: { n: number; w: number }; /** when a line of it was played last */ seen: number | null }
export type Reply = { uci: string | null; san: string; source: 'games' | 'lichess' | 'course'; n: number; total: number; all: { san: string; n: number }[]; ratings: [number, number | null] | null
  /** someone who really played it, and how that game went for me */
  who: { name: string; elo: number | null; result: 'win' | 'loss' | 'draw'; at: number | null; site: boolean } | null }
export type Why = { /** which of the moves on the board */ i: number; san: string; key?: string; status?: string; by?: string; /** who can still be asked to write it */ ask?: string | null; err?: string; text?: { why_not: string; what_to_notice: string; what_best_does: string } }
type Judged = { ok: boolean; course: boolean; loss: number; best: { uci: string; san: string }; book: { uci: string; san: string } | null }

export const courses = $state({ list: [] as Listed[], v: null as Course | null, err: '' })
export async function loadCourses() {
  try { courses.list = await api.get('/api/courses'); courses.err = '' } catch (e) { courses.err = (e as Error).message }
}
let asked = 0
export async function loadCourse(id: string) {
  const mine = ++asked                                  // an older answer does not replace a newer one
  try {
    const got = await api.get<Course>(`/api/courses/${encodeURIComponent(id)}`)
    if (mine === asked) { courses.v = got; courses.err = '' }
  } catch (e) { if (mine === asked) courses.err = (e as Error).message }
}
/** the range of ratings in words */
export const band = (c: { min: number; max: number }) => c.max >= 3500 ? (c.min ? `${c.min}+` : 'any rating') : c.min ? `${c.min}–${c.max}` : `up to ${c.max}`
/** the lines the way goes over; the side replies wait beside it */
export const main = (v: Variation) => v.lines.filter(l => l.also == null)
export const side = (v: Variation) => v.lines.filter(l => l.also != null)
export const knownLines = (v: Variation) => main(v).filter(l => l.known).length
export const isKnown = (v: Variation) => main(v).every(l => l.known)
export const isDue = (v: Variation) => v.lines.some(l => l.tried && l.due)
/** played through once from memory, with or without a mistake */
export const isPast = (v: Variation) => main(v).every(l => l.tried)
/** How far the way is open: up to the first variation that has not been played through. A test can open it further on. */
export function reach(c: Course): number {
  let i = Math.max(0, c.variations.findLastIndex(v => c.opened.includes(v.id) || v.lines.some(l => l.tried)))
  while (i + 1 < c.variations.length && isPast(c.variations[i])) i++
  return i
}
/** the variation to learn next: the furthest one that is open and not known */
export const front = (c: Course) => c.variations.slice(0, reach(c) + 1).findLast(v => !isKnown(v)) ?? c.variations[0]
/** where to go on: what is due for repeating, else the next one to learn */
export const onward = (c: Course) => c.variations.find(isDue) ?? front(c)
/** what is asked before a variation further on opens: one line from up to five of those that would be skipped */
export function gate(c: Course, v: Variation) {
  const all = c.variations.slice(0, c.variations.indexOf(v)).filter(x => !isPast(x)), own = all.filter(x => !x.other), from = own.length ? own : all
  const n = Math.min(5, from.length)
  return Array.from({ length: n }, (_, i) => from[Math.floor(((i + 1) * from.length) / n) - 1]).map(x => ({ v: x, l: x.lines[0] }))
}
/** where a line leaves the ones before it: what they share is not played again */
export function branch(v: Variation, l: Line): number {
  const before = v.lines.slice(0, v.lines.indexOf(l))
  return Math.max(0, ...before.map(o => { let i = 0; while (o.moves[i] && o.moves[i].uci === l.moves[i]?.uci) i++; return i }))
}

export type Phase = 'watch' | 'help' | 'memory'
export type Msg = { kind: 'ok' | 'bad' | 'warn' | 'hint'; text: string }
type Task = { v: Variation; l: Line; phases: Phase[]; from: number }
const ROUND = 8                                        // my moves in one round against the opponents

class Run {
  /** learn: watch, play with help, play from memory; test: from memory only; met: against what opponents really play */
  kind = $state<'learn' | 'test' | 'gate' | 'met' | null>(null)
  /** the variation a gate leads to, and whether it opened */
  goal = $state.raw<Variation | null>(null)
  passed = $state(false)
  /** right moves so far: the coach nods */
  good = $state(0)
  tasks = $state.raw<Task[]>([])
  i = $state(0)
  phase = $state<Phase>('watch')
  /** the moves on the board */
  moves = $state.raw<Step[]>([])
  msg = $state.raw<Msg | null>(null)
  hint = $state(0)                                     // 1: the piece, 2: the move
  answer = $state.raw<{ uci: string; san: string } | null>(null)
  busy = $state(false)
  err = $state('')
  misses = $state(0)
  /** a line or a round is finished and waits for the player */
  rest = $state(false)
  over = $state(false)
  clean = $state(0)
  reply = $state.raw<Reply | null>(null)
  first = $state(0); asked = $state(0)                 // against opponents: right at the first try, out of
  /** how many moves the board shows while the player looks back; null: all of them */
  at = $state<number | null>(null)
  /** the explanation the player asked for */
  why = $state.raw<Why | null>(null)
  #whyTimer: ReturnType<typeof setTimeout> | undefined
  #timer: ReturnType<typeof setTimeout> | undefined
  #turn = 0                                            // an answer that arrives after the lesson went on is dropped
  #slip = { on: false }                                // a mistake in this position; every position has its own
  #tries = 0                                           // only the latest try, or a hint after it, is talked about
  #checks: Promise<void>[] = []                        // tries in this line the engine still looks at

  get side() { return courses.v?.side ?? 'w' }
  get task(): Task | null { return this.tasks[this.i] ?? null }
  /** the moves up to the position on the board */
  get view() { return this.at == null ? this.moves : this.moves.slice(0, this.at) }
  get fen() { return this.view.length ? this.#chess(this.view).fen() : START }
  #chess(moves = this.moves) { const c = new Chess(); for (const m of moves) c.move(m.san); return c }
  /** looks at the position after the first n moves; the lesson waits where it is */
  look(n: number) {
    const to = Math.max(0, Math.min(this.moves.length, n))
    if (!this.kind || to === this.view.length) return
    this.at = to === this.moves.length ? null : to
    this.hush()
  }
  get mine() { return (this.moves.length % 2 === 0 ? 'w' : 'b') === this.side }
  get next(): Step | null { return this.kind === 'met' ? null : this.task?.l.moves[this.moves.length] ?? null }
  get canMove() { return !!this.kind && this.at == null && !this.over && !this.rest && !this.busy && this.mine && (this.kind === 'met' ? this.moves.length > 0 : this.phase !== 'watch' && !!this.next) }
  /** the piece or the move to show on the board */
  get shown(): { uci: string; all: boolean } | null {
    if (!this.canMove) return null
    if (this.kind === 'met') return this.answer && this.hint ? { uci: this.answer.uci, all: this.hint > 1 } : null
    const u = this.next?.uci
    return u && (this.hint || this.phase === 'help') ? { uci: u, all: this.hint > 1 } : null
  }

  /** how much of a line is done, over all its rounds */
  get part() { const t = this.task; return !t ? 0 : (t.phases.indexOf(this.phase) + (this.rest ? 1 : this.moves.length / t.l.moves.length)) / t.phases.length }
  /** a gate may have one slip in four lines or more */
  get allowed() { return this.tasks.length > 3 ? 1 : 0 }

  /** the way to a variation further on */
  knock(v: Variation) { this.start('gate', gate(courses.v!, v)); this.goal = v }
  start(kind: 'learn' | 'test' | 'gate', list: { v: Variation; l: Line }[]) {
    if (!list.length) return
    this.#reset(); this.kind = kind
    this.tasks = list.map(({ v, l }, i) => ({ v, l, from: l.also != null && kind === 'learn' ? l.also : i && list[i - 1].v === v ? this.#cut(v, l) : 0, phases: kind === 'learn' ? ['watch', 'help', 'memory'] : ['memory'] }))
    ui.session = true
    this.#open(0)
  }
  // the opponent's move that makes the difference is played again, so there is something to answer
  #cut(v: Variation, l: Line) { const n = branch(v, l); return (n % 2 === 0 ? 'w' : 'b') === this.side ? Math.max(0, n - 1) : n }
  meet() { this.#reset(); this.kind = 'met'; ui.session = true; this.#round() }
  /** `stay`: the course is still on the screen and shows what was learned. On the way to another one it must not be asked for again */
  stop(stay = true) { this.#reset(); ui.session = false; if (stay && courses.v) loadCourse(courses.v.id) }
  #reset() {
    clearTimeout(this.#timer); this.#turn++
    this.goal = null; this.passed = false; this.good = 0; this.at = null; this.hush()
    this.kind = null; this.tasks = []; this.i = 0; this.moves = []; this.rest = this.over = this.busy = false
    this.clean = 0; this.err = ''; this.reply = null; this.#ask()
  }
  #ask() { this.msg = null; this.hint = 0; this.answer = null; this.#slip = { on: false }; this.#tries++ }
  #later(f: () => void, ms: number) { clearTimeout(this.#timer); this.#timer = setTimeout(f, pace(ms)) }

  // ---------------------------------------------------------------- lines of the course
  #open(i: number, phase?: Phase) {
    this.i = i; this.phase = phase ?? this.tasks[i].phases[0]
    this.#again()
  }
  #again() {
    clearTimeout(this.#timer); this.#turn++; this.at = null; this.hush()
    this.rest = false; this.busy = false; this.misses = 0; this.#checks = []; this.#ask()
    this.moves = this.task!.l.moves.slice(0, this.task!.from)
    this.#go(650)
  }
  /** plays what the player does not have to find */
  #go(ms = 550) {
    if (!this.next) { this.#later(() => this.#ended(), 500); return }
    if (this.phase === 'watch') { this.#later(() => this.#step(), ms); return }
    if (this.mine) return
    this.#later(() => {
      this.moves = [...this.moves, this.next!]; this.#ask()
      this.#go()
    }, ms)
  }
  /** while watching the player sets the pace: one press, one move */
  #step() {
    clearTimeout(this.#timer); this.hush()
    if (!this.next) return
    this.moves = [...this.moves, this.next]; this.#ask()
    if (!this.next) this.#ended()
  }
  async #ended() {
    const turn = this.#turn
    if (this.phase === 'memory') await Promise.all(this.#checks)      // a try may still turn out to be a mistake
    if (turn !== this.#turn) return
    this.rest = true
    if (this.phase !== 'memory') return
    const { v, l } = this.task!, clean = this.misses === 0
    if (clean) { this.clean++; play('correct') }
    if (this.kind === 'gate' && !clean) return           // a line that was never learned is not put down as forgotten
    try { Object.assign(l, await api.post(`/api/courses/${courses.v!.id}/line`, { variation: v.id, line: l.id, clean }), { tried: true, due: !clean }); this.err = '' }
    catch (e) { this.err = `This line was not saved: ${(e as Error).message}` }
  }
  /** the one button: the next move while watching, the next part when something is finished */
  forward() {
    if (this.over || !this.kind) return
    if (this.kind === 'met') { if (this.rest) this.#round(); return }
    if (!this.rest && this.at != null) { this.look(this.at + 1); return }
    if (!this.rest) { if (this.phase === 'watch') this.#step(); return }
    const t = this.task!, k = t.phases.indexOf(this.phase)
    if (this.phase === 'memory' && this.misses && this.kind !== 'gate') this.#again()
    else if (k + 1 < t.phases.length) this.#open(this.i, t.phases[k + 1])
    else this.skip()
  }
  skip() { if (this.i + 1 < this.tasks.length) this.#open(this.i + 1); else this.#close() }
  async #close() {
    const turn = this.#turn
    if (this.goal && this.tasks.length - this.clean <= this.allowed) {
      try { courses.v!.opened = await api.post(`/api/courses/${courses.v!.id}/open`, { variation: this.goal.id }); this.passed = true }
      catch (e) { this.err = `The way could not be opened: ${(e as Error).message}`; return }
      if (turn !== this.#turn) return                    // left in the meantime
    }
    this.over = true; this.rest = true; play('done')
    if (this.passed || (!this.goal && this.clean && this.tasks.every(t => isPast(t.v)))) celebrate()
  }
  /** back to where the line leaves the others */
  replay() { this.#again() }

  // ---------------------------------------------------------------- the player's move
  move(m: { from: string; to: string; promotion?: string; san: string }): boolean {
    if (!this.canMove) return false
    this.hush()
    const uci = m.from + m.to + (m.promotion ?? '')
    if (this.kind === 'met') { this.#judge(uci, m.san); return true }
    if (uci === this.next!.uci) {
      this.moves = [...this.moves, this.next!]; this.#ask(); this.good++
      this.#go(this.moves.at(-1)!.note && this.phase === 'help' ? 1500 : 550)
      return true
    }
    this.#checks.push(this.#other(uci, m.san))
    return false
  }
  #miss(slip = this.#slip) { if (!slip.on) { slip.on = true; this.misses++ } }
  /** Not the course's move: is it a good one all the same? That is no mistake. The board stays free while the engine looks,
   *  and when it takes longer than a moment the player hears at once that the line goes another way */
  async #other(uci: string, san: string) {
    const turn = this.#turn, slip = this.#slip, nth = ++this.#tries
    const say = (msg: Msg) => { if (nth === this.#tries && turn === this.#turn) this.msg = msg }
    const soon = setTimeout(() => say({ kind: 'warn', text: `${san} is not the move of this line. Try again.` }), 250)
    // without the engine, or when it takes too long, only the course's move counts
    const ok = await Promise.race([
      api.post<Judged>(`/api/courses/${courses.v!.id}/judge`, { moves: this.moves.map(x => x.uci), uci }).then(j => j.ok, () => false),
      new Promise<boolean>(f => setTimeout(() => f(false), 5000))])
    clearTimeout(soon)
    if (turn !== this.#turn) return
    if (ok) { say({ kind: 'warn', text: `${san} is good too. This line goes another way: find the other move.` }); return }
    this.#miss(slip)
    if (nth === this.#tries) play('wrong')
    say({ kind: 'bad', text: `${san} is not the move here. Try again.` })
  }
  // ---------------------------------------------------------------- what a move is for
  /** the move the button asks about: the last one, but while playing the player's own, which the opponent answers at once */
  get asks() { if (this.at != null) return this.at - 1; const n = this.moves.length - 1; return n > 0 && this.phase !== 'watch' && this.kind !== 'met' && this.mine ? n - 1 : n }
  hush() { clearTimeout(this.#whyTimer); this.why = null }
  async ask(i = this.asks, writer = false) {
    const m = this.moves[i], cid = courses.v?.id
    if (!m || !cid) return
    if (this.why?.i === i && !this.why.err && !writer) { this.hush(); return }
    const had = writer ? this.why : null
    this.hush()
    const mine: Why = this.why = had ? { ...had, ask: null, status: 'queued' } : { i, san: m.san }
    // an answer counts as long as the same question is open
    const still = () => this.why?.i === i && this.why.san === mine.san && this.kind
    const take = (r: any) => {
      if (!still()) return
      this.why = { i, san: m.san, key: r.key, status: r.status, by: r.by, ask: r.ask, text: r.prose ?? r.template }
      if (r.status === 'queued' && !r.prose) this.#whyTimer = setTimeout(() => api.get(`/api/explain/${r.key}`).then(take, fail), 2000)
    }
    const fail = (e: any) => { if (still()) this.why = { ...this.why!, err: e.status === 404 || e.status === 405 ? 'The app was updated while it was running. Start Lossless again, then ask once more.' : e.message } }
    await api.post(`/api/courses/${cid}/why`, { moves: this.moves.slice(0, i + 1).map(x => x.uci), ask: writer }).then(take, fail)
  }
  async help() {
    if (!this.canMove || this.hint > 1) return
    if (this.kind === 'met' && !this.answer) {
      const turn = this.#turn
      this.busy = true
      try { const j = await api.post<Judged>(`/api/courses/${courses.v!.id}/judge`, { moves: this.moves.map(x => x.uci) }); if (turn === this.#turn) this.answer = j.best }
      catch (e) { this.err = (e as Error).message }
      if (turn !== this.#turn) return
      this.busy = false
      if (!this.answer) return
    }
    this.#miss(); this.#tries++; play('hint'); this.msg = null
    this.hint = this.kind !== 'met' && this.phase === 'help' ? 2 : this.hint + 1
  }

  // ---------------------------------------------------------------- against what opponents play
  #round() {
    this.#turn++; this.at = null; this.hush(); this.rest = false; this.reply = null; this.first = this.asked = 0; this.misses = 0; this.#ask()
    this.moves = []
    // what every line of the course begins with is made for the player, up to a move of their own: 1.d4, or 1.e4 e5
    const [one, ...rest] = courses.v!.variations.flatMap(v => v.lines.map(l => l.moves))
    let n = 0
    while (one[n] && rest.every(l => l[n]?.uci === one[n].uci)) n++
    if ((n % 2 ? 'w' : 'b') !== this.side) n--
    this.busy = true                                      // until the first answer: a move made in between would be answered twice
    const begin = (i: number) => { if (i > n) this.#answer(); else this.#later(() => { this.moves = one.slice(0, i); begin(i + 1) }, 450) }
    begin(1)
  }
  async #answer() {
    const turn = this.#turn
    this.busy = true
    try {
      const [r] = await Promise.all([api.post<Reply>(`/api/courses/${courses.v!.id}/reply`, { moves: this.moves.map(m => m.uci) }), new Promise(f => setTimeout(f, pace(600)))])
      if (turn !== this.#turn) return
      this.busy = false; this.err = ''
      if (!r.uci || this.asked >= ROUND) { this.#finish(); return }
      this.reply = r; this.#ask()
      this.moves = [...this.moves, { uci: r.uci, san: r.san, note: '' }]
      const c = this.#chess()
      if (c.isGameOver()) this.#finish()
    } catch (e) { if (turn === this.#turn) { this.busy = false; this.err = (e as Error).message; this.rest = true } }
  }
  #finish() { this.rest = true; if (this.asked && this.first === this.asked) play('correct') }
  async #judge(uci: string, san: string) {
    const turn = this.#turn, before = this.moves
    this.moves = [...before, { uci, san, note: '' }]; this.busy = true; this.msg = null
    try {
      const j = await api.post<Judged>(`/api/courses/${courses.v!.id}/judge`, { moves: before.map(m => m.uci), uci })
      if (turn !== this.#turn) return
      this.busy = false; this.err = ''
      if (!j.ok) {
        this.moves = before; this.answer = j.best; this.#miss(); play('wrong')
        this.msg = { kind: 'bad', text: `${san} is not good enough here. Try again.` }
        return
      }
      this.asked++; if (!this.#slip.on) this.first++
      const text = j.course ? `${san}, as in the course.` : j.book ? `${san} is good. The course plays ${j.book.san}.` : `${san} is good.`
      await this.#answer()
      if (turn === this.#turn) this.msg = { kind: 'ok', text }
    } catch (e) { if (turn === this.#turn) { this.busy = false; this.moves = before; this.err = (e as Error).message } }
  }
}
export const run = new Run()
