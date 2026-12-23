<script lang="ts">
  import { api } from '../api'
  import Seg from './Seg.svelte'

  /** How Claude or Gemini gets onto this computer, for someone who may never have used a terminal: one line to copy, sign in, look
   *  again. The desktop apps alone are not enough, which is the first thing people with one of them run into. */
  type Who = 'claude' | 'gemini'
  let { os = 'linux', who = $bindable('claude'), choose = true, onready }:
    { os?: string; who?: Who; choose?: boolean; onready: () => unknown } = $props()
  const T = {
    claude: { name: 'Claude', sh: 'curl -fsSL https://claude.ai/install.sh | bash', ps: 'irm https://claude.ai/install.ps1 | iex', run: 'claude',
      app: 'The Claude desktop app keeps its own copy for itself, so this is needed beside it. It uses the same plan (Pro or Max).' },
    gemini: { name: 'Gemini', sh: 'curl -fsSL https://antigravity.google/cli/install.sh | bash', ps: 'irm https://antigravity.google/cli/install.ps1 | iex', run: 'agy',
      app: 'If you have the Antigravity app, this is needed beside it. You stay signed in with the same Google account.' },
  }
  const t = $derived(T[who]), line = $derived(os === 'windows' ? t.ps : t.sh)
  const where = $derived(os === 'windows' ? 'Open the start menu, type PowerShell and press Enter.' : os === 'macos' ? 'Press ⌘ and space, type Terminal and press Enter.' : 'Open a terminal.')
  let copied = $state(false), busy = $state(false), said = $state('')
  async function copy() {
    try { await navigator.clipboard.writeText(line); copied = true; setTimeout(() => (copied = false), 1600) } catch { said = 'Select the line and copy it.' }
  }
  async function look() {
    busy = true; said = ''
    try {
      const r = await api.get('/api/writer?who=' + who)
      if (!r.here) said = `${t.name} is not on this computer yet.`
      else if (r.signed === false) said = `It is installed, but not signed in. Type ${t.run} in the terminal and follow it.`
      else await onready()
    } catch (e: any) { said = e.message } finally { busy = false }
  }
</script>

<div class="get">
  {#if choose}<div class="row"><span class="n">Which plan do you have?</span><span class="spacer"></span>
    <Seg label="Plan" options={[{ v: 'claude', l: 'Claude' }, { v: 'gemini', l: 'Google AI' }]} value={who} onchange={(v) => { who = v as Who; said = '' }} /></div>{/if}
  <ol>
    <li>{where} Paste this line and press Enter:
      <span class="line"><code>{line}</code><button onclick={copy}>{copied ? 'Copied' : 'Copy'}</button></span></li>
    <li>When it is done, type <code>{t.run}</code>, press Enter and sign in.</li>
    <li><button class="primary" onclick={look} disabled={busy}>{busy ? 'Looking…' : 'Done, look again'}</button>{#if said}<span class="muted small" role="status">{said}</span>{/if}</li>
  </ol>
  <p class="muted small">{t.app}</p>
</div>

<style>
  .get { display: flex; flex-direction: column; gap: var(--s-4); }
  .row { display: flex; align-items: center; gap: var(--s-3); } .n { font-weight: 550; }
  ol { margin: 0; padding-left: 1.4em; display: flex; flex-direction: column; gap: var(--s-4); line-height: 1.5; }
  li::marker { color: var(--muted); }
  li:last-child { display: list-item; } li:last-child span { margin-left: var(--s-3); }
  .line { display: flex; align-items: center; gap: var(--s-3); margin-top: var(--s-2); padding: 0.45rem 0.45rem 0.45rem 0.75rem; background: var(--well); border-radius: var(--r); }
  .line code { flex: 1; overflow-wrap: anywhere; user-select: all; }
</style>
