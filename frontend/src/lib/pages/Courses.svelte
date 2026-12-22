<script lang="ts">
  import { onMount } from 'svelte'
  import OnBoard from '../board/OnBoard.svelte'
  import Icon from '../Icon.svelte'
  import Path from '../course/Path.svelte'
  import Lesson from '../course/Lesson.svelte'
  import Coach from '../course/Coach.svelte'
  import { host, seat } from '../course/cast'
  import Mini from '../ui/Mini.svelte'
  import Pick from '../ui/Pick.svelte'
  import Range from '../ui/Range.svelte'
  import Tip from '../ui/Tip.svelte'
  import { band, branch, courses, isDue, gate, isKnown, knownLines, loadCourse, reach, run, type Line, type Variation } from '../course/course.svelte'
  import { fmtSan } from '../format'
  import { rise } from '../motion.svelte'
  import { mePlayer } from '../people.svelte'
  import { onControl, route, setQuery } from '../router.svelte'
  import { saveSettings, turn } from '../stores.svelte'
  import { prefs, setUi } from '../theme.svelte'
  import { START } from '../stage.svelte'

  /** One opening, from its first moves to its rare lines. The path and the variation at hand; a lesson takes the second column. */
  let cid = $state(route.query.c ?? '')
  let picked = $state(route.query.v ?? '')
  onMount(() => { loadCourse(cid); return () => { if (run.kind) run.stop() } })
  const c = $derived(courses.v)
  // where to go on: what is due, else the first variation not known yet
  const front = $derived(c ? c.variations.slice(0, reach(c) + 1).findLast(v => !isKnown(v)) ?? c.variations[0] : null)
  const next = $derived(c?.variations.find(isDue) ?? front)
  const open = $derived(c ? reach(c) : 0)
  /** where the way goes on after a lesson: the variation a gate opened, else the next one open and not known */
  const onto = $derived(run.passed ? run.goal : front)
  const v = $derived((run.kind && run.kind !== 'met' ? run.task?.v : null) ?? c?.variations.find(x => x.id === picked) ?? next)
  const shut = $derived(!!c && !!v && c.variations.indexOf(v) > open)
  $effect(() => { setQuery({ c: cid, v: picked }) })

  const lines = $derived(c?.variations.flatMap(x => x.lines) ?? [])
  const known = $derived(lines.filter(l => l.known).length)
  const due = $derived(c?.variations.flatMap(x => x.lines.filter(l => l.tried && l.due).map(l => ({ v: x, l }))) ?? [])
  const todo = $derived(v ? v.lines.filter(l => !l.known) : [])
  const asks = $derived(c && v ? gate(c, v).length : 0)
  const learn = (x: Variation, ls: Line[]) => run.start('learn', ls.map(l => ({ v: x, l })))
  const test = (x: Variation) => run.start('test', x.lines.map(l => ({ v: x, l })))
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
    try { await saveSettings({ met_min, met_max }); await loadCourse(c?.id) } catch (e) { rangeErr = (e as Error).message; Object.assign(courses.v!, was) }
  }
  let rangeErr = $state('')
  /** who sits across: in a round the person who really played the move, else the one of this part */
  const them = $derived.by(() => {
    if (!c || !v) return null
    const color = c.side === 'w' ? 'b' as const : 'w' as const, w = run.kind === 'met' ? run.reply?.who : null
    if (w) return { name: w.name, rating: w.elo, color, site: w.site ? w.name : undefined }
    return run.kind === 'met' ? { name: 'Your opponents', rating: band(c), color, anon: true } : seat(host(v.stage), color)
  })
  const last = $derived(run.kind ? run.moves.at(-1)?.uci : v?.last)
  const hint = $derived(run.shown)
  /** the path can be put away, in a lesson and outside; it stays so until it is asked for again */
  const path = $derived(prefs.v.coursePath)
  const toggle = () => turn(() => setUi({ coursePath: !path }))
  function onkey(e: KeyboardEvent) {
    const t = e.target as HTMLElement
    if (['INPUT', 'TEXTAREA', 'SELECT'].includes(t?.tagName) || e.ctrlKey || e.metaKey || e.altKey || document.querySelector('.jump, .menu')) return
    if (e.key.toLowerCase() === 'p') toggle()
    else if (!run.kind) { if (e.key !== 'Enter' || onControl(e) || !v) return; shut ? run.knock(v) : learn(v, todo.length ? todo : v.lines) }
    else if (e.key === 'Enter' && !onControl(e)) { if (run.over) goOn(); else run.forward() }
    else if (e.key === 'ArrowRight') { if (run.phase === 'watch' && !run.rest) run.forward() }
    else if (e.key === 'ArrowLeft') { if (run.kind !== 'met') run.back() }
    else if (e.key.toLowerCase() === 'h') run.help()
    else return
    e.preventDefault()
  }
</script>

<svelte:window onkeydown={onkey} />
<OnBoard fen={run.kind ? run.fen : v?.fen ?? START} orientation={c?.side ?? 'w'} lastMove={last ? [last.slice(0, 2), last.slice(2, 4)] : null} sound={!!run.kind}
  movable={run.canMove ? run.side : 'none'} onmove={(m) => run.move(m)}
  marks={hint ? [{ sq: hint.uci.slice(0, 2), kind: 'hint' }] : []} arrows={hint?.all ? [{ from: hint.uci.slice(0, 2), to: hint.uci.slice(2, 4), kind: 'hint' }] : []}
  top={them} bottom={c ? mePlayer(c.side) : null} />

{#snippet shelf()}<Tip text={path ? 'Hide the path' : 'Show the path'} keys="P">{#snippet children(props)}<button {...props} class="small quiet" aria-expanded={path} onclick={toggle}><Icon name={path ? 'close' : 'path'} size={path ? 13 : 16} /> {path ? 'Hide' : 'Path'}</button>{/snippet}</Tip>{/snippet}
{#snippet others()}{#if courses.list.length > 1}<Pick small label="Course" options={courses.list.map(x => ({ value: x.id, label: x.name }))} value={c?.id ?? ''} onchange={(x) => { if (run.kind) run.stop(); cid = x; picked = ''; loadCourse(x) }} />{/if}{/snippet}
{#snippet review()}{#if due.length && !run.kind}<button class="small" onclick={() => run.start('test', due)}>Review {due.length} due</button>{/if}{/snippet}

<div class="two pathpage" class:running={!!run.kind} class:solo={!path && !!c}>
  {#if path || !c}
  <section class="sec map" aria-label="The course">
    <div class="sec-head">
      <div class="row"><h1 class:sr={courses.list.length > 1 && !!c}>{c?.name ?? 'Courses'}</h1>{#if c}<div class="which">{@render others()}</div>{/if}<span class="spacer"></span>
        {@render review()}{#if c}{@render shelf()}{/if}</div>
      {#if c}<p class="muted">{known ? `${known} of ${lines.length} lines known.` : `${c.variations.length} variations, ${lines.length} lines.`} Finish one and the next opens.</p>{/if}
    </div>
    {#if c && v}<Path course={c} at={v.id} onpick={(id) => (picked = id)} locked={!!run.kind} />
    {:else if courses.err}<div class="sec-body"><p class="err" role="alert">The course could not be loaded: {courses.err}</p><p class="muted">Restart run.sh if the app was just updated.</p><div><button onclick={() => loadCourse(cid)}>Try again</button></div></div>{/if}
  </section>
  {/if}

  {#if c && v}
    {#if run.kind}<Lesson ongoon={goOn} {onto} tools={path ? undefined : shelf} />
    {:else}
      <section class="sec var" aria-label="Variation">
        {#key v.id}
        <div class="sec-head" in:rise={{ y: 8, ms: 320 }}>
          <div class="row"><h2 class="vn">{v.name}</h2>{#if !path}<span class="spacer"></span>{@render others()}{@render review()}{@render shelf()}{/if}</div>
          <div class="says"><Coach key={v.id}><p>{v.about}{#if v.other}{' '}Here you play other moves than in the rest of the course.{/if}</p>
            <p>{#if v.met.n}You met this in <b>{v.met.n}</b> game{v.met.n === 1 ? '' : 's'} ({band(c)}) and won {v.met.w}.{:else}It has not come up in your games yet ({band(c)}).{/if}</p>
            {#if shut}<p>It opens after {c.variations[c.variations.indexOf(v) - 1].name}. Or show me that you know the way there: {asks} line{asks === 1 ? '' : 's'} from memory.</p>{/if}</Coach></div>
          <div class="acts">
            {#if shut}<button class="primary big" onclick={() => { if (front) picked = front.id }}>Go to {front?.name}</button>
            <button onclick={() => run.knock(v)}>I know the way <kbd>↵</kbd></button>
            {:else}
            <button class="primary big" onclick={() => learn(v, todo.length ? todo : v.lines)}>{todo.length === v.lines.length ? 'Learn it' : todo.length ? 'Go on learning' : 'Go through it again'} <kbd>↵</kbd></button>
            <button onclick={() => test(v)}>I know it, test me</button>{/if}
          </div>
        </div>
        <div class="sec-body lines" in:rise={{ y: 8, ms: 320, delay: 40 }}>
          <div><h3>{v.lines.length === 1 ? 'The line' : `${v.lines.length} lines`}{#if knownLines(v)}<span class="muted cnt">{knownLines(v)} known</span>{/if}</h3>
            <div class="ls">{#each v.lines as l (l.id)}<button class="ln" disabled={shut} onclick={() => learn(v, [l])} aria-label="Learn {own(v, l)}{l.known ? ', known' : ''}"><span class="pic"><Mini fen={l.fen} orientation={c.side} last={l.moves.at(-1)!.uci} />{#if l.known}<span class="st"><Icon name="check" size={9} /></span>{/if}</span><span class="mv">{own(v, l)}</span>{#if l.tried && l.due}<span class="muted small">Due again</span>{/if}</button>{/each}</div>
          </div>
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
  /* the name of the course is where another one is chosen */
  .which { min-width: 0; margin: -0.1875rem 0 -0.1875rem -0.625rem; } .which :global(.pick) { padding: 0 0.625rem; min-height: 2.25rem; background: none; box-shadow: none; font-size: var(--fs-2xl); font-weight: 640; font-stretch: 104%; letter-spacing: -0.02em; }
  .which :global(.pick:hover), .which :global(.pick[aria-expanded='true']) { background: var(--tint-2); }
  .vn { font-size: var(--fs-2xl); } .says { padding-top: var(--s-2); }
  .sec-head .acts { padding-top: var(--s-2); }
  .cnt { font-weight: 400; margin-left: 0.6em; }
  .ls { display: grid; grid-template-columns: repeat(auto-fill, minmax(9.5rem, 1fr)); gap: var(--s-2); margin: var(--s-2) -0.5rem 0; }
  .ln { flex-direction: column; align-items: stretch; justify-content: flex-start; gap: var(--s-2); padding: 0.5rem; background: none; white-space: normal; text-align: left; font-weight: 500; font-size: var(--fs-sm); line-height: 1.4; }
  .ln:hover:not(:disabled) { background: var(--tint-2); } .pic { position: relative; }
  .st { position: absolute; top: -0.35rem; right: -0.35rem; width: 1.125rem; height: 1.125rem; border-radius: 50%; display: grid; place-items: center; background: rgb(93, 168, 62); color: #fff; }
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
