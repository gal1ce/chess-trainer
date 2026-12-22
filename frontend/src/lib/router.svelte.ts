export const route = $state({ path: '/', parts: [] as string[], query: {} as Record<string, string> })

function parse() {
  const h = location.hash.replace(/^#/, '') || '/'
  const [path, qs] = h.split('?')
  route.path = path
  route.parts = path.split('/').filter(Boolean)
  route.query = Object.fromEntries(new URLSearchParams(qs ?? ''))
}
parse()
addEventListener('hashchange', parse)

export function go(path: string) { location.hash = path }

/** Replace the query part of the current route without a history entry. */
export function setQuery(q: Record<string, string | number | null | undefined>) {
  const qs = new URLSearchParams()
  for (const [k, v] of Object.entries(q)) if (v !== null && v !== undefined && v !== '') qs.set(k, String(v))
  const s = qs.toString()
  history.replaceState(null, '', '#' + route.path + (s ? '?' + s : ''))
  route.query = Object.fromEntries(qs)
}

/** Enter belongs to a button or link only when the keyboard put the focus there; after a mouse click it is the page's again. */
export const onControl = (e: KeyboardEvent) => {
  const c = (e.target as HTMLElement | null)?.closest?.('button, a, [role="radio"]')
  return !!c && c.matches(':focus-visible')
}
