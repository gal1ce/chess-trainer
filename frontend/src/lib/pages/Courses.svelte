<script lang="ts">
  import { onMount, untrack } from 'svelte'
  import OnBoard from '../board/OnBoard.svelte'
  import Icon from '../Icon.svelte'
  import Path from '../course/Path.svelte'
  import Lesson from '../course/Lesson.svelte'
  import Coach from '../course/Coach.svelte'
  import Options from '../course/Options.svelte'
  import { exploreOf, type Node } from '../review/explore.svelte'
  import { host, seat } from '../course/cast'
  import Mini from '../ui/Mini.svelte'
  import Range from '../ui/Range.svelte'
  import Tip from '../ui/Tip.svelte'
  import { band, branch, courses, front as ahead, gate, isKnown, knownLines, loadCourse, main, onward, reach, run, side, type Line, type Step, type Variation } from '../course/course.svelte'
  import { fmtSan } from '../format'
  import type { Rating } from '../rating'
  import { rise } from '../motion.svelte'
  import { mePlayer } from '../people.svelte'
  import { onControl, route, setQuery } from '../router.svelte'
  import { saveSettings, turn } from '../stores.svelte'
  import { prefs, setUi } from '../theme.svelte'
  import { START } from '../stage.svelte'

  /** One opening, from its first moves to its rare lines. The path and the variation at hand; a lesson takes the second column. */
  let { cid }: { cid: string } = $props()
  let picked = $state(route.query.v ?? '')
  onMount(() => { loadCourse(cid); return () => { if (run.kind) run.stop(false) } })
  const c = $derived(courses.v?.id === cid ? courses.v : null)
  const front = $derived(c ? ahead(c) : null), next = $derived(c ? onward(c) : null)
  const open = $derived(c ? reach(c) : 0)
  /** where the way goes on after a lesson: the variation a gate opened, else the next one open and not known */
  const onto = $derived(run.passed ? run.goal : front)
  const v = $derived((run.kind && run.kind !== 'met' ? run.task?.v : null) ?? c?.variations.find(x => x.id === picked) ?? next)
  const shut = $derived(!!c && !!v && c.variations.indexOf(v) > open)
  $effect(() => { setQuery({ c: cid, v: picked }) })

  const lines = $derived(c?.variations.flatMap(x => x.lines) ?? [])
  const known = $derived(lines.filter(l => l.known).length)
  const due = $derived(c?.variations.flatMap(x => x.lines.filter(l => l.tried && l.due).map(l => ({ v: x, l }))) ?? [])
  /** what comes next here: the main lines, and when they are known the side replies */
  const oft = (l: Line) => l.moves[l.also!].also ?? 0
  const rest = $derived(v ? side(v).filter(l => !l.known).sort((a, b) => oft(b) - oft(a)) : [])
  const todo = $derived(!v ? [] : isKnown(v) ? rest.slice(0, 8) : main(v).filter(l => !l.known))
  /** the side replies by the move they answer: "I push this pawn, and what if they take it?" */
  const asides = $derived.by(() => {
    const by = new Map<string, { at: number; ms: Step[]; ls: Line[] }>()
    for (const l of v ? side(v) : []) {
      const k = l.moves.slice(0, l.also!).map(m => m.uci).join(' ')
      if (!by.has(k)) by.set(k, { at: l.also!, ms: l.moves.slice(0, l.also!), ls: [] })
      by.get(k)!.ls.push(l)
    }
    return [...by.values()].sort((a, b) => a.at - b.at).map(a => ({ ...a, ls: a.ls.sort((x, y) => oft(y) - oft(x)) }))
  })
  const often = (n: number) => n >= 50 ? 'Most play this' : n >= 30 ? '1 in 3 games' : n >= 22 ? '1 in 4 games' : n >= 3 ? `1 in ${Math.round(100 / n)} games` : 'Rare'
  const no = (p: number) => `${Math.floor(p / 2) + 1}${p % 2 ? '…' : '.'}\u00a0`
  const asks = $derived(c && v ? gate(c, v).length : 0)
  const learn = (x: Variation, ls: Line[]) => run.start('learn', ls.map(l => ({ v: x, l })))
  const test = (x: Variation) => run.start('test', x.lines.filter(l => l.also == null || l.tried).map(l => ({ v: x, l })))
  function goOn() { const n = onto; run.stop(); if (n) picked = n.id }
  /** the moves that tell a line from the ones before it */
  function own(x: Variation, l: Line) {
    const from = Math.max(0, x.lines.indexOf(l) ? branch(x, l) : x.key - 1)
    return l.moves.slice(from, from + 5).map((m, i) => { const p = from + i; return (p % 2 === 0 ? `${p / 2 + 1}.\u00a0` : i ? '' : `${(p + 1) / 2}…\u00a0`) + fmtSan(m.san, prefs.v.notation) }).join(' ')
  }
  async function setRange(met_min: number, met_max: number) {
    rangeErr = ''
    const was = { min: c!.min, max: c!.max }
    Object.assign(courses.v!, { min: met_min, max: met_max })      // at once: the other end may be changed before the answer is here
    try { await saveSettings({ met_min, met_max }); await loadCourse(cid) } catch (e) { rangeErr = (e as Error).message; Object.assign(courses.v!, was) }
  }
  let rangeErr = $state('')
  /** who sits across: in a round the person who really played the move, else the one of this part */
  const them = $derived.by(() => {
    if (!c || !v) return null
    const color = c.side === 'w' ? 'b' as const : 'w' as const, w = run.kind === 'met' ? run.reply?.who : null
    if (w) return { name: w.name, rating: w.elo, color, site: w.site ? w.name : undefined }
    return run.kind === 'met' ? { name: 'Your opponents', rating: band(c), color, anon: true } : seat(host(v.stage), color)
  })
  const last = $derived(run.kind ? run.view.at(-1)?.uci : v?.last)
  const hint = $derived(run.shown)

  // Stockfish looks at the moves of a lesson as they are played, for their signs and the win chance
  const ex = exploreOf('courses')
  let node = $state.raw<Node | null>(null)
  $effect(() => {
    const ms = run.kind ? run.moves : [], want = prefs.v.courseRating || (prefs.v.courseBar && prefs.v.showBar), still = run.kind ? '' : v?.fen
    untrack(() => {
      if (want && still) ex.see(still)
      let x: Node | null = want && run.kind ? ex.root(0, START, 0) : null
      for (const m of ms) x = x && ex.add(x, m.san)
      node = x
    })
  })
  /** the one on the board, which may be an earlier one */
  const here = $derived.by(() => { let x = node; while (x?.up && x.ply > run.view.length) x = x.up; return x })
  $effect(() => { const x = here; if (x) untrack(() => ex.open(x)) })
  const signs = $derived.by(() => {
    const out: (Rating | null)[] = []
    if (prefs.v.courseRating) for (let x = node; x?.up; x = x.up) out[x.ply - 1] = ex.cost(x)?.rated ?? null
    return out
  })
  const chance = (fen: string) => { const l = ex.seen[fen]; return !l ? null : fen.split(' ')[1] === c!.side ? l.wp : 100 - l.wp }
  const bar = $derived.by(() => {
    if (!prefs.v.courseBar || !c) return null
    if (!run.kind) return { now: v ? chance(v.fen) : null }
    // a move that has not been looked at yet: the bar waits where it was
    let x = here
    while (x?.up && chance(x.fen) == null) x = x.up
    return x ? { now: chance(x.fen), was: x === here && x.up ? chance(x.up.fen) : undefined } : { now: null }
  })
  /** the path can be put away, in a lesson and outside; it stays so until it is asked for again */
  const path = $derived(prefs.v.coursePath)
  const toggle = () => turn(() => setUi({ coursePath: !path }))
  function onkey(e: KeyboardEvent) {
    const t = e.target as HTMLElement
    if (['INPUT', 'TEXTAREA', 'SELECT'].includes(t?.tagName) || e.ctrlKey || e.metaKey || e.altKey || document.querySelector('.jump, .menu')) return
    if (e.key.toLowerCase() === 'p') toggle()
    else if (!run.kind) { if (e.key !== 'Enter' || onControl(e) || !v) return; shut ? run.knock(v) : learn(v, todo.length ? todo : main(v)) }
    else if (e.key === 'Enter' && !onControl(e)) { if (run.over) goOn(); else run.forward() }
    else if (e.key === 'ArrowRight') { if (run.at != null) run.look(run.at + 1); else if (run.kind !== 'met' && run.phase === 'watch' && !run.rest) run.forward() }
    else if (e.key === 'ArrowLeft') run.look(run.view.length - 1)
    else if (e.key === 'Home') run.look(0)
    else if (e.key === 'End') run.look(run.moves.length)
    else if (e.key.toLowerCase() === 'h') run.help()
    else if (e.key.toLowerCase() === 'w') run.ask()
    else return
    e.preventDefault()
  }
</script>

<svelte:window onkeydown={onkey} />
<OnBoard fen={run.kind ? run.fen : v?.fen ?? START} orientation={c?.side ?? 'w'} lastMove={last ? [last.slice(0, 2), last.slice(2, 4)] : null} sound={!!run.kind}
  movable={run.canMove ? run.side : 'none'} onmove={(m) => run.move(m)}
  marks={hint ? [{ sq: hint.uci.slice(0, 2), kind: 'hint' }] : []} arrows={hint?.all ? [{ from: hint.uci.slice(0, 2), to: hint.uci.slice(2, 4), kind: 'hint' }] : []}
  rating={run.kind ? signs[run.view.length - 1] ?? null : null} {bar} top={them} bottom={c ? mePlayer(c.side) : null} />

{#snippet shelf()}<Tip text={path ? 'Hide the path' : 'Show the path'} keys="P">{#snippet children(props)}<button {...props} class="small quiet" aria-expanded={path} onclick={toggle}><Icon name={path ? 'close' : 'path'} size={path ? 13 : 16} /> {path ? 'Hide' : 'Path'}</button>{/snippet}</Tip>{/snippet}
{#snippet tools()}<Options />{#if !path}{@render shelf()}{/if}{/snippet}
{#snippet all()}<a class="btn quiet small icon" href="#/courses" aria-label="All courses" title="All courses"><Icon name="prev" size={16} /></a>{/snippet}
{#snippet review()}{#if due.length && !run.kind}<button class="small" onclick={() => run.start('test', due)}>Review {due.length} due</button>{/if}{/snippet}

<div class="two pathpage" class:running={!!run.kind} class:solo={!path && !!c}>
  {#if path || !c}
  <section class="sec map" aria-label="The course">
    <div class="sec-head">
      <div class="row">{@render all()}<h1>{c?.name ?? 'Course'}</h1><span class="spacer"></span>
        {@render review()}{#if c}{@render shelf()}{/if}</div>
      {#if c}<p class="muted">{known ? `${known} of ${lines.length} lines known.` : `${c.chapters.length} chapters, ${c.variations.length} variations, ${lines.length} lines.`} A chapter for each thing they can play.</p>{/if}
    </div>
    {#if c && v}<Path course={c} at={v.id} onpick={(id) => (picked = id)} locked={!!run.kind} />
    {:else if courses.err}<div class="sec-body"><p class="err" role="alert">The course could not be loaded: {courses.err}</p><p class="muted">Restart run.sh if the app was just updated.</p><div><button onclick={() => loadCourse(cid)}>Try again</button></div></div>{/if}
  </section>
  {/if}

  {#if c && v}
    {#if run.kind}<Lesson ongoon={goOn} {onto} {tools} {signs} />
    {:else}
      <section class="sec var" aria-label="Variation">
        {#key v.id}
        <div class="sec-head" in:rise={{ y: 8, ms: 320 }}>
          <div class="row">{#if !path}{@render all()}{/if}<h2 class="vn">{v.name}</h2><span class="spacer"></span>{#if !path}{@render review()}{/if}{@render tools()}</div>
          <div class="says"><Coach key={v.id}><p>{v.about}{#if v.other}{' '}Here you play other moves than in the rest of the course.{/if}</p>
            <p>{#if v.met.n}You met this in <b>{v.met.n}</b> game{v.met.n === 1 ? '' : 's'} ({band(c)}) and won {v.met.w}.{:else}It has not come up in your games yet ({band(c)}).{/if}</p>
            {#if shut}<p>It opens after {c.variations[c.variations.indexOf(v) - 1].name}. Or show me that you know the way there: {asks} line{asks === 1 ? '' : 's'} from memory.</p>{/if}</Coach></div>
          <div class="acts">
            {#if shut}<button class="primary big" onclick={() => { if (front) picked = front.id }}>Go to {front?.name}</button>
            <button onclick={() => run.knock(v)}>I know the way <kbd>↵</kbd></button>
            {:else}
            <button class="primary big" onclick={() => learn(v, todo.length ? todo : main(v))}>{isKnown(v) && todo.length ? (rest.length > 8 ? `Learn side replies, ${todo.length} of ${rest.length}` : 'Learn the side replies') : todo.length === main(v).length ? 'Learn it' : todo.length ? 'Go on learning' : 'Go through it again'} <kbd>↵</kbd></button>
            <button onclick={() => test(v)}>I know it, test me</button>{/if}
          </div>
        </div>
        <div class="sec-body lines" in:rise={{ y: 8, ms: 320, delay: 40 }}>
          <div><h3>{main(v).length === 1 ? 'The line' : `${main(v).length} lines`}{#if knownLines(v)}<span class="muted cnt">{knownLines(v)} known</span>{/if}</h3>
            <div class="ls">{#each main(v) as l (l.id)}<button class="ln" disabled={shut} onclick={() => learn(v, [l])} aria-label="Learn {own(v, l)}{l.known ? ', known' : ''}"><span class="pic"><Mini fen={l.fen} orientation={c.side} last={l.moves.at(-1)!.uci} />{#if l.known}<span class="st"><Icon name="check" size={9} /></span>{/if}</span><span class="mv">{own(v, l)}</span>{#if l.tried && l.due}<span class="muted small">Due again</span>{/if}</button>{/each}</div>
          </div>
          {#if asides.length}<div class="asides"><h3>What if they play something else?</h3>
            {#each asides as a (a.ls[0].id)}<div class="aside"><p class="muted">After {a.at > 1 ? `${no(a.at - 2)}${fmtSan(a.ms[a.at - 2].san, prefs.v.notation)} ` : ''}{(a.at - 1) % 2 && a.at > 1 ? '' : no(a.at - 1)}{fmtSan(a.ms[a.at - 1].san, prefs.v.notation)}</p>
              {#each a.ls as l (l.id)}<button class="ask" disabled={shut} onclick={() => learn(v, [l])} aria-label="Learn {own(v, l)}{l.known ? ', known' : ''}"><b>{no(a.at)}{fmtSan(l.moves[a.at].san, prefs.v.notation)}</b><span class="then">{l.moves.slice(a.at + 1, a.at + 5).map((m, i) => ((a.at + i) % 2 ? no(a.at + 1 + i) : '') + fmtSan(m.san, prefs.v.notation)).join(' ')}</span>{#if l.known}<span class="yes"><Icon name="check" size={9} /></span>{:else}<small class="muted">{l.tried && l.due ? 'Due again' : often(l.moves[a.at].also!)}</small>{/if}</button>{/each}
            </div>{/each}</div>{/if}
        </div>
        {/key}
        <div class="sec-foot met">
          <h2>What your opponents really play</h2>
          <p class="muted">They answer the way people answered in your own games, as often as they did. Find the best reply each time.{#if !c.lichess}{' '}Where you have few games, a <a href="#/settings?part=games">Lichess key</a> fills in with players of that level.{/if}</p>
          <Range min={c.min} max={c.max} side={c.side} onchange={setRange} />
          {#if rangeErr}<p class="err small" role="alert">{rangeErr}</p>{/if}
          <div class="acts"><button onclick={() => run.meet()}><Icon name="play" size={14} /> Play against them</button></div>
        </div>
      </section>
    {/if}
  {/if}
</div>

<style>
  .map { overflow: hidden; }
  .row > .icon { margin-left: -0.5rem; }
  .vn { font-size: var(--fs-2xl); } .says { padding-top: var(--s-2); }
  .sec-head .acts { padding-top: var(--s-2); }
  .cnt { font-weight: 400; margin-left: 0.6em; }
  .ls { display: grid; grid-template-columns: repeat(auto-fill, minmax(9.5rem, 1fr)); gap: var(--s-2); margin: var(--s-2) -0.5rem 0; }
  .ln { flex-direction: column; align-items: stretch; justify-content: flex-start; gap: var(--s-2); padding: 0.5rem; background: none; white-space: normal; text-align: left; font-weight: 500; font-size: var(--fs-sm); line-height: 1.4; }
  .ln:hover:not(:disabled) { background: var(--tint-2); } .pic { position: relative; }
  .st { position: absolute; top: -0.35rem; right: -0.35rem; width: 1.125rem; height: 1.125rem; border-radius: 50%; display: grid; place-items: center; background: rgb(93, 168, 62); color: #fff; }
  .asides { padding-top: var(--s-4); } .aside { padding-top: var(--s-3); }
  .ask { display: grid; grid-template-columns: 5.5rem minmax(0, 1fr) auto; align-items: center; gap: var(--s-3); width: calc(100% + 1.25rem); margin: 0 -0.625rem; padding: 0.35rem 0.625rem; min-height: 2.25rem; background: none; text-align: left; font-weight: 400; white-space: normal; }
  .ask:hover:not(:disabled) { background: var(--tint-2); } .ask b { font-weight: 620; } .then { color: var(--muted); } .ask small { font-size: var(--fs-sm); }
  .yes { width: 1.125rem; height: 1.125rem; border-radius: 50%; display: grid; place-items: center; background: rgb(93, 168, 62); color: #fff; }
  .met { position: relative; display: flex; flex-direction: column; gap: var(--s-2); padding-top: var(--in); }
  .met::before { content: ''; position: absolute; top: 0; left: var(--in); right: var(--in); border-top: var(--hair) solid var(--line); }
  .met p { max-width: 60ch; text-wrap: pretty; } .met .acts { padding-top: var(--s-1); }
  .met :global(.range) { margin-top: var(--s-2); } .solo .met :global(.range) { max-width: 36rem; }
  .lines { flex: 0 1 auto; }
  .pathpage.solo { grid-template-columns: minmax(0, 1fr); }
  /* one under the other there is no room for a list that scrolls by itself: the whole part scrolls */
  @container side (max-width: 739px) { .var { overflow: auto; scrollbar-width: none; } .var > * { flex: none; } .lines { overflow: visible; } .pathpage { grid-template-rows: minmax(0, 1fr) minmax(0, 1.2fr); } .running .map { display: none; } .running, .pathpage.solo { grid-template-rows: minmax(0, 1fr); } }
  @media (max-width: 820px), (max-aspect-ratio: 1/1) { .map { height: 30rem; } }
</style>
