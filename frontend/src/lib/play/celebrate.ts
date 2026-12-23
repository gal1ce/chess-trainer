import { boardRect } from '../stage.svelte'
import { motionOk } from '../motion.svelte'
import { palette, prefs } from '../theme.svelte'

/** One burst out of the board, a moment after the last move has landed. */
export async function celebrate() {
  if (!prefs.v.confetti || !motionOk()) return
  const { default: confetti } = await import('canvas-confetti')
  await new Promise(f => setTimeout(f, 350))
  const r = boardRect()
  if (!r?.width) return
  const y = (r.top + r.height * 0.75) / innerHeight, colors = [palette().mark, '#ffffff', '#2fa872', '#d9d4c7', '#e98f30']
  for (const [x, angle] of [[r.left + r.width * 0.1, 65], [r.right - r.width * 0.1, 115]])
    confetti({ particleCount: 70, angle, spread: 60, startVelocity: r.height / 22, scalar: 1.1, ticks: 160, origin: { x: x / innerWidth, y }, colors, zIndex: 70, disableForReducedMotion: true })
}
