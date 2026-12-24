/** What a title says, in the app's own look (.tip) instead of the browser's. While the mouse is on the element its title is put away,
 *  so that the browser does not show it as well. */
const WAIT = 450, SOON = 250
export function hints() {
  let el: Element | null = null, text = '', box: HTMLElement | null = null, timer = 0, closed = 0
  function away() {
    clearTimeout(timer)
    if (el && !el.hasAttribute('title') && el.isConnected) el.setAttribute('title', text)
    if (box) { box.remove(); box = null; closed = performance.now() }
    el = null
  }
  function show() {
    if (!el?.isConnected) return away()
    box = document.createElement('div')
    box.className = 'tip hint'; box.textContent = text; box.setAttribute('aria-hidden', 'true')
    document.body.append(box)
    const r = el.getBoundingClientRect(), b = box.getBoundingClientRect(), up = r.top - b.height - 8
    box.style.left = `${Math.round(Math.max(8, Math.min(innerWidth - b.width - 8, r.left + r.width / 2 - b.width / 2)))}px`
    box.style.top = `${Math.round(up > 8 ? up : r.bottom + 8)}px`
  }
  function over(e: PointerEvent) {
    const t = e.target as Element
    if (el?.contains(t) && !t.closest('[title]')) return
    away()
    const next = e.pointerType === 'touch' ? null : t.closest?.('[title]')
    if (!next?.getAttribute('title')) return
    el = next; text = next.getAttribute('title')!
    next.removeAttribute('title')
    timer = window.setTimeout(show, performance.now() - closed < SOON ? 0 : WAIT)
  }
  const out = (e: PointerEvent) => { if (el && !(e.relatedTarget instanceof Node && el.contains(e.relatedTarget))) away() }
  const on: [string, (e: any) => void][] = [['pointerover', over], ['pointerout', out], ['pointerdown', away], ['keydown', away], ['scroll', away]]
  for (const [k, f] of on) document.addEventListener(k, f, { capture: true, passive: true })
  return () => { away(); for (const [k, f] of on) document.removeEventListener(k, f, { capture: true }) }
}
