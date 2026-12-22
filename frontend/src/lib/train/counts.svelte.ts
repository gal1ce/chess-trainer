import { api } from '../api'

/** Training queue sizes and puzzle ratings. */
export type Count = { total: number; new: number; due: number; learned: number }
export type Rating = { r: number; rd: number; games: number }
export const train = $state({ counts: {} as Record<string, Count>, ratings: {} as Record<string, Rating>, pool: null as any, loaded: false })

export async function loadTrain() {
  try {
    const [c, p] = await Promise.all([api.get('/api/train/counts'), api.get('/api/puzzles/status')])
    train.counts = c
    train.ratings = p.ratings ?? {}
    train.pool = p.pool ?? null
  } catch { /* server restarting */ }
  train.loaded = true
}

export const KINDS = [
  { id: 'threat', name: 'Threats', desc: 'Find what your opponent wants, then stop it.' },
  { id: 'own_mistake', name: 'Your mistakes', desc: 'Positions where you went wrong. Find a better move.' },
  { id: 'missed_chance', name: 'Missed chances', desc: 'Your opponent blundered and you let it go.' },
  { id: 'quiet', name: 'Quiet positions', desc: 'No tactics. Find a good, calm move.' },
  { id: 'puzzle', name: 'Puzzles', desc: 'Lichess puzzles near your rating, mostly on the themes you miss.' },
] as const

export function totals() {
  const v = Object.values(train.counts)
  return { due: v.reduce((a, c) => a + c.due, 0), fresh: v.reduce((a, c) => a + c.new, 0), learned: v.reduce((a, c) => a + c.learned, 0), total: v.reduce((a, c) => a + c.total, 0) }
}
