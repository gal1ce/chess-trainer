<script lang="ts">
  import type { Snippet } from 'svelte'
  import { Tooltip } from 'bits-ui'

  /** What an icon button does, and its key. After the first one opens, its neighbours open at once. */
  let { text, keys = '', side = 'top', children }: {
    text: string; keys?: string; side?: 'top' | 'right' | 'bottom' | 'left'; children: Snippet<[Record<string, unknown>]>
  } = $props()
</script>

<Tooltip.Root>
  <Tooltip.Trigger>{#snippet child({ props })}{@render children(props)}{/snippet}</Tooltip.Trigger>
  <Tooltip.Portal><Tooltip.Content class="tip" {side} sideOffset={8}>{text}{#if keys}<kbd>{keys}</kbd>{/if}</Tooltip.Content></Tooltip.Portal>
</Tooltip.Root>
