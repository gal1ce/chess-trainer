<script lang="ts">
  import { Dialog } from 'bits-ui'
  import { api } from '../api'
  import { dayName, history, how, opp, timeControl } from '../history.svelte'
  import { card, countryOf, person, titleOf } from '../people.svelte'
  import { timeAgo } from '../format'
  import { online } from './online.svelte'
  import Face from '../ui/Face.svelte'
  import Flag, { landName } from '../ui/Flag.svelte'
  import Title from '../ui/Title.svelte'

  /** Somebody the player has met: what their public profile on Lichess or chess.com says, and how the games between the two went. */
  type About = { name: string; real: string | null; bio: string | null; place: string | null; joined: number | null; seen: number | null; online: boolean; closed: boolean; hours: number | null; url: string
    speeds: { name: string; rating: string; games: number }[]; record: { win: number; draw: number; loss: number } | null }
  const p = $derived(person.v), site = $derived(p?.site ?? ''), lichess = $derived(site[0] === '@')
  let a = $state.raw<About | null>(null), err = $state('')
  $effect(() => {
    const s = site
    a = null; err = ''
    if (!s) return
    let on = true
    api.get<About>(`/api/people/${encodeURIComponent(s)}/about`).then(x => { if (on) a = x }, e => { if (on) err = e.message })
    return () => { on = false }
  })
  const land = $derived(p && countryOf(p))
  const met = $derived(p ? history.games.filter(g => g.source === (lichess ? 'lichess' : 'chesscom') && opp(g).toLowerCase() === p.name.toLowerCase()) : [])
  const n = (r: string) => met.filter(g => g.result === r).length
  const all = $derived(a?.record ? a.record.win + a.record.draw + a.record.loss : 0)
  const pct = (x: number) => Math.round((100 * x) / all)
  const since = (t: number) => new Date(t * 1000).toLocaleDateString('en', { month: 'long', year: 'numeric' })
  const SAY = { win: 'Won', loss: 'Lost', draw: 'Draw' } as Record<string, string>
  const close = () => (person.v = null)
  function edit() { const x = person.v!; close(); card.v = { player: x } }
  // the page behind has keys of its own; none of them is meant while this is open
  function keys(e: KeyboardEvent) { if (e.key === 'Tab') return; e.stopPropagation(); if (e.key === 'Escape') { e.preventDefault(); close() } }
</script>

<Dialog.Root bind:open={() => !!p, (v) => { if (!v) close() }}>
  <Dialog.Portal>
    <Dialog.Overlay class="jump-veil" />
    <Dialog.Content class="card" onkeydown={keys} onOpenAutoFocus={(e) => { e.preventDefault(); (e.currentTarget as HTMLElement | null)?.focus() }}>
      {#if p}<div class="all">
        <header><Face player={p} size={5} /><div class="who"><Dialog.Title class="person-h"><Title title={titleOf(p)} /><span class="clip">{a?.name ?? p.name}</span>{#if land}<Flag country={land} />{/if}</Dialog.Title>
          <p class="muted">{[a?.real, a?.place || (land && landName(land))].filter(Boolean).join(', ') || (lichess ? 'On Lichess' : 'On chess.com')}</p>
          {#if a}<p class="muted small">{[a.closed ? 'This account is closed' : a.online ? 'Online now' : a.seen && `Last seen ${timeAgo(a.seen)}`, a.joined && `joined ${since(a.joined)}`].filter(Boolean).join(', ')}</p>{/if}</div></header>
        {#if err}<p class="err" role="alert">{err}</p>
        {:else}
          <div class="speeds" class:wait={!a}>{#each a?.speeds ?? [] as s (s.name)}<div><span class="muted small">{s.name}</span><b>{s.rating}</b><span class="muted small">{s.games.toLocaleString('en')} {s.games === 1 ? 'game' : 'games'}</span></div>{:else}<p class="muted">{a ? 'No games yet.' : 'Loading…'}</p>{/each}</div>
          {#if a?.record && all}<div class="rec"><div class="wdl" aria-hidden="true"><i class="w" style:flex-grow={a.record.win}></i><i class="d" style:flex-grow={a.record.draw}></i><i class="l" style:flex-grow={a.record.loss}></i></div>
            <p class="small muted">{pct(a.record.win)}% won, {pct(a.record.draw)}% drawn, {pct(a.record.loss)}% lost{a.hours ? `, ${a.hours.toLocaleString('en')} hours played` : ''}</p></div>{/if}
          {#if a?.bio}<p class="bio">{a.bio}</p>{/if}
        {/if}
        <section><h3>You and {p.name}</h3>
          {#if met.length}<p class="muted small">{[n('win') && `${n('win')} won`, n('draw') && `${n('draw')} drawn`, n('loss') && `${n('loss')} lost`].filter(Boolean).join(', ')}</p>
            {#if !online.live}<ul>{#each met.slice(0, 5) as g (g.id)}<li><a href="#/game/{g.id}" onclick={close}><b class="res-{g.result}">{SAY[g.result]}</b><span class="muted clip">{how(g.termination)}</span><span class="spacer"></span><span class="muted small">{g.time_control ? `${timeControl(g.time_control)}, ` : ''}{dayName(g.end_time)}</span></a></li>{/each}</ul>{/if}
          {:else}<p class="muted small">{online.live ? 'This is your first game.' : 'No finished games yet.'}</p>{/if}</section>
        <footer><button class="quiet small" onclick={edit}>Title and photo</button>{#if a}<a class="btn quiet small" href={a.url} target="_blank" rel="noreferrer">Open on {lichess ? 'Lichess' : 'chess.com'}</a>{/if}<span class="spacer"></span><button onclick={close}>Close</button></footer>
      </div>{/if}
    </Dialog.Content>
  </Dialog.Portal>
</Dialog.Root>

<style>
  .all { display: flex; flex-direction: column; gap: var(--s-5); padding: var(--s-5); }
  header { display: flex; align-items: center; gap: var(--s-4); min-width: 0; } .who { min-width: 0; display: flex; flex-direction: column; gap: 2px; }
  :global(.person-h) { display: flex; align-items: center; gap: 0.5rem; min-width: 0; font-size: var(--fs-xl); font-weight: 650; }
  .speeds { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: var(--s-3); min-height: 4.25rem; } .speeds div { display: flex; flex-direction: column; } .speeds b { font-size: var(--fs-xl); font-weight: 650; line-height: 1.3; } .speeds p { grid-column: 1 / -1; align-self: center; }
  .rec { display: flex; flex-direction: column; gap: var(--s-2); }
  .bio { max-height: 7.5rem; overflow: auto; line-height: 1.5; white-space: pre-line; overflow-wrap: anywhere; }
  section { display: flex; flex-direction: column; gap: 2px; padding-top: var(--s-4); border-top: var(--hair) solid var(--line); }
  ul { list-style: none; margin: var(--s-1) -0.6rem 0; padding: 0; } li a { display: flex; align-items: center; gap: 0.5rem; min-height: 2.1rem; padding: 0 0.6rem; border-radius: 7px; text-decoration: none; } li a:hover { background: var(--tint-2); } li b { font-weight: 600; }
  footer { display: flex; align-items: center; gap: var(--s-1); } footer > :first-child { margin-left: -0.7rem; }
  @media (max-width: 480px) { .speeds { grid-template-columns: repeat(2, minmax(0, 1fr)); } }
</style>
