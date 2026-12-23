<script lang="ts">
  import { dur } from '../motion.svelte'

  /** What a bot says. hang: right under its picture, with a tip towards it; otherwise in the text, with its name.
   *  late: it answers a move, so it waits until the piece has landed */
  let { text, by, hang = false, late = false }: { text: string; by: string; hang?: boolean; late?: boolean } = $props()
  /** words on two lines leave a box as wide as there was room; it closes up to the longest line */
  function snug(el: HTMLElement) {
    const r = document.createRange(); r.selectNodeContents(el)
    const k = el.getBoundingClientRect().width / (el.offsetWidth || 1) || 1, xs = [...r.getClientRects()], c = getComputedStyle(el)
    // the name above the words is a block of its own and as wide as the box
    const text = xs.filter(x => x.width / k < el.clientWidth - parseFloat(c.paddingLeft) - parseFloat(c.paddingRight) - 1)
    if (text.length > 1) el.style.width = Math.ceil(Math.max(...text.map(x => x.right - x.left)) / k + parseFloat(c.paddingLeft) + parseFloat(c.paddingRight)) + 2 + 'px'
  }
  const speak = (_: Element) => ({ duration: dur(300), delay: late ? dur(220) : 0, css: (t: number) => { const e = 1 - (1 - t) ** 4; return `opacity: ${Math.min(1, t * 3)}; scale: ${0.7 + 0.3 * e}` } })
</script>

<p class="says" class:hang class:long={text.length > 64} in:speak use:snug>{#if !hang}<span class="by">{by}</span>{/if}{text}</p>

<style>
  .says { align-self: flex-start; width: fit-content; max-width: 100%; margin: 0; padding: 0.5rem 1rem 0.55rem; border-radius: 14px; background: var(--text); color: var(--surface); font-size: var(--fs-lg); font-weight: 550; line-height: 1.38; text-wrap: balance; transform-origin: 0 0; }
  .long { font-size: var(--fs-md, 0.9375rem); }
  .by { display: block; font-size: var(--fs-sm); opacity: 0.65; }
  /* the tip stands under the middle of the picture, 4.25rem wide */
  .hang { position: relative; transform-origin: 2.125rem -0.35rem; }
  .hang::before { content: ''; position: absolute; top: -0.3rem; left: 1.7rem; width: 0.85rem; height: 0.85rem; border-radius: 3px; background: inherit; rotate: 45deg; }
</style>
