import { celebrate } from './celebrate'
import { Chess } from 'chess.js'
import { api } from '../api'
import { history, loadHistory } from '../history.svelte'
import { bots, REAL, type Bot } from '../people.svelte'
import { play } from '../sound'
import { START } from '../stage.svelte'
import { judge, type Rating } from '../rating'
import { pace, prefs } from '../theme.svelte'
import { line, react, type Said } from './talk'
import type { Say } from './voices'
import type { Look } from '../review/explore.svelte'

/** A game against a bot. It lives outside the page, so it goes on while the player looks at something else, and it is kept
 *  in the browser until it is over. The finished game is filed on the server with the others. */
type Move = { uci: string; san: string; from: string; to: string }
type End = { result: 'win' | 'loss' | 'draw'; how: string; resigned: boolean; flag?: 'w' | 'b' }
const LS = 'ct-play'
/** seconds for the game and added after every move */
export type Tc = { base: number; inc: number }
type Side = 'w' | 'b'
const flip = (c: Side): Side => (c === 'w' ? 'b' : 'w')
export const tcText = (t: Tc | null) => (t ? (t.inc ? `${t.base}+${t.inc}` : String(t.base)) : '')
export const tcOf = (s: string): Tc | null => { const m = s.match(/^(\d+)(?:\+(\d+))?$/); return m ? { base: +m[1], inc: +(m[2] ?? 0) } : null }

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
  /** what Stockfish says about the positions of the game, for the ratings of the moves */
  looks = $state.raw<Record<string, Look>>({})
  #looking = false
  #known = new Map<string, Rating>()
  opening = $state('')
  /** what the bot has said, by the length of the game when it said it */
  #said = $state.raw<Said[]>([])
  #told: string[] = []
  #wp: number | null = null     // the bot's win chance the last time it looked; not known after moves were taken back
  #idle: ReturnType<typeof setTimeout> | undefined
  /** the remark that belongs to the position shown; an old one has had its time */
  get says(): { text: string; old: boolean; now: boolean; key: string } | null {
    if (!prefs.v.talk || !this.bot) return null
    const s = this.#said.findLast(x => x.ply <= this.at)
    return s ? { text: s.text, old: this.at - s.ply > 3 && !this.end, now: this.back == null && s.ply === this.at, key: s.ply + s.text } : null
  }
  #say(say: string, text = this.bot ? line(this.bot.id, say as Say) : '') {
    if (!prefs.v.talk || !this.bot) return
    this.#told = [...this.#told, say]
    this.#said = [...this.#said, { ply: this.moves.length, text }]
    // the end has its own sounds; otherwise just after the piece has landed
    if (!this.end) play('talk', this.moves.length ? 260 : 120)
    this.keep()
  }
  /** its own move has landed */
  #remark(wp: number | null) {
    const was = this.#wp, b = this.bot!, i = this.moves.length - 2
    if (wp != null) this.#wp = wp
    if (!prefs.v.talk || this.end) return
    const r = react({ id: b.id, c: this.#c, color: this.color, opening: this.opening, was, now: wp, sign: i < 0 ? null : this.rated(i), signs: prefs.v.ratePlay, streak: i >= 6 && [i, i - 2, i - 4, i - 6].every(k => ['best', 'excellent', 'great', 'brilliant'].includes(this.rated(k) ?? '')),
      left: this.tc ? { bot: this.#has(flip(this.color)), me: this.#has(this.color), low: this.low } : null, told: this.#told, last: this.#said.at(-1)?.ply ?? -9 })
    if (r) this.#say(r.say, r.text)
    // someone who thinks for long is spoken to once
    clearTimeout(this.#idle)
    const n = this.moves.length
    if (!this.#told.includes('idle')) this.#idle = setTimeout(() => { if (this.bot && !this.end && this.mine && this.moves.length === n && !document.hidden) this.#say('idle') }, 75_000)
  }
  /** null: a game without clocks */
  tc = $state.raw<Tc | null>(null)
  /** what both had when the move that is being thought about began, and what was left after every move */
  #left = $state.raw({ w: 0, b: 0 })
  #after = $state.raw<number[]>([])
  #from = 0                     // when that was
  #cap = $state(Infinity)               // the bot is charged for its own thinking, not for waiting for a sign to be shown
  #now = $state(0)
  #timer: ReturnType<typeof setInterval> | undefined
  #warned = false
  #turn = 0                     // a reply still on its way when the game changes is dropped

  /** whose clock runs. It starts with the first move of the game */
  get running(): Side | null { return this.tc && this.bot && !this.end && this.moves.length ? this.#sideAt(this.moves.length) as Side : null }
  #used(c: Side) { const s = Math.max(0, this.#now - this.#from) / 1000; return c === this.color ? s : Math.min(s, this.#cap) }
  #has(c: Side) { return Math.max(0, this.#left[c] - (this.running === c ? this.#used(c) : 0)) }
  /** what the clock of a side shows: now, or after the move that is looked back at */
  clock = (c: Side): number | null => {
    if (!this.tc) return null
    if (this.back == null) return this.#has(c)
    for (let i = this.back - 1; i >= 0; i--) if (this.#sideAt(i) === c) return this.#after[i]
    return this.tc.base
  }
  /** seconds a move took */
  spent = (i: number): number | null => (!this.tc || this.#after[i] == null ? null : Math.max(0, (i > 1 ? this.#after[i - 2] : this.tc.base) + this.tc.inc - this.#after[i]))
  get low() { return this.tc ? Math.min(30, Math.max(10, this.tc.base / 10)) : 0 }
  /** the move has been made: its time is taken off, and the other clock starts */
  #press() {
    if (!this.tc) return
    const c = this.#sideAt(this.moves.length) as Side        // moves is still the list before this move
    this.#now = Date.now()
    this.#left = { ...this.#left, [c]: this.#has(c) + this.tc.inc }
    this.#after = [...this.#after, Math.round(this.#left[c] * 10) / 10]
    this.#from = this.#now; this.#cap = Infinity
  }
  #run() {
    clearInterval(this.#timer)
    if (this.tc && this.bot && !this.end) this.#timer = setInterval(() => this.#tick(), 100)
  }
  #tick() {
    this.#now = Date.now()
    const c = this.running
    if (!c) return
    const s = this.#has(c)
    if (c === this.color && s < this.low && !this.#warned) { this.#warned = true; play('low') }
    if (s > 0) return
    // out of time: lost, unless the other side has too little left to mate with (play.py decides it the same way)
    this.#turn++; this.thinking = false
    this.#left = { ...this.#left, [c]: 0 }; this.#from = this.#now
    const rest = this.#c.board().flat().filter(p => p && p.color !== c && p.type !== 'k').map(p => p!.type)
    const can = rest.length > 1 || (rest.length === 1 && !'nb'.includes(rest[0]))
    this.#finish(can ? { result: c === this.color ? 'loss' : 'win', how: 'on time', resigned: false, flag: c } : { result: 'draw', how: 'because time ran out with too little left to mate', resigned: false, flag: c })
  }
  /** how long the bot thinks, in seconds: a share of what it has left, less in the opening. A person would take longer; nobody
   *  wants to wait that long for a bot */
  #think() {
    const has = this.#left[flip(this.color)], n = this.moves.length
    const s = (has / 110 + this.tc!.inc * 0.45) * (n < 12 ? 0.4 : 1) * (0.35 + 1.5 * Math.random() ** 1.7) * (REAL[this.bot!.id]?.pace ?? 1)
    return Math.min(9, Math.max(has < 10 ? 0.25 : 0.4, s))
  }

  get at() { return this.back ?? this.moves.length }
  get mine() { return !!this.bot && !this.end && this.#sideAt(this.moves.length) === this.color }
  #sideAt(n: number) { return n % 2 ? 'b' : 'w' }
  /** how good a move was (0 is the first); null while Stockfish has not looked yet, or when ratings are off */
  rated(i: number): Rating | null {
    const m = this.moves[i], fen = this.fens[i], a = this.looks[fen], b = this.looks[this.fens[i + 1]]
    if (!prefs.v.ratePlay || !m || !a || !b) return null
    const key = fen + m.san, was = this.moves[i - 1], l = was && this.looks[this.fens[i - 1]]
    let r = this.#known.get(key)
    if (!r) this.#known.set(key, (r = judge(fen, m.san, a, b, was?.san.includes('x') ? was.to : null, l ? 100 - l.wp : null).rated))
    return r
  }
  /** looks at the positions one after another, the newest first */
  async watch() {
    if (this.#looking) return
    this.#looking = true
    try {
      for (let fen; (prefs.v.ratePlay || prefs.v.playBar || prefs.v.playBest) && this.bot && (fen = this.fens.findLast(f => !this.looks[f])); ) {
        const r = await api.post<Look>('/api/look', { fen, deep: true })
        this.looks = { ...this.looks, [fen]: r }
        this.keep()
      }
    } catch { /* the game goes on without ratings; the next move tries again */ }
    this.#looking = false
  }
  /** the bot holds its reply until the player's move has its sign, and long enough for it to be seen */
  async #shown(me: number) {
    const i = this.moves.length - 1, since = performance.now()
    if (!prefs.v.ratePlay || i < 0) return
    while (me === this.#turn && !this.rated(i) && performance.now() - since < 2500) { if (!this.#looking) return; await new Promise(f => setTimeout(f, 60)) }
    const r = this.rated(i)
    if (r) await new Promise(f => setTimeout(f, r === 'brilliant' ? pace(1700) : r === 'great' ? pace(1250) : 750))
  }
  get canTakeBack() { return !!this.bot && !this.end && this.moves.length > (this.color === 'w' ? 0 : 1) }

  start(bot: Bot, color: 'w' | 'b', tc: Tc | null = null) {
    this.#turn++
    this.tc = tc; this.#left = { w: tc?.base ?? 0, b: tc?.base ?? 0 }; this.#after = []; this.#from = this.#now = Date.now(); this.#warned = false; this.#cap = Infinity
    this.opening = ''
    this.#c = new Chess()
    this.bot = bot; this.color = color; this.end = null; this.saved = null; this.err = ''; this.thinking = false
    this.#said = []; this.#told = []; this.#wp = 50; clearTimeout(this.#idle)
    this.#read()
    const before = history.games.filter(x => x.bot === bot.id).sort((a, b) => (b.end_time ?? 0) - (a.end_time ?? 0)).slice(0, 3).map(x => x.result), row = before.length === 3 && before.every(r => r === before[0])
    // now and then it just says hello, whatever happened last time
    this.#say(!before.length || before[0] === 'draw' || Math.random() < 0.25 ? 'start' : before[0] === 'win' ? (row ? 'rowWon' : 'lastLost') : row ? 'rowLost' : 'lastWon')
    this.#run()
    this.reply()
  }
  leave() { clearInterval(this.#timer); clearTimeout(this.#idle); this.tc = null; this.#turn++; this.bot = null; this.end = null; this.thinking = false; this.#c = new Chess(); this.#read() }
  #read() {
    const h = this.#c.history({ verbose: true })
    this.moves = h.map(m => ({ uci: m.from + m.to + (m.promotion ?? ''), san: m.san, from: m.from, to: m.to }))
    this.fens = [START, ...h.map(m => m.after)]
    this.back = null
    this.watch()
    this.keep()
  }
  /** what is needed to go on with it in a new window; the clocks stand still while the app is closed */
  keep() {
    try {
      if (this.bot && !this.end) {
        this.#now = Date.now()
        localStorage.setItem(LS, JSON.stringify({ bot: this.bot, color: this.color, moves: this.moves.map(m => m.san), tc: this.tc, left: { w: this.#has('w'), b: this.#has('b') }, after: this.#after, looks: this.looks, opening: this.opening, said: this.#said, told: this.#told, wp: this.#wp }))
      } else localStorage.removeItem(LS)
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
      this.looks = s.looks ?? {}; this.opening = s.opening ?? ''
      this.#said = s.said ?? []; this.#told = s.told ?? []; this.#wp = s.wp ?? null
      this.#c = c; this.color = s.color; this.tc = s.tc ?? null
      if (this.tc) { this.#left = s.left; this.#after = s.after; this.#from = this.#now = Date.now(); this.#warned = s.left[s.color] < this.low }
      this.bot = bots().find(b => b.id === s.bot.id) ?? s.bot
      this.#read()
      this.#run()
      if (!this.#over()) this.reply()
    } catch { localStorage.removeItem(LS) }
  }
  play(san: string) {
    if (!this.mine) return false
    if (this.tc) { this.#tick(); if (this.end) return false }
    try { this.#c.move(san) } catch { return false }
    this.err = ''
    this.#press()
    this.#read()
    if (!this.#over()) this.reply()
    return true
  }
  async reply() {
    if (!this.bot || this.end || this.mine) return
    const me = ++this.#turn, since = performance.now()
    this.thinking = true; this.err = ''
    const think = this.tc ? this.#think() : 0
    if (this.tc) this.#cap = think
    // with little time on the clocks nobody waits for a sign
    const hurry = !!this.tc && this.tc.base + 40 * this.tc.inc < 480
    try {
      const [r] = await Promise.all([api.post<{ san: string; opening?: string | null; wp?: number | null }>('/api/play/move', { moves: this.moves.map(m => m.uci), elo: this.bot.elo, bot: this.bot.id, ...(this.tc ? { think } : {}) }), hurry ? null : this.#shown(me)])
      // a reply that comes at once feels like a machine, and there is no time to see your own move land
      // what it says at the start is to be read before it opens the game; no clock runs yet
      const least = !this.moves.length && prefs.v.talk ? 2600 : this.tc ? think * 1000 : (this.moves.length < 8 ? 450 : 650) + Math.random() * 900
      await new Promise(f => setTimeout(f, Math.max(0, least - (performance.now() - since))))
      if (me !== this.#turn) return
      this.#tick()
      if (me !== this.#turn) return
      this.#c.move(r.san)
      if (r.opening) this.opening = r.opening
      this.#press()
      this.thinking = false
      this.#read()
      if (!this.#over()) this.#remark(r.wp ?? null)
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
  /** the best move here, for the arrow that stands there all the time; null until Stockfish has looked */
  get best() { return prefs.v.playBest && this.mine && this.back == null ? this.looks[this.fens.at(-1)!]?.lines[0]?.uci ?? null : null }

  /** the bot was edited: it plays on at its new strength from its next move. A finished game keeps the one it was played at */
  changed(b: Bot) { if (this.bot?.id === b.id && !this.end) { this.bot = b; this.keep() } }

  /** help with the move to make: first the piece, asked again also where it goes. It is gone with the position */
  #hint = $state.raw<{ fen: string; uci: string; all: boolean } | null>(null)
  hinting = $state(false)
  get hint() { return this.mine && this.back == null && this.#hint?.fen === this.fens.at(-1) ? this.#hint : null }
  async help() {
    if (!this.mine || this.back != null || this.hinting || this.hint?.all) return
    if (this.hint) { this.#hint = { ...this.hint, all: true }; play('hint'); return }
    const fen = this.fens.at(-1)!
    this.hinting = true; this.err = ''
    try {
      const l = this.looks[fen] ?? await api.post<Look>('/api/look', { fen })
      if (this.mine && fen === this.fens.at(-1) && l.lines[0]) { this.#hint = { fen, uci: l.lines[0].uci, all: false }; play('hint'); if (!this.#told.includes('hint')) this.#say('hint') }
    } catch (e: any) { this.err = `No hint: ${e.message}` } finally { this.hinting = false }
  }
  takeBack() {
    if (!this.canTakeBack) return
    this.#turn++; this.thinking = false
    this.#c.undo()
    if (this.#sideAt(this.#c.history().length) !== this.color) this.#c.undo()
    // the time that has gone by is not given back
    if (this.tc) { this.#now = Date.now(); this.#left = { w: this.#has('w'), b: this.#has('b') }; this.#from = this.#now; this.#cap = Infinity; this.#after = this.#after.slice(0, this.#c.history().length) }
    this.err = ''
    this.#said = this.#said.filter(s => s.ply <= this.#c.history().length); this.#wp = null
    this.#read()
    if (this.#told.filter(t => t === 'takeback').length < 2) this.#say('takeback')
  }
  /** ends it without a result; it is not kept anywhere */
  abort() { if (this.bot && !this.end) this.leave() }
  resign() {
    if (!this.bot || this.end) return
    this.#turn++; this.thinking = false
    if (this.moves.length < 2) { this.leave(); return }
    this.#finish({ result: 'loss', how: 'by resignation', resigned: true })
  }
  #finish(end: End) { this.#left = { w: this.#has('w'), b: this.#has('b') }; clearInterval(this.#timer); clearTimeout(this.#idle); this.end = end; this.#read(); this.#say(end.result === 'draw' ? 'draw' : end.result === 'loss' ? (end.resigned ? 'resigned' : end.flag ? 'flagged' : 'mated') : end.flag ? 'outOfTime' : 'beaten'); this.save(); if (end.result === 'win') celebrate() }
  async save() {
    if (!this.end || !this.bot || this.saved) return
    const me = this.#turn
    this.err = ''
    try {
      const r = await api.post<{ id: string }>('/api/play/finish', { moves: this.moves.map(m => m.uci), color: this.color, bot: this.bot.id, resigned: this.end.resigned, ...(this.tc ? { tc: tcText(this.tc), clocks: this.#after, flag: this.end.flag ?? null } : {}) })
      if (me === this.#turn) this.saved = r.id
      loadHistory()
    } catch (e: any) { if (me === this.#turn) this.err = `The game was not saved: ${e.message}` }
  }
  look(d: number) { const n = Math.max(0, Math.min(this.moves.length, this.at + d)); this.back = n === this.moves.length ? null : n }
}
export const game = new BotGame()
if (typeof window !== 'undefined') window.addEventListener('pagehide', () => { if (game.bot && game.tc) game.keep() })
