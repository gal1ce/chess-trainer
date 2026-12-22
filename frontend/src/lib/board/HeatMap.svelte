<script lang="ts">
  import type { Heat } from '../stage.svelte'
  /** How well each square is known, laid over the real board. */
  let { heat, orientation }: { heat: Heat; orientation: 'w' | 'b' } = $props()
  const squares = $derived.by(() => {
    const r = orientation === 'w' ? [8, 7, 6, 5, 4, 3, 2, 1] : [1, 2, 3, 4, 5, 6, 7, 8]
    const f = orientation === 'w' ? [...'abcdefgh'] : [...'hgfedcba']
    return r.flatMap(y => f.map(x => x + y))
  })
</script>

<div class="heat" role="img" aria-label="Median answer time per square">
  {#each squares as s, i (s)}
    {@const h = heat[s]}
    <span class:dark={('abcdefgh'.indexOf(s[0]) + +s[1]) % 2 === 1 && !h} title={h?.title ?? `${s}: not tried yet`} style:background={h?.color ?? 'transparent'} style:--d="{(Math.floor(i / 8) + (i % 8)) * 14}ms">{#if h}<b>{h.text}</b>{/if}<small>{s}</small></span>
  {/each}
</div>

<style>
  .heat { position: absolute; inset: 0; display: grid; grid-template: repeat(8, 1fr) / repeat(8, 1fr); border-radius: 5px; overflow: hidden; container-type: inline-size; }
  span { position: relative; display: grid; place-items: center; transition: background-color var(--t-out) var(--soft); animation: sq var(--t-move) var(--out) var(--d) backwards; }
  /* the same frame as on the board below */
  span::after { content: ''; position: absolute; inset: 0; z-index: 1; opacity: 0; box-shadow: inset 0 0 0 max(2px, 0.42cqw) #fff; transition: opacity calc(70ms * var(--m)); }
  @media (hover: hover) { span:hover::after { opacity: 1; } }
  @keyframes sq { from { opacity: 0; } }
  .dark small { color: var(--sq-light); }
  b { font-size: 2.7cqw; font-weight: 650; color: #17171a; }
  small { position: absolute; left: 0.65cqw; top: 0.5cqw; font-size: 1.6cqw; font-weight: 600; line-height: 1.1; color: rgba(20, 20, 22, 0.62); }
</style>
