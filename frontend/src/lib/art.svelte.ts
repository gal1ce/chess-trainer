import { api } from './api'
import { settings } from './stores.svelte'

/** What the board and the pieces are made of. A board is two colours, and for stone and wood also a picture
 *  of the whole board (painted by tools/boards.py). The colours stay in use wherever the board is drawn small. */
export type BoardArt = { id: string; name: string; light: string; dark: string; img?: string; thumb?: string }
export const BOARDS: BoardArt[] = [
  { id: 'marble', name: 'Marble', light: '#ccc3ab', dark: '#5d5752', img: '/boards/marble.webp', thumb: '/boards/marble-s.webp' },
  { id: 'walnut', name: 'Walnut', light: '#d2ac7a', dark: '#7a4d31', img: '/boards/walnut.webp', thumb: '/boards/walnut-s.webp' },
  { id: 'ash', name: 'Ash', light: '#d0c4af', dark: '#6b645b', img: '/boards/ash.webp', thumb: '/boards/ash-s.webp' },
  { id: 'jade', name: 'Jade', light: '#ccc4ab', dark: '#426854', img: '/boards/jade.webp', thumb: '/boards/jade-s.webp' },
  { id: 'steel', name: 'Steel', light: '#ececd7', dark: '#4b7399' },
  { id: 'meadow', name: 'Meadow', light: '#ebecd2', dark: '#749553' },
  { id: 'sand', name: 'Sand', light: '#f0dab7', dark: '#b48862' },
  { id: 'slate', name: 'Slate', light: '#dcdddb', dark: '#878a8c' },
  { id: 'clay', name: 'Clay', light: '#f1e3d6', dark: '#b0695a' },
  { id: 'plum', name: 'Plum', light: '#e6dfe4', dark: '#846c86' },
  { id: 'night', name: 'Night', light: '#a5a29c', dark: '#45433f' },
]

export const SETS: { id: string; name: string; by: string }[] = [
  { id: 'anvil', name: 'Anvil', by: 'Made for this app' },
  { id: 'merida', name: 'Merida', by: 'Armando H. Marroquin, GPLv2+' },
  { id: 'staunty', name: 'Staunty', by: 'sadsnake1, CC BY-NC-SA 4.0' },
  { id: 'cburnett', name: 'Cburnett', by: 'Colin M.L. Burnett, GPLv2+' },
  { id: 'maestro', name: 'Maestro', by: 'sadsnake1, CC BY-NC-SA 4.0' },
  { id: 'california', name: 'California', by: 'Jerry S., CC BY-NC-SA 4.0' },
  { id: 'cardinal', name: 'Cardinal', by: 'sadsnake1, CC BY-NC-SA 4.0' },
  { id: 'tatiana', name: 'Tatiana', by: 'sadsnake1, CC BY-NC-SA 4.0' },
  { id: 'gioco', name: 'Gioco', by: 'sadsnake1, CC BY-NC-SA 4.0' },
  { id: 'icpieces', name: 'IC Pieces', by: 'sadsnake1, CC BY-NC-SA 4.0' },
  { id: 'fresca', name: 'Fresca', by: 'sadsnake1, CC BY-NC-SA 4.0' },
  { id: 'chessnut', name: 'Chessnut', by: 'Alexis Luengas, Apache 2.0' },
  { id: 'alpha', name: 'Alpha', by: 'Eric Bentzen, free for personal use' },
  { id: 'leipzig', name: 'Leipzig', by: 'Armando H. Marroquin, freeware' },
  { id: 'companion', name: 'Companion', by: 'David L. Brown, freeware' },
  { id: 'celtic', name: 'Celtic', by: 'Maurizio Monge, MIT' },
  { id: 'pebble', name: 'Pebble', by: 'Made for this app' },
]

/** the player's own pictures, kept on this computer by the server; the number changes when a file does */
export const own = $state({ v: { pieces: null as number | null, board: null as number | null, faces: {} as Record<string, number> } })
/** a folder on this computer whose pictures stand for opponents who have none (backend/app/crowd.py). v: changes with what is in it */
export type Crowd = { dir: string; n: number; v: string | null; /** names with different pictures, to show a few */ some: string[]; /** the system has a window for choosing it */ ask: boolean }
export const crowd = $state({ v: { dir: '', n: 0, v: null, some: [], ask: false } as Crowd })
export async function loadOwn() { api.get<Crowd>('/api/crowd').then(v => (crowd.v = v), () => {}); try { const v = await api.get('/api/own'); own.v = { ...v, faces: v.faces ?? {} } } catch { /* an older server has no such route */ } }
export async function uploadOwn(kind: 'pieces' | 'board', files: File[]) {
  const f = new FormData()
  for (const x of files) f.append('files', x)
  own.v = await api.post(`/api/own/${kind}`, f)
}

export const pieceSet = (): string => {
  const s = settings.v.piece_set ?? 'anvil'
  return s === 'own' && !own.v.pieces ? 'anvil' : s
}
/** the picture of one piece, e.g. piece('wP') */
export const piece = (code: string, set = pieceSet()) => (set === 'own' ? `/api/own/${code}?v=${own.v.pieces}` : `/pieces/${set}/${code}.svg`)
export const ownBoard = () => (own.v.board ? `/api/own/board?v=${own.v.board}` : null)
