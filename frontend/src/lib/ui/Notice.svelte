<script lang="ts">
  import Icon from '../Icon.svelte'
  import { blunders, history, opp, type Game } from '../history.svelte'
  import { resultLabel } from '../format'
  import { go, route } from '../router.svelte'
  import { leave, rise } from '../motion.svelte'

  /** A game you just finished on chess.com, as soon as it has been analysed. Old games of an account that was just added are no news. */
  let newest = ''
  let waiting = $state('')
  let shown = $state<Game | null>(null)
  let timer: ReturnType<typeof setTimeout> | undefined
  $effect(() => {
    const g = history.games[0]
    if (!g) return
    if (newest && g.id !== newest && g.source === 'chesscom' && Date.now() / 1000 - (g.end_time ?? 0) < 6 * 3600) waiting = g.id
    newest = g.id
    const w = waiting && history.games.find(x => x.id === waiting && x.stats)
    if (w) {
      waiting = ''
      shown = w
      hold()
    }
  })
  $effect(() => { if (shown && route.path === '/game/' + shown.id) shown = null })
  function hold(ms = 14000) { clearTimeout(timer); timer = setTimeout(() => (shown = null), ms) }
  const text = (g: Game) => { const b = blunders(g); return b ? `${b} blunder${b > 1 ? 's' : ''} to look at.` : 'No blunders.' }
</script>

{#if shown}
  {@const g = shown}
  <div class="notice" role="status" in:rise={{ y: 24 }} out:leave={{ ms: 220 }} onpointerenter={() => clearTimeout(timer)} onpointerleave={() => hold(5000)}>
    <p><b><span class="res-{g.result}">{resultLabel(g.result)}</span> against {opp(g)}</b><span class="muted">{text(g)}</span></p>
    <button class="primary small" onclick={() => go('/game/' + g.id)}>Review</button>
    <button class="quiet small icon" onclick={() => (shown = null)} aria-label="Dismiss"><Icon name="close" size={14} /></button>
  </div>
{/if}

<style>
  .notice { position: fixed; right: var(--s-5); bottom: var(--s-5); z-index: 70; display: flex; align-items: center; gap: var(--s-3); padding: var(--s-3) var(--s-3) var(--s-3) var(--s-4); border-radius: var(--r-lg); background: var(--raised); box-shadow: var(--float); }
  p { display: flex; flex-direction: column; margin-right: var(--s-4); line-height: 1.4; }
  @media (max-width: 820px) { .notice { left: var(--s-3); right: var(--s-3); bottom: 4.5rem; } p { flex: 1; } }
</style>
