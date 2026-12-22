<script lang="ts" module>
  /** Titles have a colour each; the women's titles take the one of their rank. Anything the player makes up is grey. */
  const TONE: Record<string, string> = { GM: '#a12a31', IM: '#a64b12', FM: '#2f7544', CM: '#7d4390', NM: '#1f7070' }
  export const TITLES = ['GM', 'IM', 'FM', 'CM', 'NM', 'WGM', 'WIM', 'WFM', 'WCM']
  export const toneOf = (t: string) => { const u = t.trim().toUpperCase(); return TONE[u] ?? (u.startsWith('W') ? TONE[u.slice(1)] : undefined) ?? '#66666c' }
</script>

<script lang="ts">
  let { title }: { title: string } = $props()
</script>

{#if title.trim()}<span class="ti" style:background={toneOf(title)}>{title.trim()}</span>{/if}

<style>
  .ti { flex: none; display: inline-block; padding: 0.2em 0.42em; border-radius: 4px; color: #fff; font-size: var(--fs-xs); font-weight: 700; line-height: 1.15; letter-spacing: 0.02em; white-space: nowrap; }
</style>
