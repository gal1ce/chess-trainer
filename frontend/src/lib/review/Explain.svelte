<script lang="ts">
  import { onDestroy } from 'svelte'
  import { api } from '../api'
  import { evalText, fmtSan, secs } from '../format'
  import { prefs } from '../theme.svelte'
  import { rise, unfold } from '../motion.svelte'
  import Icon from '../Icon.svelte'

  type Kind = 'refutation' | 'best' | 'threat'
  /** Why a move failed. It loads as soon as the move is up, and shows only once `open`: while the player is still
   *  looking for something better it stays out of sight. */
  let { row, gameId, open = true, onplay }: {
    row: any; gameId: string; open?: boolean
    onplay: (sans: string[], title: string, kind: Kind, fromFen?: string, notes?: Record<number, string>) => void
  } = $props()

  let ex: any = $state(null)
  const by = $derived(ex?.by ?? 'Claude')
  let loading = $state(false)
  let err = $state('')
  let showFacts = $state(false)
  let timer: ReturnType<typeof setTimeout> | undefined
  let current = ''
  onDestroy(() => { clearTimeout(timer); current = '' })

  async function load(prose: boolean) {
    clearTimeout(timer)
    const k = current
    loading = !ex
    err = ''
    try {
      const r = await api.get(`/api/games/${gameId}/explain/${row.ply}${prose ? '?prose=1' : ''}`)
      if (k !== current) return
      ex = r
      if (r.status === 'queued' || (prose && r.status === 'facts')) timer = setTimeout(() => load(false), 2500)
    } catch (e: any) { if (k === current) err = e.message }
    loading = false
  }
  // facts and prose are requested right away for the moves worth explaining
  $effect(() => {
    const k = gameId + ':' + row.ply
    if (k === current) return
    current = k
    ex = null; showFacts = false; err = ''; loading = false
    clearTimeout(timer)
    if (row.explain) load(true)
  })

  const fig = $derived(prefs.v.notation)
  const text = $derived(ex ? ex.prose ?? ex.template : null)
  const f = $derived(ex?.facts)
  const threat = $derived(f?.threat_before && f.threat_before.gain >= 15 ? f.threat_before : null)
  const slip = $derived(!['best', 'good'].includes(row.cls))

  function notesFor(kind: 'refutation' | 'best'): Record<number, string> {
    const out: Record<number, string> = {}
    for (const n of ex?.prose?.line_notes ?? []) if (n.line === kind) out[kind === 'refutation' ? n.ply + 1 : n.ply] = n.note   // the refutation is played after the move itself
    return out
  }
  const playRefutation = () => onplay([row.san, ...(f?.refutation.line ?? row.refutation)], `Why ${row.san} fails`, 'refutation', undefined, notesFor('refutation'))
  const playBest = () => { const l = f?.best.line ?? row.top[0]?.line; onplay(l, `Best line, ${l[0]}`, 'best', undefined, notesFor('best')) }
  function playThreat() {
    const p = row.fen.split(' ')
    p[1] = p[1] === 'w' ? 'b' : 'w'; p[3] = '-'
    onplay(threat.line, `The threat, ${threat.move}`, 'threat', p.join(' '))
  }
</script>

{#if open}
  <div class="ex">
    {#if text}
      <div class="part" in:rise={{ y: 8 }}><h3>Why not {fmtSan(row.san, fig)}</h3><p class="prose">{text.why_not}</p></div>
      {#if text.what_to_notice}<div class="part" in:rise={{ y: 8, delay: 50 }}><h3>What to notice</h3><p class="prose">{text.what_to_notice}</p></div>{/if}
      {#if text.what_best_does}<div class="part" in:rise={{ y: 8, delay: 100 }}><h3>What {fmtSan(f?.best.san ?? 'the best move', fig)} does</h3><p class="prose">{text.what_best_does}</p></div>{/if}
    {:else if loading}<div class="skel" style="width:35%"></div><div class="skel" style="height:4.5rem"></div>
    {:else if err}<p class="err">{err}</p>
    {:else if row.cls === 'best'}<p class="muted">The engine's first choice.</p>
    {:else if row.cls === 'good'}<p class="muted">A good move{row.top[0] && row.top[0].uci !== row.uci ? `. The engine slightly prefers ${fmtSan(row.top[0].san, fig)}` : ''}.</p>
    {:else}<p class="muted">The game was already decided here.</p>{/if}

    <div class="lines">
      {#if row.explain || ex}
        {#if (f?.refutation.line ?? row.refutation)?.length}<button class="small" onclick={playRefutation}><Icon name="play" size={13} /> Why it fails</button>{/if}
        {#if row.top[0]}<button class="small" onclick={playBest}><Icon name="play" size={13} /> Best line</button>{/if}
        {#if threat}<button class="small" onclick={playThreat}><Icon name="play" size={13} /> The threat</button>{/if}
      {:else if slip || row.cls === 'good'}<button class="small" onclick={() => load(true)}>Explain this move</button>{/if}
    </div>

    <div class="src muted small">
      {#if ex}
        {#if ex.prose}<span>Written by {by} from the engine's facts.</span>
        {:else if ex.status === 'queued'}<span class="thinking">{by} is writing a clearer explanation…</span>
        {:else if ex.status === 'rejected'}<span title={(ex.problems ?? []).join('\n')}>Engine facts only: {by}'s text said things the engine did not confirm.</span>
        {:else if ex.status === 'error'}<span>Engine facts only, {by} could not be reached. <button class="text small" onclick={() => load(true)}>Try again</button></span>
        {:else}<span>Engine facts.</span>{/if}
      {/if}
      <button class="text small" aria-expanded={showFacts} onclick={() => (showFacts = !showFacts)}>{showFacts ? 'Hide engine data' : 'Engine data'}</button>
    </div>
    {#if showFacts}
      <dl class="facts small" transition:unfold>
        <dt>Evaluation</dt><dd>{evalText(row.eval_before)} to {evalText(row.eval_after)}, White's view</dd>
        {#if row.spent != null}<dt>Time spent</dt><dd>{secs(row.spent)}</dd>{/if}
        {#if row.top?.length}<dt>First choices</dt><dd>{row.top.map((t: any) => `${fmtSan(t.san, fig)} ${Math.round(t.wp)}%`).join(', ')}</dd>{/if}
        {#if f}
          <dt>Refutation</dt><dd>{f.refutation.line.join(' ')}</dd>
          <dt>Best line</dt><dd>{f.best.line.join(' ')}</dd>
          {#if f.threat_before}<dt>Their threat</dt><dd>{f.threat_before.line.join(' ')} (−{Math.round(f.threat_before.gain)}% if ignored)</dd>{/if}
          <dt>Kind of error</dt><dd>{f.kind.replace(/_/g, ' ')}</dd>
        {/if}
        {#if ex?.prose}<dt>Plain facts</dt><dd>{ex.template.why_not} {ex.template.what_to_notice}</dd>{/if}
      </dl>
    {/if}
  </div>
{/if}

<style>
  .ex { display: flex; flex-direction: column; gap: var(--s-4); }
  .part { display: flex; flex-direction: column; gap: var(--s-1); }
  .lines { display: flex; flex-wrap: wrap; gap: var(--s-2); }
  .src { display: flex; flex-wrap: wrap; justify-content: space-between; gap: var(--s-1) var(--s-4); }
  .facts { display: grid; grid-template-columns: 7rem minmax(0, 1fr); gap: var(--s-2) var(--s-4); padding: var(--s-4); border-radius: var(--r); background: var(--tint); }
  dt { color: var(--muted); }
</style>
