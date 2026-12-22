<script lang="ts">
  import { onMount } from 'svelte'
  import { Chess } from 'chess.js'
  import { api } from '../api'
  import { go } from '../router.svelte'
  import { rise } from '../motion.svelte'
  import { mePlayer, titles } from '../people.svelte'
  import { saveSettings, settings } from '../stores.svelte'
  import { START } from '../stage.svelte'
  import { prefs, setUi } from '../theme.svelte'
  import { warm } from '../sound'
  import OnBoard from '../board/OnBoard.svelte'
  import Accounts from '../ui/Accounts.svelte'
  import Choose from '../ui/Choose.svelte'
  import Photo from '../ui/Photo.svelte'
  import Seg from '../ui/Seg.svelte'
  import Switch from '../ui/Switch.svelte'

  /** The first start: four questions, all of them optional. The player's name, title and photo stand beside the board while
   *  they are typed, and the look changes on the real board. Everything here is also in Settings. */
  const STEPS = ['you', 'games', 'look', 'words'] as const
  let at = $state(0)
  const step = $derived(STEPS[at])
  let typed = $state(''), accounts: ReturnType<typeof Accounts> | undefined = $state()
  let has = $state.raw<{ engine: boolean; claude: boolean; gemini: boolean; writer: 'claude' | 'gemini' } | null>(null)
  const who = $derived((settings.v.writer || has?.writer || 'claude') as 'claude' | 'gemini')
  let busy = $state(false), err = $state('')
  const myself = $derived(mePlayer('w'))
  // shown beside the board while it is typed, saved with "Next"
  const setTitle = (t: string) => { const { me: _, ...rest } = titles(); settings.v.titles = t.trim() ? { ...rest, me: t } : rest }
  onMount(() => { api.get('/api/setup').then(r => (has = r)).catch(() => {}) })

  // the board is a real one: pieces can be picked up and played while choosing
  let fen = $state(START), lastMove = $state<[string, string] | null>(null)
  function onmove(m: { from: string; to: string; san: string }) {
    const c = new Chess(fen)
    c.move(m.san)
    fen = c.fen(); lastMove = [m.from, m.to]
    return true
  }

  async function next() {
    if (busy) return
    busy = true; err = ''; warm()
    try {
      if (step === 'you') { setTitle((titles().me ?? '').trim()); await saveSettings({ player_name: settings.v.player_name.trim(), titles: titles() }) }
      if (step === 'games' && typed.trim() && !(await accounts!.add())) return
      if (at < STEPS.length - 1) at++
      else { await saveSettings({ setup_done: true }); go('/') }
    } catch (e: any) { err = e.message } finally { busy = false }
  }
  const nextText = $derived(at === STEPS.length - 1 ? 'Start' : step === 'games' && !settings.v.accounts.length && !typed.trim() ? 'Go on without an account' : 'Next')
  const enter = (e: KeyboardEvent) => { if (e.key === 'Enter') { e.preventDefault(); next() } }
</script>

<OnBoard {fen} {lastMove} tray={false} movable="both" {onmove} bottom={myself} />

<div class="stack">
  <section class="sec grow" aria-label="First start">
    <div class="sec-body">
      {#key step}<div class="page" class:wide={step === 'look'} in:rise={{ y: 8, ms: 320 }}>
        {#if step === 'you'}
          <header><h1>Who is playing?</h1><p class="muted">It stays on this computer. You can change everything later in Settings.</p></header>
          <div class="fields">
            <label><span>Name</span><!-- svelte-ignore a11y_autofocus --><input bind:value={settings.v.player_name} maxlength="32" autocomplete="off" spellcheck="false" onkeydown={enter} autofocus /></label>
            <label><span>Title <span class="muted">if you like: GM, IM or your own</span></span><input value={titles().me ?? ''} oninput={(e) => setTitle(e.currentTarget.value)} maxlength="8" autocomplete="off" spellcheck="false" onkeydown={enter} /></label>
            <Photo player={myself} hint="Without one you get a piece, or your chess.com picture." />
          </div>
        {:else if step === 'games'}
          <header><h1>Do you play on chess.com?</h1><p class="muted">Your public games are fetched, analysed here and turned into exercises. No password is needed. Add every account you have.</p></header>
          <Accounts bind:this={accounts} bind:typed />
          <p class="muted small">Games from elsewhere can be pasted on the Games page. Puzzles, bots and the squares drill need no account.</p>
        {:else if step === 'look'}
          <header><h1>How should it look?</h1><p class="muted">Move the pieces on the board to try them.</p></header>
          <section><div class="row"><h2>App</h2><span class="spacer"></span><Seg label="Light or dark" options={[{ v: 'light', l: 'Light' }, { v: 'dark', l: 'Dark' }]} value={prefs.v.mode} onchange={(v) => setUi({ mode: v as 'light' | 'dark' })} /></div><Choose what="theme" /></section>
          <section><h2>Board</h2><Choose what="board" /></section>
          <section><h2>Pieces</h2><Choose what="pieces" /></section>
        {:else}
          <header><h1>Who explains your mistakes?</h1><p class="muted">Stockfish finds what went wrong and the app says it in short sentences. Gemini or Claude can write them out more clearly, on a plan you already have.</p></header>
          {#if has && (has.claude || has.gemini)}
            {#if has.claude && has.gemini}<div class="row"><span class="n">Whose plan do you have?</span><span class="spacer"></span>
              <Seg label="Written by" options={[{ v: 'claude', l: 'Claude' }, { v: 'gemini', l: 'Gemini' }]} value={who} onchange={(v) => { settings.v.writer = v; saveSettings({ writer: v }).catch((e) => (err = e.message)) }} /></div>{/if}
            <div class="row"><span class="n">Let {who === 'gemini' ? 'Gemini' : 'Claude'} write the explanations<span class="muted small">Through {who === 'gemini' ? 'the Antigravity CLI' : 'the Claude Code'} on this computer. It uses your own {who === 'gemini' ? 'Google AI' : 'Claude'} plan, up to {settings.v.claude_daily_cap} explanations a day in the background.</span></span><span class="spacer"></span>
              <Switch label="Let {who === 'gemini' ? 'Gemini' : 'Claude'} write the explanations" on={settings.v.claude_on} onchange={(v) => saveSettings({ claude_on: v }).catch((e) => (err = e.message))} /></div>
          {:else if has}
            <p>Neither is on this computer, so you get the short ones. With a Google AI plan, type this in a terminal, then type <code>agy</code> and sign in with Google:</p>
            <p><code class="cmd">curl -fsSL https://antigravity.google/cli/install.sh | bash</code></p>
            <p class="muted small">With a Claude plan, install Claude Code and sign in. Both can also be done later: it is used from the next start.</p>{/if}
          {#if has && !has.engine}<p class="err">Stockfish was not found, so games cannot be analysed. Install it with your package manager and start the app again.</p>{/if}
        {/if}
        {#if err}<p class="err small" role="alert">{err}</p>{/if}
        <div class="acts" class:stay={step === 'look'}><button class="primary big" onclick={next} disabled={busy}>{nextText}</button>
          {#if at}<button class="quiet big" onclick={() => { at--; err = '' }}>Back</button>{/if}
          <span class="muted small">{at + 1} of {STEPS.length}</span></div>
      </div>{/key}
    </div>
  </section>
</div>

<style>
  .cmd { display: block; padding: 0.6rem 0.75rem; background: var(--well); border-radius: var(--r); overflow-wrap: anywhere; line-height: 1.5; user-select: all; }
  .sec-body { padding-top: var(--in); }
  /* a short question stands in the middle of the board's height, a long list fills it */
  .page { display: flex; flex-direction: column; gap: var(--s-5); width: 100%; max-width: 34rem; margin: auto 0; padding: 0 var(--s-5); }
  .page.wide { max-width: 50rem; gap: var(--s-6); margin: 0; }
  header { display: flex; flex-direction: column; gap: var(--s-2); }
  section section { display: flex; flex-direction: column; gap: var(--s-3); }
  .fields { display: flex; flex-direction: column; gap: var(--s-4); }
  label { display: flex; flex-direction: column; gap: var(--s-2); font-weight: 550; } label .muted { font-weight: 400; margin-left: var(--s-1); }
  .n { font-weight: 550; } .n .muted { display: block; font-weight: 400; max-width: 46ch; }
  .acts .small { margin-left: auto; }
  .stay { position: sticky; bottom: calc(-1 * var(--in)); z-index: 4; background: var(--surface); padding: var(--s-3) 0 var(--in); margin-bottom: calc(-1 * var(--in)); }
  @media (max-width: 820px), (max-aspect-ratio: 1/1) { .page { padding: 0; max-width: none; } }
</style>
