<script lang="ts">
  import { onDestroy, onMount } from 'svelte'
  import { api } from '../api'
  import { route, setQuery } from '../router.svelte'
  import { glideTo, rise, unfold } from '../motion.svelte'
  import OnBoard from '../board/OnBoard.svelte'
  import GetWriter from '../ui/GetWriter.svelte'
  import Seg from '../ui/Seg.svelte'
  import Color from '../ui/Color.svelte'
  import Slider from '../ui/Slider.svelte'
  import Step from '../ui/Step.svelte'
  import Pick from '../ui/Pick.svelte'
  import Range from '../ui/Range.svelte'
  import { saveSetting, saveSettings, settings } from '../stores.svelte'
  import CrowdFolder from '../ui/CrowdFolder.svelte'
  import { own, uploadOwn } from '../art.svelte'
  import { MIN_SIZE, THEMES, apply, isCustom, palette, prefs, resetColors, setColor, setUi, type Palette, type UiPrefs } from '../theme.svelte'
  import { EVENTS, NONE, PACKS, play, warm, type Sfx } from '../sound'
  import Switch from '../ui/Switch.svelte'
  import Land from '../ui/Land.svelte'
  import Layout from '../ui/Layout.svelte'
  import Accounts from '../ui/Accounts.svelte'
  import Choose from '../ui/Choose.svelte'
  import Photo from '../ui/Photo.svelte'
  import Title from '../ui/Title.svelte'
  import { lookUp, mePlayer, setTitle, siteCountry, titleOf, titles } from '../people.svelte'
  import Icon from '../Icon.svelte'
  import { look, restart, update } from '../update.svelte'
  import { timeAgo } from '../format'
  import { Chess } from 'chess.js'

  /** Eight parts, by what the player came to change; one is on screen at a time, beside the board that shows the result.
   *  Everything stands on two edges: names on the left one, controls on the right one. Pictures to choose from use the
   *  whole width between them. */
  const PARTS = [{ v: 'board', l: 'Board and pieces' }, { v: 'marks', l: 'On the board' }, { v: 'layout', l: 'Layout' }, { v: 'sound', l: 'Sounds' }, { v: 'look', l: 'App look' }, { v: 'games', l: 'You and your games' }, { v: 'claude', l: 'Explanations' }, { v: 'updates', l: 'Updates' }]
  const part = $derived(PARTS.some(p => p.v === route.query.part) ? route.query.part : 'board')
  const COLORS: { key: keyof Palette; label: string; help?: string }[] = [
    { key: 'ground', label: 'Background' }, { key: 'surface', label: 'Table' }, { key: 'text', label: 'Text' }, { key: 'accent', label: 'Main button' },
    { key: 'mark', label: 'Where you are', help: 'The page you are on, the move just played, the choice you made.' },
  ]
  /** while the colour of moves in advance is being chosen, two squares of the board show it */
  let capTimer: ReturnType<typeof setTimeout> | undefined
  /** typed letter by letter: only the number it ends with is stored */
  function dayCap(v: number) { settings.v.claude_daily_cap = Math.round(v); clearTimeout(capTimer); capTimer = setTimeout(() => save({ claude_daily_cap: Math.round(v) }), 500) }
  let trying = $state(false), preTimer: ReturnType<typeof setTimeout> | undefined
  function preColor(c: string) { setUi({ preColor: c }); trying = true; clearTimeout(preTimer); preTimer = setTimeout(() => (trying = false), 5000) }
  const PREVIEW = 'r1bqk2r/pppp1ppp/2n2n2/2b1p3/2B1P3/3P1N2/PPP2PPP/RNBQK2R w KQkq - 1 5'
  const PREVIEW_MOVES = ['e1g1', 'e8g8', 'c1g5', 'h7h6', 'g5f6', 'd8f6', 'b1c3', 'd7d6']
  let fen = $state(PREVIEW)
  let lastMove: [string, string] | null = $state(['f8', 'c5'])

  let nav: HTMLElement | undefined = $state(), thumb: HTMLElement | undefined = $state()
  const place = (instant = false) => thumb && glideTo(thumb, nav?.querySelector<HTMLElement>('[aria-current]'), instant)
  $effect(() => { part; if (nav) place() })
  $effect(() => { if (!nav) return; const ro = new ResizeObserver(() => place(true)); ro.observe(nav); return () => ro.disconnect() })

  // ---------------------------------------------------------------- the player
  const myself = $derived(mePlayer('w'))
  $effect(() => { if (part === 'games' && myself.site) lookUp(myself.site) })
  let meErr = $state('')
  const me = (patch: Record<string, unknown>) => { meErr = ''; saveSettings(patch).catch((e: any) => (meErr = e.message)) }

  // the key goes to the server and never comes back: the page only learns whether there is one
  let keyText = $state(''), keyErr = $state(''), keyBusy = $state(false)
  async function setKey(key: string) {
    keyBusy = true; keyErr = ''
    try { settings.v.lichess_token = (await api.post('/api/lichess/key', { key })).lichess; keyText = '' } catch (e: any) { keyErr = e.message }
    keyBusy = false
  }

  let asked = $state(false)      // only an answer to the button is worth saying
  $effect(() => { if (part === 'updates') { asked = false; look() } })
  async function check() { await look(true); asked = true; if (update.v?.available) update.open = true }

  type Flag = 'showLast' | 'showRating' | 'showDests' | 'showHover' | 'showCheck' | 'showArrows' | 'showDrawn' | 'showBar' | 'showTaken' | 'showClock' | 'premoves' | 'autoQueen' | 'whiteBottom' | 'listTimes' | 'listSigns' | 'confetti'
  const MARKS: { k: Flag; l: string; h?: string }[] = [
    { k: 'showLast', l: 'Last move', h: 'The two squares of the move just played.' },
    { k: 'showRating', l: 'How good it was', h: 'In a review. Against a bot the switch is under the moves.' },
    { k: 'showDests', l: 'Where a piece can go', h: 'Dots, and rings round what it can take.' },
    { k: 'showHover', l: 'Frame on the square under the mouse' },
    { k: 'showCheck', l: 'King in check' },
  ]
  const ARROWS: { k: Flag; l: string; h?: string }[] = [
    { k: 'showArrows', l: 'Arrows of the app', h: 'Hints, answers and lines. Without them an answer marks its two squares.' },
    { k: 'showDrawn', l: 'My own arrows and marks', h: 'Drawn with the right mouse button.' },
  ]
  const BESIDE: { k: Flag; l: string; h?: string }[] = [{ k: 'showBar', l: 'Win chance' }, { k: 'showTaken', l: 'Captured pieces' }, { k: 'showClock', l: 'Clocks' }]

  // ---------------------------------------------------------------- sounds
  const packName = $derived(PACKS.find(p => p.id === prefs.v.pack)?.name ?? PACKS[0].name)
  function setPack(id: string) {
    setUi({ pack: id }); warm()
    // enough to know it by: a move, a capture, a right answer
    clearTimeout(tryTimer); play('move', 0, id); play('capture', 330, id); tryTimer = setTimeout(() => play('correct', 0, id), 720)
  }
  let tryTimer: ReturnType<typeof setTimeout> | undefined
  function setSound(k: Sfx, v: string) {
    const { [k]: _, ...rest } = prefs.v.sounds
    setUi({ sounds: v ? { ...rest, [k]: v } : rest }); warm(); play(k)
  }
  let demoTimer: ReturnType<typeof setInterval> | undefined
  // a few moves play on the board so the pieces, sounds and animation can be judged
  function demo() {
    clearInterval(demoTimer)
    fen = PREVIEW; lastMove = null
    let i = 0
    const c = new Chess(PREVIEW)
    demoTimer = setInterval(() => {
      if (i >= PREVIEW_MOVES.length) return clearInterval(demoTimer)
      const u = PREVIEW_MOVES[i++]
      c.move({ from: u.slice(0, 2), to: u.slice(2, 4) })
      fen = c.fen(); lastMove = [u.slice(0, 2), u.slice(2, 4)]
    }, 700)
  }
  // the pieces can be picked up here, which is the only way to judge how they feel
  function onmove(m: { from: string; to: string; san: string }) {
    clearInterval(demoTimer)
    const c = new Chess(fen)
    c.move(m.san)
    fen = c.fen(); lastMove = [m.from, m.to]
    return true
  }

  const pal = $derived(palette(prefs.v))
  onDestroy(() => { clearInterval(demoTimer); clearTimeout(tryTimer) })

  // ---------------------------------------------------------------- who writes the explanations
  type Model = { id: string; name: string; description: string; efforts: string[]; older: boolean }
  const EFFORT: Record<string, string> = { low: 'Low', medium: 'Medium', high: 'High', xhigh: 'Extra high', max: 'Max' }
  const ORDER = Object.keys(EFFORT)
  let models = $state.raw<Model[] | null>(null), modelsErr = $state(''), changed = $state(''), saveErr = $state('')
  type Who = 'claude' | 'gemini'
  const NAME: Record<Who, string> = { claude: 'Claude', gemini: 'Gemini' }
  let has = $state.raw<(Record<Who, boolean> & { os: string }) | null>(null), who = $state<Who>('claude')
  // the list comes from the installed program, so it is right for this computer and this version
  function loadModels() {
    const w = who
    models = null; modelsErr = ''
    api.get('/api/claude/models?who=' + w).then(r => { if (w === who) { models = r.models; modelsErr = r.error ?? '' } }).catch(() => { if (w === who) { models = []; modelsErr = 'Restart the app to load the list' } })
  }
  onMount(() => { api.get('/api/setup').then(r => { has = r; who = r.writer ?? 'claude' }).catch(() => {}).finally(loadModels) })
  function setWho(w: Who) { who = w; changed = ''; save({ writer: w }); loadModels() }
  const inUse = $derived((settings.v[`${who}_model`] ?? '') as string), level = $derived(settings.v[`${who}_effort`] as string)
  const model = $derived(models?.find(m => m.id === inUse))
  const modelOptions = $derived([
    // a saved model the list does not have stays visible and stays chosen
    ...(models && !model ? [{ value: inUse, label: inUse || 'Default', note: modelsErr ? 'In use' : 'In use, but not in the list of this computer' }] : !models ? [{ value: inUse, label: inUse || 'Default' }] : []),
    ...(models ?? []).filter(m => !m.older).map(m => ({ value: m.id, label: m.name, note: m.description })),
    ...(models ?? []).filter(m => m.older).map(m => ({ value: m.id, label: m.name, group: 'Older models' })),
  ])
  const efforts = $derived(model ? model.efforts : ORDER)
  const save = (patch: Record<string, unknown>) => { saveErr = ''; saveSettings(patch).catch((e: any) => (saveErr = e.message)) }
  function setModel(id: string) {
    const m = models?.find(x => x.id === id), now = level
    changed = ''
    if (!m || !m.efforts.length || m.efforts.includes(now)) return save({ [`${who}_model`]: id })
    // this model does not have the level in use: take the nearest weaker one, and say so
    const to = m.efforts.filter(e => ORDER.indexOf(e) < ORDER.indexOf(now)).at(-1) ?? m.efforts[0]
    changed = `${m.name} has no ${EFFORT[now] ?? now} level, so it is set to ${EFFORT[to]}.`
    save({ [`${who}_model`]: id, [`${who}_effort`]: to })
  }

  // ---------------------------------------------------------------- the player's own pictures
  let piecesIn: HTMLInputElement | undefined = $state(), boardIn: HTMLInputElement | undefined = $state()
  let said = $state<{ kind: 'pieces' | 'board'; ok: boolean; text: string } | null>(null)
  async function take(kind: 'pieces' | 'board', e: Event) {
    const el = e.target as HTMLInputElement, files = [...(el.files ?? [])]
    el.value = ''
    if (!files.length) return
    try {
      await uploadOwn(kind, files)
      if (kind === 'pieces') await saveSetting('piece_set', 'own')
      else { setUi({ board: 'own' }); apply() }
      said = { kind, ok: true, text: 'Added.' }
    } catch (x: any) { said = { kind, ok: false, text: x.message } }
  }
</script>

<OnBoard {fen} {lastMove} rating={part === 'marks' && prefs.v.showRating && fen === PREVIEW ? 'book' : null} tray={false} marks={trying ? [{ sq: 'b1', kind: 'pre' }, { sq: 'c3', kind: 'pre' }] : []} movable="both" {onmove} arrows={part === 'marks' && fen === PREVIEW ? [{ from: 'c1', to: 'g5', kind: 'best' }] : []} />

{#snippet name(label: string, help = '')}<span class="n">{label}{#if help}<span class="help">{help}</span>{/if}</span>{/snippet}
{#snippet flags(list: { k: Flag; l: string; h?: string }[])}{#each list as f (f.k)}<div class="r">{@render name(f.l, f.h)}<Switch label={f.l} on={prefs.v[f.k]} onchange={(v) => setUi({ [f.k]: v } as Partial<UiPrefs>)} /></div>{/each}{/snippet}
{#snippet picked()}<span class="ok"><Icon name="check" size={9} /></span>{/snippet}

<div class="stack set">
  <section class="sec grow" aria-label="Settings">
    <div class="sec-head"><h1>Settings</h1></div>
    <div class="cols">
    <nav aria-label="Parts of the settings" bind:this={nav}><span class="thumb" bind:this={thumb} aria-hidden="true"></span>
      {#each PARTS as p}<button aria-current={part === p.v ? 'true' : undefined} onclick={() => setQuery({ part: p.v === 'board' ? '' : p.v })}>{p.l}</button>{/each}</nav>
    <div class="sec-body">
      {#key part}<div class="page" in:rise={{ y: 8, ms: 320 }}>
      {#if part === 'board'}
        <section><h2>Board</h2>
          <Choose what="board" />
          <div class="rows">
          {#if prefs.v.board === 'custom'}<div class="r" transition:unfold>{@render name('Your two colours')}<span class="row">
            <span class="own"><Color label="Light squares" value={prefs.v.boardLight} onchange={(v) => setUi({ boardLight: v })} />Light</span>
            <span class="own"><Color label="Dark squares" value={prefs.v.boardDark} onchange={(v) => setUi({ boardDark: v })} />Dark</span></span></div>{/if}
          <div class="r size">{@render name('Size')}<span class="row"><span class="muted small">{prefs.v.size >= 1 ? 'Largest' : `${Math.round(prefs.v.size * 100)}%`}</span><Slider label="Board size" say="{Math.round(prefs.v.size * 100)}%" min={MIN_SIZE} max={1} step={0.01} value={prefs.v.size} onchange={(size) => setUi({ size })} /></span></div>
          <div class="r">{@render name('Your own picture', 'A square picture of a whole board.')}<button onclick={() => boardIn?.click()}>{own.v.board ? 'Replace' : 'Choose a file'}</button></div>
          {#if said?.kind === 'board'}<p class="small {said.ok ? 'res-win' : 'err'}" role="status">{said.text}</p>{/if}
          </div>
          <input type="file" accept=".svg,.png,.webp,.jpg,.jpeg" bind:this={boardIn} onchange={(e) => take('board', e)} hidden />
        </section>
        <section><h2>Pieces</h2>
          <Choose what="pieces" />
          <div class="rows">
          <div class="r">{@render name('Your own set', 'Twelve pictures named like wP.svg or black-queen.png, chosen together.')}<button onclick={() => piecesIn?.click()}>{own.v.pieces ? 'Replace' : 'Choose files'}</button></div>
          {#if said?.kind === 'pieces'}<p class="small {said.ok ? 'res-win' : 'err'}" role="status">{said.text}</p>{/if}
          </div>
          <input type="file" accept=".svg,.png,.webp,.jpg,.jpeg" multiple bind:this={piecesIn} onchange={(e) => take('pieces', e)} hidden />
        </section>
      {:else if part === 'marks'}
        <section><h2>Squares</h2><div class="rows">
          <div class="r">{@render name('Coordinates')}<Pick align="end" label="Coordinates" options={[{ value: 'auto', label: 'Fade as I learn the squares' }, { value: 'full', label: 'On every square' }, { value: 'edge', label: 'On the edges' }, { value: 'faint', label: 'Faint, on the edges' }, { value: 'off', label: 'Off' }]} value={settings.v.coord_labels} onchange={(v) => saveSetting('coord_labels', v)} /></div>
          {@render flags(MARKS)}</div></section>
        <section><h2>Arrows</h2><div class="rows">{@render flags(ARROWS)}</div></section>
        <section><h2>Beside the board</h2><div class="rows">{@render flags(BESIDE)}</div></section>
        <section><h2>Moving</h2><div class="rows">
          <div class="r">{@render name('Move a piece by')}<Seg label="Move a piece by" options={[{ v: 'both', l: 'Either' }, { v: 'drag', l: 'Dragging' }, { v: 'click', l: 'Clicking' }]} value={prefs.v.moveBy} onchange={(v) => setUi({ moveBy: v as UiPrefs['moveBy'] })} /></div>
          {@render flags([{ k: 'premoves', l: 'Moves in advance', h: 'Played the moment it is your turn.' }])}
          {#if prefs.v.premoves}<div class="r" transition:unfold>{@render name('Colour of moves in advance', 'The two squares, until the move is played.')}<span class="row">{#if prefs.v.preColor}<button class="quiet" onclick={() => preColor('')}>Original</button>{/if}<Color label="Colour of moves in advance" value={prefs.v.preColor || '#181614'} onopen={() => preColor(prefs.v.preColor)} onchange={preColor} /></span></div>{/if}
          {@render flags([{ k: 'autoQueen', l: 'Always promote to a queen', h: 'Hold Ctrl as the pawn arrives to choose another piece.' }])}
          <div class="r">{@render name('Animation')}<span class="row"><button class="quiet" onclick={demo}>Play a few moves</button><Seg label="Movement" options={[{ v: 'slow', l: 'Slow' }, { v: 'normal', l: 'Normal' }, { v: 'fast', l: 'Fast' }, { v: 'off', l: 'Off' }]} value={prefs.v.animation} onchange={(v) => setUi({ animation: v as UiPrefs['animation'] })} /></span></div>
        </div></section>
        <section><h2>After a game</h2><div class="rows">{@render flags([{ k: 'confetti', l: 'Confetti for a win', h: 'When you beat a bot.' }])}</div></section>
      {:else if part === 'layout'}
        <section><h2>Where things stand</h2>
          <p class="help lead">Drag a part to its place, or press it to change sides.<span class="thin"> In a narrow window like this one only the win chance moves.</span></p>
          <Layout />
          <div class="rows">{@render flags([{ k: 'whiteBottom', l: 'White always at the bottom', h: 'Otherwise the board is seen from your side.' }])}
            {#each [{ k: 'boardAt', l: 'Board' }, { k: 'menuAt', l: 'Menu' }, { k: 'barAt', l: 'Win chance', h: 'Beside the board.' }] as const as x (x.k)}
            <div class="r">{@render name(x.l, 'h' in x ? x.h : '')}<Seg label={x.l} options={[{ v: 'l', l: 'Left' }, { v: 'r', l: 'Right' }]} value={prefs.v[x.k]} onchange={(v) => setUi({ [x.k]: v } as Partial<UiPrefs>)} /></div>{/each}
            <div class="r">{@render name('Columns of a page', 'In a review: the question and the moves.')}<Seg label="Columns of a page" options={[{ v: 'l', l: 'Question first' }, { v: 'r', l: 'Moves first' }]} value={prefs.v.colsAt} onchange={(v) => setUi({ colsAt: v as 'l' | 'r' })} /></div></div>
        </section>
      {:else if part === 'sound'}
        <section><div class="rows top">
          <div class="r">{@render name('Sound')}<Switch label="Sound" on={prefs.v.sound} onchange={(v) => setUi({ sound: v })} /></div>
          <div class="r" class:dim={!prefs.v.sound}>{@render name('Volume')}<Slider label="Volume" say="{Math.round(prefs.v.volume * 100)}%" min={0} max={1} step={0.05} value={prefs.v.volume} disabled={!prefs.v.sound} onchange={(volume) => setUi({ volume })} oncommit={() => play('move')} /></div>
        </div></section>
        <section class:dim={!prefs.v.sound} inert={!prefs.v.sound}><h2>Pack</h2>
          <div class="packs">{#each PACKS as p (p.id)}<button class="pack" aria-pressed={prefs.v.pack === p.id} onclick={() => setPack(p.id)}><span class="n">{p.name}<span class="help">{p.about}</span></span>{#if prefs.v.pack === p.id}{@render picked()}{/if}</button>{/each}</div>
        </section>
        <section class:dim={!prefs.v.sound} inert={!prefs.v.sound}><div class="row"><h2>Each sound</h2><span class="spacer"></span>{#if Object.keys(prefs.v.sounds).length}<button class="quiet small" onclick={() => setUi({ sounds: {} })}>All from {packName}</button>{/if}</div>
          <div class="rows">{#each EVENTS as e (e.id)}<div class="r">{@render name(e.name)}<span class="row"><button class="quiet icon" onclick={() => play(e.id)} disabled={prefs.v.sounds[e.id] === NONE} aria-label="Hear: {e.name}"><Icon name="play" size={13} /></button>
            <span class="which"><Pick align="end" label={e.name} options={[{ value: '', label: `As the pack, ${packName}` }, ...PACKS.map(p => ({ value: p.id, label: p.name })), { value: NONE, label: 'Silent' }]} value={prefs.v.sounds[e.id] ?? ''} onchange={(v) => setSound(e.id, v)} /></span></span></div>{/each}</div>
        </section>
      {:else if part === 'look'}
        <section><h2>Theme</h2>
          <Choose what="theme" />
          <div class="rows"><div class="r">{@render name('Light or dark')}<Seg label="Mode" options={[{ v: 'light', l: 'Light' }, { v: 'dark', l: 'Dark' }]} value={prefs.v.mode} onchange={(v) => setUi({ mode: v as 'light' | 'dark' })} /></div>
          <div class="r">{@render name('Text size', 'The board keeps its size.')}<Seg label="Text size" options={[{ v: 's', l: 'Small' }, { v: 'm', l: 'Normal' }, { v: 'l', l: 'Large' }]} value={prefs.v.text} onchange={(v) => setUi({ text: v as 's' | 'm' | 'l' })} /></div></div>
        </section>
        <section><h2>Your own colours</h2>
          <p class="help lead">They belong to {THEMES.find(t => t.id === prefs.v.theme)?.name} in {prefs.v.mode} mode. </p>
          <div class="rows">{#each COLORS as c}<div class="r">{@render name(c.label, c.help)}<Color label={c.label} value={pal[c.key]} onchange={(v) => setColor(c.key, v)} /></div>{/each}
          {#if isCustom()}<div class="r" transition:unfold>{@render name('The original colours')}<button onclick={resetColors}>Bring them back</button></div>{/if}</div>
        </section>
      {:else if part === 'games'}
        <section><h2>You</h2>
          <div class="rows"><Photo player={myself} />
          <label class="r">{@render name('Name', 'Empty: your chess.com username.')}<input value={settings.v.player_name} maxlength="32" spellcheck="false" onchange={(e) => me({ player_name: e.currentTarget.value.trim() })} /></label>
          <label class="r">{@render name('Title', 'GM, IM or anything you like. Only you see it.')}<span class="row"><Title title={titleOf(myself)} /><input class="narrow" maxlength="8" placeholder={titleOf(myself, true) || 'None'} spellcheck="false" value={titles().me ?? ''} onchange={(e) => { meErr = ''; setTitle('me', e.currentTarget.value.trim()).catch((x) => (meErr = x.message)) }} /></span></label>
          <div class="r">{@render name('Flag', 'Shown beside your name.')}<Land value={settings.v.country ?? ''} site={siteCountry(myself)} onchange={(v) => me({ country: v })} /></div>
          </div>{#if meErr}<p class="err small" role="alert">{meErr}</p>{/if}
        </section>
        <section><h2>Your chess.com accounts</h2>
          <p class="help lead">The first one is your main account: your photo, rating and flag come from it. Drag them into the order you want. Games are fetched from all of them, and stay when you remove an account.</p>
          <Accounts />
        </section>
        <section><h2>Pictures of opponents</h2>
          <CrowdFolder />
        </section>
        <section><h2>Puzzles</h2>
          <div class="rows"><div class="r">{@render name('Difficulty', { easier: 'About 200 points below your puzzle rating.', harder: 'About 200 points above your puzzle rating.' }[settings.v.puzzle_level as string] ?? 'Around your puzzle rating.')}<Seg label="Difficulty" options={[{ v: 'easier', l: 'Easier' }, { v: 'normal', l: 'My level' }, { v: 'harder', l: 'Harder' }]} value={settings.v.puzzle_level ?? 'normal'} onchange={(v) => me({ puzzle_level: v })} /></div></div>
        </section>
        <section><h2>Opening courses</h2>
          <div class="rows"><div class="r tall">{@render name('Your opponents', 'Only games against people in this range count for what they play against you.')}<Range min={settings.v.met_min ?? 500} max={settings.v.met_max ?? 3500} onchange={(met_min, met_max) => { settings.v = { ...settings.v, met_min, met_max }; me({ met_min, met_max }) }} /></div>
          {#if settings.v.lichess_token}<div class="r">{@render name('Lichess key', 'Saved on this computer. Where you have few games of your own, players of that level on Lichess answer.')}<button onclick={() => setKey('')} disabled={keyBusy}>Remove</button></div>
          {:else}<div class="r tall">{@render name('Lichess key', 'Fills in where you have few games of your own. Tick no boxes on that page, just create the key and paste it here.')}<form class="row" onsubmit={(e) => { e.preventDefault(); setKey(keyText) }}><a href="https://lichess.org/account/oauth/token/create?description=Chess+Trainer" target="_blank" rel="noreferrer">Make a free key</a><input type="password" autocomplete="off" aria-label="Lichess key" placeholder="lip_…" bind:value={keyText} /><button disabled={keyBusy || !keyText.trim()}>{keyBusy ? 'Checking…' : 'Save'}</button></form></div>{/if}</div>
          {#if keyErr}<p class="err small" role="alert">{keyErr}</p>{/if}
        </section>
        <section><h2>Going through a game</h2>
          <div class="rows"><div class="r">{@render name('Quiz me on my mistakes', prefs.v.ask ? 'At a costly move you look for a better one first.' : 'The game just goes on. The better move is shown when you ask for it.')}<Switch label="Quiz me on my mistakes" on={prefs.v.ask} onchange={(v) => setUi({ ask: v })} /></div>
          {@render flags([{ k: 'listSigns', l: 'Signs in the list of moves', h: 'Such as !! and ??.' }, { k: 'listTimes', l: 'Time taken for each move' }])}
          <div class="r">{@render name('Notation')}<Seg label="Notation" options={[{ v: 'letters', l: 'Nf3' }, { v: 'figurines', l: '♘f3' }]} value={prefs.v.notation} onchange={(v) => setUi({ notation: v as 'letters' | 'figurines' })} /></div></div>
        </section>
      {:else if part === 'claude'}
        <section><h2>Who writes them</h2>
          <p class="help lead">Stockfish finds what went wrong, {NAME[who]} puts it into words. It uses your own {who === 'gemini' ? 'Google AI' : 'Claude'} plan.</p>
          <div class="rows"><div class="r">{@render name('Written by', !has || has[who] ? '' : 'Not on this computer yet.')}<Seg label="Written by" options={[{ v: 'claude', l: 'Claude' }, { v: 'gemini', l: 'Gemini' }]} value={who} onchange={(v) => setWho(v as Who)} /></div>
          {#if has && !has[who]}<div class="get"><GetWriter os={has.os} {who} choose={false} onready={async () => { has = await api.get('/api/setup'); loadModels() }} /></div>{/if}
          <div class="r">{@render name(`Let ${NAME[who]} write them`, settings.v.claude_on ? '' : 'Off: you read the short sentences made from the engine\'s facts.')}<Switch label="Let {NAME[who]} write them" on={settings.v.claude_on} onchange={(v) => save({ claude_on: v })} /></div>
          <div class="r">{@render name('Model')}<Pick align="end" label="Model" options={modelOptions} value={inUse} onchange={setModel} /></div>
          {#if modelsErr && has?.[who] !== false}<p class="help" role="status">The list of models could not be loaded. {modelsErr}.</p>{/if}
          <div class="r">{@render name('Effort', efforts.length ? 'More effort thinks longer and uses more of your plan.' : '')}
            {#if efforts.length}<Seg label="Effort" options={efforts.map(e => ({ v: e, l: EFFORT[e] ?? e }))} value={level} onchange={(v) => { changed = ''; save({ [`${who}_effort`]: v }) }} />
            {:else}<span class="muted">{model?.name} has no levels to choose from.</span>{/if}</div>
          </div>
          {#if changed}<p class="help" role="status" in:unfold>{changed}</p>{/if}
          {#if saveErr}<p class="err small" role="alert">{saveErr}</p>{/if}
          <p class="help">Both count from the next explanation. A new model writes its own when you open a move; a new effort leaves those already written as they are.</p>
        </section>
        <section><h2>In the background</h2>
          <div class="rows"><div class="r">{@render name('Explanations a day, at most', 'For your recent games. Moves you open yourself are always explained.')}<span class="count"><Step label="Explanations a day" zero="None" step={10} max={999} value={+settings.v.claude_daily_cap || 0} onchange={dayCap} /></span></div></div>
        </section>
      {:else if part === 'updates'}
        {@const u = update.v}
        <section>{#if u && !u.current}
          <div class="rows top"><div class="r">{@render name('Runs from the source', u.changed ? 'The code has changed since the app was started.' : 'The app runs the newest code in its folder.')}{#if u.changed && u.can_restart}<button class="primary" disabled={update.busy} onclick={restart}>{update.busy ? 'Starting again…' : 'Start again'}</button>{/if}</div></div>
          {#if u.changed && !u.can_restart}<p class="help">Stop it and run ./run.sh once more.</p>{/if}
        {:else if u}
          <div class="rows top">
            <div class="r">{@render name(`Lossless ${u.current}`, u.available ? `Version ${u.latest?.version} is ready.` : asked && !u.error ? 'This is the newest version.' : u.checked ? `Checked ${timeAgo(u.checked)}` : '')}
              {#if u.available}<button class="primary" onclick={() => (update.open = true)}>Update</button>{:else}<button disabled={update.busy} onclick={check}>{update.busy ? 'Checking…' : 'Check now'}</button>{/if}</div>
            <div class="r">{@render name('Look for a new version when the app is opened', 'Asks GitHub, at most every six hours. Nothing about you is sent.')}<Switch label="Look for a new version when the app is opened" on={settings.v.update_check !== false} onchange={(v) => save({ update_check: v })} /></div>
          </div>
          {#if u.error}<p class="err small" role="alert">{u.error}</p>{/if}
        {/if}
        {#if update.err && !update.open}<p class="err small" role="alert">{update.err}</p>{/if}</section>
      {/if}
      </div>{/key}
    </div>
    </div>
  </section>
</div>

<style>
  .get { padding: var(--s-3) 0 var(--s-4); max-width: 38rem; }
  /* The page keeps the width it has beside the largest board and stays at the right edge, so changing the board's size
     moves nothing here: the slider stays under the pointer. */
  .set { width: min(100%, var(--side-w)); margin-left: auto; } :global(.board-r) .set { margin: 0; }
  @media (max-width: 820px), (max-aspect-ratio: 1/1) { .set { width: 100%; } .size { display: none !important; } }
  .thin { display: none; } @media (max-width: 820px), (max-aspect-ratio: 1/1) { .thin { display: inline; } }
  .sec-head { padding-bottom: var(--s-4); }
  .set > .sec { container: panel / inline-size; }
  .cols { flex: 1; min-height: 0; display: grid; grid-template: auto minmax(0, 1fr) / minmax(0, 1fr); }
  .sec-body { padding-bottom: var(--in); gap: 0; }
  /* the parts: a line of words above the page, a column beside it where there is room */
  nav { position: relative; isolation: isolate; display: flex; flex-wrap: wrap; gap: 2px; padding: 0 var(--in) var(--s-3); margin-left: -0.75rem; }
  nav button { background: none; color: var(--muted); padding: 0 0.75rem; justify-content: flex-start; }
  nav button:hover:not(:disabled) { background: var(--tint); color: var(--text); }
  nav button[aria-current], nav button[aria-current]:hover:not(:disabled) { background: none; color: var(--text); }
  .thumb { position: absolute; left: 0; top: 0; z-index: -1; opacity: 0; border-radius: var(--r); background: var(--tint-3); }
  @container panel (min-width: 720px) {
    .cols { grid-template: minmax(0, 1fr) / 12.5rem minmax(0, 1fr); }
    nav { flex-direction: column; flex-wrap: nowrap; padding: 0 0 0 var(--in); align-self: start; }
    .sec-body { padding-left: var(--s-6); }
    .page { max-width: 50rem; }
  }
  .page { display: flex; flex-direction: column; gap: var(--s-7); padding-top: var(--s-1); }
  section section { display: flex; flex-direction: column; gap: var(--s-3); min-width: 0; }
  .dim { opacity: 0.4; } .dim, section section { transition: opacity var(--t-out) var(--soft); }

  /* a row: its name on the left edge, its control on the right one, a hairline to the next */
  .rows { display: flex; flex-direction: column; }
  .r.tall { flex-direction: column; align-items: stretch; gap: var(--s-3); padding: var(--s-3) 0 var(--s-4); }
  .r { display: flex; align-items: center; justify-content: space-between; gap: var(--s-2) var(--s-5); min-height: 3.25rem; padding: var(--s-2) 0; }
  .rows > :global(* + *) { border-top: var(--hair) solid var(--line); }
  .r > :global(*) { flex: none; max-width: 100%; } .r > .n { flex: 1 1 9rem; min-width: 0; } .r.tall > .n { flex: none; } .r.tall > .row { justify-content: flex-start; } .r .row { gap: var(--s-2) var(--s-3); justify-content: flex-end; }
  @container (max-width: 479px) { .r:not(.size) { flex-wrap: wrap; } }
  /* the value beside the slider has a fixed place, so the slider stays under the pointer whatever it says */
  .size .row { flex-wrap: nowrap; } .size .row > span { width: 3.25rem; text-align: right; }
  .n { font-weight: 550; line-height: 1.4; }
  .help { display: block; font-size: var(--fs-sm); font-weight: 400; line-height: 1.45; color: var(--muted); max-width: 72ch; text-wrap: pretty; }
  .lead { margin-top: calc(-1 * var(--s-2)); }
  .which { width: 13.5rem; } .which :global(.pick) { width: 100%; }

  .ok { position: absolute; top: -6px; right: -6px; width: 1.125rem; height: 1.125rem; border-radius: 50%; display: grid; place-items: center; background: var(--mark); color: var(--mark-ink); animation: pop-in var(--t-out) var(--out); }

  .packs { display: grid; gap: var(--s-2); grid-template-columns: repeat(auto-fill, minmax(min(100%, 12rem), 1fr)); }
  @container (min-width: 600px) { .packs { grid-template-columns: repeat(3, minmax(0, 1fr)); } }
  .pack { justify-content: flex-start; text-align: left; white-space: normal; gap: var(--s-3); padding: 0.7rem 0.85rem; border-radius: var(--r); background: var(--key); color: var(--text); position: relative; font-weight: 400; min-height: 4rem; }
  .pack[aria-pressed='true'], .pack[aria-pressed='true']:hover:not(:disabled) { background: var(--mark-soft); font-weight: 400; }
  .own { display: flex; align-items: center; gap: var(--s-2); } .count { width: 9rem; }
  .r > input { width: min(100%, 20rem); }
</style>
