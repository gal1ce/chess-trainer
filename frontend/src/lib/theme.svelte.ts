import { saveSetting, settings } from './stores.svelte'
import { BOARDS, ownBoard } from './art.svelte'

/** Appearance: three themes over one layout, each with a dark and a light mode.
 *  Colours a theme sets can be overridden per theme and mode. */

export type Mode = 'dark' | 'light'
export type Palette = {
  ground: string; rail: string; surface: string; well: string
  text: string; muted: string; faint: string
  accent: string; accentInk: string; rim: string
  /** what shadows are made of: never the colour of the edges (rim) */
  shade: string
}
export type Theme = { id: string; name: string; blurb: string; serif: boolean; dark: Palette; light: Palette }

export const THEMES: Theme[] = [
  {
    id: 'mono', name: 'Mono', blurb: 'Neutral greys. The board is the only colour in the room.', serif: false,
    dark: {
      ground: '#131314', rail: '#131314', surface: '#1d1d1f', well: '#18181a',
      text: '#f2f2f0', muted: '#adadb1', faint: '#8f8f95', accent: '#f2f2f0', accentInk: '#17171a', rim: '#ffffff', shade: '#000000',
    },
    light: {
      ground: '#e9e9e7', rail: '#e9e9e7', surface: '#ffffff', well: '#f3f3f1',
      text: '#19191b', muted: '#56565a', faint: '#66666b', accent: '#29292c', accentInk: '#ffffff', rim: '#000000', shade: '#6b5532',
    },
  },
  {
    id: 'felt', name: 'Felt', blurb: 'The inside of a chess case: oxblood cloth, brass on the thing to press.', serif: false,
    dark: {
      ground: '#1c1011', rail: '#1c1011', surface: '#2a191a', well: '#231415',
      text: '#f6ebe4', muted: '#cbb0a8', faint: '#ab8c84', accent: '#dfb468', accentInk: '#23130a', rim: '#ffe2d2', shade: '#0a0304',
    },
    light: {
      ground: '#e6d8ce', rail: '#e6d8ce', surface: '#fdf8f4', well: '#f3e9e2',
      text: '#2b1517', muted: '#664744', faint: '#75534f', accent: '#7c2b30', accentInk: '#ffffff', rim: '#3c1416', shade: '#7a5232',
    },
  },
  {
    id: 'book', name: 'Book', blurb: 'An annotated chess book: warm stock, serif explanations, red ink.', serif: true,
    dark: {
      ground: '#171512', rail: '#171512', surface: '#24211c', well: '#1d1a16',
      text: '#efe9dd', muted: '#b8af9f', faint: '#988f7f', accent: '#e8765b', accentInk: '#1c110d', rim: '#f0e6d4', shade: '#050301',
    },
    light: {
      ground: '#e7e0d2', rail: '#e7e0d2', surface: '#fdfaf3', well: '#f3ede0',
      text: '#1e1c18', muted: '#585145', faint: '#696153', accent: '#a8342a', accentInk: '#ffffff', rim: '#2a2014', shade: '#7d5a24',
    },
  },
]

export type Side = 'l' | 'r'
export type UiPrefs = {
  theme: string
  mode: Mode
  custom: Record<string, Partial<Palette>>     // key: `${theme}:${mode}`
  sound: boolean
  volume: number                                // 0..1
  notation: 'letters' | 'figurines'
  animation: 'slow' | 'normal' | 'fast' | 'off'
  lines: boolean                                // the review lists Stockfish's moves for the position on the board
  ask: boolean                                  // the review asks for a better move before showing one
  board: string                                 // one of BOARDS, 'own' (a picture) or 'custom' (two colours)
  boardLight: string
  boardDark: string
  size: number                                  // the board's share of the room it could have, MIN_SIZE..1
  text: 's' | 'm' | 'l'
  pack: string                                  // sound pack, one of PACKS in sound.ts
  sounds: Record<string, string>                // events that take their sound from another pack, or 'none'
  // what the board shows and how pieces are moved
  showLast: boolean; showRating: boolean; showDests: boolean; showHover: boolean; showCheck: boolean
  showArrows: boolean; showDrawn: boolean; showBar: boolean; showTaken: boolean; showClock: boolean
  moveBy: 'both' | 'drag' | 'click'
  premoves: boolean
  autoQueen: boolean                            // a pawn becomes a queen at once; with Ctrl held the choice opens
  whiteBottom: boolean                          // the board is seen from White's side whoever the player is
  listTimes: boolean; listSigns: boolean        // what stands beside a move in the list of a review
  coursePath: boolean                           // the path stands beside the variation or lesson at hand
  confetti: boolean                             // a win against a bot
  ratePlay: boolean                             // moves are rated while a game against a bot goes on
  playBar: boolean; playBest: boolean           // help while it goes on: the win chance, an arrow for the best move
  /** a run on the Squares page; 0 means no limit (bonus: none, within: any time) */
  drill: { secs: number; n: number; bonus: number; within: number }
  /** where things stand: the menu, the board, the win chance beside it, and which column of a page comes first */
  menuAt: Side; boardAt: Side; barAt: Side; colsAt: Side
}

export const MIN_SIZE = 0.6
export const DEFAULT_UI: UiPrefs = {
  theme: 'mono', mode: 'dark', custom: {}, sound: true, volume: 0.7, notation: 'letters', animation: 'normal', ask: true, lines: false,
  board: 'marble', boardLight: '#ececd7', boardDark: '#4b7399', size: 1, text: 'm',
  pack: 'wood', sounds: {}, showLast: true, showRating: true, ratePlay: true, playBar: false, playBest: false, showDests: true, showHover: true, showCheck: true, showArrows: true, showDrawn: true, showBar: true, showTaken: true, showClock: true,
  moveBy: 'both', premoves: true, autoQueen: false, whiteBottom: false, listTimes: true, listSigns: true, confetti: true, coursePath: true, drill: { secs: 30, n: 0, bonus: 0, within: 0 },
  menuAt: 'l', boardAt: 'l', barAt: 'l', colsAt: 'l',
}
const TEXT = { s: 0.92, m: 1, l: 1.12 }

const LS = 'ct-ui'
function cached(): UiPrefs {
  try { return { ...DEFAULT_UI, ...JSON.parse(localStorage.getItem(LS) ?? '{}') } } catch { return { ...DEFAULT_UI } }
}

export const prefs = $state({ v: cached() })

export function themeOf(id: string) { return THEMES.find(t => t.id === id) ?? THEMES[0] }

export function palette(p: UiPrefs = prefs.v): Palette {
  const t = themeOf(p.theme)
  return { ...t[p.mode], ...(p.custom[`${t.id}:${p.mode}`] ?? {}) }
}

function hexRgb(h: string): string {
  const m = h.replace('#', '')
  const n = parseInt(m.length === 3 ? [...m].map(c => c + c).join('') : m, 16)
  return `${(n >> 16) & 255}, ${(n >> 8) & 255}, ${n & 255}`
}

export function boardArt(p: UiPrefs = prefs.v): { light: string; dark: string; img?: string | null } {
  if (p.board === 'custom') return { light: p.boardLight, dark: p.boardDark }
  if (p.board === 'own' && ownBoard()) return { ...BOARDS[0], img: ownBoard() }
  return BOARDS.find(b => b.id === p.board) ?? BOARDS[0]
}

/** write the palette into CSS variables on <html> */
export function apply(p: UiPrefs = prefs.v) {
  const t = themeOf(p.theme)
  const c = palette(p)
  const r = document.documentElement
  const set = (k: string, v: string) => r.style.setProperty(k, v)
  set('--ground', c.ground); set('--rail', c.rail); set('--surface', c.surface); set('--well', c.well)
  set('--text', c.text); set('--muted', c.muted); set('--faint', c.faint)
  set('--accent', c.accent); set('--accent-ink', c.accentInk)
  set('--accent-rgb', hexRgb(c.accent)); set('--ground-rgb', hexRgb(c.ground)); set('--rim-rgb', hexRgb(c.rim)); set('--text-rgb', hexRgb(c.text))
  // menus sit one step above cards: the same white in light mode, a lighter grey in dark
  set('--raised', p.mode === 'dark' ? `color-mix(in oklab, ${c.surface} 92%, ${c.text})` : c.surface)
  set('--shade-rgb', hexRgb(c.shade))
  const b = boardArt(p)
  set('--sq-light', b.light); set('--sq-dark', b.dark)
  // a1 is dark and h1 light: one 2×2 tile, repeated
  set('--board', b.img ? `url("${b.img}") 0 0 / 100% 100%` : 'repeating-conic-gradient(var(--sq-dark) 0 25%, var(--sq-light) 0 50%) 0 0 / 25% 25%')
  set('--bs', String(Math.max(MIN_SIZE, Math.min(1, p.size)))); set('--ts', String(TEXT[p.text] ?? 1))
  r.dataset.mode = p.mode
  r.dataset.serif = String(t.serif)
  r.dataset.anim = p.animation
  r.style.colorScheme = p.mode
}

/** take the stored prefs from the server once settings are loaded */
export function adopt() {
  const s = settings.v.ui
  if (s && Object.keys(s).length) prefs.v = { ...DEFAULT_UI, ...s }
  apply()
  localStorage.setItem(LS, JSON.stringify(prefs.v))
}

let saveTimer: ReturnType<typeof setTimeout> | undefined
export function setUi(patch: Partial<UiPrefs>) {
  prefs.v = { ...prefs.v, ...patch }
  apply()
  localStorage.setItem(LS, JSON.stringify(prefs.v))
  clearTimeout(saveTimer)
  saveTimer = setTimeout(() => saveSetting('ui', prefs.v), 400)
}

export function setColor(key: keyof Palette, value: string) {
  const k = `${prefs.v.theme}:${prefs.v.mode}`
  setUi({ custom: { ...prefs.v.custom, [k]: { ...(prefs.v.custom[k] ?? {}), [key]: value } } })
}

export function resetColors() {
  const k = `${prefs.v.theme}:${prefs.v.mode}`
  const custom = { ...prefs.v.custom }
  delete custom[k]
  setUi({ custom })
}

export function isCustom() { return !!prefs.v.custom[`${prefs.v.theme}:${prefs.v.mode}`] }

/** animation speed multiplier for timed sequences (refutation playback etc.) */
export function pace(ms: number) {
  return prefs.v.animation === 'fast' ? ms * 0.6 : prefs.v.animation === 'slow' ? ms * 1.4 : prefs.v.animation === 'off' ? ms * 0.5 : ms
}

// apply the cached prefs before the first paint
apply()
