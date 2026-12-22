<script lang="ts">
  import Shape from '../ui/Shape.svelte'
  import { blunders, mistakes, openingParts, opp, oppElo, shapes, timeControl, type Game } from '../history.svelte'
  import { resultLabel } from '../format'

  /** One game in a list: result, opponent, opening, the shape it took. */
  let { game: g, selected = false, onpick, when = '' }: { game: Game; selected?: boolean; onpick?: (g: Game) => void; when?: string } = $props()
  const o = $derived(openingParts(g.opening))
  const errors = $derived.by(() => {
    if (!g.stats) return g.status === 'error' ? 'Analysis failed' : 'Analysing…'
    const b = blunders(g), m = mistakes(g)
    if (b) return `${b} blunder${b > 1 ? 's' : ''}`
    return m ? `${m} mistake${m > 1 ? 's' : ''}` : 'Clean'
  })
</script>

<a class="gr" class:sel={selected} data-game={g.id} href="#/game/{g.id}" aria-current={selected ? 'true' : undefined}
   onclick={(e) => { if (onpick && !e.ctrlKey && !e.metaKey && !e.shiftKey) { e.preventDefault(); onpick(g) } }}>
  <span class="res res-{g.result}">{resultLabel(g.result)}</span>
  <span class="who">
    <span class="l1"><span class="side-dot {g.my_color === 'w' ? 'b' : 'w'}" title={g.my_color === 'w' ? 'They had Black, you had White' : 'They had White, you had Black'}></span><b class="clip">{opp(g)}</b><span class="elo muted small">{oppElo(g) ?? ''}</span></span>
    <span class="muted small clip">{o.family}</span>
  </span>
  <span class="shape"><Shape w={shapes.v[g.id]?.w} /></span>
  <span class="acc muted" title="Your accuracy">{g.stats?.me.accuracy != null ? `${g.stats.me.accuracy.toFixed(0)}%` : ''}</span>
  <span class="end">
    <span>{errors}</span>
    <span class="muted small">{when || timeControl(g.time_control) || (g.bot ? 'Bot' : '')}</span>
  </span>
</a>

<style>
  .gr { display: grid; grid-template-columns: 2.4rem minmax(0, 17rem) minmax(3.5rem, 1fr) 3rem 6rem; gap: var(--s-4); align-items: center; padding: 0.42rem 0.625rem; margin: 0 -0.625rem; border-radius: var(--r); text-decoration: none; line-height: 1.35; }
  .gr:hover { background: var(--tint-2); }
  .gr.sel { background: var(--mark-soft); }
  .res { font-weight: 640; }
  .who { min-width: 0; display: flex; flex-direction: column; }
  .l1 { display: flex; align-items: center; gap: 0.45rem; min-width: 0; }
  b { font-weight: 600; }
  .shape { height: 1.625rem; }
  .acc { text-align: right; }
  .end { display: flex; flex-direction: column; align-items: flex-end; white-space: nowrap; }
  /* the row follows the room its list has, not the page: in a narrow column it keeps what tells games apart */
  @container (max-width: 560px) { .gr { grid-template-columns: 2.4rem minmax(0, 1fr) minmax(3.5rem, 6rem) 5.6rem; } .acc { display: none; } }
  @container (max-width: 400px) { .gr { grid-template-columns: 2.4rem minmax(0, 1fr) 3rem 4.9rem; gap: var(--s-2); } .elo { display: none; } }
</style>
