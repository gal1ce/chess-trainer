<script lang="ts">
  import Before from '../train/Before.svelte'
  import { onDestroy, onMount } from 'svelte'
  import { session as s, other } from '../train/session.svelte'
  import { KINDS, totals, train } from '../train/counts.svelte'
  import { history, currentClass, mainAccount, myElo, openingParts, opp, dayName, DAY } from '../history.svelte'
  import { CLS_LABEL, fmtSan, timeAgo } from '../format'
  import { go, onControl, route, setQuery } from '../router.svelte'
  import { mePlayer, playerOf } from '../people.svelte'
  import { ui } from '../stores.svelte'
  import { prefs } from '../theme.svelte'
  import { rise, unfold } from '../motion.svelte'
  import { EMPTY, type Player } from '../stage.svelte'
  import OnBoard from '../board/OnBoard.svelte'
  import Icon from '../Icon.svelte'
  import Seg from '../ui/Seg.svelte'
  import Trail from '../train/Trail.svelte'
  import GameRow from '../games/GameRow.svelte'

  const t = $derived(totals())
  const fig = $derived(prefs.v.notation)

  onMount(() => { s.resume() })
  $effect(() => { ui.session = s.phase === 'run' })
  onDestroy(() => { ui.session = false; s.pause() })
  // the queue follows the counts: a game analysed while the lobby is open adds its positions
  $effect(() => { if (train.loaded) { t.total; if (s.phase === 'lobby') s.fill() } })
  // ?start=N begins straight away
  $effect(() => {
    const n = +(route.query.start ?? 0)
    if (!n || !s.ready || !train.loaded) return
    setQuery({})
    if (s.phase === 'run') return
    if ([10, 20, 30].includes(n)) s.length = n
    if (s.phase === 'done') s.start()
    else s.fill().then(() => s.start())
  })

  function onkey(e: KeyboardEvent) {
    const el = e.target as HTMLElement
    if (['INPUT', 'TEXTAREA', 'SELECT'].includes(el?.tagName) || e.ctrlKey || e.metaKey || e.altKey || document.querySelector('.jump')) return
    const onButton = onControl(e)
    if (s.phase !== 'done' && s.canLook && ['ArrowLeft', 'ArrowRight', 'Home', 'End'].includes(e.key) && !el.closest?.('[role="radio"], [role="radiogroup"]')) {
      e.preventDefault()
      const at = s.back ?? s.past.length - 1
      s.look(e.key === 'ArrowLeft' ? at - 1 : e.key === 'ArrowRight' ? at + 1 : e.key === 'Home' ? 0 : s.past.length - 1)
      return
    }
    if (s.phase === 'run') {
      if (s.pz === 'why') { if (['Enter', 'Escape', 'w'].includes(e.key) && !(e.key === 'Enter' && onButton)) { e.preventDefault(); s.closeWhy() } }
      else if (e.key === 'h') s.hint()
      else if (e.key === 'w') s.showWhy()
      else if (e.key === 's') s.skip()
      else if (s.pz === 'solved' && (e.key === 'n' || (e.key === 'Enter' && !onButton))) { e.preventDefault(); s.next() }
    } else if (e.key === 'Enter' && !onButton && (s.available || s.slots.length)) { e.preventDefault(); s.start() }
  }

  // ---------------------------------------------------------------- the question
  const it = $derived(s.it)
  const src = $derived(it?.source)
  const inThreat = $derived(!!it && it.kind === 'threat' && !s.threatFound)
  // a threat question has the player move the other side's pieces, so every question says which side is theirs
  const colour = (c?: 'w' | 'b') => (c === 'b' ? 'Black' : 'White')
  const question = $derived.by(() => {
    if (!it) return ''
    if (inThreat) return `What does ${colour(other(it.side))} want to play?`
    if (s.pz === 'solved') return s.slot?.state === 'clean' ? 'Right.' : 'Got there.'
    if (it.kind === 'threat') return s.threatFound?.san ? `Now stop ${fmtSan(s.threatFound.san, fig)}.` : 'Now stop it.'
    if (s.step > 0) return 'Keep going.'
    if (it.kind === 'missed_chance') return 'They slipped. Punish it.'
    if (it.kind === 'own_mistake') return 'Find a better move than you did.'
    if (it.kind === 'quiet') return 'Find a good, calm move.'
    return it.prompt
  })
  const KIND: Record<string, string> = { puzzle: 'Puzzle', threat: 'Threat', own_mistake: 'Your mistake', missed_chance: 'Missed chance', quiet: 'Quiet position' }
  const origin = $derived.by(() => {
    if (!src) return ''
    if (src.lichess) return `Lichess puzzle rated ${src.rating}`
    return `Move ${src.move_no} against ${src.opponent}${src.date ? `, ${dayName(src.date).toLowerCase() === 'today' ? 'today' : dayName(src.date)}` : ''}`
  })

  // ---------------------------------------------------------------- the board
  /** the two people of the game a position comes from; a Lichess puzzle has only the player */
  function sideOf(x: any, c: 'w' | 'b'): Player {
    if (!x || c === x.side) return mePlayer(c)
    const g = x.game_id && history.games.find(y => y.id === x.game_id)
    return g ? playerOf(g, c) : { color: c, name: x.source?.opponent ?? 'Opponent', anon: true }
  }
  const names = (c: 'w' | 'b'): Player => sideOf(it, c)
  let look = $state(0)            // which finished position the recap shows
  let picked = $state(false)      // its best move is drawn once the player picks a position
  $effect(() => { if (s.phase === 'done') { look = s.at; picked = false } })
  const seen = $derived(s.phase === 'done' ? s.slots[look]?.it : null)
  const seenArrows = $derived(seen && picked ? [{ from: seen.steps[0].best.slice(0, 2), to: seen.steps[0].best.slice(2, 4), kind: 'best' as const }] : [])

  // ---------------------------------------------------------------- recap and form
  const firsts = $derived(s.slots.filter(x => !x.repeat))
  const clean = $derived(firsts.filter(x => x.state === 'clean').length)
  const mine = $derived(history.games.filter(g => g.account === mainAccount(history.games)))
  const tc = $derived(currentClass(mine))
  const rated = $derived(mine.filter(g => g.time_class === tc && myElo(g) != null))
  const weekAgo = $derived(rated.find(g => g.end_time <= Date.now() / 1000 - 7 * DAY))
  const delta = $derived(rated[0] && weekAgo ? myElo(rated[0])! - myElo(weekAgo)! : 0)
  const latest = $derived(history.games.slice(0, 40))
  const slip = $derived(history.games.find(g => g.stats?.biggest && g.stats.biggest.loss >= 12))
</script>

<svelte:window onkeydown={onkey} />

{#if s.phase === 'done' && seen}
  <OnBoard fen={seen.steps[0].fen} orientation={seen.side} lastMove={seen.steps[0].last ? [seen.steps[0].last.slice(0, 2), seen.steps[0].last.slice(2, 4)] : null} arrows={seenArrows}
           top={sideOf(seen, other(seen.side))} bottom={sideOf(seen, seen.side)} sound={false} />
{:else if it && s.seen}
  <OnBoard fen={s.seen.fen} orientation={s.orientation} lastMove={s.seen.last} bar={{ now: null }} top={names(other(s.orientation))} bottom={names(s.orientation)} />
{:else if it}
  <OnBoard fen={s.fen} orientation={s.orientation} lastMove={s.lastMove} flash={s.flash} badges={s.badges} arrows={[...s.arrows, ...s.hintArrows]} marks={s.hintMarks}
           movable={s.pz === 'threat' ? other(it.side) : s.pz === 'move' ? it.side : 'none'} premove={s.pz === 'busy' && s.preOk ? it.side : null}
           onmove={s.onmove} bar={s.bar} sound={!s.quiet} top={names(other(s.orientation))} bottom={names(s.orientation)} />
{:else}
  <OnBoard fen={EMPTY} tray={false} />
{/if}

{#snippet ask()}
  <p class="origin muted small"><b>{KIND[it.kind] ?? it.kind}</b><span class="clip">{origin}</span>{#if it.crit}<span class="tag warn" title="Only one move keeps the position">Only one good move</span>{/if}</p>
  <h1>{question}</h1>
  {#if s.pz !== 'solved'}<p class="tomove"><span class="side-dot {it.side}"></span><span>You are {colour(it.side)}{inThreat ? '' : ', your move'}{#if it.kind === 'missed_chance' && src?.their_blunder}<span class="muted">, after {fmtSan(src.their_blunder, fig)}</span>{/if}</span></p>{/if}
  <Before />
{/snippet}

{#if s.phase === 'run' && it}
  <div class="stack">
    <section class="sec" aria-label="Practice">
      <div class="top"><div class="prog" role="progressbar" aria-valuemin="0" aria-valuemax={s.slots.length} aria-valuenow={s.done} aria-label="Session progress">
        {#each s.slots as x, i (x.key)}<i class={x.state} class:now={i === s.at}></i>{/each}
      </div><span class="muted small">{s.at + 1} of {s.slots.length}</span><button class="quiet small" onclick={() => s.end()}>End</button></div>
      {#key s.slot?.key}
        <div class="sec-head play" in:rise={{ y: 10 }} aria-live="polite">
          {@render ask()}
          <div class="say">
            {#if s.msg}{#key s.msg}
              <p class="msg {s.msg.tone}" in:rise={{ y: 5, ms: 300 }}><Icon name={s.msg.tone === 'ok' ? 'check' : s.msg.tone === 'bad' ? 'close' : 'retry'} size={17} /><span>{s.msg.text}</span></p>
            {/key}{:else}
              <p class="muted">{s.pz === 'busy' ? '' : s.pz === 'why' ? 'This is what happens after it.' : inThreat ? `Your opponent is ${colour(other(it.side))}. Make the move you expect from them.` : 'Take your time. Check what they threaten before you move.'}</p>
            {/if}
          </div>
          <div class="acts" class:hold={s.pz === 'busy'}>
            {#if s.pz === 'solved'}
              <button class="primary" onclick={() => s.next()}>{s.at + 1 >= s.slots.length ? 'Finish' : 'Next position'} <kbd>↵</kbd></button>
              {#if it.game_id}<button onclick={() => go(`/game/${it.game_id}?ply=${it.ply}`)}>See it in the game</button>
              {:else if src?.lichess}<a class="btn" href="https://lichess.org/training/{src.lichess}" target="_blank" rel="noreferrer">Open on Lichess</a>{/if}
            {:else if s.pz === 'why'}
              <button class="primary" onclick={() => s.closeWhy()}>Try again <kbd>↵</kbd></button>
            {:else}
              {#if s.wrong}<button onclick={() => s.showWhy()} disabled={s.pz === 'busy'}><Icon name="eye" size={16} /> Why not {fmtSan(s.wrong.san, fig)} <kbd>W</kbd></button>{/if}
              <button onclick={() => s.hint()} disabled={s.hintLevel >= 3 || s.pz === 'busy'}><Icon name="hint" size={16} /> Hint <kbd>H</kbd></button>
              {#if s.canSlip}<button class="quiet" onclick={() => s.slip()} disabled={s.pz === 'busy'}>That was a slip</button>{/if}
              {#if s.misses >= 1 && s.hintLevel < 3}<button class="quiet" onclick={() => s.show()} disabled={s.pz === 'busy'}>Show the move</button>{/if}
              <button class="quiet" onclick={() => s.skip()} disabled={s.pz === 'busy'}>Skip <kbd>S</kbd></button>
            {/if}
          </div>
        </div>
        {#if s.hintText || s.slowNote || (s.wrong && s.whySeen && s.pz !== 'solved') || (s.pz === 'solved' && ((it.kind === 'quiet' && it.plan) || src?.played || s.outcome))}
        <div class="notes" in:unfold>
          {#if s.slowNote && s.pz !== 'solved'}<p class="msg warn" in:unfold><Icon name="clock" size={16} filled /><span>Your first move came in under five seconds, and only one move holds here. Slow down on these.</span></p>{/if}
          {#if s.hintText}<p class="msg hint" in:unfold><Icon name="hint" size={16} filled /><span>{s.hintText}</span></p>{/if}

          {#if s.wrong && s.whySeen && s.pz !== 'solved'}
            {@const ex = s.wrong.explain?.prose ?? s.wrong.explain?.template}
            <div class="why" in:unfold>
              <h3>{fmtSan(s.wrong.san, fig)} costs you {Math.round(s.wrong.loss)}%</h3>
              {#if s.wrong.refutation.length}<p class="muted small">{s.wrong.refutation.slice(0, 6).map((x: string) => fmtSan(x, fig)).join(' ')}</p>{/if}
              {#if ex}<p class="prose">{ex.why_not}</p>{:else}<p class="muted thinking">Working out why…</p>{/if}
              {#if ex && s.wrong.explain.status === 'queued'}<p class="muted small thinking">{s.wrong.explain.by ?? 'Claude'} is writing a clearer explanation…</p>{/if}
            </div>
          {/if}

          {#if s.pz === 'solved'}
            {#if it.kind === 'quiet' && it.plan}
              <div class="why" in:rise={{ delay: 120 }}>
                <h3>The plan</h3>
                <ul>
                  {#if it.plan.open_files.length}<li>Open files: {it.plan.open_files.join(', ')}</li>{/if}
                  {#if it.plan.half_open_files.length}<li>Half-open files for you: {it.plan.half_open_files.join(', ')}</li>{/if}
                  {#if it.plan.pawn_breaks.length}<li>Pawn breaks: {it.plan.pawn_breaks.join(', ')}</li>{/if}
                  {#if it.plan.least_active}<li>Least active piece: the {it.plan.least_active.piece} on {it.plan.least_active.square}, with {it.plan.least_active.moves} moves</li>{/if}
                </ul>
              </div>
            {/if}
            {#if src?.played}
              <div class="why" in:rise={{ delay: 120 }}>
                <h3>In the game</h3>
                {#if src.cls === 'best' || src.cls === 'good'}<p>You played {fmtSan(src.played, fig)}, {src.cls === 'best' ? 'the best move' : 'a good move'}.</p>
                {:else}
                  <p>You played <b>{fmtSan(src.played, fig)}</b>, <span class="cls-{src.cls}">{CLS_LABEL[src.cls].toLowerCase()}</span>. It cost you {Math.round(src.loss)}%.</p>
                  {#if s.gameEx}
                    {@const g = s.gameEx.prose ?? s.gameEx.template}
                    <p class="prose">{g.why_not}</p>
                    {#if g.what_to_notice}<h3 class="notice">What to notice</h3><p class="prose">{g.what_to_notice}</p>{/if}
                  {/if}
                {/if}
              </div>
            {/if}
            {#if s.outcome}
              <p class="muted small" in:rise={{ y: 6 }}>
                {#if s.outcome.retired}This puzzle will not come back.{:else if s.outcome.moved}{s.outcome.learned ? 'Learned. ' : ''}You will see it again in {s.outcome.interval_days} day{s.outcome.interval_days === 1 ? '' : 's'}.{/if}
                {#each s.outcome.ratings ?? [] as rc}{' '}{rc.category === 'threat' ? 'Threat' : 'Puzzle'} rating {rc.after} <span class={rc.after >= rc.before ? 'res-win' : 'res-loss'}>({rc.after >= rc.before ? '+' : '−'}{Math.abs(rc.after - rc.before)})</span>.{/each}
              </p>
            {/if}
          {/if}
        </div>
        {/if}
      {/key}
    </section>
    <section class="sec grow" aria-label="This session"><Trail /></section>
  </div>

{:else if s.phase === 'done'}
  <div class="stack">
    <section class="sec" aria-label="Result">
      <div class="sec-head" in:rise>
        <p class="score"><b>{clean}</b><span class="muted">of {firsts.length} on the first try</span></p>
        <p class="muted">{clean === firsts.length ? 'They come back later, further apart each time.' : 'The others are due again tomorrow. Pick one below to see its best move on the board.'}
          {#each [['overall', 'Puzzle rating'], ['threat', 'Threat rating']] as [cat, label]}
            {@const a = s.startRatings[cat]?.r}
            {@const b = train.ratings[cat]?.r}
            {#if a != null && b != null && a !== b}{' '}{label} <b>{b}</b> <span class={b > a ? 'res-win' : 'res-loss'}>({b > a ? '+' : '−'}{Math.abs(b - a)})</span>.{/if}
          {/each}</p>
        <div class="acts gap"><button class="primary" onclick={() => s.start()}>Train again <kbd>↵</kbd></button><button onclick={() => s.again()}>Change the session</button></div>
      </div>
    </section>
    <section class="sec grow" aria-label="Positions of this session">
      {#if seen}
        {#key look}<p class="seen" in:rise={{ y: 5, ms: 300 }}><b>Position {look + 1}.</b> {fmtSan(seen.steps[0].best_san, fig)} was best{seen.source?.played && seen.source.played !== seen.steps[0].best_san ? `; in the game you played ${fmtSan(seen.source.played, fig)}` : ''}.{#if seen.game_id}{' '}<a href="#/game/{seen.game_id}?ply={seen.ply}">See it in the game</a>{/if}</p>{/key}
      {/if}
      <Trail picked={look} onpick={(i) => { look = i; picked = true }} />
    </section>
  </div>

{:else}
  <div class="stack">
    <section class="sec lobby" aria-label="Practice">
      <div class="next">
        {#if it && s.slots.length}{#key it.id}<div class="askwrap" in:rise={{ y: 8 }}>{@render ask()}</div>{/key}
        {:else if !s.kinds.length}<h1>Pick what to practise.</h1>
        {:else if s.ready && train.loaded}<h1>Nothing to practise yet.</h1><p class="muted">Positions are taken from your games as soon as each one is analysed. <a href="#/games">Add games</a>.</p>
        {:else}<div class="skel" style="width:40%"></div><div class="skel" style="height:2rem"></div>{/if}
        {#if s.error}<p class="err">{s.error}</p>{/if}
        {#if s.slots.length}<p class="muted">{t.due ? `${t.due} position${t.due === 1 ? ' is' : 's are'} due today; the rest are new.` : 'Nothing is due today, so these are all new.'} Playing a move starts the session too.</p>{/if}
        <div class="acts gap">
          <button class="primary" disabled={!s.slots.length} onclick={() => s.start()}>Start the session <kbd>↵</kbd></button>
          <span class="len"><Seg label="Session length" options={[10, 20, 30].map(n => ({ v: n, l: `${n}` }))} value={s.length} onchange={(n) => s.setLength(n)} /><span class="muted">positions</span></span>
        </div>
      </div>
      <div class="kinds" role="group" aria-label="What to practise">
        {#each KINDS as k}
          {@const c = train.counts[k.id]}
          <button class="kind" aria-pressed={!!s.chosen[k.id]} onclick={() => s.toggle(k.id)} title={k.desc}>
            <span class="box"><Icon name="check" size={11} /></span>
            <span class="kt"><b>{k.name}</b><span class="muted small clip">{k.desc}</span></span>
            <span class="kn small muted">{#if c?.due}<b>{c.due} due</b>{:else}{(c?.new ?? 0).toLocaleString()} new{/if}</span>
          </button>
        {/each}
      </div>
    </section>

    <section class="sec grow" aria-label="Your last games">
      <div class="sec-head">
        <div class="row"><h2>Your last games</h2><span class="spacer"></span><a class="small muted" href="#/games">All {history.games.length || ''} games</a></div>
        {#if rated[0]}<p class="muted"><a class="form" href="#/progress"><span class="cap">{tc}</span> rating <b>{myElo(rated[0])}</b>{#if delta}, <span class={delta > 0 ? 'res-win' : 'res-loss'}>{delta > 0 ? 'up' : 'down'} {Math.abs(delta)}</span> in a week{/if}</a>.{#if slip}{' '}Costliest recent move: <a href="#/game/{slip.id}?ply={slip.stats!.biggest!.ply}">{fmtSan(slip.stats!.biggest!.san, fig)} against {opp(slip)}, −{Math.round(slip.stats!.biggest!.loss)}%</a>.{/if}</p>{/if}
      </div>
      <div class="sec-body list">
        {#if !history.loaded}{#each Array(7) as _}<div class="skel" style="height:2.6rem"></div>{/each}
        {:else if !latest.length}<p class="empty">No games yet. They come from chess.com on their own; add your username in <a href="#/settings">Settings</a>, or paste a PGN on the <a href="#/games">Games</a> page.</p>
        {:else}
          {#each latest as g (g.id)}<GameRow game={g} when={timeAgo(g.end_time)} />{/each}
        {/if}
      </div>
    </section>
  </div>
{/if}

<style>
  .origin { display: flex; align-items: center; gap: var(--s-2); min-width: 0; }
  .origin b { flex: none; font-weight: 600; color: var(--text); } .origin .tag { flex: none; }
  .askwrap { display: flex; flex-direction: column; gap: var(--s-2); }
  .tomove { display: flex; align-items: center; gap: var(--s-2); font-weight: 550; }

  /* the position waiting on the board, with the button that plays it; beside it what the session is made of */
  .lobby { display: grid; grid-template-columns: minmax(0, 1fr); gap: var(--s-4) var(--s-7); padding: var(--in); }
  @container side (min-width: 740px) { .lobby { grid-template-columns: minmax(0, 1fr) minmax(20rem, 26rem); align-items: start; } }
  .next { display: flex; flex-direction: column; gap: var(--s-2); min-width: 0; }
  .len { display: inline-flex; align-items: center; gap: var(--s-2); }
  .gap { margin: var(--s-3) 0 var(--s-2); }

  .top { display: flex; align-items: center; gap: var(--s-3); padding: var(--s-3) var(--s-3) 0 var(--in); white-space: nowrap; }
  .prog { display: flex; flex: 1; gap: 3px; }
  .prog i { flex: 1; height: 4px; border-radius: 2px; background: var(--tint-3); transition: background-color var(--t-move) var(--soft), flex-grow var(--t-move) var(--out); }
  .prog i.now { background: var(--mark); flex-grow: 2.2; }
  .prog i.clean { background: var(--d-win); } .prog i.helped { background: var(--c-inaccuracy); } .prog i.skipped { background: var(--faint); }
  .play { padding-top: var(--s-4); padding-bottom: var(--in); }
  /* the answer comes where the instruction was, so the buttons under it stay put */
  .say { min-height: 1.5rem; display: flex; align-items: center; margin-bottom: var(--s-2); }
  .acts { min-height: 2.25rem; }

  .notes { display: flex; flex-direction: column; gap: var(--s-4); padding: 0 var(--in) var(--in); max-height: 46vh; overflow: auto; }
  .why { display: flex; flex-direction: column; gap: var(--s-1); }
  .why ul { padding-left: 1.1rem; }
  .notice { margin-top: var(--s-2); color: var(--c-hint); }
  .seen { padding: var(--in) var(--in) 0; }

  .score { display: flex; align-items: baseline; gap: 0.5rem; font-size: var(--fs-xl); }
  .score b { font-size: var(--fs-3xl); line-height: 1; font-weight: 700; font-stretch: 112%; letter-spacing: -0.03em; }
  .sec-head p b { color: var(--text); }

  .kinds { display: flex; flex-direction: column; margin: 0 -0.625rem; }
  .kind { background: none; box-shadow: none; justify-content: flex-start; text-align: left; gap: var(--s-3); padding: 0.4rem 0.625rem; font-weight: 400; line-height: 1.35; min-width: 0; }
  .kind:hover:not(:disabled) { background: var(--tint-2); }
  .kind:active:not(:disabled) { scale: 0.99; }
  .kind b { font-weight: 600; }
  .box { width: 1.0625rem; height: 1.0625rem; border-radius: 4.5px; display: grid; place-items: center; flex: none; background: var(--accent); color: var(--accent-ink); transition: background-color var(--t-in) var(--soft), color var(--t-in) var(--soft); }
  .kind[aria-pressed='false'] .box { background: var(--well); color: transparent; box-shadow: var(--sunk); }
  .kind[aria-pressed='false'] .kt, .kind[aria-pressed='false'] .kn { opacity: 0.55; }
  .kt { flex: 1; min-width: 0; display: flex; flex-direction: column; transition: opacity var(--t-in) var(--soft); }
  .kn { white-space: nowrap; transition: opacity var(--t-in) var(--soft); } .kn b { color: var(--text); }

  .list { gap: 0; padding-bottom: var(--s-2); }
  .form { text-decoration: none; } .form b { color: var(--text); font-weight: 650; }
</style>
