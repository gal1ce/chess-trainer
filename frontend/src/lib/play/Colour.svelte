<script lang="ts">
  import { piece } from '../art.svelte'

  /** Which side to play: the white king on a light square, the black one on a dark square, and either between them, half of each. */
  type V = 'w' | 'b' | 'r'
  let { value, onchange }: { value: V; onchange: (v: V) => void } = $props()
  const SIDES: { v: V; l: string }[] = [{ v: 'w', l: 'White' }, { v: 'r', l: 'Either colour' }, { v: 'b', l: 'Black' }]
</script>

<div class="sides" role="group" aria-label="Your colour">
  {#each SIDES as s (s.v)}<button type="button" class={s.v} aria-pressed={value === s.v} aria-label={s.l} title={s.l} onclick={() => onchange(s.v)}>
    {#if s.v !== 'b'}<img class="wk" src={piece('wK')} alt="" />{/if}{#if s.v !== 'w'}<img class="bk" src={piece('bK')} alt="" />{/if}</button>{/each}
</div>

<style>
  .sides { display: flex; gap: 6px; flex: none; }
  /* a black king needs a square lighter than itself, a white one a darker one: fixed tones, whatever the board and theme */
  button { --l: #d9d9d2; --d: #6c6c75; position: relative; width: 2.75rem; height: 2.75rem; min-height: 0; padding: 0; overflow: hidden; border-radius: var(--r); background: var(--d); opacity: 0.55; transition: opacity var(--t-out) var(--soft), box-shadow var(--t-out) var(--soft); }
  button:hover:not(:disabled) { background: var(--d); opacity: 0.85; } .b, .b:hover:not(:disabled) { background: var(--l); }
  .r, .r:hover:not(:disabled) { background: linear-gradient(90deg, var(--d) 50%, var(--l) 50%); }
  button[aria-pressed='true'], button[aria-pressed='true']:hover:not(:disabled) { opacity: 1; box-shadow: 0 0 0 2px var(--surface), 0 0 0 4px var(--mark); }
  img { position: absolute; inset: -3%; width: 106%; height: 106%; max-width: none; }
  .r .wk { clip-path: inset(0 50% 0 0); } .r .bk { clip-path: inset(0 0 0 50%); }
</style>
