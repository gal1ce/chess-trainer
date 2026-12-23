<script lang="ts" module>
  // files of their own, fetched when a flag is first seen
  const files = import.meta.glob<string>('/node_modules/country-flag-icons/3x2/*.svg', { query: '?url&no-inline', import: 'default' })
  /** chess.com has codes of its own for places without one; those not listed here stay without a flag */
  const THEIRS: Record<string, [string, string]> = { XE: ['GB-ENG', 'England'], XS: ['GB-SCT', 'Scotland'], XW: ['GB-WLS', 'Wales'], XC: ['ES-CT', 'Catalonia'], XK: ['XK', 'Kosovo'] }
  const names = new Intl.DisplayNames(['en'], { type: 'region' })
  /** empty for the codes that stand for no country */
  export const landName = (c: string) => THEIRS[c]?.[1] ?? (c[0] === 'X' ? '' : names.of(c) ?? c)
  /** every place with a flag, by name */
  export const LANDS = [...Object.keys(files).map(f => f.slice(-6, -4)).filter((c, i) => /3x2\/[A-Z]{2}\.svg$/.test(Object.keys(files)[i]) && c[0] !== 'X'), ...Object.keys(THEIRS)]
    .map(code => ({ code, name: landName(code) })).filter(l => l.name && l.name !== l.code).sort((a, b) => a.name.localeCompare(b.name))
</script>

<script lang="ts">
  let { country }: { country: string } = $props()
  const [file, name] = $derived(THEIRS[country] ?? [country[0] === 'X' ? '' : country, landName(country)])
  const get = $derived(files[`/node_modules/country-flag-icons/3x2/${file}.svg`])
</script>

{#if get}{#await get() then src}<img {src} alt={name} title={name} />{/await}{/if}

<style>
  /* whole pixels, or the same flag is drawn differently from row to row; rounded down, which is 13 px beside a name: one for each American stripe. Not cover: Firefox then smears it between two pixels */
  img { --h: round(down, 0.78em, 1px); flex: none; height: var(--h); width: round(calc(var(--h) * 1.5), 1px); object-fit: fill; border-radius: 2px; }
</style>
