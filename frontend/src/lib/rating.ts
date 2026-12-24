import { Chess, type Move, type Square } from 'chess.js'
import { inBook } from './book'

/** How good a move was, as a sign on the board. The six classes come from what the move cost (backend/app/chesscore.py);
 *  here the good ones are told apart further: a sacrifice that works, the only good move, a move of a known opening. */
export type Rating = 'brilliant' | 'great' | 'best' | 'excellent' | 'good' | 'book' | 'forced' | 'imprecise' | 'inaccuracy' | 'mistake' | 'miss' | 'blunder'
/** a move the engine would play, with the win% it leaves the side to move */
type Option = { san: string; wp: number }

const VALUE: Record<string, number> = { p: 1, n: 3, b: 3, r: 5, q: 9, k: 0 }
/** given up for less than this it is a trade, not a sacrifice; a rook for a knight is one */
const OFFER = 2
/** a sacrifice has to leave a sound position, and it is nothing special where another move was winning anyway */
const SOUND = 45, WON = 97
/** win% between the only good move and the next one, and what it has to leave to be worth a mark */
const ONLY = 15, ALIVE = 40
/** as good as the best move; a gift (win% lost by the other side the move before) that is worth taking; and how much less than before
 *  the gift still counts as only having missed it */
const NEAR = 1.5, GIFT = 20, SLIP = 10

const worth = (m: Move) => (m.captured ? VALUE[m.captured] : 0) + (m.promotion ? VALUE[m.promotion] - 1 : 0)
/** the legal ways to take on a square, or anywhere; asking who attacks it first is much cheaper than writing out every move */
const on = (c: Chess, sq: Square): Move[] =>
  c.attackers(sq, c.turn()).flatMap(a => c.moves({ square: a, verbose: true }).filter(m => m.to === sq && m.captured))
const theirs = (c: Chess) => c.board().flat().filter(p => p && p.color !== c.turn() && p.type !== 'k').map(p => p!.square)

/** what the side to move wins by taking on a square, when both sides go on taking there as long as it pays */
function exchange(c: Chess, sq: Square): number {
  const m = on(c, sq).sort((a, b) => VALUE[a.piece] - VALUE[b.piece])[0]
  if (!m) return 0
  c.move(m.san)
  const v = worth(m) - exchange(c, sq)
  c.undo()
  return Math.max(0, v)
}
function bestCapture(c: Chess): number {
  return Math.max(0, ...theirs(c).map(sq => exchange(c, sq)))
}
/** the same position with the other side to move; null when that is not possible */
function passed(fen: string): Chess | null {
  const f = fen.split(' ')
  f[1] = f[1] === 'w' ? 'b' : 'w'; f[3] = '-'
  try { const c = new Chess(f.join(' ')); return c } catch { return null }
}

/** The move leaves a piece to be taken for clearly less than it is worth, and it did not have to. */
export function sacrifices(fen: string, san: string): boolean {
  const c = new Chess(fen), mv = c.move(san), got = worth(mv)
  if (c.isGameOver()) return false
  for (const m of theirs(c).flatMap(sq => on(c, sq))) {
    const cost = VALUE[m.captured!] - got
    if (m.captured === 'p' || cost < OFFER) continue
    c.move(m.san)
    const net = cost - bestCapture(c)
    c.undo()
    if (net >= OFFER && chosen(fen, m.to === mv.to ? mv.from : m.to)) return true
  }
  return false
}
/** the piece was safe before the move, or could have gone somewhere safe */
function chosen(fen: string, sq: Square): boolean {
  const c = new Chess(fen)
  if (!c.inCheck()) { const p = passed(fen); if (!p || exchange(p, sq) < OFFER) return true }
  return c.moves({ verbose: true, square: sq }).some(m => {
    c.move(m.san)
    const lost = exchange(c, m.to) - worth(m)
    c.undo()
    return lost < OFFER
  })
}

/** `before` is the square of the move before it, when that one took something; `gift` the win% this side had before the other one's
 *  last move, when that was a bad one */
export function rate(x: { fen: string; san: string; cls: string; loss: number; options: Option[]; before?: string | null; gift?: number | null }): Rating {
  const cls = x.cls as Rating
  if (cls !== 'best' && cls !== 'good') {
    if (cls === 'imprecise') { const c = new Chess(x.fen); c.move(x.san); if (inBook(c.fen())) return 'book' }
    const had = x.options[0]?.wp ?? 0
    return x.gift != null && x.loss >= SLIP && had - x.gift >= GIFT && had - x.loss >= x.gift - SLIP ? 'miss' : cls
  }
  const c = new Chess(x.fen), mv = c.move(x.san)
  if (inBook(c.fen())) return 'book'
  if (x.options.length === 1) return 'forced'
  if (mv.san.endsWith('#')) return 'best'
  const best = x.options[0]?.wp ?? 50, after = best - x.loss, other = x.options.find(o => o.san !== mv.san)?.wp
  const plain = cls === 'good' && x.loss <= NEAR ? 'excellent' : cls
  if (other === undefined) return plain
  if (x.loss <= 2 && after >= SOUND && other < WON && sacrifices(x.fen, mv.san)) return 'brilliant'
  // taking back, or taking what was there for the taking, is no find
  if (cls === 'best' && best - other >= ONLY && after >= ALIVE && !(mv.captured && (mv.to === x.before || exchange(new Chess(x.fen), mv.to) >= OFFER))) return 'great'
  return plain
}

type Seen = { wp: number; lines: { wp: number; san: string[] }[] }
/** a move between two positions the engine has looked at; win% is that of the side that made it */
export function judge(fen: string, san: string, a: Seen, b: Seen, before?: string | null, gift?: number | null): { before: number; after: number; loss: number; cls: string; rated: Rating } {
  const k = a.lines.findIndex(l => l.san[0] === san), loss = k === 0 ? 0 : Math.max(0, a.wp - (100 - b.wp))
  const cls = k === 0 ? 'best' : loss <= 3 || (k > 0 && loss <= 5) ? 'good' : loss < 10 ? 'imprecise' : loss < 20 ? 'inaccuracy' : loss < 30 ? 'mistake' : 'blunder'
  return { before: a.wp, after: a.wp - loss, loss, cls, rated: rate({ fen, san, cls, loss, options: a.lines.map(l => ({ san: l.san[0], wp: l.wp })), before, gift }) }
}

/** every move of an analysed game, as it came from the server */
export const rateAll = (moves: any[]): Rating[] => moves.map((m, i) => rate({ fen: m.fen, san: m.san, cls: m.cls, loss: m.loss, options: m.top,
  before: moves[i - 1]?.capture ? moves[i - 1].uci.slice(2, 4) : null, gift: i ? 100 - moves[i - 1].wp_before : null }))
