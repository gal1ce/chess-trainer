import { api } from './api'

export const status = $state({ v: null as any })

export function pollStatus() {
  let t: ReturnType<typeof setTimeout>
  let stopped = false
  const tick = async () => {
    try { status.v = await api.get('/api/status') } catch { /* server restarting */ }
    if (!stopped) t = setTimeout(tick, 2500)
  }
  tick()
  return () => { stopped = true; clearTimeout(t) }
}

/** Changes whenever a game is added or finishes analysis: pages showing game lists reload on it. */
export function gamesStamp(): string {
  const v = status.v
  if (!v) return ''
  const n = Object.values(v.games ?? {}).reduce((a: number, b: any) => a + b, 0)
  return `${v.latest_game}:${n}:${v.games?.done ?? 0}`
}

export const sync = $state({ asked: 0 })

/** True while a chess.com sync is queued or running (or was just asked for and the status has not caught up). */
export function syncing(): boolean {
  const j = status.v?.jobs?.sync
  return !!(j && ((j.queued ?? 0) + (j.running ?? 0) > 0)) || Date.now() - sync.asked < 2600
}

export function lastSync(): number | null {
  const t = (status.v?.accounts ?? []).map((a: any) => a.last_sync ?? 0)
  return t.length ? Math.min(...t) || null : null
}

let lastAuto = 0
export async function syncNow(auto = false) {
  if (auto && Date.now() - lastAuto < 30_000) return
  lastAuto = Date.now()
  if (!auto) sync.asked = Date.now()
  try { await api.post('/api/sync') } catch { /* server restarting */ }
}
