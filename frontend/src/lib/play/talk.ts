import { Chess, type Color, type Move, type Square } from 'chess.js'
import { chatty, linesOf, type Say } from './voices'
import { ABOUT, OPENINGS } from './voices-more'

/** What a bot has to say about the move it just answered. It speaks when its own move has landed, never before: a remark must
 *  not warn the player while there is still something to find. */
const NAMES: Record<string, string> = { p: 'pawn', n: 'knight', b: 'bishop', r: 'rook', q: 'queen', k: 'king' }
const VALUE: Record<string, number> = { p: 1, n: 3, b: 3, r: 5, q: 9, k: 0 }
export type Said = { ply: number; text: string }
export type Scene = {
  id: string; c: Chess; color: 'w' | 'b'; opening: string
  /** the bot's win chance before its last two moves; null when it did not have to look */
  was: number | null; now: number | null
  /** the sign on the player's last move, when signs are shown */
  sign: string | null; signs: boolean
  /** the player's last four moves were all good ones, out of the book */
  streak?: boolean
  /** seconds left where there are clocks */
  left: { bot: number; me: number; low: number } | null
  /** what it has spoken of in this game, and when it last spoke */
  told: string[]; last: number
}
type Idea = { say: Say; piece?: string; /** how likely it is said, 1 is always */ p: number; once?: boolean; /** the text is set: about this very opening */ text?: string; tell?: string }

/** "Sicilian Defense Open 2...d6" is nothing anybody says */
export const shortName = (o: string) => (o.match(/^.*?\b(Defense|Game|Opening|Attack|Gambit|System)\b/)?.[0] ?? o).replace(/\b(King|Queen|Bishop|Bird|Petrov|Alekhine|Owen)s\b/g, "$1's").trim()

const flip = (c: Color): Color => (c === 'w' ? 'b' : 'w')
/** does the piece that has just moved attack two things worth having, from where it cannot be taken? */
function forks(c: Chess, m: Move): boolean {
  const own = m.color, foe = flip(own)
  if (c.isAttacked(m.to, foe)) return false
  const v = VALUE[c.get(m.to)?.type ?? 'p']
  return c.board().flat().filter(x => x && x.color === foe && x.type !== 'p' && c.attackers(x.square, own).includes(m.to)
    && (x.type === 'k' || VALUE[x.type] > v || !c.isAttacked(x.square, foe))).length > 1
}
/** pieces of a side that would open their own king if they left */
function pins(fen: string, side: Color): Square[] {
  const c = new Chess(fen), foe = flip(side), all = c.board().flat().filter(x => x && x.color === side), king = all.find(x => x!.type === 'k')!.square
  if (c.isAttacked(king, foe)) return []
  return all.filter(x => 'nbrq'.includes(x!.type)).filter(x => { c.remove(x!.square); const open = c.isAttacked(king, foe); c.put({ type: x!.type, color: side }, x!.square); return open }).map(x => x!.square)
}
/** the opening on the board, if this bot has something to say about it */
function about(s: Scene): Idea[] {
  const k = OPENINGS.find(([k, r]) => r.test(s.opening) && ABOUT[s.id]?.[k])?.[0]
  return k ? [{ say: 'opening', p: 0.8, once: true, text: ABOUT[s.id][k], tell: 'about-' + k }] : []
}

export function ideas(s: Scene): Idea[] {
  const h = s.c.history({ verbose: true }) as Move[], n = h.length, mine = h[n - 1], me = h[n - 2], before = h[n - 3], bot = flip(s.color)
  if (!mine || mine.color === s.color) return []
  const out: Idea[] = [], d = s.was != null && s.now != null ? s.now - s.was : 0
  const big = (m?: Move) => (m?.captured && VALUE[m.captured] >= 3 ? NAMES[m.captured] : '')
  if (mine.promotion) out.push({ say: 'promoted', p: 1 })
  if (me?.promotion) out.push({ say: 'theirQueen', p: 1 })
  if (d >= 12 && big(mine) && !big(me) && before) {
    if (mine.from === before.to && forks(new Chess(before.after), before)) out.push({ say: 'forkPaid', piece: big(mine), p: 1 })
    else if (pins(before.after, s.color).includes(mine.to)) out.push({ say: 'pinPaid', piece: big(mine), p: 1 })
  }
  // a piece counts as won when the chances say so too, not in the middle of an exchange
  if (d >= 12 && big(mine) && !big(me)) out.push({ say: 'got', piece: big(mine), p: 0.9 })
  if (d <= -12 && big(me)) out.push({ say: 'lost', piece: big(me), p: 0.9 })
  if (s.sign === 'brilliant') out.push({ say: 'brilliant', p: 1 })
  if (s.sign === 'great') out.push({ say: 'great', p: 1 })
  if (d <= -18 && !big(me)) out.push({ say: 'slip', p: 0.6 })
  if (me && d <= 0 && forks(new Chess(me.after), me)) out.push({ say: 'forked', p: 0.8 })
  if (s.told.includes('behind') && (s.now ?? 0) > 48) out.push({ say: 'comeback', p: 0.9, once: true })
  if (s.told.includes('ahead') && (s.now ?? 100) < 55) out.push({ say: 'escaped', p: 0.9, once: true })
  if (s.streak) out.push({ say: 'streak', p: 0.6, once: true })
  if (me && [me, mine].some(m => m.flags.includes('e'))) out.push({ say: 'enPassant', p: 0.9, once: true })
  // without the signs the player has chosen not to be told
  if (d >= 18 && s.signs) out.push({ say: 'blunder', p: 0.6 })
  if (s.left && s.left.me < s.left.low && s.left.bot > s.left.me) out.push({ say: 'yourClock', p: 0.7, once: true })
  else if (s.left && s.left.bot < s.left.low) out.push({ say: 'hurry', p: 0.7, once: true })
  if (n > 12 && (s.now ?? 50) > 88) out.push({ say: 'ahead', p: 0.6, once: true })
  if (n > 12 && (s.now ?? 50) < 14) out.push({ say: 'behind', p: 0.6, once: true })
  if (me?.piece === 'q' && n <= 9) out.push({ say: 'earlyQueen', p: 0.8, once: true })
  if (me?.piece === 'k' && n < 70 && !me.san.startsWith('O-') && (s.color === 'w' ? +me.to[1] : 9 - +me.to[1]) >= 4 && s.c.board().flat().some(x => x?.type === 'q' && x.color === bot)) out.push({ say: 'kingOut', p: 0.8, once: true })
  if (n > 8 && h.slice(0, -2).some(m => m.after.split(' ').slice(0, 4).join() === mine.after.split(' ').slice(0, 4).join())) out.push({ say: 'repeat', p: 0.7, once: true })
  const men = s.c.board().flat().filter(Boolean).map(x => x!.type)
  if (!men.includes('q')) {
    if ([mine, me].some(m => m?.captured === 'q')) out.push({ say: 'queens', p: 0.9, once: true })
    else if (men.filter(t => 'nbr'.includes(t)).length <= 5) out.push({ say: 'endgame', p: 0.7, once: true })
  }
  if (me && n <= 2) out.push({ say: me.san === 'e4' ? 'e4' : me.san === 'd4' ? 'd4' : 'other', p: s.color === 'w' ? 0.6 : 0, once: true })
  if (n >= 5 && n <= 20 && s.opening) out.push(...about(s))
  if (n >= 5 && n <= 16 && s.opening && !s.told.some(t => t.startsWith('about-'))) out.push({ say: 'opening', p: 0.5, once: true })
  if (me?.san.startsWith('O-')) out.push({ say: 'castled', p: 0.5, once: true })
  if (me && n > 6) { const was = pins(me.before, bot); if (pins(me.after, bot).some(q => !was.includes(q))) out.push({ say: 'pinned', p: 0.4, once: true }) }
  if (me && big(me) && big(mine) && mine.to === me.to && VALUE[me.captured!] === VALUE[mine.captured!] && mine.captured !== 'q') out.push({ say: 'trade', p: 0.45 })
  if (n >= 100) out.push({ say: 'longGame', p: 0.8, once: true })
  if (mine.san.endsWith('+')) out.push({ say: 'check', p: 0.35 })
  if (me?.san.endsWith('+')) out.push({ say: 'checked', p: 0.35 })
  if (n > 8 && Math.abs((s.now ?? s.was ?? 50) - 50) < 25) out.push({ say: 'quiet', p: chatty(s.id) * 0.5 })
  return out.filter(i => !(i.once && s.told.includes(i.tell ?? i.say)))
}
const LOUD = new Set<Say>(['promoted', 'theirQueen', 'got', 'lost', 'great', 'brilliant', 'forkPaid', 'pinPaid', 'forked'])

/** At most one remark. Someone who talks at every move is soon not listened to: small things wait until it has been quiet a while. */
export function react(s: Scene, rnd = Math.random): { say: string; text: string } | null {
  const since = s.c.history().length - s.last
  for (const i of ideas(s)) {
    if (since < (LOUD.has(i.say) || s.last === 0 && since < 3 ? 2 : i.once ? 4 : 6)) continue
    if (rnd() < i.p) return { say: i.tell ?? i.say, text: i.text ?? line(s.id, i.say, { piece: i.piece, opening: shortName(s.opening) }, rnd) }
  }
  return null
}

/** The lines heard lately are not repeated while there are others, also from one game to the next. */
const LS = 'ct-said'
let heard: string[] | undefined
export function line(id: string, say: Say, fill: { piece?: string; opening?: string } = {}, rnd = Math.random): string {
  if (!heard) try { heard = JSON.parse(localStorage.getItem(LS) ?? '[]') as string[] } catch { heard = [] }
  const all = linesOf(id, say), age = (t: string) => heard!.lastIndexOf(t)
  const fresh = all.filter(t => age(t) < 0), from = fresh.length ? fresh : [all.reduce((a, b) => (age(b) < age(a) ? b : a))]
  const t = from[Math.floor(rnd() * from.length)]
  heard = [...heard.filter(x => x !== t), t].slice(-600)
  try { localStorage.setItem(LS, JSON.stringify(heard)) } catch { /* private window */ }
  return t.replace('{piece}', fill.piece ?? 'piece').replace('{opening}', fill.opening ?? 'opening')
}
