<script lang="ts">
  import { Popover } from 'bits-ui'
  import Icon from '../Icon.svelte'
  import Switch from '../ui/Switch.svelte'
  import { prefs, setUi, type UiPrefs } from '../theme.svelte'

  /** What a course shows on the board, one press away. The first two are the course's own; the others hold everywhere. */
  type Flag = 'courseRating' | 'courseBar' | 'showLast' | 'showDests' | 'showHover' | 'showArrows' | 'showTaken' | 'sound'
  const GROUPS: { h: string; rows: { k: Flag; l: string; h?: string }[] }[] = [
    { h: 'In courses', rows: [{ k: 'courseRating', l: 'How good a move is', h: 'A sign on every move, from Stockfish.' }, { k: 'courseBar', l: 'Win chance', h: 'The bar beside the board.' }] },
    { h: 'On every board', rows: [{ k: 'showLast', l: 'Last move' }, { k: 'showDests', l: 'Where a piece can go' }, { k: 'showHover', l: 'Frame under the mouse' }, { k: 'showArrows', l: 'Arrows of the app' }, { k: 'showTaken', l: 'Captured pieces' }, { k: 'sound', l: 'Sound' }] },
  ]
  // the bar can be off for the whole app: then it is off here, and switching it on brings it back
  const on = (k: Flag) => prefs.v[k] && (k !== 'courseBar' || prefs.v.showBar)
  const set = (k: Flag, v: boolean) => setUi({ [k]: v, ...(k === 'courseBar' && v ? { showBar: true } : {}) } as Partial<UiPrefs>)
  const keep = (e: KeyboardEvent) => { if (e.key !== 'Escape') e.stopPropagation() }
</script>

<Popover.Root>
  <Popover.Trigger>{#snippet child({ props })}<button {...props} class="small quiet icon" aria-label="Board options" title="Board options"><Icon name="settings" size={16} /></button>{/snippet}</Popover.Trigger>
  <Popover.Portal><Popover.Content class="menu" align="end" sideOffset={6} collisionPadding={12} onkeydown={keep}>
    <div class="opts">
      {#each GROUPS as g (g.h)}<section><h3>{g.h}</h3>
        {#each g.rows as r (r.k)}<div class="o"><span><span>{r.l}</span>{#if r.h}<span class="muted small">{r.h}</span>{/if}</span><Switch label={r.l} on={on(r.k)} onchange={(v) => set(r.k, v)} /></div>{/each}</section>{/each}
    </div>
  </Popover.Content></Popover.Portal>
</Popover.Root>

<style>
  .opts { width: 19rem; max-width: 100%; max-height: min(34rem, calc(100vh - 6rem)); overflow: auto; padding: var(--s-3); display: flex; flex-direction: column; gap: var(--s-4); }
  h3 { margin-bottom: var(--s-1); color: var(--muted); font-size: var(--fs-sm); font-weight: 500; }
  .o { display: flex; align-items: center; justify-content: space-between; gap: var(--s-4); min-height: 2.25rem; padding: 0.2rem 0; }
  .o > span { display: flex; flex-direction: column; line-height: 1.35; }
</style>
