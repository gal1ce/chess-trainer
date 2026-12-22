import { tick } from 'svelte'
import { api } from './api'

export const settings = $state({ v: {} as Record<string, any>, loaded: false })

export async function loadSettings() {
  settings.v = await api.get('/api/settings')
  settings.loaded = true
}

export async function saveSetting(key: string, value: unknown) {
  await saveSettings({ [key]: value })
}
export async function saveSettings(patch: Record<string, unknown>) {
  settings.v = await api.put('/api/settings', patch)
}

/** theatre: focus mode. The board and the panel of the task fill the window; the rest of the app steps out. The browser
 *  itself is left alone: its window, tabs and full screen are not ours to change. */
/** session: a training or squares run is on screen; the number keys do not leave it */
export const ui = $state({ theatre: false, session: false })

let turning = 0
/** Only the frame round the page changes, so the position, the session and the scroll places stay as they are.
 *  The board grows into its new size where the browser can do that (view transitions). */
export function setFocus(on: boolean) { if (ui.theatre !== on) turn(() => (ui.theatre = on)) }
/** Any change of the frame: the board travels to its new place and size, the rest fades over. The board itself is never scaled,
 *  because it measures itself while it moves. */
export function turn(change: () => void) {
  const root = document.documentElement
  if (!document.startViewTransition || root.dataset.anim === 'off' || matchMedia('(prefers-reduced-motion: reduce)').matches) { change(); return }
  const me = ++turning
  root.classList.add('turning')
  document.startViewTransition(async () => { change(); await tick() })
    .finished.finally(() => { if (me === turning) root.classList.remove('turning') })
}
