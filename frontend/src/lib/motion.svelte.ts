import { animate } from 'motion'
import { prefs } from './theme.svelte'

/** Movement in one place. Hover and state changes are CSS (app.css: 190 ms in, 340 ms out).
 *  Anything that travels (a selection, a drop, a thumbnail) uses a spring from the motion library,
 *  so it can be redirected halfway without a jump. */

export const reduced = () => matchMedia('(prefers-reduced-motion: reduce)').matches
export const motionOk = () => prefs.v.animation !== 'off' && !reduced()

/** Duration following the animation setting; 0 when motion is off. */
export function dur(ms: number): number {
  if (!motionOk()) return 0
  return prefs.v.animation === 'fast' ? Math.round(ms * 0.6) : prefs.v.animation === 'slow' ? Math.round(ms * 1.4) : ms
}

const outQuint = (t: number) => 1 - (1 - t) ** 5

/** Arrive: content settles into place out of a slight blur, which hides the seam with what it replaces. */
export function rise(_: Element, o: { y?: number; x?: number; delay?: number; ms?: number } = {}) {
  const { y = 14, x = 0, delay = 0, ms = 460 } = o
  return {
    duration: dur(ms), delay: dur(delay), easing: outQuint,
    css: (t: number, u: number) => `opacity:${t};transform:translate3d(${u * x}px,${u * y}px,0);filter:blur(${(u * 5).toFixed(2)}px)`,
  }
}
/** Leave: quickly, in place. */
export function leave(_: Element, o: { ms?: number } = {}) {
  return { duration: dur(o.ms ?? 140), css: (t: number) => `opacity:${t}` }
}
/** Open a block to its own height, so what is below moves aside instead of jumping. */
export function unfold(node: HTMLElement, o: { ms?: number; delay?: number } = {}) {
  const h = node.offsetHeight, gap = parseFloat(getComputedStyle(node.parentElement!).rowGap) || 0
  return {
    duration: dur(o.ms ?? 420), delay: dur(o.delay ?? 0), easing: outQuint,
    css: (t: number, u: number) => `overflow:hidden;height:${h * t}px;margin-bottom:${-gap * u}px;opacity:${t}`,
  }
}

const SPRING = { type: 'spring', visualDuration: 0.36, bounce: 0.16 } as const

/** Move an indicator (selection thumb, nav tile) to its target's box inside the same offset parent. */
export function glideTo(el: HTMLElement, target: HTMLElement | null | undefined, instant = false) {
  if (!target) { el.style.opacity = '0'; return }
  const to = { x: target.offsetLeft, y: target.offsetTop, width: target.offsetWidth, height: target.offsetHeight }
  const first = el.style.opacity !== '1'
  el.style.opacity = '1'
  const d = dur(360)
  animate(el, to, instant || first || !d ? { duration: 0 } : { ...SPRING, visualDuration: d / 1000 })
}

/** A result thumbnail comes off the board and lands in its slot. */
export function flyFrom(el: HTMLElement, from: DOMRect | undefined) {
  const d = dur(560)
  if (!d || !from) return
  const r = el.getBoundingClientRect()
  if (!r.width) return
  const x = from.left + from.width / 2 - (r.left + r.width / 2), y = from.top + from.height / 2 - (r.top + r.height / 2)
  el.style.zIndex = '30'
  animate(el, { x: [x * 0.55, 0], y: [y * 0.55, 0], scale: [2.6, 1], opacity: [0, 1] }, { type: 'spring', visualDuration: d / 1000, bounce: 0.14 })
    .then(() => { el.style.zIndex = '' })
}
