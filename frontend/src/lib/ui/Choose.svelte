<script lang="ts">
  import { saveSetting } from '../stores.svelte'
  import { BOARDS, SETS, own, piece, pieceSet } from '../art.svelte'
  import { THEMES, prefs, setUi } from '../theme.svelte'
  import Icon from '../Icon.svelte'

  /** Themes, boards and piece sets, chosen by looking at them. The board beside the page shows the result at once. */
  let { what }: { what: 'theme' | 'board' | 'pieces' } = $props()

  const boards = $derived([...BOARDS, ...(own.v.board ? [{ id: 'own', name: 'Yours', light: '', dark: '', thumb: `/api/own/board?v=${own.v.board}` }] : []),
    { id: 'custom', name: 'Two colours', light: prefs.v.boardLight, dark: prefs.v.boardDark, thumb: undefined }])
  const sets = $derived([...(own.v.pieces ? [{ id: 'own', name: 'Yours', by: 'From your own files' }] : []), ...SETS])
  const tile = (b: { id: string; light: string; dark: string; thumb?: string }) =>
    b.thumb ? `url("${b.thumb}") 0 0 / ${b.id === 'own' ? '400% 400%' : '100% 100%'}` : `repeating-conic-gradient(${b.dark} 0 25%, ${b.light} 0 50%)`
</script>

{#snippet picked()}<span class="ok"><Icon name="check" size={9} /></span>{/snippet}

{#if what === 'board'}
  <div class="tiles">{#each boards as b (b.id)}<button class="tile" aria-pressed={prefs.v.board === b.id} onclick={() => setUi({ board: b.id })}>
    <span class="sq" style:background={tile(b)}><img src={piece('bN')} alt="" /><img src={piece('wK')} alt="" /></span><span class="small clip">{b.name}</span>{#if prefs.v.board === b.id}{@render picked()}{/if}</button>{/each}</div>
{:else if what === 'pieces'}
  <div class="tiles sets">{#each sets as s (s.id)}<button class="tile" aria-pressed={pieceSet() === s.id} onclick={() => saveSetting('piece_set', s.id)} title={s.by}>
    <span class="pcs"><img src={piece('wN', s.id)} alt="" loading="lazy" /><img src={piece('bQ', s.id)} alt="" loading="lazy" /></span><span class="small clip">{s.name}</span>{#if pieceSet() === s.id}{@render picked()}{/if}</button>{/each}</div>
{:else}
  <div class="themes">{#each THEMES as t}
    {@const c = t[prefs.v.mode]}
    <button class="tile theme" aria-pressed={prefs.v.theme === t.id} onclick={() => setUi({ theme: t.id })}>
      <span class="sw" style:background={c.ground}><span class="sp" style:background={c.surface}><i style:background={c.text}></i><i style:background={c.muted}></i><i style:background={c.accent}></i></span></span>
      <span><b style:font-family={t.serif ? "'Literata Variable', serif" : 'inherit'}>{t.name}</b><span class="help">{t.blurb}</span></span>
      {#if prefs.v.theme === t.id}{@render picked()}{/if}</button>{/each}</div>
{/if}

<style>
  /* things to choose by looking: the picture and its name, nothing round them. The chosen one carries the yellow mark */
  .tiles { display: grid; grid-template-columns: repeat(auto-fill, minmax(4.75rem, 1fr)); gap: var(--s-4) var(--s-3); }
  /* full rows: 12 boards by 6, 18 sets by 9 */
  @container (min-width: 600px) { .tiles { grid-template-columns: repeat(6, minmax(0, 1fr)); } .tiles.sets { grid-template-columns: repeat(9, minmax(0, 1fr)); } }
  .tile { position: relative; flex-direction: column; gap: 6px; padding: 0; background: none; font-weight: 450; min-height: 0; min-width: 0; color: var(--muted); border-radius: 6px; }
  .tile:hover:not(:disabled) { background: none; color: var(--text); } .tile[aria-pressed='true'] { color: var(--text); font-weight: 600; }
  .tile > .small { max-width: 100%; }
  .sq, .pcs { display: grid; grid-template-columns: 1fr 1fr; width: 100%; border-radius: 6px; overflow: hidden; transition: filter var(--t-out) var(--soft); }
  .tile:hover :is(.sq, .pcs) { filter: brightness(1.08); transition-duration: var(--t-in); }
  .sq { aspect-ratio: 1; grid-template-rows: 1fr 1fr; } .sq img:first-child { grid-area: 1 / 1; } .sq img:last-child { grid-area: 2 / 2; }
  .pcs { background: linear-gradient(90deg, var(--sq-light) 50%, var(--sq-dark) 50%); } .sq img, .pcs img { width: 100%; aspect-ratio: 1; }
  .ok { position: absolute; top: -6px; right: -6px; width: 1.125rem; height: 1.125rem; border-radius: 50%; display: grid; place-items: center; background: var(--mark); color: var(--mark-ink); animation: pop-in var(--t-out) var(--out); }

  .themes { display: grid; grid-template-columns: repeat(auto-fill, minmax(min(100%, 14rem), 1fr)); gap: var(--s-2); }
  .theme { flex-direction: row; justify-content: flex-start; text-align: left; white-space: normal; gap: var(--s-3); padding: 0.7rem 0.85rem; border-radius: var(--r); background: var(--key); color: var(--text); font-weight: 400; min-height: 4rem; }
  .theme:hover:not(:disabled) { background: var(--key-on); }
  .theme[aria-pressed='true'], .theme[aria-pressed='true']:hover:not(:disabled) { background: var(--mark-soft); font-weight: 400; }
  .theme b { font-weight: 640; }
  .help { display: block; font-size: var(--fs-sm); line-height: 1.45; color: var(--muted); text-wrap: pretty; }
  .sw { flex: none; width: 4rem; height: 3rem; padding: 7px 7px 0 12px; border-radius: 5px; border: var(--seam); overflow: hidden; }
  .sp { height: 100%; border-radius: 4px 4px 0 0; display: flex; flex-direction: column; gap: 3px; padding: 6px 6px 0; } .sp i { height: 3px; border-radius: 2px; } .sp i:nth-child(2) { width: 65%; } .sp i:last-child { width: 45%; height: 7px; margin-top: 2px; }
</style>
