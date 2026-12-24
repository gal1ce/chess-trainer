<script lang="ts">
  import { Dialog } from 'bits-ui'
  import { own } from '../art.svelte'
  import { bots, botPlayer, card, dropFace, keyOf, photoOf, putFace, REAL, setTitle, siteCountry, titleOf, titles, type Bot } from '../people.svelte'
  import { saveSetting, saveSettings, settings } from '../stores.svelte'
  import { game } from './game.svelte'
  import Face from '../ui/Face.svelte'
  import Land from '../ui/Land.svelte'
  import Slider from '../ui/Slider.svelte'
  import Title, { TITLES } from '../ui/Title.svelte'

  /** Who someone is, in a window of its own: a bot (new or known), the player, or an opponent. A bot has a name and a
   *  strength to set; of a person only the title and the picture are the player's to choose. */
  const what = $derived(card.v)
  let bot = $state<Bot | null>(null), title = $state(''), name = $state(''), motto = $state(''), land = $state(''), err = $state(''), sure = $state(false)
  let file: HTMLInputElement | undefined = $state()
  $effect.pre(() => {
    const w = what
    if (!w) return
    err = ''; sure = false
    bot = w.bot ? { ...w.bot } : null
    name = settings.v.player_name ?? ''; motto = settings.v.motto ?? ''; land = settings.v.country ?? ''
    title = w.bot ? w.bot.title : titles()[keyOf(w.player!)] ?? ''
  })
  const who = $derived(bot ? bot.id : what?.player ? keyOf(what.player) : '')
  const shown = $derived(bot ? botPlayer(bot, 'b') : what?.player)
  const given = $derived(shown && !bot ? titleOf({ ...shown, title: undefined }, true) : '')
  const MIN = 200, MAX = 3600
  const real = $derived(bot ? REAL[bot.id] : undefined)
  const says = $derived(!bot ? '' : real?.elo === bot.elo ? `Highest FIDE rating, ${real.peak}.` : bot.elo < 500 ? 'Leaves pieces standing.' : bot.elo < 850 ? 'Errs as often as people around 650.' : bot.elo < 1400 ? 'Sees most simple threats.' : bot.elo < 2000 ? 'Rarely lets anything go.' : bot.elo <= 2800 ? 'Hardly ever errs.' : bot.elo < 3300 ? 'Stockfish. Stronger than any person.' : 'Stockfish, and it takes its time.')
  function close(id?: string) { const w = card.v; card.v = null; if (id) w?.done?.(id) }
  /** closed without saving: a photo already given to a bot that was never added goes too */
  function cancel() { const w = card.v; close(); if (w?.fresh && w.bot && own.v.faces[w.bot.id]) dropFace(w.bot.id).catch(() => {}) }
  const run = async (f: () => Promise<unknown>) => { err = ''; try { await f(); return true } catch (e: any) { err = e.message; return false } }
  async function save() {
    if (!bot) {
      const me = what?.player?.me
      if (await run(async () => { if (me) await saveSettings({ player_name: name.trim(), motto: motto.trim(), country: land }); await setTitle(who, title.trim()) })) close()
      return
    }
    if (!bot.name.trim()) { err = 'The bot needs a name.'; return }
    const v = { ...bot, name: bot.name.trim(), title: title.trim(), about: bot.about.trim() }
    if (await run(() => saveSetting('bots', what!.fresh ? [...bots(), v] : bots().map(x => (x.id === v.id ? v : x))))) { game.changed(v); close(v.id) }
  }
  async function remove() {
    if (!sure) { sure = true; return }
    const id = bot!.id
    if (await run(async () => { await saveSetting('bots', bots().filter(x => x.id !== id)); if (own.v.faces[id]) await dropFace(id) })) close()
  }
  function photo(e: Event) {
    const el = e.target as HTMLInputElement, f = el.files?.[0]
    el.value = ''
    if (f) run(() => putFace(who, f))
  }
  // the page behind has keys of its own; none of them is meant while this is open
  function keys(e: KeyboardEvent) { if (e.key === 'Tab' || (e.key === 'Escape' && document.querySelector('.menu'))) return; e.stopPropagation(); if (e.key === 'Escape') { e.preventDefault(); cancel() } }
</script>

<Dialog.Root bind:open={() => !!what, (v) => { if (!v) cancel() }}>
  <Dialog.Portal>
    <Dialog.Overlay class="jump-veil" />
    <Dialog.Content class="card" onkeydown={keys} onOpenAutoFocus={(e) => { e.preventDefault(); document.querySelector<HTMLInputElement>(bot ? '.card [name=name]' : '.card [name=title]')?.focus() }}>
      {#if what && shown}
        <form onsubmit={(e) => { e.preventDefault(); save() }}>
          <Dialog.Title class="card-h">{what.fresh ? 'A new bot' : bot ? what.bot!.name : what.player!.me ? 'You' : what.player!.name}</Dialog.Title>
          <div class="pic"><Face player={shown} size={6} />
            <input type="file" accept="image/*" bind:this={file} onchange={photo} hidden />
            <button type="button" class="small" onclick={() => file?.click()}>{photoOf(shown) ? 'Change photo' : 'Add a photo'}</button>
            {#if bot && !photoOf(shown)}<button type="button" class="small quiet" onclick={() => (bot!.face = Math.random().toString(36).slice(2, 10))}>Another face</button>{/if}
            {#if own.v.faces[who]}<button type="button" class="small quiet" onclick={() => run(() => dropFace(who))}>Remove</button>{:else if real}<a class="by muted" href={real.url} target="_blank" rel="noreferrer">Photo: {real.by}</a>{/if}</div>
          <div class="fields">
            {#if bot}<label><span class="small muted">Name</span><input name="name" bind:value={bot.name} maxlength="30" spellcheck="false" autocomplete="off" /></label>
            {:else if what.player!.me}<label><span class="small muted">Name</span><input name="name" bind:value={name} maxlength="32" placeholder={settings.v.main_account || 'You'} spellcheck="false" autocomplete="off" /></label>{/if}
            <div class="f"><label><span class="small muted">Title</span><input name="title" bind:value={title} maxlength="8" placeholder={given || 'None'} spellcheck="false" autocomplete="off" /></label>
              <div class="quick" role="group" aria-label="Titles">{#each TITLES as t}<button type="button" aria-pressed={title.trim().toUpperCase() === t} aria-label={t} onclick={() => (title = title.trim().toUpperCase() === t ? '' : t)}><Title title={t} /></button>{/each}</div></div>
            {#if bot}
              <div class="f"><span class="small muted">Flag</span><Land bot align="start" value={bot.country ?? ''} onchange={(v) => (bot!.country = v)} /></div>
              <label><span class="small muted">About</span><input bind:value={bot.about} maxlength="120" placeholder="A line about them" autocomplete="off" /></label>
              <div class="f"><span class="row small"><span class="muted">Strength</span><b>{bot.elo}</b><span class="muted">{says}</span></span>
                <Slider wide label="Strength" say="{bot.elo}, {says}" min={MIN} max={MAX} step={50} value={bot.elo} onchange={(v) => (bot!.elo = v)} /></div>
            {:else}{#if what.player!.me}<div class="f"><span class="small muted">Flag</span><Land align="start" value={land} site={siteCountry(what.player!)} onchange={(v) => (land = v)} /></div>
              <label><span class="small muted">About you</span><input bind:value={motto} maxlength="120" placeholder="A line for your profile" autocomplete="off" /></label>{/if}
              <p class="small muted">Only you see this.{#if given}{' '}Left empty, it is {given} as on {what?.player?.site?.[0] === '@' ? 'Lichess' : 'chess.com'}.{/if}</p>{/if}
            {#if err}<p class="err small" role="alert">{err}</p>{/if}
          </div>
          <div class="acts foot">
            {#if bot && !what.fresh && bots().length > 1}<button type="button" class="quiet del" onclick={remove} onblur={() => (sure = false)}>{sure ? 'Really delete?' : 'Delete'}</button>{/if}
            <span class="spacer"></span><button type="button" class="quiet" onclick={cancel}>Cancel</button>
            <button class="primary" disabled={!!bot && !bot.name.trim()}>{what.fresh ? 'Add' : 'Save'}</button></div>
        </form>
      {/if}
    </Dialog.Content>
  </Dialog.Portal>
</Dialog.Root>

<style>
  :global(.card) { position: fixed; z-index: 80; left: 50%; top: 50%; translate: -50% -50%; width: min(35rem, calc(100vw - 2rem)); max-height: calc(100dvh - 2rem); overflow: auto; background: var(--raised); border-radius: var(--r-xl); box-shadow: var(--float); outline: 0; animation: jump var(--t-out) var(--out); }
  :global(.card-h) { grid-column: 1 / -1; font-size: var(--fs-xl); font-weight: 640; overflow-wrap: anywhere; }
  form { display: grid; grid-template-columns: 7rem minmax(0, 1fr); gap: var(--s-5); padding: var(--s-5); }
  .pic { display: flex; flex-direction: column; align-items: center; gap: var(--s-2); }
  .by { font-size: var(--fs-xs, 0.6875rem); line-height: 1.35; text-align: center; overflow-wrap: anywhere; }
  .fields { display: flex; flex-direction: column; gap: var(--s-4); }
  label, .f { display: flex; flex-direction: column; gap: var(--s-1); min-width: 0; } .f { gap: var(--s-2); }
  input { width: 100%; }
  .quick { display: flex; flex-wrap: wrap; gap: 2px; margin-left: -4px; }
  .quick button { min-height: 0; padding: 4px; background: none; border-radius: 7px; } .quick button:hover { background: var(--tint-2); } .quick button[aria-pressed='true'] { background: var(--tint-3); }
  .foot { grid-column: 1 / -1; } .del { margin-left: -0.875rem; }
  @media (max-width: 480px) { form { grid-template-columns: minmax(0, 1fr); gap: var(--s-4); } }
</style>
