<script lang="ts">
  import { untrack, type Snippet } from 'svelte'
  import OnBoard from '../board/OnBoard.svelte'
  import Icon from '../Icon.svelte'
  import MoveCell from '../ui/MoveCell.svelte'
  import MoveTimes from '../ui/MoveTimes.svelte'
  import Seg from '../ui/Seg.svelte'
  import Switch from '../ui/Switch.svelte'
  import Tabs from '../ui/Tabs.svelte'
  import Chat from './Chat.svelte'
  import End from './End.svelte'
  import Calls from './Calls.svelte'
  import Friends from './Friends.svelte'
  import Pick from '../ui/Pick.svelte'
  import Slider from '../ui/Slider.svelte'
  import Tip from '../ui/Tip.svelte'
  import { how, timeControl } from '../history.svelte'
  import { editPlayer, mePlayer } from '../people.svelte'
  import { go, onControl } from '../router.svelte'
  import { prefs } from '../theme.svelte'
  import { rise } from '../motion.svelte'
  import { START } from '../stage.svelte'
  import { online as o } from './online.svelte'

  /** Playing people on Lichess: signing in, looking for an opponent, the game. No engine, no signs and no win chance here: the
   *  rules forbid help of any kind. The review comes after the game. */
  let { against }: { against: Snippet } = $props()
  const POOL = ['600', '600+5', '900+10', '1200', '1800', '1800+20'], ALL = ['180+2', '300', '300+3', '600', '900+10', '1800'], LT = 'ct-li-tc', LR = 'ct-li-rated', LC = 'ct-li-color'
  type Want = 'random' | 'white' | 'black'
  const WANTS: { v: Want; l: string }[] = [{ v: 'random', l: 'Random' }, { v: 'white', l: 'White' }, { v: 'black', l: 'Black' }]
  let want = $state<Want>(WANTS.find(w => w.v === localStorage.getItem(LC))?.v ?? 'random')
  /** against whom: anyone, somebody by name, or Lichess's computer. The last two may also be quicker */
  type Mode = 'any' | 'friend' | 'ai'
  const MODES: { v: Mode; l: string }[] = [{ v: 'any', l: 'Anyone' }, { v: 'friend', l: 'Somebody you know' }, { v: 'ai', l: 'Computer' }]
  let mode = $state<Mode>(o.friend ? 'friend' : 'any'), level = $state(+(localStorage.getItem('ct-li-level') ?? 3)), span = $state(localStorage.getItem('ct-li-span') ?? '')
  $effect(() => { if (o.friend) mode = 'friend' })
  let tcAny = $state(localStorage.getItem(LT) ?? '900+10'), tcOwn = $state(localStorage.getItem(LT + '2') ?? '600')
  const TCS = $derived(mode === 'any' ? POOL : ALL), tc = $derived(mode === 'any' ? tcAny : tcOwn)
  function setTc(v: string) { if (mode === 'any') { tcAny = v; localStorage.setItem(LT, v) } else { tcOwn = v; localStorage.setItem(LT + '2', v) } }
  let rated = $state(localStorage.getItem(LR) !== '0')
  const base = $derived(+tc.split('+')[0]), inc = $derived(+(tc.split('+')[1] ?? 0))
  /** Lichess's own classes, each with a rating of its own */
  const speed = (v: string) => { const [b, i = 0] = v.split('+').map(Number); return b + 40 * i < 480 ? 'Blitz' : b + 40 * i < 1500 ? 'Rapid' : 'Classical' }
  const mySpeed = $derived(speed(o.s.seek ? `${o.s.seek.time * 60}+${o.s.seek.inc}` : tc).toLowerCase() as 'blitz' | 'rapid' | 'classical')
  const myRating = $derived(parseInt(o.s.ratings?.[speed(tcAny).toLowerCase() as 'rapid'] ?? '') || 0)
  const SPANS = [{ value: '', label: 'Any rating' }, ...[100, 200, 400].map(n => ({ value: String(n), label: `Within ${n} of mine` })), { value: 'up', label: 'Mine and above' }]
  const range = $derived(!span || !myRating ? null : span === 'up' ? [myRating, 4000] : [Math.max(0, myRating - +span), myRating + +span])
  const seek = () => { const [b, i = 0] = tcAny.split('+').map(Number); return o.do('seek', { time: b / 60, inc: i, rated, color: want, span: range }) }
  async function start() {
    if (mode === 'any') return seek()
    if (mode === 'ai') return o.do('computer', { level, base, inc, color: want })
    if (await o.do('challenge', { name: o.friend.trim(), base, inc, rated, color: want })) o.friend = ''
  }
  /** the board before the game stands the way it will */
  const mine = $derived((o.s.seek?.color ?? o.s.out?.color ?? want) === 'black' ? 'b' as const : 'w' as const)
  const g = $derived(o.g)
  // every news is a new object: what hangs on the game or its end asks these
  const gid = $derived(g?.id), over = $derived(!!g?.end)
  const color = $derived(g?.color ?? 'w'), them = $derived(color === 'w' ? 'b' as const : 'w' as const)
  const seatOf = (c: 'w' | 'b') => { const s = g![c]; return c === color ? { ...mePlayer(c, s.name), rating: s.rating, gain: s.gain } : { color: c, name: s.name, rating: s.rating, gain: s.gain, site: s.name === 'Anonymous' || s.ai ? undefined : '@' + s.name } }
  const last = $derived(o.at > 0 ? o.moves[o.at - 1] : null)
  const secs = (t: number | null) => (t == null ? 0 : Math.max(0, Math.ceil(t - o.now / 1000)))
  const waited = $derived(o.s.seek ?? o.s.out ? Math.max(0, Math.floor(o.now / 1000 - (o.s.seek ?? o.s.out)!.since)) : 0)
  const pairs = $derived(Array.from({ length: Math.ceil(o.moves.length / 2) }, (_, i) => i * 2))
  const longest = $derived(Math.max(1, ...o.moves.map((_, i) => o.spent(i) ?? 0)))
  const title = $derived(!g?.end ? (o.mine ? 'Your move' : `${g?.[them].name} is thinking`)
    : g.end.result === 'none' ? 'The game was aborted' : `${g.end.result === 'win' ? 'You won' : g.end.result === 'loss' ? 'You lost' : 'A draw'} ${g.end.how === 'abandoned' ? 'because a player left' : how(g.end.how)}`)
  const line = $derived(!g ? '' : g.end ? (g.rated ? 'Rated game on Lichess' : 'Casual game on Lichess')
    : o.note ? o.note : g.first && o.mine ? `Make your first move within ${secs(g.first)} s` : `${g.rated ? 'Rated' : 'Casual'}, ${timeControl(g.inc ? `${g.base}+${g.inc}` : String(g.base))}`)
  let sure = $state(false)
  /** what the panel shows during a game; the next game starts with the moves again */
  let tab = $state<'moves' | 'chat' | 'info'>('moves')
  const show = (v: string) => { tab = v as typeof tab; o.openChat(v === 'chat') }
  $effect(() => { gid; untrack(() => show('moves')); return () => untrack(() => o.openChat(false)) })
  const INFO = $derived(!g ? [] : [['Opponent', `${g[them].name}${g[them].rating ? `, ${g[them].rating}` : ''}`], ['You', `${g[color].name}${g[color].rating ? `, ${g[color].rating}` : ''}`], ['Your colour', color === 'w' ? 'White' : 'Black'],
    ['Time', `${timeControl(g.inc ? `${g.base}+${g.inc}` : String(g.base))}, ${speed(`${g.base}+${g.inc}`).toLowerCase()}`], ['Game', g.rated ? 'Rated' : 'Casual'], ...(g.stake ? [['Your rating', (['win', 'draw', 'loss'] as const).map(k => `${k} ${g.stake![k] > 0 ? '+' : g.stake![k] < 0 ? '−' : '±'}${Math.abs(g.stake![k])}`).join(', ')]] : [])])
  $effect(() => { gid; over; sure = false })
  let sheet: HTMLElement | undefined = $state()
  $effect(() => { o.at; requestAnimationFrame(() => {
    const e = sheet?.querySelector<HTMLElement>('[aria-current]'), b = sheet?.getBoundingClientRect(), r = e?.getBoundingClientRect()
    if (sheet && b && r) sheet.scrollTop += Math.min(0, r.top - b.top - 12) + Math.max(0, r.bottom - b.bottom + 12)
  }) })
  const jump = (k: number) => { o.back = k + 1 >= o.moves.length ? null : k + 1 }
  function onkey(e: KeyboardEvent) {
    const t = e.target as HTMLElement
    if (['INPUT', 'TEXTAREA', 'SELECT'].includes(t?.tagName) || e.ctrlKey || e.metaKey || e.altKey || document.querySelector('.jump, .menu')) return
    if (g && e.key === 'ArrowLeft') o.look(-1)
    else if (g && e.key === 'ArrowRight') o.look(1)
    else if (g && e.key === 'Home') o.look(-9999)
    else if (g && e.key === 'End') o.back = null
    else if (e.key === 'Enter' && !onControl(e) && g?.saved) go('/game/' + g.saved)
    else return
    e.preventDefault()
  }
</script>

<svelte:window onkeydown={onkey} />

{#if g?.end}{@const own = o.s.inbox?.some(c => c.fits && c.name === g[them].name)}
  <End id={g.id} result={g.end.result} how={g.end.result === 'none' ? 'Nothing changes' : g.end.how === 'abandoned' ? 'because a player left' : how(g.end.how)} me={seatOf(color)} them={seatOf(them)} saved={g.saved} looking={o.back != null} rated={g.rated}
       acts={[...(g[them].name !== 'Anonymous' && g.end.result !== 'none' ? [{ l: own ? 'Accept rematch' : 'Rematch', f: () => o.do('rematch'), off: o.busy }] : []), ...(g[them].ai ? [] : [{ l: 'Next opponent', f: seek, off: o.busy }])]} />{/if}
{#if g}
  <OnBoard fen={o.fens[o.at]} orientation={color} lastMove={last ? [last.from, last.to] : null} movable={o.back == null && o.mine ? color : 'none'} premove={o.back == null && o.live && !o.mine ? color : null}
           onmove={(m) => o.play(m.san)} top={seatOf(them)} bottom={seatOf(color)} clocks={{ base: g.base, left: o.clock, turn: o.back == null ? o.running : null, low: o.low }} />
{:else}
  <OnBoard fen={START} orientation={mine} movable="none" top={{ color: mine === 'w' ? 'b' : 'w', name: 'Your opponent', anon: true }} bottom={o.s.name ? { ...mePlayer(mine, o.s.name), rating: o.s.ratings?.[mySpeed] } : mePlayer(mine)} clocks={{ base, left: () => base, turn: null }} />
{/if}

<div class="stack">
{#if !g}
  <section class="sec" aria-label="Play on Lichess">
    <div class="sec-body first">
      {#if !o.s.seek && !o.s.out && !o.s.opening}{@render against()}{/if}
      {#if o.s.name}<Calls />{/if}
      {#if !o.s.name}
        <div class="tx"><h1>Play people on Lichess</h1><p class="muted">Real opponents on this board. The games count for your Lichess rating, and each one is analysed here when it is over. You need a free Lichess account.</p></div>
        <a class="btn primary big" href="/api/online/login">Sign in on lichess.org</a>
        <p class="muted small">This app may play games for you and see and change whom you follow. It never sees your password. During a game the engine, hints and reviews are off: help of any kind is against the rules.</p>
      {:else if o.s.seek}
        <div class="tx" in:rise={{ y: 5, ms: 260 }}><h1>Looking for an opponent</h1><p class="muted">{o.s.seek.rated ? 'Rated' : 'Casual'}, {o.s.seek.color === 'random' ? '' : `you play ${o.s.seek.color}, `}{timeControl(o.s.seek.inc ? `${o.s.seek.time * 60}+${o.s.seek.inc}` : String(o.s.seek.time * 60))}. {waited} s so far. The game starts by itself.</p></div>
        <button class="big" onclick={() => o.do('cancel')} disabled={o.busy}>Cancel</button>
      {:else if o.s.out}
        <div class="tx" in:rise={{ y: 5, ms: 260 }}><h1>Waiting for {o.s.out.name}</h1><p class="muted">{o.s.out.rated ? 'Rated' : 'Casual'}, {o.s.out.color === 'random' ? '' : `you play ${o.s.out.color}, `}{timeControl(o.s.out.inc ? `${o.s.out.base}+${o.s.out.inc}` : String(o.s.out.base))}. {waited} s so far. The game starts when they accept.</p></div>
        <button class="big" onclick={() => o.do('cancel')} disabled={o.busy}>Cancel</button>
      {:else if o.s.opening}
        <div class="tx"><h1>The game starts</h1><p class="muted">Connecting to Lichess.</p></div>
      {:else}
        <div class="tx"><h1>Play on Lichess</h1><p class="muted">{mode === 'any' ? 'Lichess finds the opponent.' : mode === 'friend' ? 'They get the challenge on Lichess and can accept or decline it.' : 'Stockfish on Lichess, always casual.'}</p></div>
        <Seg wide label="Against" options={MODES} value={mode} onchange={(v) => { mode = v; if (v !== 'friend') o.friend = '' }} />
        {#if mode === 'friend'}<Friends />{/if}
        {#if mode === 'ai'}<div class="line"><span class="tx"><b>Level {level}</b><span class="muted small">1 is the weakest, 8 the strongest</span></span><Slider label="Level" min={1} max={8} value={level} onchange={(v) => { level = v; localStorage.setItem('ct-li-level', String(v)) }} /></div>{/if}
        <div class="tiles" role="group" aria-label="Time">{#each TCS as v}<button aria-pressed={v === tc} onclick={() => setTc(v)}><b>{timeControl(v)}</b><span>{speed(v)}</span></button>{/each}</div>
        <div class="line"><span class="tx"><b>Your colour</b><span class="muted small">{mode !== 'any' ? (want === 'random' ? 'Either one' : `You play ${want}`) : want === 'random' ? 'White and black about equally often' : 'Finding an opponent can take longer'}</span></span><Seg label="Your colour" options={WANTS} value={want} onchange={(v) => { want = v; localStorage.setItem(LC, v) }} /></div>
        {#if mode === 'any' && myRating}<div class="line"><span class="tx"><b>Opponent's rating</b><span class="muted small">{range ? `${range[0]} ${range[1] >= 4000 ? 'and above' : `to ${range[1]}`}. Can take longer` : 'Lichess looks for somebody near yours'}</span></span><Pick label="Opponent's rating" align="end" options={SPANS} value={span} onchange={(v) => { span = v; localStorage.setItem('ct-li-span', v) }} /></div>{/if}
        {#if mode !== 'ai'}<div class="line"><span class="tx"><b>Rated</b><span class="muted small">{rated ? `Counts for your ${speed(tc).toLowerCase()} rating` : 'Just for fun, your rating stays as it is'}</span></span><Switch label="Rated" on={rated} onchange={(v) => { rated = v; localStorage.setItem(LR, v ? '1' : '0') }} /></div>{/if}
        <button class="primary big" onclick={start} disabled={o.busy || (mode === 'friend' && !o.friend.trim())}>{mode === 'any' ? 'Find an opponent' : mode === 'ai' ? 'Start' : 'Send the challenge'}</button>
        <div class="line foot"><span class="muted small clip">Signed in as {o.s.name}</span><button class="quiet small" onclick={() => o.do('logout')} disabled={o.busy}>Sign out</button></div>
        {#if !o.s.more}<p class="muted small"><a href="/api/online/login">Sign in once more</a> to give an opponent time in a game, to follow people and to see who of them is online. Your present sign-in only allows playing.</p>{/if}
      {/if}
      {#if o.err || o.s.err}<p class="err" role="alert">{o.err || o.s.err}</p>{/if}
    </div>
  </section>
{:else}
  <section class="sec" aria-label="The game"><div class="sec-head tabbed"><div class="say" aria-live="polite">{#key title}<h1 in:rise={{ y: 5, ms: 260 }}>{title}</h1>{/key}{#if o.news}<button class="news" onclick={() => show('chat')} in:rise={{ y: 4, ms: 260 }}><i></i><span class="clip">{g[them].name}: {o.news}</span></button>{:else}<p class="muted clip">{line}</p>{/if}</div>
    {#if o.err || o.s.err}<p class="err" role="alert">{o.err || o.s.err}</p>{/if}
    <Tabs wide label="Show" tabs={[{ v: 'moves', l: 'Moves' }, { v: 'chat', l: 'Chat', n: o.unread }, { v: 'info', l: 'Info' }]} value={tab} onchange={show} /></div></section>
  {#if tab === 'chat'}<section class="sec grow" aria-label="Chat"><Chat /></section>
  {:else if tab === 'info'}<section class="sec grow" aria-label="About the game"><dl>{#each INFO as [k, v]}<div><dt class="muted">{k}</dt><dd class="clip">{v}</dd></div>{/each}</dl>
    <p class="links"><a href="https://lichess.org/{g.id}" target="_blank" rel="noreferrer">This game on Lichess</a>{#if g[them].name !== 'Anonymous' && !g[them].ai}<button class="text" onclick={() => editPlayer(seatOf(them))}>Profile of {g[them].name}</button>{/if}</p></section>
  {:else}<section class="sec grow" aria-label="Moves">
    <div class="moves" bind:this={sheet}>
      {#each pairs as i}<div class="pair"><span class="muted small">{i / 2 + 1}</span>{#each [i, i + 1] as k}{#if o.moves[k]}<MoveCell san={o.moves[k].san} kind={null} me={(k % 2 ? 'b' : 'w') === color} on={o.at === k + 1} onclick={() => jump(k)} />{:else}<span></span>{/if}{/each}{#if prefs.v.listTimes}<MoveTimes each={[o.spent(i), o.spent(i + 1)]} {longest} />{/if}</div>{/each}
      {#if !o.moves.length}<p class="muted">The moves appear here.</p>{/if}
    </div>
  </section>{/if}
  <section class="sec" aria-label="Controls"><div class="sec-foot ctl">
    <div class="keys">
      {#each [['first', 'Start', 'Home', () => o.look(-9999), o.at === 0], ['prev', 'Back', '←', () => o.look(-1), o.at === 0], ['next', 'Forward', '→', () => o.look(1), o.back == null], ['last', 'Now', 'End', () => (o.back = null), o.back == null]] as [ic, tx, ky, f, off]}
        <Tip text={tx as string} keys={ky as string}>{#snippet children(props)}<button {...props} onclick={f as () => void} disabled={off as boolean} aria-label={tx as string}><Icon name={ic as any} /></button>{/snippet}</Tip>
      {/each}
    </div>
    {#if g.end}
      {#if g.saved}<a class="btn primary big" href="#/game/{g.saved}">Review this game <kbd>↵</kbd></a>{:else if g.end.result !== 'none' && !o.s.err}<button class="primary big" disabled>Fetching the game…</button>{/if}
      <Calls />
      {#if o.s.out}<div class="ask" in:rise={{ y: 4, ms: 220 }}><span class="clip">Waiting for {o.s.out.name}, {waited} s</span><span class="spacer"></span><button onclick={() => o.do('cancel')} disabled={o.busy}>Cancel</button></div>
      {:else}<div class="keys">{#if g[them].name !== 'Anonymous'}<button onclick={() => o.do('rematch')} disabled={o.busy}><Icon name="retry" size={16} /> Rematch</button>{/if}{#if !g[them].ai}<button onclick={seek} disabled={o.busy}>Next opponent</button>{/if}<button onclick={() => o.do('leave')} disabled={o.busy}>Done</button></div>{/if}
    {:else if sure}
      <div class="ask" in:rise={{ y: 4, ms: 220 }}><span>Resign? It counts as a loss.</span><span class="spacer"></span><button class="quiet" onclick={() => (sure = false)}>Play on</button><button class="primary" onclick={() => o.do('resign')} disabled={o.busy}>Resign</button></div>
    {:else if g.gone != null}
      <div class="ask" in:rise={{ y: 4, ms: 220 }}><span>{g[them].name} has left.</span><span class="spacer"></span>{#if secs(g.gone) === 0}<button class="quiet" onclick={() => o.do('claim-draw')} disabled={o.busy}>Call it a draw</button>{/if}<button class="primary" onclick={() => o.do('claim')} disabled={o.busy || secs(g.gone) > 0}>{secs(g.gone) ? `Claim the win in ${secs(g.gone)} s` : 'Claim the win'}</button></div>
    {:else if g.offer}
      <div class="ask" in:rise={{ y: 4, ms: 220 }}><span>{g[them].name} {g.offer === 'draw' ? 'offers a draw.' : 'asks to take a move back.'}</span><span class="spacer"></span><button class="quiet" onclick={() => o.do(`no-${g!.offer}`)} disabled={o.busy}>Decline</button><button class="primary" onclick={() => o.do(g!.offer!)} disabled={o.busy}>Accept</button></div>
    {:else}
      <div class="keys acts" class:four={o.moves.length > 1 && o.s.more && !g[them].ai}>
        {#if o.moves.length < 2}<button class="quiet" onclick={() => o.do('abort')} disabled={o.busy}><Icon name="close" size={15} /> Abort</button>
        {:else}
          {#if g.asked === 'takeback'}<button class="quiet" onclick={() => o.do('no-takeback')} disabled={o.busy}>Withdraw request</button>
          {:else}<button class="quiet" onclick={() => o.takeBack()} disabled={o.busy} title={g[them].ai ? 'Your last move is taken back at once' : `Asks ${g[them].name} to let you take your last move back`}>Take back</button>{/if}
          {#if o.threefold}<button class="quiet" onclick={() => o.do('draw')} disabled={o.busy} title="The same position three times: the game is a draw if you say so">Claim a draw</button>
          {:else if !g[them].ai}<button class="quiet" onclick={() => o.do('draw')} disabled={o.busy || !!g.asked}>{g.asked === 'draw' ? 'Draw offered' : 'Offer a draw'}</button>{/if}
          {#if o.s.more && !g[them].ai}<button class="quiet" onclick={() => o.do('time')} disabled={o.busy} title="{g[them].name} gets 15 seconds more">Give 15 s</button>{/if}
          <button class="quiet" onclick={() => (sure = true)}><Icon name="flag" size={16} /> Resign</button>{/if}
      </div>
    {/if}
  </div></section>
{/if}
</div>

<style>
  .first { padding-top: var(--in); gap: var(--s-5); } .tx { display: flex; flex-direction: column; gap: 3px; } .tx h1 { font-size: var(--fs-2xl, 1.625rem); }
  /* the times are what is chosen here, so they are the big thing. The chosen one is yellow as everywhere; white is only the button that starts */
  .tiles { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 6px; }
  .tiles button { flex-direction: column; justify-content: center; gap: 2px; height: 4.25rem; padding: 0; border-radius: var(--r-lg); background: var(--tint); color: var(--text); transition: background-color var(--t-out) var(--soft); }
  .tiles button:hover:not(:disabled) { background: var(--tint-2); transition-duration: var(--t-in); } .tiles b { font-size: var(--fs-lg); font-weight: 640; line-height: 1.3; } .tiles span { font-size: var(--fs-sm); font-weight: 400; color: var(--muted); }
  .tiles button[aria-pressed='true'], .tiles button[aria-pressed='true']:hover:not(:disabled) { background: var(--mark); color: var(--mark-ink); } .tiles button[aria-pressed='true'] span { color: inherit; }
  .line { display: flex; align-items: center; justify-content: space-between; gap: var(--s-4); min-width: 0; } .line b { font-weight: 600; }
  .foot { margin-top: calc(-1 * var(--s-3)); } .foot button { margin-right: -0.6rem; }
  .say { display: flex; flex-direction: column; gap: 2px; min-width: 0; padding-right: 4.5rem; } .say h1 { font-size: var(--fs-xl); }
  /* a message stands in the place of the line under the title, so nothing moves */
  .news { align-self: flex-start; max-width: 100%; min-height: 0; padding: 0; gap: 0.45rem; background: none !important; font-weight: 550; line-height: 1.5; } .news i { flex: none; width: 0.5rem; height: 0.5rem; border-radius: 50%; background: var(--mark); }
  /* the words stand on the edge between the two sections */
  .tabbed { padding-bottom: 0; }
  dl { margin: 0; padding: var(--s-3) var(--in); } dl div { display: flex; justify-content: space-between; gap: var(--s-4); min-height: 2.5rem; align-items: center; } dd { margin: 0; font-weight: 550; } .links { display: flex; flex-direction: column; align-items: flex-start; gap: var(--s-2); margin: 0; padding: 0 var(--in) var(--in); }
  .ctl { display: flex; flex-direction: column; gap: var(--s-2); } .ctl > .big { width: 100%; }
  .keys { display: grid; grid-auto-flow: column; grid-auto-columns: minmax(0, 1fr); gap: 4px; } .keys button { padding-inline: 0; min-width: 0; }
  .four { grid-auto-flow: row; grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .ask { display: flex; align-items: center; gap: var(--s-2); min-height: 2.25rem; }
  .moves { flex: 1; min-height: 0; overflow: auto; padding: var(--in); }
  .pair { display: grid; grid-template-columns: 2.2rem minmax(0, 1fr) minmax(0, 1fr) auto; align-items: center; gap: 2px; }
  @media (max-width: 820px), (max-aspect-ratio: 1/1) { .moves { max-height: 24rem; } }
</style>
