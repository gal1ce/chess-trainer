<script lang="ts">
  import { session, type Slot } from './session.svelte'
  import { KINDS } from './counts.svelte'
  import Mini from '../ui/Mini.svelte'
  import Icon from '../Icon.svelte'
  import { flyFrom } from '../motion.svelte'
  import { boardRect } from '../stage.svelte'

  /** The finished part of the session: every position you finish leaves the board and lands here with its result.
   *  What is still to come is only counted (in the bar above), never drawn as empty boxes. */
  let { onpick, picked = -1 }: { onpick?: (i: number) => void; picked?: number } = $props()
  const WORD = { todo: 'to play', clean: 'first try', helped: 'with help', skipped: 'skipped' } as const
  const kind = (s: Slot) => KINDS.find(k => k.id === s.it?.kind)?.name ?? 'Position'
  function land(el: HTMLElement) { flyFrom(el, boardRect()) }
  // only what finishes while this is on screen flies; a page you come back to is already in place
  const settled = new Set(session.slots.filter(s => s.state !== 'todo').map(s => s.key))
  const shown = $derived(session.slots.map((s, i) => ({ s, i })).filter(x => x.s.state !== 'todo' && x.s.it))
</script>

<div class="sec-head"><h2>This session</h2>{#if !shown.length}<p class="muted">Positions you finish collect here, with how they went.</p>{/if}</div>
<div class="sec-body">
  <ol class="trail">
    {#each shown as { s, i } (s.key)}
      <li class="{s.state}" class:picked={picked === i}>
        <button class="shot" disabled={!onpick} onclick={() => onpick?.(i)} aria-label="Position {i + 1}, {kind(s)}, {WORD[s.state]}" {@attach (el) => { if (!settled.has(s.key)) { settled.add(s.key); land(el as HTMLElement) } }}>
          <Mini fen={s.it.kind === 'threat' ? s.it.threat.fen : s.it.fen} orientation={s.it.side} />
          <span class="res"><Icon name={s.state === 'clean' ? 'check' : s.state === 'helped' ? 'hint' : 'next'} size={11} filled /></span>
        </button>
        <span class="small muted clip">{kind(s)}</span>
      </li>
    {/each}
  </ol>
</div>

<style>
  .trail { list-style: none; padding: 6px 6px 0 0; display: grid; grid-template-columns: repeat(auto-fill, minmax(8rem, 1fr)); gap: var(--s-4); }
  @container (min-width: 700px) { .trail { grid-template-columns: repeat(auto-fill, minmax(9.5rem, 1fr)); } }
  @container (max-width: 480px) { .trail { grid-template-columns: repeat(auto-fill, minmax(5rem, 1fr)); gap: var(--s-3); } }
  li { display: flex; flex-direction: column; gap: 4px; min-width: 0; }
  .shot { position: relative; display: block; width: 100%; padding: 0; min-height: 0; background: none; box-shadow: none; border-radius: 4px; }
  .shot:disabled { opacity: 1; }
  .shot:hover:not(:disabled) { background: none; scale: 1.03; }
  .res { position: absolute; right: -5px; top: -5px; width: 1.2rem; height: 1.2rem; border-radius: 50%; display: grid; place-items: center; color: #fff; box-shadow: 0 0 0 2px var(--surface); }
  .clean .res { background: #1f9358; } .helped .res { background: #b06f10; } .skipped .res { background: #77777c; }
  .picked .shot { box-shadow: 0 0 0 2px var(--mark); }
</style>
