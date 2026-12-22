<script lang="ts">
  import { own } from '../art.svelte'
  import { dropFace, photoOf, putFace } from '../people.svelte'
  import type { Player } from '../stage.svelte'
  import Face from './Face.svelte'

  /** The player's own photo: shown, chosen, removed. */
  let { player, hint = 'Shown beside the board.' }: { player: Player; hint?: string } = $props()
  let input: HTMLInputElement, err = $state('')
  async function take(e: Event) {
    const el = e.target as HTMLInputElement, f = el.files?.[0]
    el.value = ''; err = ''
    if (f) try { await putFace('me', f) } catch (x: any) { err = x.message }
  }
</script>

<div class="photo"><Face {player} size={3.5} />
  <span class="n">Photo<span class="help">{own.v.faces.me ? 'Your own.' : photoOf(player) ? 'From your chess.com profile.' : 'None yet.'} {hint}</span>{#if err}<span class="help err" role="alert">{err}</span>{/if}</span>
  <span class="row">{#if own.v.faces.me}<button class="quiet" onclick={() => dropFace('me').catch((x) => (err = x.message))}>Remove</button>{/if}<button onclick={() => input.click()}>{own.v.faces.me ? 'Replace' : 'Choose a photo'}</button></span>
  <input type="file" accept="image/*" bind:this={input} onchange={take} hidden />
</div>

<style>
  .photo { display: flex; align-items: center; flex-wrap: wrap; gap: var(--s-2) var(--s-4); min-height: 3.25rem; padding: var(--s-2) 0; }
  .n { flex: 1 1 9rem; min-width: 0; font-weight: 550; line-height: 1.4; }
  .help { display: block; font-size: var(--fs-sm); font-weight: 400; line-height: 1.45; color: var(--muted); } .help.err { color: var(--c-blunder); }
</style>
