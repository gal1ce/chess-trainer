<script lang="ts">
  import { Select } from 'bits-ui'
  import Icon from '../Icon.svelte'

  /** A select menu (bits-ui: typeahead, arrow keys, positioning) in the app's own look. An option can carry a note
   *  under its name, and options with the same group stand together under it. */
  type Option = { value: string; label: string; note?: string; group?: string }
  let { options, value, onchange, label, small = false }: {
    options: Option[]; value: string; onchange: (v: string) => void; label: string; small?: boolean
  } = $props()
  const NONE = '__all'
  let open = $state(false)
  // while the menu is open the keyboard is the menu's: a typed "6" looks for a name, it does not change the page
  const keep = (e: KeyboardEvent) => { if (open && e.key !== 'Escape') e.stopPropagation() }
  const items = $derived(options.map(o => ({ ...o, value: o.value || NONE })))
  const groups = $derived([...new Set(items.map(o => o.group ?? ''))].map(g => ({ g, items: items.filter(o => (o.group ?? '') === g) })))
  const shown = $derived(options.find(o => o.value === value)?.label ?? value)
</script>

<Select.Root type="single" bind:open {items} value={value || NONE} onValueChange={(v) => onchange(v === NONE ? '' : v)}>
  <Select.Trigger aria-label={label} onkeydown={keep}>
    {#snippet child({ props })}
      <button {...props} class="pick" class:small><span class="clip">{shown}</span><Icon name="down" size={14} /></button>
    {/snippet}
  </Select.Trigger>
  <Select.Portal>
    <Select.Content class="menu" onkeydown={keep} sideOffset={6} align="start">
      {#each groups as { g, items } (g)}
        <Select.Group>
          {#if g}<Select.GroupHeading class="menu-head">{g}</Select.GroupHeading>{/if}
          {#each items as o (o.value)}
            <Select.Item value={o.value} label={o.label}>
              {#snippet children({ selected })}<span class="tick" style:opacity={selected ? 1 : 0}><Icon name="check" size={14} /></span>{#if o.note}<span class="two-line"><b>{o.label}</b><span class="note">{o.note}</span></span>{:else}{o.label}{/if}{/snippet}
            </Select.Item>
          {/each}
        </Select.Group>
      {/each}
    </Select.Content>
  </Select.Portal>
</Select.Root>

<style>
  .pick { justify-content: space-between; max-width: 22rem; }
  .pick :global(.icon) { color: var(--muted); transition: rotate var(--t-out) var(--out); }
  .pick[aria-expanded='true'] :global(.icon) { rotate: 180deg; }
  .tick { display: grid; }
  .two-line { display: flex; flex-direction: column; line-height: 1.35; } .two-line b { font-weight: 600; }
  .note { font-size: var(--fs-sm); color: var(--muted); }
</style>
