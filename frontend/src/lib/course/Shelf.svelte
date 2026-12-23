<script module lang="ts">
  import type { Course } from './course.svelte'
  /** the course at hand with its lines, kept so that coming back shows at once what is next */
  let full = $state.raw<Course | null>(null)
</script>

<script lang="ts">
  import { onMount } from 'svelte'
  import { api } from '../api'
  import { piece } from '../art.svelte'
  import { go, onControl } from '../router.svelte'
  import Diorama from './Diorama.svelte'
  import { courses, loadCourses, onward, type Listed } from './course.svelte'

  /** All the courses: the one learned last, large and ready to go on, and the others as cards. Each has its opening on the cover. */
  onMount(loadCourses)
  const latest = $derived(courses.list.filter(c => c.seen).sort((a, b) => b.seen! - a.seen!)[0] ?? null)
  const others = $derived(courses.list.filter(c => c !== latest))
  $effect(() => { const id = latest?.id; if (id) api.get<Course>(`/api/courses/${id}`).then(c => (full = c)).catch(() => {}) })
  const next = $derived(full && full.id === latest?.id ? onward(full) : null)
  const link = (c: Listed) => `#/courses?c=${c.id}`
  const films: Record<string, { play: () => void } | undefined> = $state({})
  /** a cover plays when the pointer rests on it, not when it only passes */
  let rest: ReturnType<typeof setTimeout> | undefined
  const over = (id: string) => { clearTimeout(rest); rest = setTimeout(() => films[id]?.play(), 300) }
  const out = () => clearTimeout(rest)
  onMount(() => out)
  const met = (c: Listed) => c.met.n ? `Met in ${c.met.n} of your games, ${c.met.w} won` : 'Not met in your games yet'
  function onkey(e: KeyboardEvent) {
    if (e.key !== 'Enter' || !latest || onControl(e) || e.ctrlKey || e.metaKey || e.altKey || document.querySelector('.jump, .menu')) return
    e.preventDefault(); go(link(latest).slice(1))
  }
</script>

<svelte:window onkeydown={onkey} />
{#snippet side(c: Listed)}<span class="side" class:b={c.side === 'b'}><img src={piece(c.side + 'K')} alt="" />You play {c.side === 'w' ? 'White' : 'Black'}</span>{/snippet}
{#snippet done(c: Listed)}<div class="done"><span class="bar" style:--c={c.colour}><i style:scale="{c.known / c.lines} 1"></i></span><span>{c.known} of {c.lines} lines known</span></div>{/snippet}

<div class="shelf">
  <h1>Courses</h1>
  {#if courses.err}<div class="fail"><p class="err" role="alert">The courses could not be loaded: {courses.err}</p><p class="muted">Restart run.sh if the app was just updated.</p><div><button onclick={loadCourses}>Try again</button></div></div>
  {:else if !courses.list.length}<div class="skel" style="height: 26rem"></div>
  {:else}
    {#if latest}
      <section class="latest" aria-label="Go on with {latest.name}">
        <!-- svelte-ignore a11y_no_static_element_interactions -->
        <div class="art" onpointerenter={() => over(latest.id)} onpointerleave={out}><Diorama bind:this={films[latest.id]} moves={latest.cover} side={latest.side} colour={latest.colour} autoplay /></div>
        <div class="tx">
          <h2>{latest.name}</h2>
          {@render side(latest)}
          <p class="blurb">{latest.blurb}</p>
          <div class="next">{#if next}<h3>Next: {next.name}</h3><p class="muted">{next.about}</p>{/if}</div>
          {@render done(latest)}
          <div class="acts"><a class="btn primary big" href={link(latest)}>Go on <kbd>↵</kbd></a>{#if latest.due}<span class="muted">{latest.due} line{latest.due === 1 ? '' : 's'} to review</span>{/if}</div>
        </div>
      </section>
    {/if}
    {#if others.length}
      {#if latest}<h2 class="more">More courses</h2>{/if}
      <ul class="cards">
        {#each others as c (c.id)}
          <li><a class="course" href={link(c)} onpointerenter={() => over(c.id)} onpointerleave={out} onfocus={() => over(c.id)} onblur={out}>
            <div class="art"><Diorama bind:this={films[c.id]} moves={c.cover} side={c.side} colour={c.colour} /></div>
            <div class="tx">
              <h3 class="nm">{c.name}</h3>
              {@render side(c)}
              <p class="blurb">{c.blurb}</p>
              <p class="muted facts">{c.variations} variations, {c.lines} lines<br />{met(c)}</p>
              {#if c.known}{@render done(c)}{/if}
            </div>
          </a></li>
        {/each}
      </ul>
    {/if}
  {/if}
</div>

<style>
  .shelf { container-type: inline-size; display: flex; flex-direction: column; gap: var(--s-5); width: 100%; max-width: 96rem; min-height: 100%; margin: 0 auto; padding: var(--in) var(--in) var(--s-7); }
  .fail { display: flex; flex-direction: column; gap: var(--s-2); }
  .art { overflow: hidden; } .art > :global(.scene) { transition: scale var(--t-page) var(--out); }
  .tx { display: flex; flex-direction: column; align-items: flex-start; gap: var(--s-2); min-width: 0; }
  .blurb { max-width: 52ch; text-wrap: pretty; }
  .side { display: inline-flex; align-items: center; gap: 0.4rem; color: var(--muted); } .side img { width: 1.5rem; height: 1.5rem; padding: 1px; border-radius: var(--r-sm); background: var(--sq-dark); } .side.b img { background: var(--sq-light); }
  .done { display: flex; align-items: center; gap: var(--s-3); width: 100%; font-size: var(--fs-sm); color: var(--muted); white-space: nowrap; } .done .bar { flex: 1; max-width: 16rem; } .done .bar > i { background: color-mix(in oklab, var(--c) 78%, var(--text)); }
  /* the course at hand */
  .latest { display: grid; grid-template-columns: minmax(0, 1.35fr) minmax(0, 1fr); background: var(--tint); border-radius: var(--r-xl); overflow: hidden; }
  .latest .art { min-height: clamp(20rem, 48dvh, 40rem); }
  .latest .tx { justify-content: center; gap: var(--s-3); padding: var(--s-6) clamp(1.25rem, 3cqw, 3rem); }
  .latest h2 { font-size: var(--fs-3xl); font-weight: 680; font-stretch: 108%; letter-spacing: -0.03em; line-height: 1.05; }
  .next { min-height: 4.5rem; padding-top: var(--s-3); } .next h3 { font-size: var(--fs-lg); } .next p { max-width: 52ch; }
  .acts { display: flex; align-items: center; gap: var(--s-4); padding-top: var(--s-2); }
  .more { font-size: var(--fs-2xl); padding-top: var(--s-4); }
  .cards { list-style: none; padding: 0; display: grid; grid-template-columns: repeat(auto-fill, minmax(min(100%, 26rem), 1fr)); gap: var(--s-5) var(--s-4); }
  .cards li { display: grid; }
  .course { display: flex; flex-direction: column; border-radius: var(--r-xl); overflow: hidden; background: var(--tint); color: var(--text); text-decoration: none; transition: background-color var(--t-out) var(--soft); }
  .course .art { height: 15rem; } .course .tx { padding: var(--s-4) var(--s-5) var(--s-5); flex: 1; } .nm { font-size: var(--fs-2xl); letter-spacing: -0.02em; }
  .course .facts { margin-top: auto; padding-top: var(--s-2); }
  .course:hover { background: var(--tint-3); transition-duration: var(--t-in); } .course:hover .art > :global(.scene) { scale: 1.03; }
  @container (max-width: 760px) { .latest { grid-template-columns: minmax(0, 1fr); } .latest .art { min-height: 0; height: 15rem; } .latest .tx { padding: var(--s-5) var(--s-4); } .latest h2 { font-size: 2rem; } .next { min-height: 0; } }
</style>
