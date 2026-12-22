import { Chess } from 'chess.js'
import { api } from '../api'
import { loadHistory } from '../history.svelte'
import type { Bot } from '../people.svelte'
import { START } from '../stage.svelte'

/** A game against a bot. It lives outside the page, so it goes on while the player looks at something else, and it is kept
 *  in the browser until it is over. The finished game is filed on the server with the others. */
type Move = { uci: string; san: string; from: string; to: string }
type End = { result: 'win' | 'loss' | 'draw'; how: string; resigned: boolean }
const LS = 'ct-play'

class BotGame {
  bot = $state.raw<Bot | null>(null)
  color = $state<'w' | 'b'>('w')
  moves = $state.raw<Move[]>([])
  fens = $state.raw<string[]>([START])
  /** a position looked back at; null is the game as it stands */
  back = $state<number | null>(null)
  end = $state.raw<End | null>(null)
  thinking = $state(false)
  err = $state('')
  /** the filed game's id */
  saved = $state<string | null>(null)
  #c = new Chess()
  #turn = 0                     // a reply still on its way when the game changes is dropped

  get at() { return this.back ?? this.moves.length }
  get mine() { return !!this.bot && !this.end && this.#sideAt(this.moves.length) === this.color }
  #sideAt(n: number) { return n % 2 ? 'b' : 'w' }
  get canTakeBack() { return !!this.bot && !this.end && this.moves.length > (this.color === 'w' ? 0 : 1) }

  start(bot: Bot, color: 'w' | 'b') {
    this.#turn++
    this.#c = new Chess()
    this.bot = bot; this.color = color; this.end = null; this.saved = null; this.err = ''; this.thinking = false
    this.#read()
    this.reply()
  }
  leave() { this.#turn++; this.bot = null; this.end = null; this.thinking = false; this.#c = new Chess(); this.#read() }
  #read() {
    const h = this.#c.history({ verbose: true })
    this.moves = h.map(m => ({ uci: m.from + m.to + (m.promotion ?? ''), san: m.san, from: m.from, to: m.to }))
    this.fens = [START, ...h.map(m => m.after)]
    this.back = null
    try {
      if (this.bot && !this.end) localStorage.setItem(LS, JSON.stringify({ bot: this.bot, color: this.color, moves: this.moves.map(m => m.san) }))
      else localStorage.removeItem(LS)
    } catch { /* private window */ }
  }
  /** the game that was going on when the browser was closed */
  resume() {
    if (this.bot) return
    try {
      const s = JSON.parse(localStorage.getItem(LS) ?? 'null')
      if (!s) return
      const c = new Chess()
      for (const m of s.moves) c.move(m)
      this.#c = c; this.bot = s.bot; this.color = s.color
      this.#read()
      if (!this.#over()) this.reply()
    } catch { localStorage.removeItem(LS) }
  }
  play(san: string) {
    if (!this.mine) return false
    try { this.#c.move(san) } catch { return false }
    this.err = ''
    this.#read()
    if (!this.#over()) this.reply()
    return true
  }
  async reply() {
    if (!this.bot || this.end || this.mine) return
    const me = ++this.#turn, since = performance.now()
    this.thinking = true; this.err = ''
    try {
      const r = await api.post<{ san: string }>('/api/play/move', { moves: this.moves.map(m => m.uci), elo: this.bot.elo })
      // a reply that comes at once feels like a machine, and there is no time to see your own move land
      const least = (this.moves.length < 8 ? 450 : 650) + Math.random() * 900
      await new Promise(f => setTimeout(f, Math.max(0, least - (performance.now() - since))))
      if (me !== this.#turn) return
      this.#c.move(r.san)
      this.thinking = false
      this.#read()
      this.#over()
    } catch (e: any) {
      if (me !== this.#turn) return
      this.thinking = false
      this.err = e.status === 405 || e.status === 404 ? 'The server is older than this page. Start the app again (run.sh).' : `No reply: ${e.message}`
    }
  }
  #over() {
    const c = this.#c
    if (!c.isGameOver()) return false
    const won = c.isCheckmate() ? (c.turn() === this.color ? 'loss' : 'win') : 'draw'
    const how = c.isCheckmate() ? 'by checkmate' : c.isStalemate() ? 'by stalemate' : c.isInsufficientMaterial() ? 'with too little left to mate' : c.isThreefoldRepetition() ? 'by repetition' : 'by the 50-move rule'
    this.#finish({ result: won, how, resigned: false })
    return true
  }
  takeBack() {
    if (!this.canTakeBack) return
    this.#turn++; this.thinking = false
    this.#c.undo()
    if (this.#sideAt(this.#c.history().length) !== this.color) this.#c.undo()
    this.err = ''
    this.#read()
  }
  resign() {
    if (!this.bot || this.end) return
    this.#turn++; this.thinking = false
    if (this.moves.length < 2) { this.leave(); return }
    this.#finish({ result: 'loss', how: 'by resignation', resigned: true })
  }
  #finish(end: End) { this.end = end; this.#read(); this.save() }
  async save() {
    if (!this.end || !this.bot || this.saved) return
    const me = this.#turn
    this.err = ''
    try {
      const r = await api.post<{ id: string }>('/api/play/finish', { moves: this.moves.map(m => m.uci), color: this.color, bot: this.bot.id, resigned: this.end.resigned })
      if (me === this.#turn) this.saved = r.id
      loadHistory()
    } catch (e: any) { if (me === this.#turn) this.err = `The game was not saved: ${e.message}` }
  }
  look(d: number) { const n = Math.max(0, Math.min(this.moves.length, this.at + d)); this.back = n === this.moves.length ? null : n }
}
export const game = new BotGame()
