import { api } from './api'

/** A newer version, or for a copy that runs from the source: newer code. The server side is backend/app/updates.py. */
export type StepState = 'waiting' | 'working' | 'done' | 'failed'
export type Job = { phase: 'idle' | 'working' | 'restarting' | 'failed'; steps?: { name: string; state: StepState; secs?: number }[]; log?: string[]; done?: number; total?: number; error?: string }
export interface Update {
  /** empty: runs from the source */
  current: string; started: number; job: Job; available: boolean; show: boolean; error: string | null; checked: number | null
  latest: { version: string; notes: string; page: string } | null
  size?: number | null; /** why it cannot update itself */ reason?: string | null
  changed?: boolean; can_restart?: boolean
}

export const update = $state({ v: null as Update | null, open: false, busy: false, err: '', lost: false, /** the page over everything that shows an update at work */ page: false, /** the new version has answered */ ready: false })
const wait = (ms: number) => new Promise(r => setTimeout(r, ms))

export async function look(fresh = false) {
  update.busy = true; update.err = ''
  try { update.v = await api.get<Update>(`/api/update${fresh ? '?fresh=true' : ''}`) } catch (e: any) { update.err = e.message }
  update.busy = false
  if (working() && !update.page) follow(update.v!)          // started in another tab
}

/** When the app is opened. An answer that took long comes too late to stand in the way: it is there the next time. */
export async function greet() {
  const t = Date.now()
  await look()
  if (update.v?.show && Date.now() - t < 10_000) update.open = true
}

/** set while the page loads again after an update */
export const FRESH = 'lossless-updated'

/** Shows what the server does, waits for the next one and loads the page it has. */
async function follow(was: Update) {
  update.page = true; update.lost = update.ready = false
  for (let gone = 0; ;) {
    await wait(300)
    try {
      const u = await api.get<Update>('/api/update')
      if (u.started !== was.started) {
        update.ready = true                 // the page plays its end and loads the new version (ui/Updating.svelte)
        await wait(12_000)
        return location.reload()
      }
      update.v = { ...was, job: u.job }
      if (u.job.phase === 'failed') { update.err = u.job.error ?? 'The update did not work.'; return }
      if (u.job.phase === 'restarting') gone ||= Date.now()
    } catch { gone ||= Date.now() }         // the old one has stopped, the new one is starting
    if (gone && Date.now() - gone > 120_000) update.lost = true
  }
}

async function begin(what: 'apply' | 'restart') {
  const was = update.v!
  update.err = ''; update.busy = true
  try { update.v = { ...was, job: await api.post<Job>(`/api/update/${what}`) }; update.open = false; follow(was) }
  catch (e: any) { update.err = e.message; update.page = false }
  update.busy = false
}
export const install = () => begin('apply')
export const restart = () => begin('restart')
/** After a failure: back to the app, which runs as before. */
export function back() { update.page = false; update.err = ''; look() }

export const working = () => !!update.v && !['idle', 'failed'].includes(update.v.job.phase)
export function close(how: 'later' | 'skip') {
  if (working()) return
  update.open = false
  if (update.v?.latest) api.post(`/api/update/${how}`, { version: update.v.latest.version }).catch(() => {})
}
