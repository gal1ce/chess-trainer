import { api } from './api'
import { settings } from './stores.svelte'

/** Every game summary, loaded once and refreshed when a game arrives or finishes analysis.
 *  Practice, Games, Openings and Progress all read from here, so moving between them never waits
 *  and every figure on those pages comes from the same rows. */

export type Classes = Partial<Record<'best' | 'good' | 'imprecise' | 'inaccuracy' | 'mistake' | 'blunder', number>>
export type Side = { accuracy: number | null; classes: Classes }
export type Game = {
  id: string; bot?: string | null; source: string; account: string; url: string | null
  white: string; black: string; white_elo: number | null; black_elo: number | null
  my_color: 'w' | 'b'; result: 'win' | 'loss' | 'draw'; termination: string | null
  time_control: string | null; time_class: string | null; rated: number | boolean
  end_time: number; eco: string | null; opening: string | null; ply_count: number | null
  status: string
  stats: null | {
    me: Side; opp: Side; max_wp: number; min_wp: number; thrown: boolean; stalemate: boolean
    biggest: { ply: number; san: string; loss: number } | null; missed_chances: number
  }
}

// raw: hundreds of games are read thousands of times when a page opens, and following every field of each made that slow
class History {
  games = $state.raw<Game[]>([])
  loaded = $state(false)
  error = $state('')
}
export const history = new History()

/** My win chance move by move for every analysed game, and the position its opening led to. Drawn in lists; loaded
 *  after the games, and simply absent while the server has not worked them out. */
export type GameShape = { w: number[]; fen: string | null; line?: string[] }
class Shapes { v = $state.raw<Record<string, GameShape>>({}) }
export const shapes = new Shapes()

let inflight: Promise<void> | null = null
export function loadHistory(): Promise<void> {
  if (inflight) return inflight
  inflight = (async () => {
    try {
      const r = await api.get<{ total: number; games: Game[] }>('/api/games?limit=100000')
      history.games = r.games
      history.error = ''
      api.get<Record<string, GameShape>>('/api/games/shapes').then(v => (shapes.v = v)).catch(() => {})
    } catch (e: any) {
      history.error = e.message ?? String(e)
    } finally {
      history.loaded = true
      inflight = null
    }
  })()
  return inflight
}

// ---------------------------------------------------------------------------------------------- per-game helpers
export const opp = (g: Game) => (g.my_color === 'w' ? g.black : g.white)
export const me = (g: Game) => (g.my_color === 'w' ? g.white : g.black)
export const myElo = (g: Game) => (g.my_color === 'w' ? g.white_elo : g.black_elo)
export const oppElo = (g: Game) => (g.my_color === 'w' ? g.black_elo : g.white_elo)
export const blunders = (g: Game) => g.stats?.me.classes.blunder ?? 0
export const mistakes = (g: Game) => g.stats?.me.classes.mistake ?? 0
export const inaccuracies = (g: Game) => g.stats?.me.classes.inaccuracy ?? 0
export const score = (g: Game) => (g.result === 'win' ? 1 : g.result === 'draw' ? 0.5 : 0)

const FAMILY_END = /^(.*?\b(?:Opening|Defense|Defence|Game|Gambit|Attack|System|Countergambit))\b/
/** "Queens Pawn Opening Accelerated London System 2...Nc6" → family "Queens Pawn Opening",
 *  variation "Accelerated London System". Names come from chess.com's ECO URLs. */
// chess.com's URLs drop apostrophes and hyphens; the common names get them back
const NAME_FIX: [RegExp, string][] = [
  [/\bKings\b/g, "King's"], [/\bQueens\b/g, "Queen's"], [/\bAlekhines\b/g, "Alekhine's"], [/\bOwens\b/g, "Owen's"],
  [/\bBirds\b/g, "Bird's"], [/\bPhilidors\b/g, "Philidor's"], [/\bPetrovs\b/g, "Petrov's"], [/\bLarsens\b/g, "Larsen's"],
  [/\bVan t\b/g, "Van 't"], [/\bCaro Kann\b/g, 'Caro-Kann'], [/\bRuy Lopez\b/g, 'Ruy López'],
]
const fixName = (s: string) => NAME_FIX.reduce((a, [re, to]) => a.replace(re, to), s)

export function openingParts(name: string | null): { family: string; variation: string } {
  if (!name || name === 'Undefined') return { family: 'Unnamed opening', variation: '' }
  const clean = name.replace(/\s+\d+\.(\.\.)?\S.*$/, '').trim()
  const m = clean.match(FAMILY_END)
  const family = fixName(m ? m[1] : clean.split(' ').slice(0, 2).join(' '))
  const variation = fixName(m ? clean.slice(m[1].length).trim() : '')
  return { family, variation }
}

export const TIME_CLASSES = ['bullet', 'blitz', 'rapid', 'daily'] as const

const TERM: Record<string, string> = {
  resigned: 'resignation', checkmated: 'checkmate', timeout: 'time', abandoned: 'abandoned', stalemate: 'stalemate',
  repetition: 'repetition', timevsinsufficient: 'time vs. insufficient material', insufficient: 'insufficient material',
  agreed: 'agreement', '50move': '50-move rule',
}
export const terminationText = (t: string | null) => (t ? TERM[t] ?? t : '')

// ---------------------------------------------------------------------------------------------- aggregates
export type Agg = {
  n: number; w: number; d: number; l: number; score: number | null
  acc: number | null; blunders: number | null; mistakes: number | null; thrown: number; analysed: number
}
export function aggregate(gs: Game[]): Agg {
  let w = 0, d = 0, l = 0, accSum = 0, accN = 0, bl = 0, mi = 0, thrown = 0, an = 0
  for (const g of gs) {
    if (g.result === 'win') w++; else if (g.result === 'draw') d++; else l++
    if (g.stats) {
      an++
      bl += blunders(g); mi += mistakes(g)
      if (g.stats.thrown) thrown++
      if (g.stats.me.accuracy != null) { accSum += g.stats.me.accuracy; accN++ }
    }
  }
  const n = gs.length
  return {
    n, w, d, l, score: n ? (w + d / 2) / n : null,
    acc: accN ? accSum / accN : null, blunders: an ? bl / an : null, mistakes: an ? mi / an : null, thrown, analysed: an,
  }
}

/** The account most games belong to: the default view on the analysis pages. */
/** The account the player calls their main one; while it has no games, the one with the most. */
export function mainAccount(gs: Game[]): string {
  const main = settings.v.main_account
  if (main && gs.some(g => g.account === main)) return main
  const c = new Map<string, number>()
  for (const g of gs) c.set(g.account, (c.get(g.account) ?? 0) + 1)
  return [...c.entries()].sort((a, b) => b[1] - a[1])[0]?.[0] ?? ''
}

/** Time classes present, most played first. */
export function timeClasses(gs: Game[]): string[] {
  const c = new Map<string, number>()
  for (const g of gs) if (g.time_class) c.set(g.time_class, (c.get(g.time_class) ?? 0) + 1)
  return [...c.entries()].sort((a, b) => b[1] - a[1]).map(e => e[0])
}

/** Trailing mean over the last k values (fewer at the start). */
export function rolling(vals: (number | null)[], k: number): (number | null)[] {
  const out: (number | null)[] = []
  const win: number[] = []
  for (const v of vals) {
    if (v != null) { win.push(v); if (win.length > k) win.shift() }
    out.push(win.length ? win.reduce((a, b) => a + b, 0) / win.length : null)
  }
  return out
}

export const DAY = 86400
export const fmtPct = (x: number | null, digits = 0) => (x == null ? '–' : (x * 100).toFixed(digits))
export const fmt1 = (x: number | null, digits = 1) => (x == null ? '–' : x.toFixed(digits))
export function shortDate(unix: number) {
  return new Date(unix * 1000).toLocaleDateString(undefined, { day: 'numeric', month: 'short' })
}

/** The time class played most recently: what "my rating" means right now. */
export const currentClass = (gs: Game[]) => gs.find(g => g.time_class)?.time_class ?? ''

/** "900+10" as people say it: 15+10; "60" is 1 min; "1/86400" is 1 day a move. */
export function timeControl(t: string | null): string {
  if (!t || t === '-') return ''
  const d = t.match(/^1\/(\d+)$/)
  if (d) return `${Math.round(+d[1] / DAY)} d a move`
  const [b, inc] = t.split('+').map(Number)
  if (b < 60) return `${b}${inc ? `+${inc}` : ''} sec`
  const min = b % 60 ? +(b / 60).toFixed(1) : b / 60
  return inc ? `${min}+${inc}` : `${min} min`
}
/** "by resignation", "on time" */
export const how = (t: string | null) => { const x = terminationText(t); return !x ? '' : t === 'timeout' ? 'on time' : `by ${x}` }
/** what a list of games can be narrowed to: a speed, or one time control of it. The most played control comes first */
export function speedOptions(gs: Game[]): { value: string; label: string; group?: string }[] {
  const by = new Map<string, Map<string, number>>()
  for (const g of gs) if (g.time_class) { const m = by.get(g.time_class) ?? new Map(); by.set(g.time_class, m); if (g.time_control) m.set(g.time_control, (m.get(g.time_control) ?? 0) + 1) }
  const cap = (s: string) => s[0].toUpperCase() + s.slice(1)
  return [{ value: '', label: 'Any time' }, ...TIME_CLASSES.filter(c => by.has(c)).flatMap(c => {
    const tcs = [...by.get(c)!].sort((a, b) => b[1] - a[1]).map(([t]) => ({ value: t, label: timeControl(t), group: cap(c) }))
    return [{ value: c as string, label: tcs.length > 1 ? `All ${c}` : cap(c), group: cap(c) }, ...(tcs.length > 1 ? tcs : [])]
  })]
}
export const ofSpeed = (g: Game, v: string) => !v || g.time_class === v || g.time_control === v
/** 9:05, 1:02:03; tenths when it is getting short */
export function clockText(s: number, tenths = true): string {
  if (tenths && s < 20) return `0:${s < 10 ? '0' : ''}${(Math.floor(s * 10) / 10).toFixed(1)}`
  const t = Math.floor(s), h = Math.floor(t / 3600), m = Math.floor(t / 60) % 60, z = (n: number) => String(n).padStart(2, '0')
  return h ? `${h}:${z(m)}:${z(t % 60)}` : `${m}:${z(t % 60)}`
}
export function dayName(unix: number): string {
  const d = new Date(unix * 1000), t = new Date()
  const days = Math.round((new Date(t.getFullYear(), t.getMonth(), t.getDate()).getTime() - new Date(d.getFullYear(), d.getMonth(), d.getDate()).getTime()) / 86400000)
  if (days === 0) return 'Today'
  if (days === 1) return 'Yesterday'
  return d.toLocaleDateString(undefined, days < 7 ? { weekday: 'long' } : { weekday: 'short', day: 'numeric', month: 'short', ...(d.getFullYear() === t.getFullYear() ? {} : { year: 'numeric' }) })
}
