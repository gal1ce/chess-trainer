<script lang="ts" module>
  /** the ended game whose card has been put away */
  let away = $state('')
</script>

<script lang="ts">
  import { onMount } from 'svelte'
  import { api } from '../api'
  import Rating from '../board/Rating.svelte'
  import Coach from '../course/Coach.svelte'
  import Icon from '../Icon.svelte'
  import { fmtSan } from '../format'
  import { rise } from '../motion.svelte'
  import { rateAll, type Rating as Kind } from '../rating'
  import { boardRect, stage, type Player } from '../stage.svelte'
  import { prefs } from '../theme.svelte'
  import Face from '../ui/Face.svelte'
  import Mark from '../ui/Mark.svelte'
  import { first, highlights, NAMES, verdict, type Result } from './verdict'

  /** How the game ended, over the middle of the board: the score, the new rating, three kinds of moves worth telling and a word from the coach.
   *  The numbers come once the game is analysed. It goes with ×, Esc, a click beside it or a look back at the moves. */
  let { id, result, how, me, them, saved, looking, acts, rated, early = null }: {
    id: string; result: Result; how: string; me: Player; them: Player; /** the game among the others */ saved: string | null; /** an older position is on the board */ looking: boolean
    /** what can be done next, beside the review */ acts: { l: string; f: () => void; off?: boolean }[]; /** on Lichess: whether it counts for the rating */ rated?: boolean
    /** the signs of all moves, where they were given while playing: then nobody waits for them */ early?: Kind[] | null
  } = $props()
  let at = $state<{ x: number; y: number; w: number } | null>(null), ready = $state(false), box: HTMLElement | undefined = $state()
  let moves = $state.raw<any[]>([]), signs = $state.raw<Kind[]>([]), acc = $state<number | null>(null), failed = $state(false)
  let shut = $state(false)
  const close = () => { shut = true }
  // it is remembered under the name of the game, which may come after it was put away
  $effect(() => { if (shut && id) away = id })
  const open = $derived(ready && !shut && (!id || away !== id) && !!at)
  onMount(() => {
    // the last move is seen first
    const t = setTimeout(() => (ready = true), 650)
    const place = () => { const r = boardRect(); at = r?.width ? { x: r.left + r.width / 2, y: r.top + r.height / 2, w: r.width } : null }
    place()
    const ro = new ResizeObserver(place)
    if (stage.el) ro.observe(stage.el)
    addEventListener('resize', place); addEventListener('scroll', place, true)
    return () => { clearTimeout(t); ro.disconnect(); removeEventListener('resize', place); removeEventListener('scroll', place, true) }
  })
  $effect(() => { if (looking && ready) close() })
  $effect(() => {
    const s = saved
    if (!s) return
    let on = true, t = 0, n = 0
    const ask = async () => {
      try {
        const g = await api.get<any>(`/api/games/${s}?peek=1`)
        if (!on) return
        if (g.status === 'done') { signs = rateAll(g.moves); acc = g.stats?.me?.accuracy ?? null; moves = g.moves; return }
        if (g.status === 'error') { failed = true; return }
      } catch { /* the next game may have begun: then nothing is told about this one */ }
      if (on && ++n < 120) t = window.setTimeout(ask, 1000)
      else if (on) failed = true
    }
    ask()
    return () => { on = false; clearTimeout(t) }
  })
  const mine = $derived(me.color), known = $derived(moves.length > 0), waits = $derived(!known && !early && !failed && result !== 'none')
  const three = $derived(known ? highlights(moves, signs, mine) : early ? highlights(early.map((_, i) => ({ color: i % 2 ? 'b' : 'w' })), early, mine) : [])
  const words = $derived(known ? verdict(moves, signs, mine, result, how, them.name, acc, (s) => fmtSan(s, prefs.v.notation)) : first(result, how, stageMoves()))
  /** how long the game was, as far as the position tells */
  function stageMoves() { const f = stage.p.fen.split(' '); return (+f[5] - 1) * 2 + (f[1] === 'b' ? 1 : 0) }
  const title = $derived({ win: 'You won', loss: 'You lost', draw: 'Draw', none: 'Game aborted' }[result])
  const score = $derived(result === 'win' ? ['1', '0'] : result === 'loss' ? ['0', '1'] : ['½', '½'])
  function onkey(e: KeyboardEvent) { if (open && e.key === 'Escape' && !document.querySelector('.menu, .card, .jump')) { e.preventDefault(); e.stopPropagation(); close() } }
  function ondown(e: PointerEvent) { if (open && box && !box.contains(e.target as Node) && stage.el?.contains(e.target as Node)) close() }
  /** on the page itself: a panel that moves while it opens would carry the card with it */
  function out(el: HTMLElement) { document.body.append(el); return { destroy: () => el.remove() } }
</script>

<svelte:window onkeydowncapture={onkey} onpointerdowncapture={ondown} />

{#if open && at}
  <div class="hold" use:out style:left="{at.x}px" style:top="{at.y}px" style:width="{Math.min(416, at.w - 16)}px">
    <div class="end {result}" role="dialog" aria-label="{title} {how}" bind:this={box} in:rise={{ y: 14, ms: 340 }}>
      <button class="quiet icon small x" onclick={close} aria-label="Close"><Icon name="close" size={15} /></button>
      <div class="top">
        <span class="p" class:won={result === 'win'}><Face player={me} size={3.75} /></span>
        <div class="mid"><h2>{title}</h2><p class="muted">{how}</p></div>
        <span class="p" class:won={result === 'loss'}><Face player={them} size={3.75} /></span>
      </div>
      {#if result !== 'none'}
        <div class="sum"><span class="pts" aria-hidden="true">{score[0]}</span>
          {#if rated && me.rating}<span class="elo"><Rating player={me} /></span>{:else}<span class="muted small">{rated === false ? 'Casual game' : ''}</span>{/if}
          <span class="pts" aria-hidden="true">{score[1]}</span></div>
        {#if waits || three.length}<div class="three" aria-busy={waits}>
          {#if waits}{#each [0, 1, 2] as i}<div class="k"><i class="gap" style:--i={i}></i><b class="gap n" style:--i={i}></b></div>{/each}
          {:else}{#each three as k, i (k.kind)}<div class="k" in:rise={{ y: 8, ms: 320, delay: i * 90 }}><Mark kind={k.kind} size="2.125rem" /><span><b>{k.n}</b><span class="muted small">{NAMES[k.kind]![k.n === 1 ? 0 : 1]}</span></span></div>{/each}{/if}
        </div>{/if}
      {/if}
      <Coach key={words} mood={result === 'win' && known ? 'yes' : ''}>{words}</Coach>
      <div class="do">
        {#if saved}<a class="btn primary big" href="#/game/{saved}">Review this game <kbd>↵</kbd></a>{/if}
        <div class="row2">{#each acts as a (a.l)}<button onclick={() => { close(); a.f() }} disabled={a.off}>{a.l}</button>{/each}</div>
      </div>
    </div>
  </div>
{/if}

<style>
  .hold { position: fixed; z-index: 60; translate: -50% -50%; }
  .end { position: relative; display: flex; flex-direction: column; gap: var(--s-4); padding: var(--s-5); border-radius: calc(var(--r-lg) + 6px); background: var(--raised); box-shadow: var(--float); }
  .x { position: absolute; top: 0.5rem; right: 0.5rem; z-index: 1; }
  .top { display: grid; grid-template-columns: auto minmax(0, 1fr) auto; align-items: center; gap: var(--s-3); padding: var(--s-3) var(--s-4) 0; text-align: center; } .mid { min-width: 0; } h2 { font-size: 1.75rem; font-weight: 700; line-height: 1.2; letter-spacing: -0.015em; } p { margin: 0; } .mid p::first-letter { text-transform: uppercase; }
  .p { border-radius: 0.75rem; } .won { box-shadow: 0 0 0 3px var(--c-win); }
  /* the points stand under the two pictures, the rating between them */
  .sum { display: grid; grid-template-columns: 3.75rem minmax(0, 1fr) 3.75rem; align-items: center; padding: 0 var(--s-4); margin-top: calc(-1 * var(--s-2)); text-align: center; } .pts { font-size: var(--fs-xl); font-weight: 650; color: var(--muted); }
  .elo { font-size: 1.5rem; font-weight: 680; line-height: 1.2; display: inline-flex; justify-content: center; align-items: baseline; gap: 0.4rem; } .elo :global(b) { font-size: var(--fs-lg); }
  .three { display: grid; grid-auto-flow: column; grid-auto-columns: minmax(0, 1fr); padding: var(--s-3) 0; border-block: var(--hair) solid var(--line); }
  .k { display: flex; align-items: center; justify-content: center; gap: 0.6rem; min-height: 2.75rem; } .k > span:last-child { display: flex; flex-direction: column; line-height: 1.2; } .k b { font-size: var(--fs-xl); font-weight: 680; }
  .gap { display: block; width: 2.125rem; height: 2.125rem; border-radius: 50%; background: var(--tint-2); animation: thinking 1.1s ease-in-out calc(var(--i) * 160ms) infinite alternate; } .gap.n { width: 2.25rem; height: 1.1rem; border-radius: 6px; }
  .do { display: flex; flex-direction: column; gap: 6px; } .do .big { width: 100%; } .row2 { display: grid; grid-auto-flow: column; grid-auto-columns: minmax(0, 1fr); gap: 6px; }
  .end :global(.coach) { min-height: 4.75rem; } .end :global(.words) { font-size: var(--fs-md, 1rem); }
  @media (max-width: 480px) { .end { padding: var(--s-4); gap: var(--s-3); } }
</style>
