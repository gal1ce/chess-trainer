import { api } from './api'
import { settings } from './stores.svelte'

/** coordinate label level per orientation, decided by the coordinate trainer's statistics */
export const labelState = $state({ w: 'full', b: 'full' } as Record<'w' | 'b', 'full' | 'edge' | 'faint' | 'off'>)

export function labelLevel(orientation: 'w' | 'b') {
  const s = settings.v.coord_labels
  if (s && s !== 'auto') return s
  return labelState[orientation]
}

export async function loadLabelLevels() {
  try {
    const r = await api.get('/api/coords/levels')
    labelState.w = r.w
    labelState.b = r.b
  } catch { /* coordinates trainer not available yet */ }
}
