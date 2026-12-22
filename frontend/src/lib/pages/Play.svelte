<script lang="ts">
  import { onMount } from 'svelte'
  import OnBoard from '../board/OnBoard.svelte'
  import Icon from '../Icon.svelte'
  import Face from '../ui/Face.svelte'
  import Seg from '../ui/Seg.svelte'
  import Title from '../ui/Title.svelte'
  import { game as g } from '../play/game.svelte'
  import { bots, botPlayer, card, mePlayer } from '../people.svelte'
  import { history } from '../history.svelte'
  import { fmtSan } from '../format'
  import { go, onControl } from '../router.svelte'
  import { prefs } from '../theme.svelte'
  import { rise } from '../motion.svelte'
  import { START } from '../stage.svelte'

  onMount(() => g.resume())
  const PICK = 'ct-bot'
  let picked = $state(localStorage.getItem(PICK) ?? '')
  const bot = $derived(bots().find(b => b.id === picked) ?? bots()[Math.min(1, bots().length - 1)])
  let side = $state<'w' | 'b' | 'r'>('w')
  function choose(id: string) { picked = id; localStorage.setItem(PICK, id) }
  const add = () => (card.v = { bot: { id: 'b' + Date.now().toString(36), name: '', title: '', elo: 700, about: '' }, fresh: true, done: choose })
  const start = (b = bot, c = side) => { g.start(b, c === 'r' ? (Math.random() < 0.5 ? 'w' : 'b') : c) }
  const score = (id: string) => {
    const x = history.games.filter(y => y.bot === id), n = (r: string) => x.filter(y => y.result === r).length
    return x.length ? [n('win') && `${n('win')} won`, n('draw') && `${n('draw')} drawn`, n('loss') && `${n('loss')} lost`].filter(Boolean).join(', ') : ''
  }

  /** the one being played, under the name it has now and at the strength it started with */
  const them = $derived(g.bot && { ...g.bot, ...bots().find(b => b.id === g.bot!.id), elo: g.bot.elo })
  const color = $derived(g.bot ? g.color : side === 'b' ? 'b' : 'w')
  const other = $derived(color === 'w' ? 'b' as const : 'w' as const)
  const last = $derived(g.at > 0 ? g.moves[g.at - 1] : null)
  let sure = $state(false)
  $effect(() => { g.moves; sure = false })
  const pairs = $derived(Array.from({ length: Math.ceil(g.moves.length / 2) }, (_, i) => i * 2))
  let sheet: HTMLElement | undefined = $state()
  $effect(() => { g.at; requestAnimationFrame(() => sheet?.querySelector('[aria-current]')?.scrollIntoView({ block: 'nearest' })) })
  function onkey(e: KeyboardEvent) {
    const t = e.target as HTMLElement
    if (['INPUT', 'TEXTAREA', 'SELECT'].includes(t?.tagName) || e.ctrlKey || e.metaKey || e.altKey || document.querySelector('.jump, .menu')) return
    if (g.bot && e.key === 'ArrowLeft') g.look(-1)
    else if (g.bot && e.key === 'ArrowRight') g.look(1)
    else if (g.bot && e.key === 'Home') g.look(-9999)
    else if (g.bot && e.key === 'End') g.back = null
    else if (e.key === 'Enter' && !onControl(e)) { if (!g.bot) { if (!bot) return; start() } else if (g.saved) go('/game/' + g.saved); else return }
    else return
    e.preventDefault()
  }
</script>

<svelte:window onkeydown={onkey} />

{#if them}
  <OnBoard fen={g.fens[g.at]} orientation={color} lastMove={last ? [last.from, last.to] : null} movable={g.back == null && g.mine ? color : 'none'} premove={g.back == null && !g.end && !g.mine ? color : null}
           onmove={(m) => g.play(m.san)} top={botPlayer(them, other)} bottom={mePlayer(color)} />
{:else}
  <!-- the first move may be made at once: it starts the game -->
  <OnBoard fen={START} orientation={color} movable={side === 'w' && bot ? 'w' : 'none'} onmove={(m) => { start(bot, 'w'); return g.play(m.san) }} top={bot ? botPlayer(bot, other) : null} bottom={mePlayer(color)} />
{/if}

<div class="stack">
{#if !g.bot && !bot}
  <section class="sec"><div class="sec-head"><h1>Start the app again to play</h1><p class="muted">The bots need the new server: stop run.sh and run it once more.</p></div></section>
{:else if !g.bot}
  <section class="sec grow" aria-label="Play a bot">
    <div class="sec-head"><h1>Play {bot?.name}</h1>
      <div class="acts go"><Seg label="Your colour" options={[{ v: 'w', l: 'White' }, { v: 'b', l: 'Black' }, { v: 'r', l: 'Either' }]} value={side} onchange={(v) => (side = v as typeof side)} />
        <button class="primary" onclick={() => start()}>Start <kbd>↵</kbd></button></div>
    </div>
    <div class="sec-body">
      <div class="row cap2"><h2>Bots</h2><span class="spacer"></span><button class="small" onclick={add}><Icon name="plus" size={12} /> Add a bot</button></div>
      <div class="bots">
        {#each bots() as b (b.id)}
          <div class="bot" class:on={b.id === bot?.id}>
            <button class="who" aria-pressed={b.id === bot?.id} onclick={() => choose(b.id)} ondblclick={() => start(b)}>
              <Face player={botPlayer(b, 'b')} size={3} />
              <span class="tx"><span class="nm"><Title title={b.title} /><b class="clip">{b.name}</b><span class="muted">{b.elo}</span></span><span class="muted small clip">{b.about}</span></span><span class="spacer"></span><span class="muted small">{score(b.id)}</span>
            </button>
            <button class="quiet icon" aria-label="Change {b.name}" onclick={() => { choose(b.id); card.v = { bot: b } }}><Icon name="edit" size={18} /></button>
          </div>
        {/each}
      </div>
    </div>
  </section>
{:else if them}
  <section class="sec" aria-label="The game">
    <div class="sec-head">
      <div class="vs"><Face player={botPlayer(them, other)} size={3.25} />
        <div aria-live="polite">{#key g.end ? 'end' : g.thinking}<h1 in:rise={{ y: 5, ms: 260 }}>{g.end ? `${g.end.result === 'win' ? 'You won' : g.end.result === 'loss' ? 'You lost' : 'A draw'} ${g.end.how}.` : g.thinking ? `${them.name} is thinking.` : 'Your move.'}</h1>{/key}
          <p class="muted">{g.end ? (g.saved ? 'It is with your other games now, and Stockfish is going through it.' : '') : `You are ${color === 'w' ? 'White' : 'Black'} against ${them.name}, ${them.elo}.`}</p></div></div>
      {#if g.err}<p class="err" role="alert">{g.err}</p>{/if}
    </div>
    <div class="sec-foot acts">
      {#if g.end}
        {#if g.saved}<a class="btn primary" href="#/game/{g.saved}">Review this game <kbd>↵</kbd></a>{:else if g.err}<button class="primary" onclick={() => g.save()}>Save it again</button>{/if}
        <button onclick={() => start(bots().find(b => b.id === g.bot!.id) ?? bot, other)}>Play again as {other === 'w' ? 'White' : 'Black'}</button>
        <button class="quiet" onclick={() => g.leave()}>Another bot</button>
      {:else}
        {#if g.err && !g.mine}<button class="primary" onclick={() => g.reply()}>Ask again</button>{/if}
        <button onclick={() => g.takeBack()} disabled={!g.canTakeBack}><Icon name="retry" size={16} /> Take back</button>
        <button class="quiet" onclick={() => (sure ? g.resign() : (sure = true))} onblur={() => (sure = false)}><Icon name="flag" size={16} /> {sure ? 'Really give up?' : g.moves.length < 2 ? 'Leave' : 'Resign'}</button>
      {/if}
    </div>
  </section>
  <section class="sec grow" aria-label="Moves">
    <div class="moves" bind:this={sheet}>
      {#each pairs as i}<div class="pair"><span class="muted small">{i / 2 + 1}</span>{#each [i, i + 1] as k}{#if g.moves[k]}<button class="mv" class:me={(k % 2 ? 'b' : 'w') === color} aria-current={g.at === k + 1 ? 'step' : undefined} onclick={() => (g.back = k + 1 === g.moves.length ? null : k + 1)}>{fmtSan(g.moves[k].san, prefs.v.notation)}</button>{/if}{/each}</div>{/each}
      {#if !g.moves.length}<p class="muted">The moves appear here.</p>{/if}
    </div>
    {#if g.back != null}<div class="sec-foot acts" in:rise={{ y: 6, ms: 240 }}><button onclick={() => (g.back = null)}>Back to the game</button></div>{/if}
  </section>
{/if}
</div>

<style>
  .go { margin-top: var(--s-2); }
  .bots { display: flex; flex-direction: column; gap: 2px; margin: 0 -0.75rem; max-width: 46rem; }
  .cap2 { padding-top: 5px; max-width: 44.5rem; margin-bottom: calc(-1 * var(--s-2)); }
  .bot { display: flex; align-items: center; border-radius: var(--r-lg); padding-right: var(--s-2); transition: background-color var(--t-out) var(--soft); }
  .bot:hover { background: var(--tint); transition-duration: var(--t-in); } .bot.on { background: var(--mark-soft); }
  .who { flex: 1; min-width: 0; justify-content: flex-start; gap: var(--s-4); padding: 0.6rem 0.75rem; background: none !important; text-align: left; font-weight: 400; }
  .tx { min-width: 0; display: flex; flex-direction: column; gap: 3px; } .nm { display: flex; gap: 0.45rem; align-items: center; font-size: var(--fs-lg); min-width: 0; } .nm b { font-weight: 640; }
  .vs { display: flex; align-items: center; gap: var(--s-4); min-height: 3.5rem; } .vs > div { min-width: 0; }
  .moves { flex: 1; min-height: 0; overflow: auto; padding: var(--in); max-width: 32rem; }
  .pair { display: grid; grid-template-columns: 2.2rem 1fr 1fr; align-items: center; gap: 2px; }
  .mv { justify-content: flex-start; background: none; min-height: 1.75rem; padding: 0 0.6rem; border-radius: 7px; font-weight: 450; color: var(--muted); }
  .mv.me { color: var(--text); font-weight: 550; } .mv:hover:not(:disabled) { background: var(--tint-2); }
  .mv[aria-current], .mv[aria-current]:hover:not(:disabled) { background: var(--mark); color: var(--mark-ink); }
</style>
