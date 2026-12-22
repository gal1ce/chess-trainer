<script lang="ts">
  import Num from '../ui/Num.svelte'
  import type { Bar } from '../stage.svelte'

  /** Win chance of the side at the bottom, as a column of their colour. When a move costs something the
   *  column drops and the lost part stays in red with its size. While you are still thinking it shows nothing. */
  let { bar: given, color }: { bar: Bar | null | undefined; color: 'w' | 'b' } = $props()
  // it is taken away while the bar still fades: it keeps what it showed
  let last: Bar = { now: null }
  const bar = $derived(given ? (last = given) : last)
  const known = $derived(bar.now != null)
  const now = $derived(bar.now ?? 50)
  const lost = $derived(bar.now != null && bar.was != null ? Math.max(0, bar.was - bar.now) : 0)
</script>

<div class="wb {color}" class:known role="meter" aria-label="{color === 'w' ? 'White' : 'Black'}'s win chance" aria-valuemin="0" aria-valuemax="100" aria-valuenow={known ? Math.round(now) : undefined} aria-valuetext={known ? undefined : 'hidden until you move'}>
  <div class="fill" style:scale="1 {known ? Math.max(0.004, now / 100) : 0}"></div>
  <div class="lost" class:on={lost >= 1} style:bottom="{now}%" style:height="{lost}%">{#if lost >= 6}<span>−{Math.round(lost)}</span>{/if}</div>
  {#if known}<span class="n"><Num value={now} from={bar.was ?? 50} /></span>{:else}<span class="q">?</span>{/if}
</div>

<style>
  .wb { position: relative; width: 100%; height: 100%; border-radius: 5px; overflow: hidden; background: var(--tint-2); font-size: 0.625rem; letter-spacing: -0.03em; font-weight: 650; transition: background-color var(--t-move) var(--soft); --mine: #fbfbf8; --theirs: #2b2a2c; }
  .wb.b { --mine: #2b2a2c; --theirs: #fbfbf8; }
  .wb.known { background: var(--theirs); }
  .wb::after { content: ''; position: absolute; inset: 0; border-radius: inherit; border: var(--seam); }
  :global([data-mode='dark']) .wb::after { border: 0; }
  .fill { position: absolute; inset: 0; background: var(--mine); transform-origin: bottom; transition: scale var(--t-data) var(--out); }
  .lost { position: absolute; left: 0; right: 0; background: var(--c-blunder); opacity: 0; display: grid; place-items: center; color: #fff; overflow: hidden; }
  .lost.on { opacity: 1; animation: lost var(--t-data) var(--out); transform-origin: top; }
  :global([data-mode='dark']) .lost { color: #2a0c0d; }
  @keyframes lost { from { transform: scaleY(0); } }
  .n { position: absolute; bottom: 6px; left: 0; right: 0; text-align: center; color: var(--theirs); }
  @media (max-width: 820px), (max-aspect-ratio: 1/1) { .wb { font-size: 0.5625rem; } .n { letter-spacing: -0.04em; } }
  .q { position: absolute; inset: 0; display: grid; place-items: center; color: var(--faint); font-size: var(--fs-sm); }
</style>
