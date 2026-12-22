<script lang="ts">
  import { CLS_LABEL, fmtSan } from '../format'
  import { prefs } from '../theme.svelte'
  import Mark from './Mark.svelte'

  /** One move in a list of moves. The sign stands before it only where there is something to say; the others are the usual case. */
  let { san, kind = null, me = false, on = false, onclick }: { san: string; kind?: string | null; me?: boolean; on?: boolean; onclick: () => void } = $props()
  const SAID = ['brilliant', 'great', 'miss', 'imprecise', 'inaccuracy', 'mistake', 'blunder']
  const say = $derived(!!kind && prefs.v.listSigns && SAID.includes(kind))
</script>

<button class="mv" class:me aria-current={on ? 'step' : undefined} {onclick}><span class="sg">{#if say}<Mark kind={kind as any} size="1.125rem" /><span class="sr">{CLS_LABEL[kind!]}</span>{/if}</span><span class={say ? `cls-${kind}` : ''}>{fmtSan(san, prefs.v.notation)}</span></button>

<style>
  .mv { justify-content: flex-start; gap: 0.4rem; background: none; box-shadow: none; min-width: 0; min-height: 1.875rem; padding: 0 0.45rem; border-radius: 7px; font-weight: 450; color: var(--muted); }
  .mv.me { color: var(--text); font-weight: 550; }
  .mv:hover:not(:disabled) { background: var(--tint-2); }
  .mv[aria-current], .mv[aria-current]:hover:not(:disabled) { background: var(--mark); color: var(--mark-ink); }
  .sg { flex: none; width: 1.125rem; display: grid; } .mv[aria-current] > span:last-child { color: inherit; }
</style>
