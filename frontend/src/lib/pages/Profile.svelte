<script lang="ts">
  import { curveMonotoneX, line as mk } from 'd3-shape'
  import Icon from '../Icon.svelte'
  import OnBoard from '../board/OnBoard.svelte'
  import GameRow from '../games/GameRow.svelte'
  import Face from '../ui/Face.svelte'
  import Flag, { landName } from '../ui/Flag.svelte'
  import Mark from '../ui/Mark.svelte'
  import Mini from '../ui/Mini.svelte'
  import Num from '../ui/Num.svelte'
  import Pick from '../ui/Pick.svelte'
  import Seg from '../ui/Seg.svelte'
  import Title from '../ui/Title.svelte'
  import { piece } from '../art.svelte'
  import { fmtSan, timeAgo } from '../format'
  import { DAY, aggregate, fmtPct, history, mainAccount, myElo, opp, shapes, shortDate, timeClasses, type Game } from '../history.svelte'
  import { rise } from '../motion.svelte'
  import { countryOf, editPlayer, lookUp, mePlayer, playerOf, titleOf } from '../people.svelte'
  import { PIECES, awards, dayKey, days, streaks } from '../profile/awards'
  import { followLands, gameOf, loadProfile, loadSite, profile, type Find } from '../profile/profile.svelte'
  import { route, setQuery } from '../router.svelte'
  import { settings } from '../stores.svelte'
  import { totals, train } from '../train/counts.svelte'
  import { prefs } from '../theme.svelte'

  /** Who the player is and what they have done. How the play develops is on Progress; this page only points there. */
  const TABS = [{ v: 'overview', l: 'Overview' }, { v: 'moves', l: 'Best moves' }, { v: 'awards', l: 'Awards' }, { v: 'lands', l: 'Countries' }]
  const tab = $derived(TABS.some(t => t.v === route.query.tab) ? route.query.tab : 'overview')

  $effect(() => { history.games.length; if (history.loaded) loadProfile() })
  $effect(() => { if (tab === 'lands' || tab === 'awards') return followLands() })

  // one account at a time, the main one first: numbers of several accounts in one sum are nobody's. All of them only when asked for
  const ALL = '*'
  const everyone = $derived(history.games.filter(g => !g.bot))
  const main = $derived(settings.v.main_account || mainAccount(everyone))
  const accounts = $derived([...new Set([main, ...((settings.v.accounts ?? []) as string[]), ...everyone.map(g => g.account)])].filter(Boolean))
  const acc = $derived(route.query.a === ALL || accounts.includes(route.query.a) ? route.query.a : main)
  const together = $derived(acc === ALL)
  const show = (q: { tab?: string; a?: string }) => { const t = q.tab ?? tab, a = q.a ?? acc; setQuery({ tab: t === 'overview' ? '' : t, a: a === main ? '' : a }) }
  $effect(() => loadSite(together ? '' : acc))

  const me = $derived(together || acc === main ? mePlayer('w') : { ...mePlayer('w', acc), site: acc })
  $effect(() => { if (me.site) lookUp(me.site) })
  const land = $derived(countryOf(me))
  const people = $derived(together ? everyone : everyone.filter(g => g.account === acc))
  // a rating belongs to one account: with all of them together it is the main one's, and says so
  const ofMain = $derived(everyone.filter(g => g.account === (together ? main : acc)))
  const all = $derived(aggregate(people))
  const month = (t: number) => new Date(t * 1000).toLocaleDateString('en-GB', { month: 'long', year: 'numeric' })

  // ---------------------------------------------------------------- ratings: one cell a speed, and the puzzles
  type Cell = { k: string; name: string; now: number; then: number; best: number; line: number[]; href: string; since: string }
  const SPAN = 90
  const cells = $derived.by((): Cell[] => {
    const from = Date.now() / 1000 - SPAN * DAY
    const out: Cell[] = timeClasses(ofMain).flatMap(k => {
      const gs = ofMain.filter(g => g.time_class === k && g.rated && myElo(g)).reverse()
      if (!gs.length) return []
      const span = gs.filter(g => g.end_time >= from), use = span.length > 1 ? span : gs, v = use.map(g => myElo(g)!)
      // measured from the end of the first day, as chess.com does: the first games of an account jump about
      const first = use.filter(g => dayKey(g.end_time * 1000) === dayKey(use[0].end_time * 1000)).at(-1)!
      return [{ k, name: k[0].toUpperCase() + k.slice(1) + (together ? `, ${main}` : ''), now: v.at(-1)!, then: myElo(first)!, best: Math.max(profile.site.best?.[k] ?? 0, ...gs.map(g => myElo(g)!)), line: v, href: `#/progress?tc=${k}${together || acc === main ? '' : `&a=${encodeURIComponent(acc)}`}`, since: shortDate(first.end_time) }]
    })
    const p = profile.about?.puzzles ?? []
    if (p.length) out.push({ k: 'puzzles', name: 'Puzzles here', now: p.at(-1)!, then: p[0], best: Math.max(...p), line: p, href: '#/', since: 'the first one' })
    return out
  })
  const path = (v: number[]) => {
    const lo = Math.min(...v), hi = Math.max(...v)
    return mk<number>().x((_, i) => (i / Math.max(1, v.length - 1)) * 100).y(y => 28 - ((y - lo) / (hi - lo || 1)) * 26).curve(curveMonotoneX)(v) ?? ''
  }

  // ---------------------------------------------------------------- days
  // practice and games against bots are the player's, whichever account is shown
  const active = $derived(days(history.games.filter(g => g.bot || together || g.account === acc), profile.about?.practice ?? {}))
  const run = $derived(streaks(active))
  let wide = $state(600)
  const weeks = $derived.by(() => {
    const now = new Date(), since = Math.min(...[...active.keys()].map(k => Date.parse(k)), now.getTime())
    // as far back as there is something to see, but never less than half a year where it fits
    const n = Math.max(8, Math.min(Math.floor((wide + 3) / 19), Math.max(26, Math.ceil((now.getTime() - since) / (7 * DAY * 1000)) + 1)))
    const monday = new Date(now.getFullYear(), now.getMonth(), now.getDate() - ((now.getDay() + 6) % 7) - 7 * (n - 1))
    return Array.from({ length: n }, (_, w) => Array.from({ length: 7 }, (_, d) => {
      const t = new Date(monday.getFullYear(), monday.getMonth(), monday.getDate() + w * 7 + d), v = active.get(dayKey(t.getTime())), k = (v?.games ?? 0) + (v?.practice ?? 0) / 5
      const did = [v?.games && `${v.games} game${v.games > 1 ? 's' : ''}`, v?.practice && `${v.practice} practised`].filter(Boolean).join(', ')
      return { t, later: t > now, level: !k ? 0 : k < 3 ? 1 : k < 8 ? 2 : k < 16 ? 3 : 4, title: `${t.toLocaleDateString('en-GB', { weekday: 'short', day: 'numeric', month: 'short' })}: ${did || 'nothing'}` }
    }))
  })
  const months = $derived(weeks.map((w, i) => (i < weeks.length - 1 && w[0].t.getMonth() !== weeks[i - 1]?.[0].t.getMonth() && (i || w[0].t.getDate() < 15) ? w[0].t.toLocaleDateString('en-GB', { month: 'short' }) : '')))

  // ---------------------------------------------------------------- best moves
  type Shown = Find & { game: Game }
  let kind = $state<'brilliant' | 'great'>('brilliant'), pick = $state(''), room = $state(60)
  const id = (f: Find) => `${f.g}:${f.ply}`
  const finds = $derived(profile.finds.flatMap((f): Shown[] => { const game = gameOf(f.g); return game && !game.bot && (together || game.account === acc) ? [{ ...f, game }] : [] }).sort((a, b) => b.game.end_time - a.game.end_time || b.ply - a.ply))
  const brilliant = $derived(finds.filter(f => f.kind === 'brilliant')), great = $derived(finds.filter(f => f.kind === 'great'))
  const list = $derived(kind === 'brilliant' ? brilliant : great)
  const shown = $derived((tab === 'moves' ? list.find(f => id(f) === pick) ?? list[0] : brilliant[0] ?? great[0]) ?? null)
  // a move chosen from the list is played, not just shown: first the position it was found in, then the move with its sign and
  // sound. Choosing the same one again plays it again. Going from tab to tab plays nothing
  let played = $state(''), waiting = $state(false), timer: ReturnType<typeof setTimeout> | undefined
  function choose(f: Find) {
    clearTimeout(timer)
    pick = played = id(f); waiting = true
    timer = setTimeout(() => (waiting = false), 650)
  }
  $effect(() => { if (tab !== 'moves') { clearTimeout(timer); waiting = false; played = '' } })
  $effect(() => () => clearTimeout(timer))
  const moveNo = (f: Find) => `${Math.floor(f.ply / 2) + 1}${f.ply % 2 ? '…' : '.'} ${fmtSan(f.san, prefs.v.notation)}`
  const last = $derived(people[0])

  // ---------------------------------------------------------------- countries
  type Land = { code: string; name: string; games: Game[]; won: number }
  const lands = $derived.by((): Land[] => {
    const by = new Map<string, Game[]>()
    for (const g of people) { const c = g.source === 'chesscom' ? profile.lands[opp(g).toLowerCase()] : ''; if (c && landName(c)) by.set(c, [...(by.get(c) ?? []), g]) }
    return [...by].map(([code, games]) => ({ code, name: landName(code), games, won: games.filter(g => g.result === 'win').length })).sort((a, b) => b.games.length - a.games.length || a.name.localeCompare(b.name))
  })
  const got = $derived(awards(people, { brilliant: brilliant.length, streak: run.best, learned: totals().learned, squares: profile.about?.squares ?? 0, countries: lands.filter(l => l.won).length }))
  const reached = $derived(got.reduce((n, a) => n + a.step, 0)), steps = $derived(got.reduce((n, a) => n + a.steps.length, 0))
  const ready = $derived(history.loaded && !!profile.about && train.loaded)
</script>

{#if shown}<OnBoard fen={waiting ? shown.was : shown.fen} lastMove={waiting ? null : [shown.from, shown.to]} rating={prefs.v.showRating && !waiting ? shown.kind : null} orientation={shown.game.my_color} sound={!waiting && played === id(shown)}
  top={playerOf(shown.game, shown.game.my_color === 'w' ? 'b' : 'w')} bottom={playerOf(shown.game, shown.game.my_color)} />
{:else if last}<OnBoard fen={shapes.v[last.id]?.fen ?? '8/8/8/8/8/8/8/8 w - - 0 1'} orientation={last.my_color} sound={false} tray={!!shapes.v[last.id]?.fen}
  top={playerOf(last, last.my_color === 'w' ? 'b' : 'w')} bottom={playerOf(last, last.my_color)} />
{:else}<OnBoard fen="8/8/8/8/8/8/8/8 w - - 0 1" tray={false} />{/if}

{#snippet about(f: Shown)}
  <p class="on"><Mark kind={f.kind} /><span><b>{moveNo(f)}</b> <span class="muted">against {opp(f.game)}, {timeAgo(f.game.end_time)}</span></span><a class="btn small" href="#/game/{f.g}?ply={f.ply}">Open the game</a></p>
{/snippet}

<div class="stack">
  <section class="sec" aria-label="Who you are">
    <div class="who">
      <button class="pic" onclick={() => editPlayer(me)} aria-label="Change your photo"><Face player={me} size={6.5} /></button>
      <div class="id">
        <h1><Title title={titleOf(me)} /><span class="clip">{me.name}</span>{#if land}<Flag country={land} />{/if}</h1>
        {#if settings.v.motto}<p class="motto">{settings.v.motto}</p>{/if}
        <p class="muted">{together ? `${accounts.length} accounts: ${accounts.join(', ')}` : [profile.site.joined && `On chess.com since ${month(profile.site.joined)}`, profile.site.league && `${profile.site.league} league`].filter(Boolean).join(', ') || (acc !== me.name ? acc : '')}</p>
        {#if all.n}<div class="rec"><span><b>{all.n}</b> games, <span class="muted">{all.w} won, {all.d} drawn, {all.l} lost</span></span><span class="wdl" aria-hidden="true"><i class="w" style:flex-grow={all.w}></i><i class="d" style:flex-grow={all.d}></i><i class="l" style:flex-grow={all.l}></i></span></div>{/if}
      </div>
      <div class="row todo"><button aria-label="Edit your profile" onclick={() => editPlayer(me)}><Icon name="edit" size={16} /><span class="word">Edit</span></button>
        {#if profile.site.url}<a class="btn quiet icon site" href={profile.site.url} target="_blank" rel="noreferrer" aria-label="Your profile on chess.com" title="On chess.com"><Icon name="link" size={18} /></a>{/if}</div>
    </div>
    <div class="tabs"><Seg label="Part of the profile" options={TABS} value={tab} onchange={(v) => show({ tab: v })} />
      {#if accounts.length > 1}<Pick label="Account" align="end" options={[...accounts.map(a => ({ value: a, label: a })), { value: ALL, label: 'All accounts' }]} value={acc} onchange={(a) => show({ a })} />{/if}</div>
  </section>

  {#key tab}<section class="sec grow" aria-label={TABS.find(t => t.v === tab)?.l}>
    <div class="sec-body body" class:tight={tab !== 'overview'} in:rise={{ y: 8, ms: 320 }}>
    {#if profile.err}<p class="err" role="alert">{profile.err}</p>{/if}
    {#if !history.loaded}{#each Array(4) as _}<div class="skel" style="height:5rem"></div>{/each}
    {:else if tab === 'overview'}
      {#if cells.length}<div class="cells">{#each cells as c (c.k)}
        <a class="cell" href={c.href} title="{c.name}, since {c.since}">
          <span class="muted">{c.name}</span>
          <span class="v"><Num value={c.now} />{#if c.now !== c.then}<span class="d {c.now > c.then ? 'res-win' : 'res-loss'}">{c.now > c.then ? '+' : '−'}{Math.abs(c.now - c.then)}</span>{/if}</span>
          <svg viewBox="0 0 100 30" preserveAspectRatio="none" aria-hidden="true"><path d={path(c.line)} /></svg>
          <span class="muted small">Best {c.best}</span>
        </a>{/each}</div>{/if}
      {#if !people.length}<p class="empty">No games yet. They arrive on their own once you have played on chess.com.</p>{/if}

      <div class="act">
        <div class="streak"><h2>{run.now ? `${run.now} day${run.now === 1 ? '' : 's'} in a row` : 'No streak now'}</h2>
          <p class="muted">{run.now ? 'with a game or practice.' : 'A game or some practice today starts one.'}</p>
          <p class="muted small">Longest {run.best}. {active.size} days in all.</p></div>
        <div class="cal" bind:clientWidth={wide} role="img" aria-label="{active.size} days with a game or practice">
          <div class="weeks" style:--n={weeks.length}>{#each months as m}<span class="m muted">{m}</span>{/each}{#each weeks as w}<span class="w">{#each w as d}<i class="l{d.level}" class:later={d.later} title={d.later ? undefined : d.title}></i>{/each}</span>{/each}</div>
        </div>
      </div>

      {#if shown}<div class="part"><div class="row"><h2>Your last {shown.kind} move</h2><span class="spacer"></span><button class="quiet small" onclick={() => show({ tab: 'moves' })}>All {finds.length}</button></div>{@render about(shown)}</div>{/if}
      {#if people.length}<div class="part"><div class="row"><h2>Last games</h2><span class="spacer"></span><a class="btn quiet small" href="#/games{together ? '' : `?a=${encodeURIComponent(acc)}`}">All games</a></div>
        <div>{#each people.slice(0, 6) as g (g.id)}<GameRow game={g} when={timeAgo(g.end_time)} />{/each}</div></div>{/if}

    {:else if tab === 'moves'}
      <div class="row top"><Seg small label="Kind of move" options={[{ v: 'brilliant', l: `Brilliant ${brilliant.length}` }, { v: 'great', l: `Great ${great.length}` }]} value={kind} onchange={(v) => { kind = v as typeof kind; room = 60 }} />
        {#if !profile.searched && !profile.err}<span class="muted thinking" role="status">Going through your games…</span>
        {:else}<span class="muted">{kind === 'brilliant' ? 'You gave up material, and it was right.' : 'The only good move there was, and you found it.'}</span>{/if}</div>
      {#if shown && list.length}{@render about(shown)}
        <div class="tiles">{#each list.slice(0, room) as f (id(f))}
          <button class="tile" aria-pressed={id(f) === id(shown)} onclick={() => choose(f)}><Mini fen={f.fen} orientation={f.game.my_color} last={f.from + f.to} /><span class="nm">{moveNo(f)}</span><span class="muted small clip">{opp(f.game)}</span></button>
        {/each}</div>
        {#if list.length > room}<button class="more" onclick={() => (room += 60)}>Show {Math.min(60, list.length - room)} more</button>{/if}
      {:else if profile.searched}<p class="empty">None yet in the games analysed so far.</p>{/if}

    {:else if tab === 'awards'}
      <p class="muted">{#if ready}<b>{reached}</b> of {steps} steps reached.{' '}{/if}Each award starts as a pawn and ends as a king.</p>
      <div class="aws">{#each got as a (a.id)}
        {@const next = a.steps[a.step]}
        {@const from = a.steps[a.step - 1] ?? 0}
        <svelte:element this={a.game ? 'a' : 'div'} class="aw" class:none={!a.step} href={a.game ? `#/game/${a.game.id}` : undefined}>
          <span class="medal"><img src={piece('w' + PIECES[Math.max(0, a.step - 1)])} alt="" /></span>
          <span class="at"><span class="l"><b>{a.name}</b><b class="val">{a.value}{a.unit}</b></span>
            <span class="muted small">{a.about}</span>
            <span class="bar"><i style:scale="{next ? Math.max(0, Math.min(1, (a.value - from) / (next - from))) : 1} 1"></i></span>
            <span class="muted small clip">{[next && `Next at ${next}${a.unit}`, a.note].filter(Boolean).join('. ') || 'All steps reached'}</span></span>
        </svelte:element>{/each}</div>

    {:else}
      <p class="muted"><b>{lands.length}</b> {lands.length === 1 ? 'country' : 'countries'} met, <b>{lands.filter(l => l.won).length}</b> beaten.{#if profile.landsLeft}{' '}{profile.landsOf - profile.landsLeft} of {profile.landsOf} opponents looked up so far. This is done once.{/if}</p>
      {#if profile.landsLeft && profile.landsOf}<span class="bar" role="progressbar" aria-label="Opponents looked up" aria-valuemin="0" aria-valuemax={profile.landsOf} aria-valuenow={profile.landsOf - profile.landsLeft}><i style:scale="{1 - profile.landsLeft / profile.landsOf} 1"></i></span>{/if}
      {#if lands.length}<div class="lands">{#each lands as l (l.code)}
        <div class="land" class:none={!l.won}><span class="fl"><Flag country={l.code} /></span><span class="at"><b class="clip">{l.name}</b><span class="muted small">{l.games.length} game{l.games.length === 1 ? '' : 's'}, {fmtPct(aggregate(l.games).score)}%</span></span></div>{/each}</div>
      {:else if !profile.landsLeft}<p class="empty">Nobody whose country is known yet.</p>{/if}
    {/if}
    </div>
  </section>{/key}
</div>

<style>
  .who { display: flex; align-items: flex-start; gap: var(--s-5); padding: var(--in) var(--in) var(--s-4); }
  .pic { padding: 0; min-height: 0; background: none; border-radius: 0.75rem; flex: none; } .pic:hover:not(:disabled) { background: none; filter: brightness(1.08); }
  .id { flex: 1; min-width: 0; display: flex; flex-direction: column; gap: var(--s-1); }
  h1 { display: flex; align-items: center; gap: 0.5rem; min-width: 0; } h1 .clip { line-height: 1.3; }
  .motto { font-size: var(--fs-lg); overflow-wrap: anywhere; }
  .rec { display: flex; flex-direction: column; gap: var(--s-2); margin-top: var(--s-2); max-width: 26rem; }
  .todo { flex: none; }
  .tabs { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: var(--s-2) var(--s-3); padding: 0 var(--in) var(--s-4); }
  .body { gap: var(--s-6); padding-top: var(--s-4); }
  .body.tight { gap: var(--s-4); }
  .part { display: flex; flex-direction: column; gap: var(--s-2); }

  /* the ratings stand in one line, told apart by hairlines */
  .cells { margin: 0 calc(-1 * var(--s-4)); display: grid; grid-auto-flow: column; grid-auto-columns: minmax(0, 1fr); flex: none; }
  .cell { display: flex; flex-direction: column; gap: 2px; min-width: 0; padding: var(--s-2) var(--s-4); text-decoration: none; position: relative; border-radius: var(--r); }
  .cell:hover { background: var(--tint); }
  .cell + .cell::before { content: ''; position: absolute; left: 0; top: var(--s-2); bottom: var(--s-2); border-left: var(--hair) solid var(--line); }
  .v { display: flex; align-items: baseline; gap: var(--s-2); font-size: var(--fs-2xl); font-weight: 680; letter-spacing: -0.02em; line-height: 1.2; } .d { font-size: var(--fs-sm); font-weight: 600; letter-spacing: 0; }
  svg { width: 100%; height: 2.25rem; margin: var(--s-1) 0; overflow: visible; } path { fill: none; stroke: var(--text); stroke-width: 1.5; vector-effect: non-scaling-stroke; stroke-linejoin: round; }
  @container (max-width: 520px) { .cells { grid-auto-flow: row; grid-template-columns: 1fr 1fr; gap: var(--s-2) 0; } .cell:nth-child(odd)::before { display: none; } }

  .act { display: grid; grid-template-columns: 13rem minmax(0, 1fr); gap: var(--s-5); align-items: center; }
  @container (max-width: 520px) { .act { grid-template-columns: minmax(0, 1fr); } }
  .weeks { display: grid; grid-template: 1.1rem auto / repeat(var(--n), 16px); column-gap: 3px; justify-content: end; }
  .m { font-size: var(--fs-xs); white-space: nowrap; width: 0; line-height: 1; }
  .w { display: grid; grid-template-rows: repeat(7, 16px); row-gap: 3px; grid-row: 2; }
  i { font-style: normal; } .w i { border-radius: 3px; background: var(--tint-2); }
  .w .l1 { background: color-mix(in oklab, var(--d-win) 32%, var(--surface)); } .w .l2 { background: color-mix(in oklab, var(--d-win) 55%, var(--surface)); } .w .l3 { background: color-mix(in oklab, var(--d-win) 78%, var(--surface)); } .w .l4 { background: var(--d-win); }
  .w .later { visibility: hidden; }

  .top { flex-wrap: wrap; gap: var(--s-2) var(--s-3); }
  .on { display: flex; align-items: center; gap: var(--s-3); min-height: 2.25rem; } .on > span:nth-child(2) { flex: 1; min-width: 0; }
  .tiles { display: grid; grid-template-columns: repeat(auto-fill, minmax(8rem, 1fr)); gap: var(--s-3) var(--s-2); margin: 0 -5px; }
  .tile { flex-direction: column; align-items: stretch; gap: 2px; padding: 5px 5px 8px; min-width: 0; min-height: 0; background: none; text-align: left; font-weight: 400; line-height: 1.35; }
  .tile:hover:not(:disabled) { background: var(--tint-2); } .tile[aria-pressed='true'], .tile[aria-pressed='true']:hover:not(:disabled) { background: var(--mark-soft); }
  .nm { margin-top: 4px; font-weight: 600; } .more { align-self: center; flex: none; }

  .aws { display: grid; grid-template-columns: repeat(auto-fill, minmax(min(100%, 19rem), 1fr)); gap: var(--s-2) var(--s-5); margin: 0 -0.625rem; }
  .aw { display: flex; align-items: center; gap: var(--s-4); padding: 0.625rem; border-radius: var(--r); text-decoration: none; min-width: 0; } a.aw:hover { background: var(--tint-2); }
  .medal { flex: none; width: 3.75rem; height: 3.75rem; padding: 0.2rem; border-radius: 0.6rem; background: var(--sq-dark); }
  .medal img { width: 100%; height: 100%; }
  .none .medal { background: var(--tint-2); } .none img { opacity: 0.35; }
  .at { flex: 1; min-width: 0; display: flex; flex-direction: column; gap: 2px; line-height: 1.4; } .l { display: flex; justify-content: space-between; gap: var(--s-2); } .at b { font-weight: 640; }
  .bar { flex: none; margin: 4px 0 2px; }

  .lands { display: grid; grid-template-columns: repeat(auto-fill, minmax(13rem, 1fr)); gap: var(--s-4) var(--s-4); }
  .land { display: flex; align-items: center; gap: var(--s-3); min-width: 0; } .land.none .fl { opacity: 0.45; }
  .fl { flex: none; width: 2.9rem; font-size: 2.45rem; line-height: 0; }
  @media (max-width: 480px) { .who { gap: var(--s-4); } .word, .site { display: none; } .pic :global(.face) { width: 4.5rem !important; height: 4.5rem !important; } .on { flex-wrap: wrap; } }
</style>
