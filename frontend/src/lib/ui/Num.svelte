<script lang="ts">
  import { untrack } from 'svelte'
  import { Tween } from 'svelte/motion'
  import { dur } from '../motion.svelte'

  /** A figure that counts to its new value when it changes (never on first paint). */
  let { value, digits = 0, from }: { value: number; digits?: number; from?: number } = $props()
  const t = new Tween(untrack(() => from ?? value), { easing: (x) => 1 - (1 - x) ** 4 })
  $effect(() => { t.set(value, { duration: dur(700) }) })
</script>

{t.current.toFixed(digits)}
