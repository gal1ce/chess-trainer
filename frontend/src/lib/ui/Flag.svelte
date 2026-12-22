<script lang="ts" module>
  // files of their own, fetched when a flag is first seen
  const files = import.meta.glob<string>('/node_modules/country-flag-icons/3x2/*.svg', { query: '?url&no-inline', import: 'default' })
  /** chess.com has codes of its own for places without one; those not listed here stay without a flag */
  const THEIRS: Record<string, [string, string]> = { XE: ['GB-ENG', 'England'], XS: ['GB-SCT', 'Scotland'], XW: ['GB-WLS', 'Wales'], XC: ['ES-CT', 'Catalonia'], XK: ['XK', 'Kosovo'] }
  const names = new Intl.DisplayNames(['en'], { type: 'region' })
</script>

<script lang="ts">
  let { country }: { country: string } = $props()
  const [file, name] = $derived(THEIRS[country] ?? (country[0] === 'X' ? ['', ''] : [country, names.of(country) ?? country]))
  const get = $derived(files[`/node_modules/country-flag-icons/3x2/${file}.svg`])
</script>

{#if get}{#await get() then src}<img {src} alt={name} title={name} />{/await}{/if}

<style>
  img { flex: none; height: 0.78em; aspect-ratio: 3 / 2; object-fit: cover; border-radius: 2px; }
</style>
