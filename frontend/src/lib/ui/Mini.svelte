<script lang="ts">
  import { piece } from '../art.svelte'

  /** A position as a picture: no interaction, cheap enough to draw by the dozen. */
  let { fen, orientation = 'w', last = null }: { fen: string; orientation?: 'w' | 'b'; last?: string | null } = $props()
  const at = (f: number, r: number) => (orientation === 'w' ? [f, 7 - r] : [7 - f, r])
  const pieces = $derived.by(() => {
    const out: { k: string; x: number; y: number }[] = []
    fen.split(' ')[0].split('/').forEach((row, i) => {
      let f = 0
      for (const ch of row) {
        if (/\d/.test(ch)) { f += +ch; continue }
        const [x, y] = at(f, 7 - i)
        out.push({ k: (ch === ch.toUpperCase() ? 'w' : 'b') + ch.toUpperCase(), x, y })
        f++
      }
    })
    return out
  })
  const marks = $derived(last ? [last.slice(0, 2), last.slice(2, 4)].map(s => at('abcdefgh'.indexOf(s[0]), +s[1] - 1)) : [])
</script>

<span class="mini" aria-hidden="true">
  {#each marks as [x, y]}<i style:left="{x * 12.5}%" style:top="{y * 12.5}%"></i>{/each}
  {#each pieces as p}<img src={piece(p.k)} alt="" draggable="false" style:left="{p.x * 12.5}%" style:top="{p.y * 12.5}%" />{/each}
</span>

<style>
  .mini { position: relative; display: block; width: 100%; aspect-ratio: 1; border-radius: 4px; overflow: hidden; background: repeating-conic-gradient(var(--sq-dark) 0 25%, var(--sq-light) 0 50%) 0 0 / 25% 25%; }
  img, i { position: absolute; width: 12.5%; height: 12.5%; }
  i { background: var(--sq-last); }
</style>
