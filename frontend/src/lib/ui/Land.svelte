<script lang="ts">
  import Flag, { LANDS, landName } from './Flag.svelte'
  import Pick from './Pick.svelte'

  /** The player's flag: the one of their chess.com profile, another one, or none. A bot has no profile: another one or none. */
  let { value, site, onchange, bot = false, align = 'end' }: { value: string; site?: string; bot?: boolean; onchange: (v: string) => void; align?: 'start' | 'end' } = $props()
  const land = $derived(value === 'none' ? '' : value || site || '')
  const options = $derived([...(bot ? [{ value: '', label: 'No flag' }] : [{ value: '', label: site && landName(site) ? `As on chess.com, ${landName(site)}` : 'As on chess.com' }, { value: 'none', label: 'No flag' }]), ...LANDS.map(l => ({ value: l.code, label: l.name, group: 'Countries' }))])
</script>

<span class="land">{#if land}<Flag country={land} />{/if}<Pick label="Flag" {options} {value} {onchange} {align} /></span>

<style>
  .land { display: flex; align-items: center; gap: var(--s-3); min-width: 0; } .land :global(img) { height: 1.125rem; }
</style>
