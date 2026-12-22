<script lang="ts">
  import { DEFAULT_UI, prefs, setUi, type Side, type UiPrefs } from '../theme.svelte'
  import Icon from '../Icon.svelte'

  /** The screen in small. A part is dragged to where it should stand, or pressed to change sides; the others make room
   *  and the app follows at once. */
  type Key = 'menuAt' | 'boardAt' | 'barAt' | 'colsAt'
  type Part = 'menu' | 'bar' | 'board' | 'one' | 'two'
  type Places = Record<Key, Side>
  const PARTS: { id: Part; name: string; moves: Key[] }[] = [
    { id: 'menu', name: 'Menu', moves: ['menuAt'] }, { id: 'board', name: 'Board', moves: ['boardAt'] }, { id: 'bar', name: 'Win chance', moves: ['barAt'] },
    { id: 'one', name: 'Question', moves: ['colsAt', 'boardAt'] }, { id: 'two', name: 'Moves', moves: ['colsAt', 'boardAt'] },
  ]
  /** left edge and width of every part, in % of the picture */
  function places(p: Places): Record<Part, [number, number]> {
    const cols = p.colsAt === 'l' ? ['one', 'two'] : ['two', 'one'], brd = p.barAt === 'l' ? ['bar', 'board'] : ['board', 'bar']
    const mid = p.boardAt === 'l' ? [...brd, ...cols] : [...cols, ...brd]
    const order = p.menuAt === 'l' ? ['menu', ...mid] : [...mid, 'menu']
    const width: Record<string, number> = { menu: 7, bar: 1.6, board: 47, one: 20.7, two: 20.7 }, out = {} as Record<Part, [number, number]>
    let x = 0
    for (const k of order) { out[k as Part] = [x, width[k]]; x += width[k] + 0.75 }
    return out
  }
  const now = $derived<Places>({ menuAt: prefs.v.menuAt, boardAt: prefs.v.boardAt, barAt: prefs.v.barAt, colsAt: prefs.v.colsAt })
  const at = $derived(places(now))
  const flip = (s: Side): Side => (s === 'l' ? 'r' : 'l')
  let box: HTMLElement
  let held = $state<{ id: Part; dx: number } | null>(null)
  let dragged = false
  function down(e: PointerEvent, p: (typeof PARTS)[number]) {
    if (e.button) return
    const el = e.currentTarget as HTMLElement, r = box.getBoundingClientRect(), x0 = e.clientX, grab = ((x0 - r.left) / r.width) * 100 - at[p.id][0]
    el.setPointerCapture(e.pointerId)
    dragged = false
    const move = (ev: PointerEvent) => {
      if (!dragged && Math.abs(ev.clientX - x0) < 4) return
      dragged = true
      const left = Math.max(0, Math.min(100 - at[p.id][1], ((ev.clientX - r.left) / r.width) * 100 - grab)), mid = left + at[p.id][1] / 2
      // of all places this part can have, the one nearest to where it is held
      let best = now, d = Infinity
      for (let m = 0; m < 1 << p.moves.length; m++) {
        const v = { ...now }
        p.moves.forEach((k, i) => { if (m >> i & 1) v[k] = flip(v[k]) })
        const [x, w] = places(v)[p.id], far = Math.abs(x + w / 2 - mid)
        if (far < d - (m ? 0 : 0.01)) { d = far; best = v }
      }
      if (p.moves.some(k => best[k] !== now[k])) setUi(best as Partial<UiPrefs>)
      held = { id: p.id, dx: left - at[p.id][0] }
    }
    const up = () => { held = null; el.removeEventListener('pointermove', move); el.removeEventListener('pointerup', up); el.removeEventListener('pointercancel', up) }
    el.addEventListener('pointermove', move); el.addEventListener('pointerup', up); el.addEventListener('pointercancel', up)
  }
  const press = (p: (typeof PARTS)[number]) => { if (dragged) { dragged = false; return } setUi({ [p.moves[0]]: flip(now[p.moves[0]]) } as Partial<UiPrefs>) }
  const changed = $derived((Object.keys(now) as Key[]).some(k => now[k] !== DEFAULT_UI[k]))
</script>

<div class="screen" role="group" aria-label="Where things stand" bind:this={box}>
  {#each PARTS as p (p.id)}
    <button type="button" class="p at-{p.id}" class:held={held?.id === p.id} style:left="{at[p.id][0] + (held?.id === p.id ? held.dx : 0)}%" style:width="{at[p.id][1]}%"
            onpointerdown={(e) => down(e, p)} onclick={() => press(p)} aria-label="{p.name}, press to change sides" title={p.name}>
      {#if p.id === 'menu'}{#each ['practice', 'bot', 'games', 'openings'] as const as i}<Icon name={i} size={13} />{/each}
      {:else if p.id === 'one'}<b>{p.name}</b><i></i><i class="s"></i>
      {:else if p.id === 'two'}<b>{p.name}</b>{#each Array(6) as _}<i class="m"></i>{/each}{/if}
    </button>
  {/each}
</div>
{#if changed}<div><button type="button" class="quiet back" onclick={() => setUi({ menuAt: 'l', boardAt: 'l', barAt: 'l', colsAt: 'l' })}><Icon name="reset" size={16} /> As it was</button></div>{/if}

<style>
  .screen { position: relative; aspect-ratio: 100 / 53; width: 100%;  border-radius: var(--r-lg); touch-action: none; user-select: none; }
  .p { position: absolute; top: 0; height: 100%; min-height: 0; padding: 0; border-radius: var(--r); background: var(--key); cursor: grab; flex-direction: column; justify-content: flex-start; align-items: flex-start; gap: 6%; overflow: hidden; color: var(--muted); touch-action: none;
    transition: left var(--t-move) var(--out), background-color var(--t-out) var(--soft), box-shadow var(--t-out) var(--soft); }
  .p:active:not(:disabled) { scale: 1; }
  .p.held { z-index: 2; cursor: grabbing; transition: background-color var(--t-in) var(--soft), box-shadow var(--t-in) var(--soft); box-shadow: var(--float); background: var(--raised); }
  .at-menu { align-items: center; gap: 7%; padding-top: 2.4%; }
  .at-bar { background: linear-gradient(var(--key-on) 38%, var(--text) 38%); border-radius: 3px; } .at-bar:hover:not(:disabled), .at-bar.held { background: linear-gradient(var(--tint-3) 38%, var(--text) 38%); }
  .at-board, .at-board:hover:not(:disabled), .at-board.held { background: var(--board); }
  .at-one, .at-two { padding: 2.4% 2.2%; } b { font-size: var(--fs-sm); font-weight: 600; color: var(--text); }
  i { display: block; width: 88%; height: 5px; border-radius: 3px; background: var(--tint-3); } i.s { width: 60%; } i.m { width: 100%; }
  .back { margin-left: -0.875rem; }
</style>
