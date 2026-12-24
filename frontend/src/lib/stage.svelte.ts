import type { BoardProps } from './board/Board.svelte'

/** The app has one board. It is mounted once by the shell and never moves; a page says what is on it
 *  with <OnBoard …/>. Changing page changes the position, not the board. */
export type Player = { face?: string; name: string; rating?: number | string | null; /** what the game just ended did to it */ gain?: number | null; color: 'w' | 'b'; note?: string; title?: string
  /** whose picture it is: the player's own, a bot's (its id), or the one of a chess.com name (with an @ before it: a Lichess name) */
  me?: boolean; bot?: string; site?: string
  /** the flag of someone the app made up; everybody else's is looked up */
  country?: string
  /** nobody in particular, as in a Lichess puzzle */
  anon?: boolean }
export type Bar = {
  /** win chance of the side at the bottom, 0–100; null while it would give the answer away */
  now: number | null
  /** where it stood before the move: the difference is drawn as what the move cost */
  was?: number | null
}
export type Heat = Record<string, { color: string; text: string; title: string }>
/** the clocks beside the names. Functions, so a running clock redraws only itself and not the board */
export type Clocks = { left: (c: 'w' | 'b') => number | null; turn: 'w' | 'b' | null; low?: number; base?: number }
export type StageProps = BoardProps & { top?: Player | null; bottom?: Player | null; bar?: Bar | null; heat?: Heat | null; tray?: boolean; clocks?: Clocks | null
  /** the one at the top talks: what it says now, if anything */
  says?: { now: { key: string; text: string } | null; late: boolean } | null
  /** the side the board is seen from is part of the task, so it cannot be turned */
  fixed?: boolean }

export const EMPTY = '8/8/8/8/8/8/8/8 w - - 0 1'
export const START = 'rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1'

class Stage {
  owner: symbol | null = null
  p = $state.raw<StageProps>({ fen: START })
  el = $state.raw<HTMLElement | null>(null)
  /** the player turned the board; the shell turns names and win bar with it, pages need not know */
  turned = $state(false)
  flip() { if (!this.p.fixed) this.turned = !this.turned }
}
export const stage = new Stage()
export const boardRect = () => stage.el?.getBoundingClientRect()
