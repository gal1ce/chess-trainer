<script lang="ts">
  import { onMount, untrack } from 'svelte'
  import { Tooltip } from 'bits-ui'
  import { go, route } from './lib/router.svelte'
  import { loadSettings, settings, setFocus, ui } from './lib/stores.svelte'
  import { loadLabelLevels } from './lib/labels.svelte'
  import { gamesStamp, lastSync, pollStatus, status, syncing, syncNow } from './lib/status.svelte'
  import { history, loadHistory } from './lib/history.svelte'
  import { loadTrain } from './lib/train/counts.svelte'
  import { session } from './lib/train/session.svelte'
  import { loadOwn } from './lib/art.svelte'
  import { adopt, prefs, setUi } from './lib/theme.svelte'
  import { timeAgo } from './lib/format'
  import { glideTo, leave, rise } from './lib/motion.svelte'
  import { stage } from './lib/stage.svelte'
  import Icon, { type IconName } from './lib/Icon.svelte'
  import Tip from './lib/ui/Tip.svelte'
  import Jump from './lib/ui/Jump.svelte'
  import PlayerCard from './lib/play/PlayerCard.svelte'
  import Notice from './lib/ui/Notice.svelte'
  import Board from './lib/board/Board.svelte'
  import HeatMap from './lib/board/HeatMap.svelte'
  import Strip from './lib/board/Strip.svelte'
  import WinBar from './lib/board/WinBar.svelte'
  import Play from './lib/pages/Play.svelte'
  import Practice from './lib/pages/Practice.svelte'
  import Games from './lib/pages/Games.svelte'
  import Openings from './lib/pages/Openings.svelte'
  import Progress from './lib/pages/Progress.svelte'
  import Review from './lib/pages/Review.svelte'
  import Settings from './lib/pages/Settings.svelte'
  import Setup from './lib/pages/Setup.svelte'
  import Squares from './lib/pages/Squares.svelte'

  type Item = { path: string; label: string; icon: IconName }
  const NAV: Item[] = [
    { path: '/', label: 'Practice', icon: 'practice' },
    { path: '/play', label: 'Play', icon: 'bot' },
    { path: '/games', label: 'Games', icon: 'games' },
    { path: '/openings', label: 'Openings', icon: 'openings' },
    { path: '/progress', label: 'Progress', icon: 'progress' },
    { path: '/coords', label: 'Squares', icon: 'squares' },
  ]
  const SETTINGS: Item = { path: '/settings', label: 'Settings', icon: 'settings' }
  const ALL = [...NAV, SETTINGS]

  // coming back to the app (after playing on chess.com) pulls new games right away
  onMount(() => {
    const back = () => { if (document.visibilityState === 'visible') syncNow(true) }
    document.addEventListener('visibilitychange', back)
    window.addEventListener('focus', back)
    return () => { document.removeEventListener('visibilitychange', back); window.removeEventListener('focus', back) }
  })
  onMount(() => {
    Promise.all([loadSettings(), loadOwn()]).then(adopt)
    loadLabelLevels()
    loadHistory()
    loadTrain()
    return pollStatus()
  })
  // a game arrived or finished analysis: the shared game list and the training counts follow
  let stamp = ''
  $effect(() => {
    const s = gamesStamp()
    if (s && stamp && s !== stamp) { loadHistory(); loadTrain() }
    stamp = s
  })

  let jump = $state(false)
  function onkey(e: KeyboardEvent) {
    if (setup) return
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k') { e.preventDefault(); jump = !jump; return }
    // Escape leaves focus mode from anywhere, also out of a text field, unless something on the page wanted it first
    if (e.key === 'Escape' && ui.theatre) {
      if (!jump && !document.querySelector('.menu')) setTimeout(() => { if (!e.defaultPrevented) setFocus(false) })
      return
    }
    const t = e.target as HTMLElement
    if (jump || (t && (['INPUT', 'TEXTAREA', 'SELECT'].includes(t.tagName) || t.isContentEditable))) return
    if (e.ctrlKey || e.metaKey || e.altKey) return
    if (e.key === '/') { e.preventDefault(); jump = true }
    else if (e.key === 't') setFocus(!ui.theatre)
    else if (e.key === 'f' && !wide) stage.flip()
    else if (!ui.theatre && !ui.session) {
      const it = ALL[+e.key - 1]
      if (it) go(it.path)
    }
  }

  // nobody has said who they are yet: only the questions, no way round them into an empty app
  const setup = $derived(settings.v.setup_done === false)
  const section = $derived.by(() => {
    if (setup) return '/setup'
    const p = '/' + (route.parts[0] ?? '')
    return p === '/train' ? '/' : p
  })
  const page = $derived(section + (section === '/game' ? '/' + route.parts[1] : ''))
  const isOn = (p: string) => section === p || (p === '/games' && section === '/game')
  // Progress is about all the games at once, so it has no position to show
  const wide = $derived(section === '/progress')
  // on a phone these pages start with their list, not with the board
  const listFirst = $derived(['/games', '/openings', '/settings'].includes(section))

  const left = $derived.by(() => {
    const g = status.v?.games ?? {}
    return (g.queued ?? 0) + (g.analysing ?? 0) + (g.pending ?? 0)
  })
  const syncText = $derived(syncing() ? 'Syncing…' : left ? `Analysing, ${left} left` : lastSync() ? `Synced ${timeAgo(lastSync())}` : 'Get new games')

  // the yellow square goes to the page you are on, the way a move is marked on the board
  let rail: HTMLElement | undefined = $state()
  let mark: HTMLElement | undefined = $state()
  const place = (instant = false) => mark && glideTo(mark, rail?.querySelector<HTMLElement>('.to[aria-current]'), instant)
  $effect(() => { section; if (rail) place() })
  $effect(() => {
    if (!rail) return
    const ro = new ResizeObserver(() => place(true))
    ro.observe(rail)
    return () => ro.disconnect()
  })
  // The page you leave fades at once; the one you open arrives in parts, from the side it has in the rail: from below when
  // you go down the list, from above when you go up. Plain CSS on opacity and position, so a busy page cannot make it stutter.
  const order = (p: string) => (p.startsWith('/game/') ? 2.5 : ALL.findIndex(n => n.path === p))
  let dir = $state(1), at = untrack(() => page)
  $effect.pre(() => { if (page !== at) { dir = order(page) < order(at) ? -1 : 1; at = page } })
  // turned by hand: the same position from the other side, with the names and the win bar following. It holds for the page
  // or the practice position at hand; the next one starts from the player's own side again
  const subject = $derived(page + (section === '/' ? `/${session.it?.id ?? ''}` : ''))
  $effect.pre(() => { subject; stage.turned = false })
  const turned = $derived(stage.turned && !stage.p.fixed)
  const p = $derived.by(() => {
    const q = stage.p
    if (!turned) return q
    return { ...q, orientation: (q.orientation ?? 'w') === 'w' ? 'b' as const : 'w' as const, top: q.bottom, bottom: q.top,
      bar: q.bar ? { now: q.bar.now == null ? null : 100 - q.bar.now } : q.bar }
  })
</script>

<svelte:window onkeydown={onkey} />
<svelte:head><title>{session.phase === 'run' ? `${session.done} of ${session.slots.length} · Chess Trainer` : 'Chess Trainer'}</title></svelte:head>

{#snippet flipper()}
  {#if !p.fixed && !wide}<Tip text="Flip the board" keys="F">{#snippet children(props)}
    <button {...props} class="quiet small icon" onclick={() => stage.flip()} aria-pressed={turned} aria-label="Flip the board"><Icon name="flip" size={18} /></button>{/snippet}</Tip>{/if}
{/snippet}

{#snippet dest(n: Item, i: number)}
  <a class="to" href="#{n.path}" aria-current={isOn(n.path) ? 'page' : undefined} aria-keyshortcuts={String(i + 1)}>
    <Icon name={n.icon} size={21} filled={isOn(n.path)} />
    <span>{n.label}</span>
    {#if n.path === '/' && session.phase === 'run'}<i class="run" aria-label="session in progress"></i>{/if}
  </a>
{/snippet}

<Tooltip.Provider delayDuration={450} skipDelayDuration={250}>
  <div class="shell" class:focus={ui.theatre} class:setup class:wide class:listFirst class:menu-r={prefs.v.menuAt === 'r'} class:board-r={prefs.v.boardAt === 'r'} class:bar-r={prefs.v.barAt === 'r'} class:cols-r={prefs.v.colsAt === 'r'}>
    <nav class="rail" aria-label="Main" bind:this={rail} inert={ui.theatre || setup}>
      <span class="mark" bind:this={mark} aria-hidden="true"></span>
      {#each NAV as n, i}{@render dest(n, i)}{/each}
      <div class="spacer"></div>
      <Tip text="Jump to a game or page" keys="Ctrl K" side={prefs.v.menuAt === 'r' ? 'left' : 'right'}>{#snippet children(props)}
        <button {...props} class="quiet icon tool" onclick={() => (jump = true)} aria-label="Jump to a game or page"><Icon name="search" /></button>{/snippet}</Tip>
      <Tip text={syncText} side={prefs.v.menuAt === 'r' ? 'left' : 'right'}>{#snippet children(props)}
        <button {...props} class="quiet icon tool" class:busy={syncing() || left > 0} onclick={() => syncNow()} aria-label="{syncText}. Fetch new games"><Icon name="sync" /></button>{/snippet}</Tip>
      <Tip text={prefs.v.sound ? 'Turn sound off' : 'Turn sound on'} side={prefs.v.menuAt === 'r' ? 'left' : 'right'}>{#snippet children(props)}
        <button {...props} class="quiet icon tool" onclick={() => setUi({ sound: !prefs.v.sound })} aria-label={prefs.v.sound ? 'Turn sound off' : 'Turn sound on'}><Icon name={prefs.v.sound ? 'sound' : 'mute'} /></button>{/snippet}</Tip>
      <Tip text={prefs.v.mode === 'dark' ? 'Light mode' : 'Dark mode'} side={prefs.v.menuAt === 'r' ? 'left' : 'right'}>{#snippet children(props)}
        <button {...props} class="quiet icon tool" onclick={() => setUi({ mode: prefs.v.mode === 'dark' ? 'light' : 'dark' })} aria-label={prefs.v.mode === 'dark' ? 'Light mode' : 'Dark mode'}><Icon name={prefs.v.mode === 'dark' ? 'sun' : 'moon'} /></button>{/snippet}</Tip>
      {@render dest(SETTINGS, NAV.length)}
    </nav>

    {#if settings.loaded}
      <div class="table">
      <section class="boardcol" aria-label="Board" inert={wide}>
        <div class="strip">
          {#if p.top}<Strip player={p.top} fen={p.fen} tray={p.tray !== false && prefs.v.showTaken} />{/if}
          <span class="spacer"></span>
          {@render flipper()}
          {#if !setup}<Tip text="Focus mode" keys="T">{#snippet children(props)}
            <button {...props} class="quiet small icon" onclick={() => setFocus(true)} aria-label="Focus mode"><Icon name="focus" size={18} /></button>{/snippet}</Tip>{/if}
        </div>
        <div class="mid">
          <div class="gut">{#if p.bar && prefs.v.showBar}<div class="gutin" in:rise={{ y: 0, ms: 300 }}><WinBar bar={p.bar} color={p.orientation ?? 'w'} /></div>{/if}</div>
          <div class="bd" bind:this={stage.el}>
            <Board {...p} />
            {#if p.heat}<HeatMap heat={p.heat} orientation={p.orientation ?? 'w'} />{/if}
          </div>
        </div>
        <div class="strip">{#if p.bottom}<Strip player={p.bottom} fen={p.fen} tray={p.tray !== false && prefs.v.showTaken} />{/if}</div>
      </section>

      <main>
        {#if ui.theatre}<div class="leave">{@render flipper()}<button class="small quiet" onclick={() => setFocus(false)}><Icon name="close" size={13} /> Leave focus mode <kbd>Esc</kbd></button></div>{/if}
        {#key page}
          <div class="view" style:--dir={dir} out:leave={{ ms: 90 }}>
            {#if section === '/setup'}<Setup />
            {:else if section === '/'}<Practice />
            {:else if section === '/play'}<Play />
            {:else if section === '/games'}<Games />
            {:else if section === '/game'}<Review id={route.parts[1]} />
            {:else if section === '/openings'}<Openings />
            {:else if section === '/progress'}<Progress />
            {:else if section === '/coords'}<Squares />
            {:else if section === '/settings'}<Settings />
            {:else}<div class="sec"><div class="sec-head"><h1>No such page</h1><p class="muted">Nothing lives at {route.path}. <a href="#/">Go to Practice</a>.</p></div></div>{/if}
          </div>
        {/key}
      </main>
      </div>
    {/if}
  </div>
  <Jump bind:open={jump} />
  <PlayerCard />
  {#if !setup}<Notice />{/if}
</Tooltip.Provider>

<style>
  /* One table: the board and what belongs to it lie on a single surface beside the rail. The board's size comes from
     the window and the size setting, never from the page, so it is the same on every page. It is kept to a multiple
     of 8 px: whole-pixel squares, no strip left over at the edge.
     --free-w is the width the board and the panel share; --b-max the largest board that leaves the panel --side-min;
     --side-w what the panel has beside that largest board. */
  .shell {
    --pad: clamp(8px, 1vh, 14px); --edge-in: clamp(6px, 0.7vh, 10px); --strip: 2.75rem; --gut: 1.25rem; --gutgap: 0.5rem; --gap: clamp(4px, 0.6vw, 14px);
    --side-min: clamp(21rem, 31vw, 32rem);
    --free-w: calc(100vw - var(--rail-w) - var(--pad) - var(--edge-in) - var(--gut) - var(--gutgap) - var(--gap));
    --room: min(100dvh - 2 * var(--pad) - 2 * var(--edge-in) - 2 * var(--strip), var(--free-w) - var(--side-min));
    --b-max: round(down, max(17rem, var(--room)), 8px);
    --b: round(down, max(17rem, var(--room) * var(--bs, 1)), 8px);
    --side-w: calc(var(--free-w) - var(--b-max));
    display: grid; grid-template-columns: var(--rail-w) minmax(0, 1fr); height: 100dvh; overflow: hidden;
  }
  /* focus mode: no rail, no names, no margin round the table; the size setting is for the normal view */
  .shell.focus { --rail-w: 0px; --pad: 0px; --edge-in: 8px; --strip: 0px; --bs: 1; }

  /* ------------------------------------------------ rail */
  .rail { position: relative; isolation: isolate; display: flex; flex-direction: column; align-items: center; gap: var(--s-1); padding: var(--pad) 0; min-width: 0; overflow: hidden; transition: opacity var(--t-out) var(--soft); }
  .focus .rail, .setup .rail { opacity: 0; padding: 0; }
  .shell.setup { --rail-w: 0px; } .setup .table { margin: var(--pad); }
  .focus .strip { display: none; }
  .focus .table { border-radius: 0; box-shadow: none; }
  .mark { position: absolute; left: 0; top: 0; z-index: -1; background: var(--mark); border-radius: var(--r-lg); opacity: 0; }
  .to { position: relative; flex: none; width: 3.875rem; height: 3.375rem; display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 4px; border-radius: var(--r-lg); color: var(--muted); text-decoration: none; font-size: var(--fs-xs); font-weight: 600; }
  .to:hover { color: var(--text); background: var(--tint-2); }
  .to[aria-current] { color: var(--mark-ink); background: transparent; }
  .run { position: absolute; top: 7px; right: 15px; width: 7px; height: 7px; border-radius: 50%; background: var(--c-blunder); box-shadow: 0 0 0 2px var(--ground); }
  .tool { flex: none; }
  .busy :global(svg) { animation: spin 1.1s linear infinite; }

  /* ------------------------------------------------ the table */
  .table { position: relative; display: grid; grid-template-columns: auto minmax(0, 1fr); min-width: 0; margin: var(--pad) var(--pad) var(--pad) 0; background: var(--surface); border-radius: var(--r-xl); box-shadow: var(--lift); overflow: hidden; transition: background-color var(--t-out) var(--soft); }
  .boardcol { padding: var(--edge-in) 0 var(--edge-in) var(--edge-in); width: calc(var(--edge-in) + var(--gut) + var(--gutgap) + var(--b)); align-self: center; transition: opacity var(--t-out) var(--soft), translate var(--t-move) var(--out); }
  /* the space is on the board's side, so both names stand equally far from it */
  .strip { height: var(--strip); padding: 0 0 0.375rem calc(var(--gut) + var(--gutgap)); display: flex; align-items: center; gap: var(--s-2); overflow: hidden; }
  .mid + .strip { padding-top: 0.375rem; padding-bottom: 0; }
  .mid { display: grid; grid-template-columns: var(--gut) var(--b); column-gap: var(--gutgap); height: var(--b); }
  .gut, .gutin { height: 100%; min-width: 0; }
  .bd { position: relative; width: var(--b); height: var(--b); }

  /* the same parts in the player's order (Settings, Layout). A page only ever knows its own side of the table */
  .bar-r .mid { grid-template-columns: var(--b) var(--gut); } .bar-r .gut { order: 2; }
  .bar-r .strip { padding-left: 0; padding-right: calc(var(--gut) + var(--gutgap)); }
  @media (min-width: 821px) and (min-aspect-ratio: 1001/1000) {
    .menu-r { grid-template-columns: minmax(0, 1fr) var(--rail-w); } .menu-r .rail { order: 2; } .menu-r .table { margin: var(--pad) 0 var(--pad) var(--pad); }
    .board-r .table { grid-template-columns: minmax(0, 1fr) auto; }
    .board-r .boardcol { order: 2; padding: var(--edge-in) var(--edge-in) var(--edge-in) 0; }
    .board-r:not(.wide) main { padding: 0 var(--gap) 0 0; }
  }

  main { display: grid; grid-template: auto minmax(0, 1fr) / minmax(0, 1fr); min-width: 0; min-height: 0; padding-left: var(--gap); }
  .view { grid-area: 2 / 1; container: side / inline-size; min-width: 0; min-height: 0; height: 100%; overflow: auto; scrollbar-width: none; }
  .view :global(:is(.stack, .two, .three) > .sec), .view :global(.pg > :is(header, .hero)) { animation: arrive var(--t-page) var(--out) backwards; }
  .view :global(:is(.stack, .two) > .sec:nth-child(2)), .view :global(.pg > .hero) { animation-delay: calc(var(--t-page) * 0.13); }
  .view :global(:is(.stack, .two) > .sec:nth-child(n + 3)), .view :global(.three > .sec) { animation-delay: calc(var(--t-page) * 0.24); }
  .view :global(.three > .sec:nth-child(2)) { animation-delay: calc(var(--t-page) * 0.32); } .view :global(.three > .sec:nth-child(3)) { animation-delay: calc(var(--t-page) * 0.4); }
  .view:global([inert]) :global(*) { animation: none !important; }
  @keyframes -global-arrive { from { opacity: 0; transform: translateY(calc(var(--dir, 1) * 2.25rem)); } 45% { opacity: 1; } }
  /* the way out has a line of its own, so it never lies on what the page puts in that corner */
  .leave { grid-area: 1 / 1; display: flex; justify-content: flex-end; padding: var(--s-2) var(--s-3) 0; }

  /* Progress: the board steps aside and the page takes the whole table */
  .wide .boardcol { position: absolute; left: 0; opacity: 0; translate: -3% 0; pointer-events: none; z-index: -1; }
  .wide main { grid-column: 1 / -1; padding-left: 0; }

  /* ------------------------------------------------ upright windows and phones: board on top, page below, tabs at the bottom */
  @media (max-width: 820px), (max-aspect-ratio: 1/1) {
    .shell, .shell.focus {
      --rail-w: 0px; --strip: 2.75rem; --gut: 0.875rem; --gutgap: 0.4rem; --tabs: 3.625rem; --gap: 0px; --edge-in: 10px;
      --b: round(down, min(100vw - 2 * var(--edge-in) - var(--gut) - var(--gutgap), var(--tall, 62dvh)), 8px);
      display: block; height: 100dvh; overflow: auto; padding-bottom: var(--tabs); background: var(--surface);
    }
    .shell.focus { --tabs: 0px; --strip: 0px; --tall: 78dvh; }
    .focus .rail, .setup .rail { display: none; }
    .shell.setup { --tabs: 0px; --tall: 38dvh; } .setup .table { margin: 0; }
    .rail { position: fixed; z-index: 50; inset: auto 0 0 0; height: var(--tabs); flex-direction: row; justify-content: space-around; padding: 0 var(--s-1); background: var(--surface); border-top: var(--hair) solid var(--line); }
    .rail .tool, .rail .spacer { display: none; }
    .to { width: auto; flex: 1; height: 3.125rem; font-size: 0.6875rem; gap: 2px; }
    .run { right: calc(50% - 18px); }
    .table { display: block; margin: 0; border-radius: 0; box-shadow: none; overflow: visible; min-height: calc(100dvh - var(--tabs)); }
    .boardcol { margin: 0 auto; padding: var(--s-1) 0; width: calc(var(--gut) + var(--gutgap) + var(--b)); }
    main { display: block; height: auto; position: relative; }
    .view { height: auto; overflow: visible; }
    .view:global([inert]) { position: absolute; inset: 0 0 auto; }
    .view :global(:is(.stack, .two)) { height: auto; grid-auto-rows: auto; grid-template-rows: none !important; }
    .view :global(.grow), .view :global(.sec-body) { flex: none; }
    .listFirst .boardcol { display: none; }
  }
</style>
