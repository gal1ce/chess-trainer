<script lang="ts">
  import { onMount, untrack } from 'svelte'
  import OnBoard from '../board/OnBoard.svelte'
  import Report from '../review/Report.svelte'
  import GameChart from '../review/GameChart.svelte'
  import Past from '../play/Games.svelte'
  import MoveCell from '../ui/MoveCell.svelte'
  import MoveTimes from '../ui/MoveTimes.svelte'
  import Tip from '../ui/Tip.svelte'
  import Icon from '../Icon.svelte'
  import Face from '../ui/Face.svelte'
  import Flag from '../ui/Flag.svelte'
  import Colour from '../play/Colour.svelte'
  import Seg from '../ui/Seg.svelte'
  import End from '../play/End.svelte'
  import Tabs from '../ui/Tabs.svelte'
  import Step from '../ui/Step.svelte'
  import Online from '../play/Online.svelte'
  import { online } from '../play/online.svelte'
  import Says from '../play/Says.svelte'
  import Title from '../ui/Title.svelte'
  import { game as g, tcOf, tcText } from '../play/game.svelte'
  import { bots, botPlayer, card, mePlayer } from '../people.svelte'
  import { history, timeControl } from '../history.svelte'
  import { fmtSan } from '../format'
  import { go, onControl, route } from '../router.svelte'
  import { prefs, setUi } from '../theme.svelte'
  import { rise, unfold } from '../motion.svelte'
  import { START } from '../stage.svelte'

  onMount(() => g.resume())
  // who sits on the other side: a bot, or somebody on Lichess
  const WITH = 'ct-with'
  let who = $state(route.query.on === 'lichess' ? 'people' : localStorage.getItem(WITH) ?? 'bots')
  function setWho(v: string) { who = v; localStorage.setItem(WITH, v) }
  $effect(() => { if (route.query.on === 'lichess') who = 'people' })
  const people = $derived(online.on || (!g.bot && who === 'people'))
  const PICK = 'ct-bot'
  let picked = $state(localStorage.getItem(PICK) ?? '')
  const bot = $derived(bots().find(b => b.id === picked) ?? bots()[Math.min(1, bots().length - 1)])
  let side = $state<'w' | 'b' | 'r'>('w')
  // the time control: the one used last, at first the one played most on chess.com
  // a row each for bullet, blitz and rapid
  const TCS = ['', '60', '60+1', '120+1', '180', '180+2', '300', '300+5', '600', '900+10', '1800'], LT = 'ct-tc'
  let tcPick = $state<string | null>(localStorage.getItem(LT)), own = $state(false)
  const most = $derived.by(() => { const c = new Map<string, number>(); for (const x of history.games) if (!x.bot && x.time_control && tcOf(x.time_control)) c.set(x.time_control, (c.get(x.time_control) ?? 0) + 1); return [...c].sort((a, b) => b[1] - a[1])[0]?.[0] ?? '600' })
  const tcs = $derived(tcPick ?? most), tc = $derived(tcOf(tcs)), custom = $derived(own || !TCS.includes(tcs))
  function setTc(v: string) { own = false; tcPick = v; localStorage.setItem(LT, v) }
  let mins = $state(10), plus = $state(5)
  function setOwn() {
    const m = Math.min(180, Math.max(0.5, +mins || 10)), i = Math.min(60, Math.max(0, Math.round(+plus || 0)))
    setTc(tcText({ base: Math.round(m * 60), inc: i })); own = true
  }
  function openOwn() { if (tc) { mins = tc.base / 60; plus = tc.inc } setOwn() }
  /** each can be switched on and off at any time, also in the middle of a game */
  const HELP = [{ k: 'ratePlay', l: 'Move signs', t: 'Every move gets a sign, such as !! or ??' }, { k: 'playBar', l: 'Win chance', t: 'The bar beside the board' }, { k: 'playBest', l: 'Best move', t: 'An arrow shows the best move all the time' }, { k: 'talk', l: 'Chat', t: 'The bot says something now and then' }] as const
  function aid(k: (typeof HELP)[number]['k']) {
    const on = !prefs.v[k]
    // the bar can be switched off for the whole app; whoever asks for it here wants to see it
    setUi({ [k]: on, ...(k === 'playBar' && on ? { showBar: true } : {}) }); g.watch()
  }
  const name = (v: string) => (v ? timeControl(v) : 'None')
  function choose(id: string) { picked = id; localStorage.setItem(PICK, id) }
  const add = () => (card.v = { bot: { id: 'b' + Date.now().toString(36), name: '', title: '', elo: 700, about: '' }, fresh: true, done: choose })
  const start = (b = bot, c = side) => { g.start(b, c === 'r' ? (Math.random() < 0.5 ? 'w' : 'b') : c, tc) }
  const score = (id: string) => {
    const x = history.games.filter(y => y.bot === id), n = (r: string) => x.filter(y => y.result === r).length
    return x.length ? [n('win') && `${n('win')} won`, n('draw') && `${n('draw')} drawn`, n('loss') && `${n('loss')} lost`].filter(Boolean).join(', ') : ''
  }

  /** the one being played, under the name it has now; once it is over, at the strength it was played at */
  const them = $derived(g.bot && { ...g.bot, ...bots().find(b => b.id === g.bot!.id), elo: g.bot.elo })
  const color = $derived(g.bot ? g.color : side === 'b' ? 'b' : 'w')
  const other = $derived(color === 'w' ? 'b' as const : 'w' as const)
  const last = $derived(g.at > 0 ? g.moves[g.at - 1] : null)
  const jump = (k: number) => { g.back = k + 1 >= g.moves.length ? null : k + 1 }
  const longest = $derived(Math.max(1, ...g.moves.map((_, i) => g.spent(i) ?? 0)))
  const played = $derived(g.moves.map((_, i) => ({ color: i % 2 ? 'b' : 'w', fen: g.fens[i], spent: g.spent(i), loss: 0 })))
  /** the player's chances after every move; one Stockfish has not looked at yet stands where the one before it did */
  const chances = $derived.by(() => { let v = 50; return g.fens.map((f, i) => { const l = g.looks[f]; if (l) v = (i % 2 ? 'b' : 'w') === color ? l.wp : 100 - l.wp; return v }) })
  /** the bot's words stay while the player thinks. Whoever moves at once still gets the time to read them */
  let words = $state.raw<{ key: string; text: string } | null>(null), since = 0
  $effect(() => {
    const s = g.says, w = untrack(() => words)
    if (s?.now) { if (w?.key !== s.key) { words = s; since = performance.now() } return }
    if (!w) return
    if (!g.bot || !prefs.v.talk || g.back != null) { words = null; return }
    const t = setTimeout(() => (words = null), Math.max(0, since + 1800 + w.text.length * 60 - performance.now()))
    return () => clearTimeout(t)
  })
  let sure = $state<'abort' | 'resign' | null>(null)
  $effect(() => { g.bot; g.end; sure = null })
  /** after the game: the report first, the moves one click away */
  let tab = $state<'report' | 'moves'>('report')
  $effect(() => { if (!g.end) tab = 'report' })
  /** the signs given while playing, once every move has one */
  const early = $derived.by(() => { if (!g.end || !prefs.v.ratePlay) return null; const l = g.moves.map((_, i) => g.rated(i)); return l.length && l.every(Boolean) ? l as NonNullable<(typeof l)[number]>[] : null })
  const report = $derived(!!g.end && prefs.v.ratePlay && tab === 'report')
  /** the same game among the others: once it is analysed, it has the accuracy of both */
  const filed = $derived(g.saved ? history.games.find(x => x.id === g.saved) : undefined)
  const pairs = $derived(Array.from({ length: Math.ceil(g.moves.length / 2) }, (_, i) => i * 2))
  let sheet: HTMLElement | undefined = $state()
  $effect(() => { g.at; requestAnimationFrame(() => {
    // only the list moves, never the page: on a phone the board stays where it is
    const e = sheet?.querySelector<HTMLElement>('[aria-current]'), b = sheet?.getBoundingClientRect(), r = e?.getBoundingClientRect()
    if (sheet && b && r) sheet.scrollTop += Math.min(0, r.top - b.top - 12) + Math.max(0, r.bottom - b.bottom + 12)
  }) })
  function onkey(e: KeyboardEvent) {
    if (people) return
    const t = e.target as HTMLElement
    if (['INPUT', 'TEXTAREA', 'SELECT'].includes(t?.tagName) || e.ctrlKey || e.metaKey || e.altKey || document.querySelector('.jump, .menu')) return
    if (g.bot && e.key === 'ArrowLeft') g.look(-1)
    else if (g.bot && e.key === 'ArrowRight') g.look(1)
    else if (g.bot && e.key === 'Home') g.look(-9999)
    else if (g.bot && e.key === 'End') g.back = null
    else if (g.mine && e.key.toLowerCase() === 'h') g.help()
    else if (e.key === 'Enter' && !onControl(e)) { if (!g.bot) { if (!bot) return; start() } else if (g.saved) go('/game/' + g.saved); else return }
    else return
    e.preventDefault()
  }
</script>

<svelte:window onkeydown={onkey} />

{#snippet against()}<div class="against"><Tabs line label="Play against" tabs={[{ v: 'bots', l: 'Bots' }, { v: 'people', l: 'People on Lichess', n: online.s.inbox?.length }]} value={who} onchange={setWho} /></div>{/snippet}
{#snippet help()}<div class="pick aids" role="group" aria-label="Help while you play">{#each HELP as h (h.k)}<button aria-pressed={prefs.v[h.k]} title={h.t} onclick={() => aid(h.k)}>{h.l}</button>{/each}</div>{/snippet}

{#if people}<Online {against} />{:else}
{#if g.end && them}<End id={g.saved ?? ''} result={g.end.result} how={g.end.how} me={mePlayer(color)} them={botPlayer(them, other)} saved={g.saved} looking={g.back != null} {early}
     acts={[{ l: 'Rematch', f: () => start(bots().find(b => b.id === g.bot!.id) ?? bot, other) }, { l: 'New game', f: () => g.leave() }]} />{/if}
{#if them}
  <OnBoard fen={g.fens[g.at]} orientation={color} lastMove={last ? [last.from, last.to] : null} rating={g.rated(g.at - 1)} movable={g.back == null && g.mine ? color : 'none'} premove={g.back == null && !g.end && !g.mine ? color : null}
           marks={g.hint ? [{ sq: g.hint.uci.slice(0, 2), kind: 'hint' }] : []} arrows={g.hint?.all ? [{ from: g.hint.uci.slice(0, 2), to: g.hint.uci.slice(2, 4), kind: 'hint' }] : g.best ? [{ from: g.best.slice(0, 2), to: g.best.slice(2, 4), kind: 'best' }] : []}
           bar={prefs.v.playBar ? { now: chances[g.at], was: g.at ? chances[g.at - 1] : undefined } : null}
           onmove={(m) => g.play(m.san)} says={prefs.v.talk ? { now: words, late: g.moves.length > 0 } : null} top={botPlayer(them, other)} bottom={mePlayer(color)} clocks={g.tc ? { base: g.tc.base, left: g.clock, turn: g.back == null ? g.running : null, low: g.low } : null} />
{:else}
  <!-- the first move may be made at once: it starts the game -->
  <OnBoard fen={START} orientation={color} bar={prefs.v.playBar ? { now: 50 } : null} movable={side === 'w' && bot ? 'w' : 'none'} onmove={(m) => { start(bot, 'w'); return g.play(m.san) }} top={bot ? botPlayer(bot, other) : null} bottom={mePlayer(color)} clocks={tc ? { base: tc.base, left: () => tc?.base ?? null, turn: null } : null} />
{/if}

<div class="stack">
{#if !g.bot && !bot}
  <section class="sec"><div class="sec-head"><h1>Start the app again to play</h1><p class="muted">The bots need the new server: stop run.sh and run it once more.</p></div></section>
{:else if !g.bot}
  <div class="two">
  <section class="sec" aria-label="Play a bot">
    <div class="sec-body first">
      {@render against()}
      {#if bot}<div class="one"><div class="tx"><h1 class="nm"><span class="clip">Play {bot.name}</span></h1><p class="muted">{bot.about}</p></div><span class="spacer"></span><Colour value={side} onchange={(v) => (side = v)} /></div>{/if}
      <div class="set"><span class="muted">Time</span><div class="tcs"><div class="pick" role="group" aria-label="Time">{#each [...TCS, 'own'] as v}{@const on = v === 'own' ? custom : !custom && v === tcs}<button aria-pressed={on} onclick={() => (v === 'own' ? openOwn() : setTc(v))}>{v === 'own' ? 'Other' : name(v)}</button>{/each}</div>
          {#if custom}<div class="own" transition:unfold><div><span><Step label="Minutes" zero="" unit="min" step={1} max={180} value={mins} onchange={(v) => { mins = v; setOwn() }} /></span></div><div><span><Step label="Seconds more for each move" zero="None" unit="s" step={1} max={60} value={plus} onchange={(v) => { plus = Math.round(v); setOwn() }} /></span>more for each move</div></div>{/if}</div>
        <span class="muted">Help</span>{@render help()}</div>
      <div class="ctl"><button class="primary big" onclick={() => start()}>Start <kbd>↵</kbd></button></div>
    </div>
  </section>
  <section class="sec" aria-label="Bots">
    <div class="sec-head"><div class="row bh"><h2>Bots</h2><span class="spacer"></span><button class="small" onclick={add}><Icon name="plus" size={12} /> Add a bot</button></div></div>
    <div class="sec-body">
      <div class="bots">
        {#each bots() as b (b.id)}
          <div class="bot" class:on={b.id === bot?.id}>
            <button class="who" aria-pressed={b.id === bot?.id} onclick={() => choose(b.id)} ondblclick={() => start(b)}>
              <Face player={botPlayer(b, 'b')} size={3} />
              <span class="tx"><span class="nm"><Title title={b.title} /><b class="clip">{b.name}</b>{#if b.country}<Flag country={b.country} />{/if}<span class="muted">{b.elo}</span></span><span class="muted small clip">{b.about}</span></span><span class="spacer"></span><span class="muted small">{score(b.id)}</span>
            </button>
            <button class="quiet icon" aria-label="Change {b.name}" onclick={() => { choose(b.id); card.v = { bot: b } }}><Icon name="edit" size={18} /></button>
          </div>
        {/each}
      </div>
      {#if bot}<div class="past"><Past bot={bot.id} name={bot.name} /></div>{/if}
    </div>
  </section>
  </div>
{:else if them}
  <section class="sec" aria-label="The game">
    <div class="sec-head" class:talks={prefs.v.talk}>
      <div class="say" class:over={!!g.end} class:said={!!words} aria-live="polite">
        <div class="head">{#key g.end ? 'end' : g.thinking}<h1 in:rise={{ y: 5, ms: 260 }}>{g.end ? `${g.end.result === 'win' ? 'You won' : g.end.result === 'loss' ? 'You lost' : 'A draw'} ${g.end.how}` : g.thinking ? `${them.name} is thinking` : 'Your move'}</h1>{/key}
          <p class="muted clip">{g.opening || `You are ${color === 'w' ? 'White' : 'Black'}${g.tc ? `, ${timeControl(tcText(g.tc))}` : ''}`}</p></div>
        {#if words}<div class="here">{#key words.key}<Says text={words.text} by={them.name} late={g.moves.length > 0} />{/key}</div>{/if}
      </div>
      {#if g.err}<p class="err" role="alert">{g.err}</p>{/if}
      {#if g.end && prefs.v.ratePlay}<div in:rise={{ y: 6, ms: 300 }}><Seg label="Show" options={[{ v: 'report', l: 'Report' }, { v: 'moves', l: 'Moves' }]} value={tab} onchange={(v) => (tab = v as typeof tab)} /></div>{/if}
    </div>
  </section>
  {#if report}
    <section class="sec grow" aria-label="Report"><div class="sec-body first">
      <GameChart w={chances} cur={g.at - 1} pos={g.at} onjump={(p) => (g.back = p >= g.moves.length ? null : p)} name={(i) => (i ? `After ${Math.ceil(i / 2)}${i % 2 ? '.' : '…'} ${fmtSan(g.moves[i - 1].san, prefs.v.notation)}` : 'The start')} />
      <Report live game={{ ...filed, result: g.end!.result }} moves={played} rated={g.moves.map((_, i) => g.rated(i) ?? 'forced')} mine={color} player={(c) => (c === color ? mePlayer(c) : botPlayer(them, c))} cur={g.at - 1} onjump={jump} />
      <Past bot={them.id} name={them.name} />
    </div></section>
  {:else}
    <section class="sec grow" aria-label="Moves">
      <div class="moves" bind:this={sheet}>
        {#each pairs as i}<div class="pair"><span class="muted small">{i / 2 + 1}</span>{#each [i, i + 1] as k}{#if g.moves[k]}<MoveCell san={g.moves[k].san} kind={g.rated(k)} me={(k % 2 ? 'b' : 'w') === color} on={g.at === k + 1} onclick={() => jump(k)} />{:else}<span></span>{/if}{/each}{#if g.tc && prefs.v.listTimes}<MoveTimes each={[g.spent(i), g.spent(i + 1)]} {longest} />{/if}</div>{/each}
        {#if !g.moves.length}<p class="muted">The moves appear here.</p>{/if}
      </div>
    </section>
  {/if}
  <section class="sec" aria-label="Controls"><div class="sec-foot ctl">
    <div class="keys">
      {#each [['first', 'Start', 'Home', () => g.look(-9999), g.at === 0], ['prev', 'Back', '←', () => g.look(-1), g.at === 0], ['next', 'Forward', '→', () => g.look(1), g.back == null], ['last', 'Now', 'End', () => (g.back = null), g.back == null]] as [ic, tx, ky, f, off]}
        <Tip text={tx as string} keys={ky as string}>{#snippet children(props)}<button {...props} onclick={f as () => void} disabled={off as boolean} aria-label={tx as string}><Icon name={ic as any} /></button>{/snippet}</Tip>
      {/each}
    </div>
    {#if g.end}
      {#if g.saved}<a class="btn primary big" href="#/game/{g.saved}">Review this game <kbd>↵</kbd></a>{:else if g.err}<button class="primary big" onclick={() => g.save()}>Save it again</button>{/if}
      <div class="keys"><button onclick={() => start(bots().find(b => b.id === g.bot!.id) ?? bot, other)}><Icon name="retry" size={16} /> Rematch as {other === 'w' ? 'White' : 'Black'}</button>
        <button onclick={() => g.leave()}><Icon name="plus" size={14} /> New game</button></div>
    {:else if sure}
      <div class="sure" in:rise={{ y: 4, ms: 220 }}><span>{sure === 'abort' ? 'Abort? This game will not be kept.' : 'Resign? It counts as a loss.'}</span><span class="spacer"></span>
        <button class="quiet" onclick={() => (sure = null)}>Play on</button><button class="primary" onclick={() => (sure === 'abort' ? g.abort() : g.resign())}>{sure === 'abort' ? 'Abort' : 'Resign'}</button></div>
    {:else}
      <div class="keys words">
        {#if g.err && !g.mine}<button class="primary wide" onclick={() => g.reply()}>Ask again</button>{/if}
        <button class="quiet" onclick={() => g.help()} disabled={!g.mine || g.back != null || g.hinting || g.hint?.all}><Icon name="hint" size={16} /> {g.hint ? 'Show the move' : 'Hint'} <kbd>H</kbd></button>
        <button class="quiet" onclick={() => g.takeBack()} disabled={!g.canTakeBack}><Icon name="retry" size={16} /> Take back</button>
        <button class="quiet" onclick={() => (g.moves.length < 2 ? g.abort() : (sure = 'abort'))}><Icon name="close" size={15} /> Abort</button>
        <button class="quiet" onclick={() => (sure = 'resign')} disabled={g.moves.length < 2}><Icon name="flag" size={16} /> Resign</button></div>
    {/if}
    {#if !g.end}{@render help()}{/if}
  </div></section>
{/if}
</div>
{/if}

<style>
  /* the head of the panel: two words on the line that closes it, level with the board's buttons in the corner */
  .against { margin-top: calc(-1 * var(--s-2)); }
  .set { display: grid; grid-template-columns: auto minmax(0, 1fr); gap: var(--s-3) var(--s-4); align-items: center; } .set > span { align-self: start; line-height: 2.25rem; } .tcs { min-width: 0; }
  .pick { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 4px; } .pick button { padding: 0; font-weight: 550; } .pick button[aria-pressed='true'], .pick button[aria-pressed='true']:hover { background: var(--text); color: var(--surface); }
  .aids { grid-template-columns: repeat(4, minmax(0, 1fr)); }
  .own { display: flex; flex-wrap: wrap; gap: var(--s-2) var(--s-4); padding-top: var(--s-2); } .own div { display: flex; align-items: center; gap: var(--s-2); color: var(--muted); } .own span { width: 8.5rem; }
  .bots { display: flex; flex-direction: column; gap: 2px; margin: 0 -0.75rem; }
  .first { padding-top: var(--in); gap: var(--s-5, 1.5rem); } .one { display: flex; align-items: center; gap: var(--s-4); min-width: 0; } .one .nm { gap: 0.6rem; } .one h1.nm { font-size: var(--fs-2xl, 1.625rem); } .one .nm .muted { font-weight: 400; }
  .past { display: flex; flex-direction: column; gap: var(--s-4); padding-top: var(--s-6); }
  @media (max-width: 820px), (max-aspect-ratio: 1/1) { .moves { max-height: 24rem; } }
  /* one under the other: what starts a game is seen whole, the bots get the rest and scroll */
  @container side (max-width: 739px) { .two { height: 100%; grid-template-rows: auto minmax(8.5rem, 1fr); } :global(.cols-r) .two { grid-template-rows: minmax(8.5rem, 1fr) auto; } .bots { max-width: none; } }
  .bot { display: flex; align-items: center; border-radius: var(--r-lg); padding-right: var(--s-2); transition: background-color var(--t-out) var(--soft); }
  .bot:hover { background: var(--tint); transition-duration: var(--t-in); } .bot.on { background: var(--mark-soft); }
  .who { flex: 1; min-width: 0; justify-content: flex-start; gap: var(--s-4); padding: 0.6rem 0.75rem; background: none !important; text-align: left; font-weight: 400; }
  .tx { min-width: 0; display: flex; flex-direction: column; gap: 3px; } .nm { display: flex; gap: 0.45rem; align-items: center; font-size: var(--fs-lg); min-width: 0; } .nm b { font-weight: 640; }
  /* the corner belongs to the board's own buttons */
  .bh { padding-right: 4.5rem; }
  .say { display: flex; flex-direction: column; gap: 2px; min-width: 0; padding-right: 4.5rem; } .say h1 { font-size: var(--fs-xl); }
  .head { display: flex; flex-direction: column; gap: 2px; min-width: 0; }
  /* where the bot's picture is in the panel its words hang from it (Seat). Elsewhere the picture is above the board: the words stand
     in the place of this line, with the name, in room for two lines so nothing below moves */
  .here { display: contents; } :global(.shell.arena) .here { display: none; }
  :global(.shell:not(.arena)) .talks .say { min-height: 5.625rem; } :global(.shell:not(.arena)) .say.over { gap: var(--s-3); } :global(.shell:not(.arena)) .said:not(.over) .head { display: none; }
  .ctl { display: flex; flex-direction: column; gap: var(--s-2); } .ctl > .btn, .ctl > .big { width: 100%; }
  .keys { display: grid; grid-auto-flow: column; grid-auto-columns: minmax(0, 1fr); gap: 4px; } .keys button { padding-inline: 0; min-width: 0; }
  .words { grid-auto-flow: row; grid-template-columns: repeat(2, minmax(0, 1fr)); } .wide { grid-column: 1 / -1; }
  .sure { display: flex; align-items: center; gap: var(--s-2); min-height: 2.25rem; }
  .moves { flex: 1; min-height: 0; overflow: auto; padding: var(--in); }
  .pair { display: grid; grid-template-columns: 2.2rem minmax(0, 1fr) minmax(0, 1fr) auto; align-items: center; gap: 2px; }
</style>
