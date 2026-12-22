import { inaccuracies, blunders, mistakes, myElo, openingParts, oppElo, opp, shortDate, type Game } from '../history.svelte'

/** Things reached, read from the games and the practice. Each has steps; the piece on its square says how far it has come:
 *  a pawn for the first step, a king for the last. */
export type Award = { id: string; name: string; about: string; value: number; steps: number[]; step: number; game?: Game; note?: string; unit?: string }

const day = (t: number) => { const d = new Date(t * 1000); return new Date(d.getFullYear(), d.getMonth(), d.getDate()).getTime() }
export const dayKey = (ms: number) => { const d = new Date(ms); return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}` }

/** how much was done on each day: games and practised positions */
export function days(games: Game[], practice: Record<string, number>): Map<string, { games: number; practice: number }> {
  const m = new Map<string, { games: number; practice: number }>()
  const at = (k: string) => { let v = m.get(k); if (!v) m.set(k, (v = { games: 0, practice: 0 })); return v }
  for (const g of games) at(dayKey(g.end_time * 1000)).games++
  for (const [k, n] of Object.entries(practice)) at(k).practice += n
  return m
}
const back = (ms: number, n = 1) => { const d = new Date(ms); return new Date(d.getFullYear(), d.getMonth(), d.getDate() - n).getTime() }
/** days in a row: up to today (yesterday still counts, today is not over), and the longest there was */
export function streaks(has: Map<string, unknown>): { now: number; best: number } {
  const run = (from: number) => { let n = 0; for (let t = from; has.has(dayKey(t)); t = back(t)) n++; return n }
  const today = day(Date.now() / 1000), now = run(today) || run(back(today))
  let best = now
  for (const k of has.keys()) { const [y, m, d] = k.split('-').map(Number), t = new Date(y, m - 1, d).getTime(); if (!has.has(dayKey(new Date(y, m - 1, d + 1).getTime()))) best = Math.max(best, run(t)) }
  return { now, best }
}

export function awards(all: Game[], x: { brilliant: number; streak: number; learned: number; squares: number; countries: number }): Award[] {
  const games = all.filter(g => !g.bot), won = games.filter(g => g.result === 'win'), old = [...games].sort((a, b) => a.end_time - b.end_time)
  const top = (gs: Game[], f: (g: Game) => number) => gs.reduce<Game | undefined>((a, g) => (f(g) > (a ? f(a) : 0) ? g : a), undefined)
  let run = 0, row = 0, end: Game | undefined
  for (const g of old) { run = g.result === 'win' ? run + 1 : 0; if (run > row) { row = run; end = g } }
  const long = (g: Game) => (g.ply_count ?? 0) >= 30
  const sharp = top(games.filter(g => g.stats && long(g)), g => g.stats!.me.accuracy ?? 0)
  const giant = top(won.filter(g => g.rated && myElo(g) && oppElo(g)), g => oppElo(g)! - myElo(g)!)
  const clean = won.filter(g => g.stats && long(g) && !blunders(g) && !mistakes(g) && !inaccuracies(g))
  const back = won.filter(g => g.stats && g.stats.min_wp <= 10)
  const mates = won.filter(g => g.termination === 'checkmated'), quick = mates.filter(g => (g.ply_count ?? 99) <= 40)
  const rated = top(games.filter(g => g.rated), g => myElo(g) ?? 0)
  const v = (id: string, name: string, about: string, value: number, steps: number[], game?: Game, note = '', unit = ''): Award =>
    ({ id, name, about, value, steps, step: steps.filter(s => value >= s).length, game, note, unit })
  const vs = (g?: Game) => (g ? `Against ${opp(g)}, ${shortDate(g.end_time)}` : '')
  return [
    v('rating', 'Climber', 'Your highest rating in any speed', rated ? myElo(rated)! : 0, [400, 600, 800, 1000, 1300, 1600], rated, rated ? `${rated.time_class![0].toUpperCase()}${rated.time_class!.slice(1)}, ${shortDate(rated.end_time)}` : ''),
    v('wins', 'Winner', 'Games won', won.length, [10, 50, 100, 250, 500, 1000]),
    v('brilliant', 'Brilliant', 'Sacrifices that worked', x.brilliant, [1, 5, 15, 40, 100, 250]),
    v('row', 'On a roll', 'Wins in a row', row, [3, 5, 7, 10, 15, 20], end, end ? `Until ${shortDate(end.end_time)}` : ''),
    v('streak', 'Good habit', 'Days in a row with a game or practice', x.streak, [3, 7, 30, 60, 100, 365]),
    v('giant', 'Giant killer', 'Points a beaten opponent was above you', giant ? oppElo(giant)! - myElo(giant)! : 0, [25, 50, 100, 200, 300, 400], giant, vs(giant)),
    v('sharp', 'Sharp', 'Your most accurate game, 15 moves or longer', Math.floor(sharp?.stats?.me.accuracy ?? 0), [70, 80, 85, 90, 95, 98], sharp, vs(sharp), '%'),
    v('clean', 'Spotless', 'Wins of 15 moves or more without a slip', clean.length, [1, 3, 10, 25, 50, 100], clean[0], clean[0] ? `Last: ${opp(clean[0])}, ${shortDate(clean[0].end_time)}` : ''),
    v('back', 'Never resign', 'Wins from 10% or less', back.length, [1, 5, 20, 50, 100, 200], back[0], back[0] ? `Last: ${opp(back[0])}, ${shortDate(back[0].end_time)}` : ''),
    v('mates', 'Finisher', 'Wins by checkmate', mates.length, [5, 25, 75, 150, 300, 600]),
    v('quick', 'Quick hands', 'Checkmates within 20 moves', quick.length, [1, 5, 15, 40, 80, 150], quick[0], quick[0] ? `Last: ${opp(quick[0])}, ${shortDate(quick[0].end_time)}` : ''),
    v('world', 'Traveller', 'Countries you have beaten', x.countries, [5, 15, 30, 60, 100, 150]),
    v('book', 'Well read', 'Different openings played', new Set(games.map(g => openingParts(g.opening).family)).size, [5, 15, 30, 50, 80, 120]),
    v('learned', 'Student', 'Training positions learned', x.learned, [5, 25, 75, 200, 500, 1000]),
    v('squares', 'Knows the board', 'Right answers on the Squares page', x.squares, [50, 200, 500, 1500, 4000, 10000]),
  ]
}
export const PIECES = ['P', 'N', 'B', 'R', 'Q', 'K']
