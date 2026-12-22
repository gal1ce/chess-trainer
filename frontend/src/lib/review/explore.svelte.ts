import { Chess } from 'chess.js'
import { api } from '../api'
import { judge } from '../rating'

/** What if: moves the player tries out from any position of a game, for both sides. They form a tree, one root for each
 *  position of the game that was left; Stockfish looks at every position that is opened. */
export type Node = { id: number; san: string; from: string; to: string; fen: string; ply: number; up: Node | null; kids: Node[]; took?: boolean
  /** only on a root: the selection in the review to come back to */
  cur?: number }
export type Look = { wp: number; over: string | null; deep?: boolean; lines: { uci: string; cp: number; mate: number | null; wp: number; san: string[] }[] }
/** the game's move numbers: "16." or "16…" */
export const label = (n: Node) => { const [, turn, , , , no] = n.up!.fen.split(' '); return no + (turn === 'w' ? '.' : '…') }

let ids = 0
export class Explore {
  /** changes with every change of the tree, whose nodes are plain objects */
  rev = $state(0)
  at = $state.raw<Node | null>(null)
  seen = $state.raw<Record<string, Look>>({})
  err = $state('')
  roots = new Map<number, Node>()
  #asking = new Set<string>()
  #deep: string[] = []
  #busy = false
  #costs = new WeakMap<Node, ReturnType<typeof judge>>()

  root(ply: number, fen: string, cur: number): Node {
    let r = this.roots.get(ply)
    if (!r) { r = { id: ++ids, san: '', from: '', to: '', fen, ply, up: null, kids: [] }; this.roots.set(ply, r) }
    r.cur = cur
    return r
  }
  add(up: Node, san: string): Node | null {
    const c = new Chess(up.fen)
    let m
    try { m = c.move(san) } catch { return null }
    const had = up.kids.find(k => k.san === m.san)
    if (had) return had
    const n: Node = { id: ++ids, san: m.san, from: m.from, to: m.to, fen: c.fen(), ply: up.ply + 1, up, kids: [], took: !!m.captured }
    up.kids.push(n); this.rev++
    return n
  }
  open(n: Node | null) {
    this.at = n; this.err = ''
    if (!n) return
    this.#look(n.fen, false)
    // the newest position first; the one before it is needed to say what the move cost
    this.#deep = [n.fen, ...(n.up ? [n.up.fen] : [])]
    this.#dig()
  }
  /** a quick look at a position that is not part of the tree */
  see(fen: string) { this.#look(fen, false) }
  /** takes away the line a move belongs to, up to where it left another one */
  drop(n: Node) {
    let x = n
    while (x.up?.up && x.up.kids.length === 1) x = x.up
    const up = x.up
    if (!up) { this.roots.delete(x.ply); this.rev++; return null }
    up.kids = up.kids.filter(k => k !== x)
    this.rev++
    return up.kids.length || up.up ? up : null
  }
  async #look(fen: string, deep: boolean) {
    const had = this.seen[fen], key = fen + deep
    if (this.#asking.has(key) || (had && (had.deep || had.over || !deep))) return
    this.#asking.add(key)
    try {
      const r = await api.post<Look>('/api/look', { fen, deep })
      if (!this.seen[fen]?.deep) this.seen = { ...this.seen, [fen]: r }
      this.err = ''
    } catch (e: any) { this.err = e.status === 405 || e.status === 404 ? 'The server is older than this page. Start the app again (run.sh).' : e.message }
    finally { this.#asking.delete(key) }
  }
  // the long searches one after another, so stepping quickly through moves does not queue them up
  async #dig() {
    if (this.#busy) return
    this.#busy = true
    while (this.#deep.length) await this.#look(this.#deep.shift()!, true)
    this.#busy = false
  }
  /** win% before and after a move, for the side that made it */
  cost(n: Node): ReturnType<typeof judge> | null {
    const a = n.up && this.seen[n.up.fen], b = this.seen[n.fen]
    if (!a || !b || !(a.deep || a.over) || !(b.deep || b.over)) return null
    let r = this.#costs.get(n)
    if (!r) this.#costs.set(n, (r = judge(n.up!.fen, n.san, a, b, n.up!.took ? n.up!.to : null)))
    return r
  }
  /** a tree as lines of moves: the first is the main one, each other one comes under the line it leaves */
  lines(ply: number): { depth: number; nodes: Node[] }[] {
    this.rev
    const out: { depth: number; nodes: Node[] }[] = []
    const walk = (n: Node, depth: number) => {
      const row: Node[] = [], side: Node[] = []
      for (let x: Node | undefined = n; x; x = x.kids[0]) { row.push(x); side.push(...x.kids.slice(1)) }
      out.push({ depth, nodes: row })
      for (const s of side) walk(s, depth + 1)
    }
    for (const k of this.roots.get(ply)?.kids ?? []) walk(k, 0)
    return out
  }
}
/** one for each game, kept while the app is open */
const all = new Map<string, Explore>()
export const exploreOf = (id: string) => { let e = all.get(id); if (!e) all.set(id, (e = new Explore())); return e }
