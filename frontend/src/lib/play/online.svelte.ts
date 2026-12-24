import { Chess } from 'chess.js'
import { api } from '../api'
import { loadHistory } from '../history.svelte'
import { play } from '../sound'
import { START } from '../stage.svelte'
import { celebrate } from './celebrate'

/** A game against a person on Lichess. The server holds the connection (backend/app/online.py); this follows its state, shows a
 *  move at once and takes it back if Lichess refuses it. Nothing here asks the engine for anything. */
type Side = 'w' | 'b'
type Seat = { name: string; rating: string | null; title: string; /** what the ended game did to the rating */ gain: number | null; /** the level, if it is Lichess's computer */ ai?: number | null }
type Ask = 'draw' | 'takeback' | null
export type OnlineGame = { id: string; color: Side; rated: boolean; w: Seat; b: Seat; base: number; inc: number; moves: string[]; left: { w: number; b: number }
  after: (number | null)[]; end: { result: 'win' | 'loss' | 'draw' | 'none'; how: string } | null; offer: Ask; asked?: Ask; /** what the game does to my rating */ stake?: { win: number; draw: number; loss: number } | null
  /** unix seconds: when a win may be claimed because they left, and until when the first move has to be made */
  gone: number | null; first: number | null; chat: { me: boolean; /** from Lichess itself */ sys: boolean; text: string }[]; /** more may still come, also after the end */ chatting: boolean; saved: string | null; age: number }
export type Call = { id: string; name: string; title: string; rating: string | null; base: number; inc: number; rated: boolean; /** mine */ color: Side | null; rematch?: string; /** can be played here */ fits: boolean }
export type Friend = { name: string; title: string; rapid: string | null; online: boolean; playing: boolean }
type State = { v: number; name: string | null; /** the player's own on Lichess */ ratings?: { blitz?: string; rapid?: string; classical?: string } | null; /** a game is being opened */ opening?: boolean; /** the key also gives time and knows whom one follows */ more?: boolean
  /** my challenge that is not answered yet, and those of others */ out?: { name: string; base: number; inc: number; rated: boolean; color: 'random' | 'white' | 'black'; since: number } | null; inbox?: Call[]
  seek: { time: number; inc: number; rated: boolean; color: 'random' | 'white' | 'black'; since: number } | null; game: OnlineGame | null; err: string }
type Move = { san: string; from: string; to: string }
const other = (c: Side): Side => (c === 'w' ? 'b' : 'w')

class Online {
  s = $state.raw<State>({ v: 0, name: null, seek: null, game: null, err: '' })
  loaded = $state(false)
  busy = $state(false)
  err = $state('')
  /** what became of a request, until the next move */
  note = $state('')
  /** whom to challenge, chosen in a profile */
  friend = $state('')
  #asked = false
  back = $state<number | null>(null)
  moves = $state.raw<Move[]>([])
  fens = $state.raw<string[]>([START])
  now = $state(Date.now())
  /** the chat: shown at all, open now, and how much of it has been seen */
  chatOn = $state(localStorage.getItem('ct-li-chat') !== '0')
  chatOpen = $state(false)
  #seen = $state(0)
  get unread() { return this.chatOn ? (this.g?.chat ?? []).slice(this.#seen).filter(c => !c.me && !c.sys).length : 0 }
  setChat(on: boolean) { this.chatOn = on; localStorage.setItem('ct-li-chat', on ? '1' : '0'); this.#seen = this.g?.chat.length ?? 0 }
  openChat(on: boolean) { this.chatOpen = on; this.read() }
  /** what stands in an open chat has been read, if the window is in front */
  read() { if (this.chatOpen && document.visibilityState === 'visible') this.#seen = this.g?.chat.length ?? 0 }
  /** the newest one not read yet, shown in short beside the moves */
  get news() { return this.unread ? this.g!.chat.findLast(c => !c.me && !c.sys)!.text : '' }
  #c = new Chess()
  #left = $state.raw({ w: 0, b: 0 })
  #from = 0
  #pending: { n: number; uci: string } | null = null       // a move on its way to Lichess, and how many there were before it
  #polling = false
  #timer: ReturnType<typeof setInterval> | undefined
  #warned = false

  get g() { return this.s.game }
  get live() { return !!this.g && !this.g.end }
  /** Lichess has the page: a game, or the search for one */
  get on() { return !!this.g || !!this.s.seek || !!this.s.out || !!this.s.opening }
  get at() { return this.back ?? this.moves.length }
  get turn(): Side { return this.moves.length % 2 ? 'b' : 'w' }
  get mine() { return this.live && this.turn === this.g!.color }
  get low() { return this.g ? Math.min(30, Math.max(10, this.g.base / 10)) : 0 }
  /** on Lichess the clocks start once both have made a move */
  get running(): Side | null { return this.live && this.moves.length > 1 ? this.turn : null }
  #has(c: Side) { return Math.max(0, this.#left[c] - (this.running === c ? Math.max(0, this.now - this.#from) / 1000 : 0)) }
  clock = (c: Side): number | null => {
    if (!this.g) return null
    if (this.back == null) return this.#has(c)
    for (let i = this.back - 1; i >= 0; i--) if ((i % 2 ? 'b' : 'w') === c) return this.g.after[i] ?? null
    return this.g.base
  }

  /** seconds a move took; not known where the connection had a gap */
  spent = (i: number): number | null => {
    const a = this.g?.after[i], b = i > 1 ? this.g?.after[i - 2] : this.g?.base
    return a == null || b == null ? null : Math.max(0, b + (i > 1 ? this.g!.inc : 0) - a)
  }

  async load() {
    try { this.#take(await api.get<State>('/api/online')) } catch { /* an older server has no such games */ }
    this.loaded = true
  }
  /** asks again and again while something can happen by itself: the server answers when it has */
  async #poll() {
    if (this.#polling) return
    this.#polling = true
    for (let bad = 0; this.s.name || this.s.seek; ) {
      try { this.#take(await api.get<State>(`/api/online?after=${this.s.v}`)); if (bad) this.err = ''; bad = 0 }
      catch { if (++bad > 2) this.err = 'The app does not answer. Is it still running?'; await new Promise(f => setTimeout(f, 1000)) }
    }
    this.#polling = false
  }
  #take(s: State) {
    if (s.v < this.s.v) return                 // an answer that was overtaken by a newer one
    const was = this.g, news = s.v !== this.s.v
    const calls = s.inbox?.filter(c => !this.s.inbox?.some(x => x.id === c.id)).length
    this.s = s
    const g = s.game
    if (calls && !this.live) play('talk')
    if (g && news) {
      const fresh = was?.id !== g.id
      if (fresh) { this.back = null; this.#warned = false; this.#pending = null; this.err = ''; this.#seen = 0; this.note = ''; if (!g.end) play('talk') }
      else if (this.chatOn && g.chat.slice(was!.chat.length).some(c => !c.me && !c.sys)) play('talk')
      this.read()
      if (g.asked === 'takeback') this.#asked = true
      if (!fresh && was!.moves.length !== g.moves.length) this.note = ''
      else if (was?.asked && !g.asked && !g.end && !this.busy) this.note = `${g[other(g.color)].name} declined ${was.asked === 'draw' ? 'the draw' : 'the take-back'}.`
      const p = this.#pending
      if (p && (g.end || g.moves.length !== p.n)) this.#pending = null
      if (!this.#pending) {
        this.now = Date.now(); this.#from = this.now - g.age * 1000; this.#left = g.left
        this.#show(g.moves)
      }
      if (g.end && !fresh && !was?.end && g.end.result === 'win') celebrate()
      if (g.saved && !was?.saved) loadHistory()
    }
    clearInterval(this.#timer)
    if (this.live || s.seek || s.out) this.#timer = setInterval(() => this.#tick(), 100)
    this.#poll()
  }
  #tick() {
    this.now = Date.now()
    if (this.running && this.running === this.g!.color && !this.#warned && this.#has(this.running) < this.low) { this.#warned = true; play('low') }
  }
  #show(ucis: string[]) {
    // most of the time one move is added; anything else is played through from the start
    const have = this.#c.history({ verbose: true }).map(m => m.from + m.to + (m.promotion ?? ''))
    if (have.length === ucis.length && have.every((u, i) => u === ucis[i]) && this.moves.length === have.length) return
    if (!(have.length < ucis.length && have.every((u, i) => u === ucis[i]))) { this.#c = new Chess(); have.length = 0 }
    for (const u of ucis.slice(have.length)) this.#c.move({ from: u.slice(0, 2), to: u.slice(2, 4), promotion: u[4] })
    const h = this.#c.history({ verbose: true })
    this.moves = h.map(m => ({ san: m.san, from: m.from, to: m.to }))
    this.fens = [START, ...h.map(m => m.after)]
    // who is looking back during the game is brought to the board when it is their turn again
    if (this.back != null && this.live && this.mine) this.back = null
  }
  play(san: string) {
    if (!this.mine || this.#pending) return false
    const n = this.moves.length, c = this.g!.color
    let m
    try { m = this.#c.move(san) } catch { return false }
    const uci = m.from + m.to + (m.promotion ?? '')
    this.now = Date.now()
    const left = this.#has(c) + (n > 1 ? this.g!.inc : 0)
    this.#pending = { n, uci }; this.err = ''
    this.#show([...this.g!.moves, uci])
    this.#left = { ...this.#left, [c]: left }; this.#from = this.now
    this.#send(uci)
    return true
  }
  async #send(uci: string) {
    try { await api.post('/api/online/move', { uci }) }
    catch (e: any) {
      if (this.#pending?.uci !== uci) return
      this.#pending = null; this.err = e.message
      const g = this.g
      if (g) { this.#left = g.left; this.#from = Date.now(); this.#show(g.moves) }
      play('wrong')
    }
  }
  async do(what: string, body: unknown = {}) {
    this.err = ''; this.busy = true
    let ok = true
    try { this.#take(await api.post<State>(`/api/online/${what}`, body)) } catch (e: any) { this.err = e.message; ok = false }
    this.busy = false
    return ok
  }
  /** Lichess says nothing when the other player has take-backs switched off: then no request appears */
  async takeBack() {
    const g = this.g!
    this.#asked = false; this.note = ''
    if (!await this.do('takeback')) return
    await new Promise(f => setTimeout(f, 2500))
    if (!this.#asked && this.live && this.g!.id === g.id && this.g!.moves.length === g.moves.length) this.note = `${this.seat(this.them).name} does not take requests to take a move back.`
  }
  get threefold() { this.moves; return this.live && this.#c.isThreefoldRepetition() }
  look(d: number) { const n = Math.max(0, Math.min(this.moves.length, this.at + d)); this.back = n === this.moves.length ? null : n }
  seat(c: Side) { return this.g![c] }
  get them(): Side { return other(this.g?.color ?? 'w') }
}
export const online = new Online()
document.addEventListener('visibilitychange', () => online.read())
