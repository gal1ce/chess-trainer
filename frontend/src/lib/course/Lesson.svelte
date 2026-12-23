<script lang="ts">
  import type { Snippet } from 'svelte'
  import { Chess, type Square } from 'chess.js'
  import Icon from '../Icon.svelte'
  import { fmtSan } from '../format'
  import { prefs } from '../theme.svelte'
  import { run, band, courses, isPast, type Phase, type Variation } from './course.svelte'
  import Coach from './Coach.svelte'
  import { COACH, host } from './cast'
  import MoveCell from '../ui/MoveCell.svelte'
  import { unfold } from '../motion.svelte'
  import type { Rating } from '../rating'

  /** The lesson beside the board: one line at a time, or a round against what opponents play. The coach says what there is to say. */
  let { ongoon, onto, tools, signs = [] }: { ongoon: () => void; onto: Variation | null; tools?: Snippet; signs?: (Rating | null)[] } = $props()
  const PHASES: { v: Phase; l: string }[] = [{ v: 'watch', l: 'Watch' }, { v: 'help', l: 'Play with help' }, { v: 'memory', l: 'From memory' }]
  const PIECE = { p: 'pawn', n: 'knight', b: 'bishop', r: 'rook', q: 'queen', k: 'king' }
  const YES = ['Yes.', 'That is the move.', 'Good.', 'Right again.', 'You have got it.']
  const met = $derived(run.kind === 'met'), gate = $derived(run.kind === 'gate')
  const fig = $derived(prefs.v.notation)
  const last = $derived(run.view.at(-1))
  // the note belongs to the player's last move, so it stays while the opponent answers
  const note = $derived.by(() => { for (let i = run.moves.length - 1; i >= Math.max(0, run.moves.length - 2); i--) if (run.moves[i].note) return { i, ...run.moves[i] }; return null })
  const pairs = $derived(Array.from({ length: Math.ceil(run.moves.length / 2) }, (_, i) => i * 2))
  const no = (i: number) => `${Math.floor(i / 2) + 1}${i % 2 ? '…' : '.'}`
  const them = $derived(host(run.task?.v.stage ?? 1))
  const n = $derived(run.tasks.length), all = $derived(run.clean === n)
  /** the variation this lesson finished */
  const done = $derived(run.over && !gate && run.task && run.tasks.some(t => t.l.also == null) && isPast(run.task.v) ? run.task.v : null)
  const title = $derived(met ? 'Against real opponents' : gate ? (run.over ? (run.passed ? 'The way is open' : 'Not yet') : `The way to ${run.goal?.name}`) : done ? `${done.name}, done` : run.over ? `${run.clean} of ${n} lines known` : run.task?.v.name ?? '')
  const button = $derived(run.over ? (onto ? `On to ${onto.name}` : 'Back to the path') : met ? 'Next round' : !run.rest ? 'Next move' : run.phase === 'watch' ? 'Now me' : run.phase === 'help' ? 'From memory' : run.misses && !gate ? 'Once more' : run.i + 1 < n ? 'Next line' : 'Finish')
  const from = $derived(run.reply?.source === 'games' ? `Your games, ${courses.v ? band(courses.v) : ''}` : run.reply?.source === 'lichess' ? `Lichess, ${run.reply.ratings![1] ? `${run.reply.ratings![0]}–${run.reply.ratings![1]}` : `${run.reply.ratings![0]}+`}` : '')

  /** who made the move just played against me */
  const story = $derived.by(() => {
    const r = run.reply, w = r?.who
    if (!r) return ''
    if (r.source === 'course') return `${fmtSan(r.san, fig)}. Nobody you met has been here, so this one is from the course.`
    if (!w) return `${fmtSan(r.san, fig)}, the way players of this level answer on Lichess.`
    const day = w.at ? ` on ${new Date(w.at * 1000).toLocaleDateString('en-GB', { day: 'numeric', month: 'long', year: 'numeric' })}` : ''
    return `${w.name} played ${fmtSan(r.san, fig)} against you${day}. You ${w.result === 'win' ? 'won' : w.result === 'loss' ? 'lost' : 'drew'} that game.`
  })
  type Talk = { key: string; text: string; head?: string; mood?: 'yes' | 'no' }
  const talk = $derived.by((): Talk => {
    const at = `${run.i}${run.phase}${run.moves.length}`, m = run.msg
    if (run.at != null) {
      const k = run.at - 1, x = run.moves[k]
      if (!x) return { key: 'b0', text: 'This is where it starts.' }
      return { key: 'b' + k + run.i, head: `${no(k)} ${fmtSan(x.san, fig)}`, text: x.note || `${(k % 2 ? 'b' : 'w') === run.side ? 'Your move' : 'Their move'}. Ask why if it looks strange.` }
    }
    if (run.over) return gate ? (run.passed ? { key: 'pass', mood: 'yes', text: `You know the way. ${run.goal!.name} is open, and so is everything before it.` } : { key: 'shut', text: `${n - run.clean} of ${n} lines had a mistake. Learn a little more first, then knock again.` })
      : done ? { key: 'done', mood: 'yes', text: `${all ? 'Every line without a mistake.' : `${run.clean} of ${n} lines without a mistake. The others come back soon.`}${onto && onto.id !== done.id ? ` ${onto.name} is next.` : ''}` }
      : { key: 'over', text: all ? 'Known. They come back when it is time to repeat them.' : 'The ones with a mistake come back soon.' }
    if (m && !(met && m.kind === 'ok')) return { key: at + m.text, text: m.text, mood: m.kind === 'bad' ? 'no' : undefined }
    if (run.hint && run.shown) {
      const sq = run.shown.uci.slice(0, 2), p = new Chess(run.fen).get(sq as Square)
      return { key: at + 'h' + run.hint, text: run.hint > 1 ? 'There it is. Play it.' : `Look at your ${p ? PIECE[p.type] : 'piece'} on ${sq}.` }
    }
    if (met) return run.rest ? { key: 'round', mood: run.asked && run.first === run.asked ? 'yes' : undefined, text: run.asked ? `${run.first} of ${run.asked} right at the first try. ${run.first === run.asked ? 'They would not enjoy playing you.' : 'Another round, and they answer differently.'}` : 'Nobody got any further than this.' }
      : run.busy && !run.mine ? { key: at + 'wait', text: m?.text ?? 'Let me see what they do.' }
      : { key: at, text: m ? `${m.text} ${story}` : story || 'These are moves people really made against you. Find the best reply.', mood: m ? 'yes' : undefined }
    if (run.rest) return run.phase === 'watch' ? { key: at + 'r', text: 'That is the whole line. Now you play it.' }
      : run.phase === 'help' ? { key: at + 'r', mood: 'yes', text: 'Good. Once more, and this time I mark nothing.' }
      : run.misses ? { key: at + 'r', text: gate ? 'Not quite. On to the next one.' : `${run.misses === 1 ? 'One mistake' : `${run.misses} mistakes`}. Play it once more and it stays.` }
      : { key: at + 'r', mood: 'yes', text: gate ? 'You do know this one.' : 'Without a mistake. I will ask you again tomorrow.' }
    if (note) return { key: 'n' + note.i + run.i + run.phase, head: `${no(note.i)} ${fmtSan(note.san, fig)}`, text: note.note, mood: run.phase !== 'watch' && note.i % 2 === (run.side === 'w' ? 0 : 1) ? 'yes' : undefined }
    if (run.phase !== 'watch' && run.good && run.moves.length > run.task!.from + 1) return { key: 'y' + run.good, text: YES[run.good % YES.length], mood: 'yes' }
    // a move without a note is still named, so the coach does not go on about something older
    if (run.phase === 'watch' && last && run.moves.length > 1) return { key: at + 'mv', text: `${(run.moves.length % 2 ? 'w' : 'b') === run.side ? 'You play' : `${them.name} plays`} ${fmtSan(last.san, fig)}.` }
    if (run.phase === 'watch') return { key: 'w' + run.i, text: run.task!.l.also != null ? `You played ${fmtSan(run.task!.l.moves[run.task!.l.also - 1].san, fig)}. What if they answer ${fmtSan(run.task!.l.moves[run.task!.l.also].san, fig)}?` : run.i ? `The next line starts where ${run.side === 'w' ? 'Black' : 'White'} does something else.` : `Watch first. ${them.hello}` }
    return run.phase === 'help' ? { key: 'p' + run.i, text: 'Your turn. I marked the piece that moves, you find the square.' }
      : { key: 'm' + run.i, text: gate ? `Line ${run.i + 1}, from ${run.task!.v.name}. No help this time.` : 'Now without me. Take your time.' }
  })
  /** a move pressed with the mouse does not keep the keyboard: Enter goes on with the lesson */
  function go(n: number) { const el = document.activeElement as HTMLElement | null; if (el && !el.matches(':focus-visible')) el.blur(); run.look(n) }
  let sheet: HTMLElement | undefined = $state()
  $effect(() => { run.moves.length; if (sheet) sheet.scrollTop = sheet.scrollHeight })
</script>

{#snippet ask()}{#if run.why || run.asks >= 0}<button class="quiet" aria-expanded={!!run.why} onclick={() => run.ask(run.why?.i)}>{run.why ? 'Hide the reason' : `Why ${fmtSan(run.moves[run.asks].san, fig)}?`} <kbd>W</kbd></button>{/if}{/snippet}

<section class="sec" aria-label="Lesson">
  <div class="sec-head">
    <div class="row"><h2 class="t">{title}</h2><span class="spacer"></span>{@render tools?.()}<button class="small quiet" onclick={() => run.stop()}><Icon name="close" size={13} /> Leave</button></div>
    {#if !met}
      <div class="steps" role="progressbar" aria-label="Lines" aria-valuemin="0" aria-valuemax={n} aria-valuenow={run.over ? n : run.i}>{#each run.tasks as _, i}<span><i style:scale="{run.over || i < run.i ? 1 : i === run.i ? run.part : 0} 1"></i></span>{/each}</div>
      {#if run.kind === 'learn' && !run.over}<div class="row under"><ol class="ph">{#each PHASES as p}<li aria-current={run.phase === p.v ? 'step' : undefined}>{p.l}</li>{/each}</ol><span class="spacer"></span><span class="muted">Line {run.i + 1} of {n}</span></div>
      {:else if gate && !run.over}<p class="muted">{run.allowed ? 'One line may have a mistake.' : 'No mistakes, and it opens.'}</p>{/if}
    {/if}
  </div>

  <div class="now" aria-live="polite">
    {#if run.err}<p class="err" role="alert">{run.err}</p>{/if}
    <Coach key={talk.key} mood={talk.mood ?? ''}>{#if talk.head}<p><b>{talk.head}</b></p>{/if}<p>{talk.text}</p></Coach>
    {#if done}<Coach key="them" who={them}><p>{them.beaten}</p></Coach>{/if}
  </div>

  <div class="acts do">
    {#if run.over}<button class="primary big" onclick={ongoon}>{button} <kbd>↵</kbd></button>{@render ask()}
    {:else if run.rest || (!met && run.phase === 'watch')}
      <button class="primary big" onclick={() => run.forward()}>{button} <kbd>↵</kbd></button>
      {#if !met && run.phase === 'watch' && !run.rest}<button class="quiet" onclick={() => run.look(run.view.length - 1)} disabled={!run.view.length}>Back <kbd>←</kbd></button>{/if}
      {#if !met && run.rest && run.phase === 'watch'}<button class="quiet" onclick={() => run.replay()}>Watch again</button>{/if}
      {#if !gate && run.rest && run.phase === 'memory' && run.misses && run.i + 1 < n}<button class="quiet" onclick={() => run.skip()}>Next line</button>{/if}
      {@render ask()}
    {:else if run.at != null}
      <button class="primary big" onclick={() => run.look(run.moves.length)}>Back to my move <kbd>End</kbd></button>
      {@render ask()}
    {:else}
      <button onclick={() => run.help()} disabled={!run.canMove || run.hint > 1}><Icon name="hint" size={16} /> {run.hint || (run.phase === 'help' && !met) ? 'Show the move' : 'Hint'} <kbd>H</kbd></button>
      {@render ask()}
      {#if run.busy && run.moves.length}<span class="muted small thinking">{COACH.name} is looking</span>{/if}
    {/if}
  </div>

  {#if met && !run.why && run.reply && run.reply.source !== 'course'}
    <div class="dist"><h3>What they play here <span class="muted">{from}</span></h3>
      {#each run.reply.all as a (a.san)}<div class="d" class:on={a.san === run.reply.san}><span>{fmtSan(a.san, fig)}</span><span class="bar"><i style:scale="{a.n / run.reply.all[0].n} 1"></i></span><span class="muted small">{Math.round((a.n / run.reply.total) * 100)}%{#if run.reply.source === 'games'}, {a.n} of {run.reply.total}{/if}</span></div>{/each}
    </div>
  {/if}

  {#if run.why}{@const w = run.why}
    <div class="why" aria-live="polite" transition:unfold>
      <h3>Why {no(w.i)} {fmtSan(w.san, fig)}</h3>
      {#if w.err}<p class="err">{w.err}</p>
      {:else if w.text}
        <p>{w.text.why_not}</p>
        {#if w.text.what_to_notice}<p>{w.text.what_to_notice}</p>{/if}
        {#if w.text.what_best_does}<p>{w.text.what_best_does}</p>{/if}
        <p class="muted small" class:thinking={w.status === 'queued'}>{w.status === 'queued' ? `${w.by} is writing a clearer explanation…` : w.status === 'ok' ? `Written by ${w.by} from the engine's facts.` : w.status === 'rejected' ? `Engine facts only: ${w.by}'s text said things the engine did not confirm.` : w.status === 'error' ? `Engine facts only, ${w.by} could not be reached.` : 'From the course and the engine.'}</p>
        {#if w.ask}<div><button class="small" onclick={() => run.ask(w.i, true)}><Icon name="hint" size={14} /> Ask {w.ask}</button></div>{/if}
      {:else}<p class="muted thinking">Stockfish is looking at it…</p>{/if}
    </div>
  {/if}

  <div class="moves" bind:this={sheet}>
    {#each pairs as i (i)}<div class="pair"><span class="muted small">{i / 2 + 1}</span>{#each [i, i + 1] as k}{#if run.moves[k]}<MoveCell san={run.moves[k].san} kind={signs[k]} me={(k % 2 ? 'b' : 'w') === run.side} on={run.moves[k] === last} onclick={() => go(k + 1)} />{:else}<span></span>{/if}{/each}</div>{/each}
  </div>
</section>

<style>
  .t { font-size: var(--fs-2xl); }
  /* one part for each line, filled as it is played */
  .steps { display: flex; gap: 4px; padding-top: var(--s-3); } .steps span { flex: 1; height: 6px; border-radius: 3px; background: var(--tint-3); overflow: hidden; }
  .steps i { display: block; height: 100%; border-radius: 3px; background: var(--c-best); transform-origin: left; transition: scale var(--t-move) var(--out); }
  .under { align-items: baseline; padding-top: var(--s-2); }
  .ph { list-style: none; padding: 0; display: flex; flex-wrap: wrap; gap: var(--s-1) var(--s-5); color: var(--muted); }
  .ph li { transition: color var(--t-out) var(--soft); } .ph li[aria-current] { color: var(--text); font-weight: 600; }
  /* the longest notes take four lines: the buttons under them stay where they are */
  .now { padding: var(--s-4) var(--in) var(--s-3); min-height: 9.5rem; display: flex; flex-direction: column; gap: var(--s-3); }
  .dist { display: flex; flex-direction: column; gap: 6px; max-width: 38rem; padding: 0 var(--in) var(--s-4); } .dist h3 span { font-weight: 400; margin-left: 0.5em; }
  .d { display: grid; grid-template-columns: 3.5rem minmax(0, 1fr) 7rem; align-items: center; gap: var(--s-3); color: var(--muted); } .d.on { color: var(--text); font-weight: 600; }
  .d .bar > i { background: var(--rim-strong); } .d.on .bar > i { background: var(--text); }
  .do { padding: var(--s-1) var(--in) var(--s-5); }
  .moves { flex: 1; min-height: 0; overflow: auto; padding: var(--s-2) var(--in) var(--in); }
  .pair { display: grid; grid-template-columns: 2.2rem minmax(0, 7rem) minmax(0, 7rem); align-items: center; gap: 2px; }
  .why { flex: 0 1 auto; min-height: 0; overflow: auto; max-width: 42rem; padding: 0 var(--in) var(--s-4); } .why div { margin-top: var(--s-3); } .why p { margin-top: var(--s-2); line-height: 1.55; text-wrap: pretty; }
  @media (max-width: 820px), (max-aspect-ratio: 1/1) { .moves { display: none; } }
</style>
