<script lang="ts">
  import { clockText } from '../history.svelte'
  import type { Rating } from '../rating'
  import type { Player } from '../stage.svelte'
  import Face from '../ui/Face.svelte'
  import Mark from '../ui/Mark.svelte'

  /** The game in numbers, the player on the left. A count opens the first of those moves, then the next one. */
  let { game, moves, rated, mine, player, cur, onjump, live = false }: {
    game: any; moves: any[]; rated: Rating[]; mine: 'w' | 'b'; player: (c: 'w' | 'b') => Player; cur: number; onjump: (i: number) => void
    /** the game that was just played: what the analysis says about it (`stats`) comes a little later */ live?: boolean
  } = $props()
  const sides = $derived([mine, mine === 'w' ? 'b' : 'w'] as ('w' | 'b')[])
  const ROWS: [string, Rating, Rating[]][] = [
    ['Brilliant', 'brilliant', ['brilliant']], ['Great', 'great', ['great']], ['Book', 'book', ['book']], ['Best', 'best', ['best']],
    ['Excellent', 'excellent', ['excellent']], ['Good', 'good', ['good']], ['Inaccuracy', 'inaccuracy', ['imprecise', 'inaccuracy']],
    ['Mistake', 'mistake', ['mistake']], ['Miss', 'miss', ['miss']], ['Blunder', 'blunder', ['blunder']],
  ]
  const TIP: Partial<Record<Rating, string>> = { excellent: 'As good as the best move', inaccuracy: 'Cost 5 to 20%', mistake: 'Cost 20 to 30%', blunder: 'Cost 30% or more', miss: 'A chance the other side gave and this side did not take', book: 'A move of a known opening' }
  const of = (c: 'w' | 'b', ks: Rating[]) => moves.flatMap((m, i) => (m.color === c && ks.includes(rated[i]) ? [i] : []))
  const table = $derived(ROWS.map(([name, kind, ks]) => ({ name, kind, at: sides.map(c => of(c, ks)) })))
  let last = $state(-1)
  function open(at: number[]) { last = at.find(i => i > last) ?? at[0]; onjump(last) }

  const acc = $derived(sides.map(c => (c === mine ? game.stats?.me : game.stats?.opp)?.accuracy ?? null))
  /** the analysis is still on its way */
  const waits = $derived(live && !game.stats && game.status !== 'error')
  const won = $derived(sides.map(c => (game.result === 'win') === (c === mine) && game.result !== 'draw'))

  // How strong the play looked: the level of the two players, moved by how far the accuracy is from what is usual in games of
  // this speed (measured over the player's own chess.com games, 1272 sides). One game says little, so it is rounded to 50
  const USUAL: Record<string, number> = { bullet: 78.4, blitz: 79.9, rapid: 81.4 }
  const level = $derived.by(() => { const e = [game.white_elo, game.black_elo].filter(Boolean); return e.length ? e.reduce((a, b) => a + b, 0) / e.length : null })
  const played = $derived(sides.map((c, i) => level == null || acc[i] == null || moves.filter(m => m.color === c).length < 10 ? null : Math.max(100, Math.min(3200, Math.round((level + (acc[i]! - (USUAL[game.time_class] ?? 81)) * 50) / 50) * 50))))

  // ---------------------------------------------------------------- the three parts of a game
  const pieces = (fen: string) => (fen.split(' ')[0].match(/[nbrq]/gi) ?? []).length
  const parts = $derived.by(() => {
    const end = moves.findIndex(m => pieces(m.fen) <= 6), from = end < 0 ? moves.length : end
    return ([['Opening', (i: number) => i < Math.min(20, from)], ['Middlegame', (i: number) => i >= 20 && i < from], ['Endgame', (i: number) => i >= from]] as const).map(([name, inside]) => ({
      name, each: sides.map(c => {
        const l = moves.filter((m, i) => m.color === c && inside(i)).map(m => m.loss as number)
        if (l.length < 3) return null
        const v = l.reduce((a, b) => a + b, 0) / l.length
        return { kind: v <= 1.5 ? 'best' : v <= 3 ? 'excellent' : v <= 5 ? 'good' : v <= 8 ? 'inaccuracy' : v <= 12 ? 'mistake' : 'blunder', tip: `${l.length} moves, ${v.toFixed(1)}% given away in each on average` }
      }),
    })).filter(p => p.each.some(Boolean))
  })
  const used = $derived(sides.map(c => { const t = moves.filter(m => m.color === c && m.spent != null); return t.length ? t.reduce((a, m) => a + m.spent, 0) : null }))
</script>

<div class="rep">
  <div class="r head"><span></span>{#each sides as c, i}<span class="p" class:won={won[i]}><span class="clip nm">{c === mine ? 'You' : player(c).name}</span><span class="pic"><Face player={player(c)} size={3.25} /></span></span>{/each}</div>
  {#snippet tiles(l: (string | number | null | undefined)[])}{#each sides as c, i}<b class="tile {c}">{#if waits}<span class="wait" role="img" aria-label="Being worked out"><i></i><i></i><i></i></span>{:else}{l[i] ?? '–'}{/if}</b>{/each}{/snippet}
  <div class="r" aria-busy={waits}><span>Accuracy</span>{@render tiles(acc.map(a => a?.toFixed(1)))}</div>
  <div class="grp">
    {#each table as t (t.kind)}<div class="r n" title={TIP[t.kind]}><span>{t.name}</span>
      {#each t.at as at, i}{#if i}<span class="mid"><Mark kind={t.kind} size="1.3rem" /></span>{/if}
        {#if at.length}<button class="c" aria-label="{t.name}, {sides[i] === mine ? 'you' : player(sides[i]).name}: {at.length}. Show them" aria-current={at.includes(cur) ? 'true' : undefined} onclick={() => open(at)}><b class="q-{t.kind}">{at.length}</b></button>{:else}<span class="c none">0</span>{/if}{/each}</div>{/each}
  </div>
  {#if waits ? moves.length >= 20 : played.some(x => x != null)}<div class="grp"><div class="r" title="An estimate from the accuracy, the speed of the game and both ratings. One game says little."><span>Played like</span>{@render tiles(played)}</div></div>{/if}
  <div class="grp">
    {#each live ? [] : parts as p (p.name)}<div class="r n"><span>{p.name}</span>{#each p.each as e}<span class="c" title={e?.tip}>{#if e}<Mark kind={e.kind} size="1.3rem" /><span class="sr">{e.kind}</span>{:else}<span class="none">–</span>{/if}</span>{/each}</div>{/each}
    {#if used.some(x => x != null)}<div class="r n"><span>Time used</span>{#each used as u}<span class="c time">{u == null ? '–' : clockText(Math.round(u), false)}</span>{/each}</div>{/if}
  </div>
</div>

<style>
  .rep { display: flex; flex-direction: column; gap: var(--s-2); max-width: 32rem; }
  .r { display: grid; grid-template-columns: minmax(0, 1fr) 5rem 2.25rem 5rem; align-items: center; justify-items: center; }
  .r > :first-child { justify-self: start; } .r > :last-child { grid-column: 4; }
  .n { min-height: 1.8125rem; }
  .grp { border-top: var(--hair) solid var(--line); padding-top: var(--s-2); }
  .p { display: flex; flex-direction: column; align-items: center; gap: 5px; width: 100%; } .nm { max-width: 6.5rem; font-size: var(--fs-sm); font-weight: 600; }
  .pic { border-radius: 0.65rem; } .won .pic { box-shadow: 0 0 0 2.5px rgb(93, 168, 62); }
  /* the tile has the colour of the pieces */
  .tile { width: 4rem; height: 2.125rem; display: grid; place-items: center; border-radius: var(--r); font-weight: 680; font-size: var(--fs-lg); }
  .tile.w { background: #fff; color: #1d1d1f; } .tile.b { background: #3a3a3e; color: #fff; }
  :global([data-mode='light']) .tile.w { box-shadow: 0 1px 3px rgba(var(--shade-rgb), 0.22); }
  .wait { display: flex; gap: 4px; } .wait i { width: 5px; height: 5px; border-radius: 50%; background: currentColor; opacity: 0.25; animation: wait 1.4s var(--soft) infinite; } .wait i:nth-child(2) { animation-delay: 0.18s; } .wait i:nth-child(3) { animation-delay: 0.36s; }
  @keyframes wait { 35% { opacity: 0.85; } 70% { opacity: 0.25; } }
  @media (prefers-reduced-motion: reduce) { .wait i { animation: none; } } :global([data-anim='off']) .wait i { animation: none; }
  .c { min-width: 3rem; min-height: 1.625rem; padding: 0; display: grid; place-items: center; } button.c { background: none; border-radius: 7px; }
  button.c:hover:not(:disabled) { background: var(--tint-2); } button.c b { color: rgb(var(--q)); font-weight: 700; font-size: var(--fs-lg); }
  :global([data-mode='light']) button.c b { color: color-mix(in oklab, rgb(var(--q)) 72%, black); }
  .mid { display: grid; } .none { color: var(--muted); opacity: 0.7; } .time { font-weight: 550; }
  @container side (max-width: 400px) { .r { grid-template-columns: minmax(0, 1fr) 4.25rem 1.75rem 4.25rem; } }
</style>
