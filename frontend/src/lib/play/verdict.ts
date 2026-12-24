import type { Rating } from '../rating'

/** What the coach says after a game, and which three kinds of moves are worth a place on the card. Everything comes from the analysis. */
type Side = 'w' | 'b'
export type Result = 'win' | 'loss' | 'draw' | 'none'
const GOOD: Rating[] = ['brilliant', 'great', 'best', 'excellent', 'book', 'good'], BAD: Rating[] = ['blunder', 'mistake', 'miss', 'inaccuracy']
export const NAMES: Partial<Record<Rating, [string, string]>> = { brilliant: ['Brilliant', 'Brilliant'], great: ['Great', 'Great'], best: ['Best', 'Best'], excellent: ['Excellent', 'Excellent'], book: ['Book', 'Book'], good: ['Good', 'Good'],
  blunder: ['Blunder', 'Blunders'], mistake: ['Mistake', 'Mistakes'], miss: ['Miss', 'Misses'], inaccuracy: ['Inaccuracy', 'Inaccuracies'] }

/** The rarest good ones first and the worst slip last. Without a slip all three are good ones. */
export function highlights(moves: any[], rated: Rating[], mine: Side): { kind: Rating; n: number }[] {
  const n = (k: Rating) => moves.filter((m, i) => m.color === mine && (rated[i] === k || (k === 'inaccuracy' && rated[i] === 'imprecise'))).length
  const has = (l: Rating[]) => l.map(kind => ({ kind, n: n(kind) })).filter(x => x.n)
  const good = has(GOOD), bad = has(BAD), two = good.slice(0, bad.length ? 2 : 3)
  return [...two, ...bad.slice(0, 3 - two.length)]
}

/** the same words for the same game, but not for every game */
const pick = <T>(l: T[], seed: number) => l[seed % l.length]
/** at once, before anything is known about the moves */
export function first(result: Result, how: string, n: number): string {
  if (result === 'none') return 'This one does not count. On to the next.'
  if (n < 6) return 'That was over before it began.'
  if (result === 'win') return pick(/mate/.test(how) ? ['Mate on the board, that is how it is done.', 'You finished it yourself. Lovely.'] : ['That point is yours. Well played.', 'A win! Let me see how you did it.'], n)
  if (result === 'loss') return pick(['That one got away. Let me see where.', 'Not this time. I am looking for the moment it turned.'], n)
  return 'Half a point each. Let me see who was closer.'
}
export function verdict(moves: any[], rated: Rating[], mine: Side, result: Result, how: string, them: string, acc: number | null, say: (san: string) => string): string {
  const own = (i: number) => moves[i].color === mine, at = (i: number) => `${say(moves[i].san)} on move ${Math.floor(i / 2) + 1}`
  // my chances after every move
  const wp = moves.map((m, i) => { const v = m.wp_before - m.loss; return own(i) ? v : 100 - v })
  const worst = (mineToo: boolean, from = 0) => moves.reduce((b, m, i) => (i >= from && own(i) === mineToo && (b < 0 || m.loss > moves[b].loss) ? i : b), -1)
  const low = Math.min(50, ...wp), high = Math.max(50, ...wp), star = moves.findIndex((_, i) => own(i) && rated[i] === 'brilliant')
  const slip = worst(true), gift = worst(false), a = acc == null ? '' : ` ${Math.round(acc)}% accuracy.`
  const also = star >= 0 ? ` And ${at(star)} was brilliant.` : ''
  if (moves.length < 6) return result === 'win' ? 'A short one, but it counts.' : 'Too short to say much about it.'
  if (result === 'win') {
    if (low <= 20 && gift >= 0) return `You were nearly lost and still won. ${them} let you back in with ${at(gift)}.${also}`
    if (slip < 0 || moves[slip].loss < 10) return `A clean game, not one real mistake.${a}${also}`
    if (gift >= 0 && moves[gift].loss >= 15) return `Good win. ${them}'s ${at(gift)} opened the door and you walked through.${also}`
    return `Good win, step by step.${a}${also}`
  }
  if (result === 'loss') {
    // lost off the board: the position itself was not
    if (wp[wp.length - 1] >= 35) return /time/.test(how) ? `The clock beat you, not the board: your position was still fine.${also}` : /resign/.test(how) ? `You gave up a game that was still open. Next time make them prove it.${also}` : `Your position was still fine when it ended.${also}`
    if (high >= 80) { const i = worst(true, wp.indexOf(high)); if (i >= 0 && moves[i].loss >= 10) return `You were winning here. It slipped away with ${at(i)}, that is the one to look at.${also}` }
    if (slip >= 0 && moves[slip].loss >= 15) return `It turned with ${at(slip)}. Without that you were still in the game.${also}`
    return `No single big mistake, ${them} was a little better each time.${a}${also}`
  }
  if (high >= 85) return `You were winning at one point. A look at the review will show you how to finish it.${also}`
  if (low <= 15) return `You were lost and saved half a point. That takes nerve.${also}`
  return `An even game from start to end.${a}${also}`
}
