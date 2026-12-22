<script lang="ts" module>
  export const GLYPH: Record<string, string> = { brilliant: '!!', great: '!', hint: '!', imprecise: '?!', inaccuracy: '?!', mistake: '?', blunder: '??' }
</script>

<script lang="ts">
  import star from '@phosphor-icons/core/assets/fill/star-fill.svg?raw'
  import book from '@phosphor-icons/core/assets/fill/book-open-fill.svg?raw'
  import check from '@phosphor-icons/core/assets/bold/check-bold.svg?raw'
  import thumb from '@phosphor-icons/core/assets/fill/thumbs-up-fill.svg?raw'
  import cross from '@phosphor-icons/core/assets/bold/x-bold.svg?raw'
  import Glyph from './Glyph.svelte'

  /** The sign of a move's rating: a disc in its colour (q-… in app.css). */
  let { kind, size = '1.35rem' }: { kind: string; size?: string } = $props()
  const PIC: Record<string, string> = { best: star, book, good: check, excellent: thumb, bad: cross, miss: cross }
</script>

<span class="mk q-{kind}" style:--d={size} aria-hidden="true">{#if PIC[kind]}<span class="pic">{@html PIC[kind]}</span>{:else}<Glyph text={GLYPH[kind] ?? ''} />{/if}</span>

<style>
  .mk { display: inline-grid; place-items: center; flex: none; width: var(--d); height: var(--d); border-radius: 50%; background: rgb(var(--q)); color: #fff; line-height: 1; }
  .pic { width: 62%; height: 62%; } .pic :global(svg) { width: 100%; height: 100%; display: block; }
</style>
