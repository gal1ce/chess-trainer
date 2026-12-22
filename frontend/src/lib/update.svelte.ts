import { api } from './api'

/** A newer version, or for a copy that runs from the source: newer code. The server side is backend/app/updates.py. */
export type Job = { phase: 'idle' | 'downloading' | 'installing' | 'restarting' | 'failed'; done?: number; total?: number; error?: string }
export interface Update {
  /** empty: runs from the source */
  current: string; started: number; job: Job; available: boolean; show: boolean; error: string | null; checked: number | null
  latest: { version: string; notes: string; page: string } | null
  size?: number | null; /** why it cannot update itself */ reason?: string | null
  changed?: boolean; can_restart?: boolean
}

export const update = $state({ v: null as Update | null, open: false, busy: false, err: '', lost: false })
const wait = (ms: number) => new Promise(r => setTimeout(r, ms))

export async function look(fresh = false) {
  update.busy = true; update.err = ''
  try { update.v = await api.get<Update>(`/api/update${fresh ? '?fresh=true' : ''}`) } catch (e: any) { update.err = e.message }
  update.busy = false
}

/** When the app is opened. An answer that took long comes too late to stand in the way: it is there the next time. */
export async function greet() {
  const t = Date.now()
  await look()
  if (update.v?.show && Date.now() - t < 10_000) update.open = true
}

/** Waits for the next server and loads the page it has. */
async function follow(was: Update) {
  update.lost = false
  for (let gone = 0; ;) {
    await wait(gone ? 1000 : 400)
    try {
      const u = await api.get<Update>('/api/update')
      if (u.started !== was.started) return location.reload()
      if (u.job.phase === 'failed') { update.err = u.job.error ?? 'The update did not work.'; update.v = { ...was, job: u.job }; return }
      update.v = { ...was, job: u.job }
      if (u.job.phase === 'restarting') gone ||= Date.now()
    } catch { gone ||= Date.now() }         // the old one has stopped, the new one is starting
    if (gone && Date.now() - gone > 120_000) update.lost = true
  }
}

export async function install() {
  const was = update.v!
  update.err = ''; update.v = { ...was, job: { phase: 'downloading', done: 0, total: was.size ?? 0 } }
  try { await api.post('/api/update/apply') } catch (e: any) { update.err = e.message; update.v = was; return }
  follow(was)
}

export async function restart() {
  const was = update.v!
  update.err = ''; update.busy = true
  try { await api.post('/api/update/restart') } catch (e: any) { update.err = e.message; update.busy = false; return }
  follow(was)
}

export const working = () => !!update.v && !['idle', 'failed'].includes(update.v.job.phase)
export function close(how: 'later' | 'skip') {
  if (working()) return
  update.open = false
  if (update.v?.latest) api.post(`/api/update/${how}`, { version: update.v.latest.version }).catch(() => {})
}
