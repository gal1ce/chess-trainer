<script lang="ts">
  import { label, type Explore } from './explore.svelte'
  import { CLS_LABEL, fmtSan } from '../format'
  import { prefs } from '../theme.svelte'
  import { rise } from '../motion.svelte'

  /** The position being tried out: where it stands, and what the last move did. */
  let { ex, mine, onback, ondrop, from }: {
    ex: Explore; mine: 'w' | 'b'; onback: () => void; ondrop: () => void; from: string
  } = $props()
  const n = $derived(ex.at!)
  const look = $derived(ex.seen[n.fen])
  const cost = $derived(ex.cost(n))
  const turn = $derived(n.fen.split(' ')[1])
  const byMe = $derived(turn !== mine)
  const fig = $derived(prefs.v.notation)
  const pct = (wp: number) => Math.round(turn === mine ? wp : 100 - wp)
  const over = $derived(look?.over === 'checkmate' ? (byMe ? 'Checkmate. You win here.' : 'Checkmate. You lose here.') : look?.over === 'stalemate' ? 'Stalemate, a draw.' : look?.over ? 'A draw.' : '')
</script>

<div class="sec-head">
  <p class="small muted">What if, {from}</p>
  {#key n.id}<h1 in:rise={{ y: 6, ms: 260 }}>{label(n)} {fmtSan(n.san, fig)}{#if cost}{' '}<span class="cls-{cost.rated}">{CLS_LABEL[cost.rated].toLowerCase()}</span>{/if}</h1>{/key}
</div>
<div class="sec-body" aria-live="polite">
  {#if ex.err}<p class="err" role="alert">{ex.err}</p>
  {:else if over}<p class="lg">{over}</p>
  {:else if !look}<p class="muted thinking">Stockfish is looking…</p>
  {:else}
    <p>You have <b>{pct(look.wp)}%</b> here.{#if cost && cost.loss >= 1}{' '}{byMe ? 'The move cost you' : 'Their move gave you'} {Math.round(cost.loss)}%.{/if}</p>
  {/if}
</div>
<div class="sec-foot acts">
  <button class="primary" onclick={onback}>Back to the game <kbd>↵</kbd></button>
  <button class="quiet" onclick={ondrop}>Remove this line</button>
</div>

