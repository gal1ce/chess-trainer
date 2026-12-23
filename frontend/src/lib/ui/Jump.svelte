<script lang="ts">
  import { Command, Dialog } from 'bits-ui'
  import Icon, { type IconName } from '../Icon.svelte'
  import Mini from './Mini.svelte'
  import { go } from '../router.svelte'
  import { history, opp, openingParts, shapes } from '../history.svelte'
  import { resultLabel, timeAgo } from '../format'
  import { setFocus } from '../stores.svelte'
  import { stage } from '../stage.svelte'
  import { syncNow } from '../status.svelte'
  import { prefs, setUi } from '../theme.svelte'

  /** Jump list: type an opponent, an opening or a page name. */
  let { open = $bindable(false) }: { open?: boolean } = $props()
  let q = $state('')
  $effect(() => { if (!open) q = '' })

  type Act = { name: string; icon: IconName; run: () => void; words?: string }
  const ACTS = $derived.by((): Act[] => [
    { name: 'Practice', icon: 'practice', run: () => go('/'), words: 'train today' },
    { name: 'Start a 10-position session', icon: 'play', run: () => go('/?start=10'), words: 'practice train quick' },
    { name: 'Play a bot', icon: 'bot', run: () => go('/play'), words: 'computer robot game' },
    { name: 'Games', icon: 'games', run: () => go('/games') },
    { name: 'Openings', icon: 'openings', run: () => go('/openings') },
    { name: 'Courses', icon: 'path', run: () => go('/courses'), words: 'learn opening variations lesson london king pawn italian vienna french advance caro-kann caro kann queens gambit declined e4 e5 e6 c6 d4 d5' },
    { name: 'Progress', icon: 'progress', run: () => go('/progress'), words: 'rating accuracy' },
    { name: 'Profile', icon: 'person', run: () => go('/profile'), words: 'me photo name rating streak' },
    { name: 'Awards', icon: 'person', run: () => go('/profile?tab=awards'), words: 'profile achievements medals' },
    { name: 'Brilliant moves', icon: 'person', run: () => go('/profile?tab=moves'), words: 'profile great best sacrifice' },
    { name: 'Squares', icon: 'squares', run: () => go('/coords'), words: 'coordinates notation' },
    { name: 'Settings', icon: 'settings', run: () => go('/settings'), words: 'board pieces size sound' },
    { name: 'Settings, Layout', icon: 'settings', run: () => go('/settings?part=layout'), words: 'board right left side order swap menu' },
    { name: 'Settings, App look', icon: 'settings', run: () => go('/settings?part=look'), words: 'theme colours dark light text size' },
    { name: 'Settings, Explanations', icon: 'settings', run: () => go('/settings?part=claude'), words: 'claude gemini model effort' },
    { name: prefs.v.mode === 'dark' ? 'Light mode' : 'Dark mode', icon: prefs.v.mode === 'dark' ? 'sun' : 'moon', run: () => setUi({ mode: prefs.v.mode === 'dark' ? 'light' : 'dark' }), words: 'theme' },
    { name: 'Flip the board', icon: 'flip', run: () => stage.flip(), words: 'turn side orientation' },
    { name: 'Focus mode', icon: 'focus', run: () => setFocus(true), words: 'fullscreen theatre' },
    { name: 'Get new games', icon: 'sync', run: () => syncNow(), words: 'sync chess.com' },
  ])
  const t = $derived(q.trim().toLowerCase())
  const acts = $derived(t ? ACTS.filter(a => `${a.name} ${a.words ?? ''}`.toLowerCase().includes(t)) : ACTS.filter(a => !a.name.includes(',') && !['Awards', 'Brilliant moves'].includes(a.name)).slice(0, 10))
  const games = $derived((t ? history.games.filter(g => opp(g).toLowerCase().includes(t) || (g.opening ?? '').toLowerCase().includes(t)) : history.games).slice(0, t ? 8 : 3))
  function run(f: () => void) { open = false; f() }
</script>

<Dialog.Root bind:open>
  <Dialog.Portal>
    <Dialog.Overlay class="jump-veil" />
    <Dialog.Content class="jump" onOpenAutoFocus={(e) => { e.preventDefault(); document.querySelector<HTMLInputElement>('.jump input')?.focus() }}>
      <Dialog.Title class="sr">Jump to a game or page</Dialog.Title>
      <Command.Root shouldFilter={false} label="Jump to">
        <div class="in"><Icon name="search" /><Command.Input bind:value={q} placeholder="Opponent, opening or page" /><kbd>Esc</kbd></div>
        <Command.List class="jump-list">
          {#if !acts.length && !games.length}<p class="none muted">Nothing matches “{q}”.</p>{/if}
          {#each acts as a (a.name)}
            <Command.Item value={'a:' + a.name} onSelect={() => run(a.run)}><Icon name={a.icon} /><span>{a.name}</span></Command.Item>
          {/each}
          {#each games as g (g.id)}
            {@const o = openingParts(g.opening)}
            <Command.Item value={'g:' + g.id} onSelect={() => run(() => go('/game/' + g.id))}>
              <span class="pic">{#if shapes.v[g.id]?.fen}<Mini fen={shapes.v[g.id].fen!} orientation={g.my_color} />{/if}</span>
              <span class="g"><span><b class="res-{g.result}">{resultLabel(g.result)}</b> against {opp(g)}</span><span class="muted small clip">{o.family}, {timeAgo(g.end_time)}</span></span>
            </Command.Item>
          {/each}
        </Command.List>
      </Command.Root>
    </Dialog.Content>
  </Dialog.Portal>
</Dialog.Root>

<style>
  :global(.jump-veil) { position: fixed; inset: 0; z-index: 79; background: rgba(0, 0, 0, 0.32); animation: veil var(--t-in) var(--soft); }
  @keyframes -global-veil { from { opacity: 0; } }
  :global(.jump) { position: fixed; z-index: 80; left: 50%; top: 14vh; translate: -50% 0; width: min(38rem, calc(100vw - 2rem)); background: var(--raised); border-radius: var(--r-xl); box-shadow: var(--float); overflow: hidden; outline: 0; animation: jump var(--t-out) var(--out); }
  @keyframes -global-jump { from { opacity: 0; transform: translateY(-10px) scale(0.98); } }
  .in { display: flex; align-items: center; gap: var(--s-3); padding: 0 var(--s-4); border-bottom: var(--hair) solid var(--line); }
  .in :global(input) { flex: 1; background: none; box-shadow: none; outline: 0; border: 0; padding: 0; min-height: 3.5rem; font-size: var(--fs-lg); }
  :global(.jump-list) { max-height: min(60vh, 32rem); overflow: auto; padding: var(--s-2); }
  :global(.jump [data-command-item]) { display: flex; align-items: center; gap: var(--s-3); padding: 0.55rem 0.7rem; border-radius: var(--r); cursor: pointer; transition: background-color var(--t-in) var(--soft); }
  :global(.jump [data-command-item][data-selected]) { background: var(--tint-2); }
  .none { padding: var(--s-4); }
  .pic { width: 2.75rem; flex: none; }
  .g { display: flex; flex-direction: column; min-width: 0; line-height: 1.4; }
</style>
