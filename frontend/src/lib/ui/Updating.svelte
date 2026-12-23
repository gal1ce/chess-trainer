<script lang="ts">
  import { Dialog } from 'bits-ui'
  import { untrack } from 'svelte'
  import { piece } from '../art.svelte'
  import { motionOk } from '../motion.svelte'
  import { play } from '../sound'
  import { back, FRESH, install, restart, update } from '../update.svelte'

  /** Over everything while the app replaces itself: one rank of the player's own board from edge to edge, and a pawn that walks it
   *  as the work goes on. On the last square it becomes a queen, and the new version opens. When a step fails, it falls. */
  const LAST = 7
  let sq = $state(0), queen = $state(false), gone = $state(false)
  const u = $derived(update.v), job = $derived(u?.job)
  const failed = $derived(job?.phase === 'failed' || !!update.err)
  const steps = $derived(job?.steps ?? [])
  const at = $derived(steps.findIndex(s => s.state === 'working'))
  /** the square it may reach while each step is at work; the last one is only for the new version */
  const ends = $derived(steps.length > 3 ? [3, 4, 5, 6] : [3, 5, 6])
  const share = $derived(job?.total ? (job.done ?? 0) / job.total : null)
  const must = $derived(update.ready ? LAST : at > 0 ? ends[at - 1] : at === 0 && share !== null ? Math.floor(share * ends[0]) : 0)
  const may = $derived(update.ready ? LAST : at < 0 ? must : at === 0 && share !== null ? must : ends[at])
  const mb = (n = 0) => Math.round(n / 1e6)
  const SAY: Record<string, string> = { 'Building the pages': 'Putting the new version together', 'Unpacking': 'Unpacking', 'Trying the new code': 'Trying it out', 'Trying it': 'Trying it out', 'Starting the new version': 'Changing over' }
  const title = $derived(queen ? 'Ready' : failed ? 'The update did not work' : u?.current && u.latest ? `Updating to ${u.latest.version}` : 'Updating')
  const say = $derived(queen ? '' : failed ? update.err || job?.error : update.lost ? 'The new version has not answered yet. If nothing happens, start Lossless again.'
    : update.ready ? 'Changing over' : at === 0 && share !== null ? `Downloading, ${mb(job?.done)} of ${mb(job?.total)} MB` : SAY[steps[at]?.name] ?? 'Changing over')

  let man = $state<HTMLElement>()
  let fresh = $state(!!sessionStorage.getItem(FRESH))         // the page after an update opens out of the dark
  sessionStorage.removeItem(FRESH)
  const wait = (ms: number) => new Promise(r => setTimeout(r, ms))
  const HOP = 460

  function hop() {
    sq++
    if (motionOk()) man?.animate([{ transform: 'none' }, { transform: 'translateY(-26%) rotate(3deg)', offset: 0.45 }, { transform: 'translateY(0) scale(1.05, 0.93)', offset: 0.84 }, { transform: 'none' }], { duration: HOP, easing: 'cubic-bezier(0.35, 0, 0.35, 1)' })
  }
  async function walk(on: () => boolean) {
    sq = 0; queen = gone = false
    await wait(500)
    for (let still = 0; on();) {
      if (failed) { await wait(100); continue }
      if (sq === LAST) {
        await wait(120); queen = true; play('promote')
        await wait(1500); gone = true
        await wait(360); sessionStorage.setItem(FRESH, '1'); location.reload()
        return
      }
      // what is done is caught up with; within a step it goes on by itself, unhurried
      if (sq < must || (sq < may && still >= 850)) { hop(); still = 0; await wait(HOP + 40) }
      else { still += 50; await wait(50) }
    }
  }
  $effect(() => { if (!update.page || failed) return; let on = true; untrack(() => walk(() => on)); return () => { on = false } })
</script>

{#if fresh}<div class="dark" onanimationend={() => (fresh = false)}></div>{/if}

<Dialog.Root open={update.page}>
  <Dialog.Portal>
    <Dialog.Content class="updating" escapeKeydownBehavior="ignore" interactOutsideBehavior="ignore">
      <div class="all" class:gone class:failed class:queen style:--at={sq}>
        <div class="rank" aria-hidden="true">
          <div class="b off"></div><div class="b lit"></div><div class="glow"></div>
          <div class="walk"><div class="turn"><div class="man" bind:this={man}><img class="p" src={piece('wP')} alt="" /><img class="q" src={piece('wQ')} alt="" /></div></div></div>
        </div>
        <div class="tx">
          <Dialog.Title class="up-h">{title}</Dialog.Title>
          <Dialog.Description class="up-s" role={failed ? 'alert' : 'status'}>{say}</Dialog.Description>
          {#if failed}
            <div class="row"><button class="primary" onclick={u?.current ? install : restart} disabled={update.busy}>Try again</button><button onclick={back}>Back to the app</button></div>
            {#if job?.log?.length}<details><summary>What went wrong</summary><pre>{job.log.join('\n')}</pre></details>{/if}
          {/if}
        </div>
      </div>
    </Dialog.Content>
  </Dialog.Portal>
</Dialog.Root>

<style>
  :global(.updating) { position: fixed; inset: 0; z-index: 100; overflow: hidden auto; background: var(--ground); outline: 0; animation: up-in var(--t-out) var(--soft); }
  @keyframes -global-up-in { from { opacity: 0; } }
  .dark { position: fixed; inset: 0; z-index: 100; background: var(--ground); pointer-events: none; animation: up-out 700ms 200ms var(--soft) both; } @keyframes up-out { to { opacity: 0; } }
  .all { --q: 12.5vw; min-height: 100%; display: grid; grid-template-rows: 1fr auto 1fr; transition: opacity 340ms var(--soft); } .all.gone { opacity: 0; }
  /* the first rank of the board in use, one square an eighth of the window */
  .rank { grid-row: 2; position: relative; height: var(--q); }
  .b { position: absolute; inset: 0; overflow: hidden; } .b::before { content: ''; position: absolute; left: 0; bottom: 0; width: 100%; height: calc(8 * var(--q)); background: var(--board); }
  .off { opacity: 0.13; }
  .lit { clip-path: inset(0 calc((7 - var(--at)) * var(--q)) 0 0); transition: clip-path 460ms cubic-bezier(0.35, 0, 0.35, 1), opacity var(--t-out) var(--soft); }
  .failed .lit { opacity: 0.35; }
  .glow { position: absolute; inset: 0; opacity: 0; background: linear-gradient(90deg, transparent 0 30%, rgb(255 255 255 / 0.55) 50%, transparent 70%) 0 0 / 300% 100%; }
  .queen .glow { animation: up-glow 1100ms var(--out); } @keyframes up-glow { 0% { opacity: 1; background-position: 0 0; } 100% { opacity: 0; background-position: 100% 0; } }
  .walk { position: absolute; left: 0; bottom: 0; width: var(--q); height: var(--q); translate: calc(var(--at) * var(--q)) 0; transition: translate 460ms cubic-bezier(0.35, 0, 0.35, 1); }
  .turn { width: 100%; height: 100%; transform-origin: 62% 90%; transition: rotate 620ms cubic-bezier(0.5, 0, 0.7, 1.25), translate 620ms var(--soft); } .failed .turn { rotate: 84deg; translate: 0 -7%; }
  .man { position: relative; width: 100%; height: 100%; transform-origin: 50% 92%; }
  .man img { position: absolute; inset: 0; width: 100%; height: 100%; transform-origin: 50% 92%; transition: scale 520ms cubic-bezier(0.3, 1.5, 0.5, 1), opacity 200ms var(--soft); }
  .q { opacity: 0; scale: 0.5; } .queen .q { opacity: 1; scale: 1; } .queen .p { opacity: 0; scale: 0.8; }
  .tx { grid-row: 3; display: flex; flex-direction: column; align-items: center; gap: var(--s-3); padding: var(--s-7) var(--s-5) var(--s-5); text-align: center; }
  :global(.up-h) { margin: 0; font-size: clamp(2rem, 3.4vw, 3.5rem); font-weight: 680; line-height: 1.1; letter-spacing: -0.03em; }
  :global(.up-s) { margin: 0; min-height: 1.5em; font-size: max(var(--fs-lg), 1.15vw); color: var(--muted); font-variant-numeric: tabular-nums; }
  .row { gap: var(--s-2); padding-top: var(--s-2); }
  details { width: min(100%, 44rem); color: var(--muted); } summary { cursor: pointer; width: fit-content; margin: 0 auto; }
  pre { max-height: 24dvh; overflow: auto; margin-top: var(--s-3); padding: var(--s-4); border-radius: var(--r-lg); background: var(--tint); font: 0.8125rem/1.6 ui-monospace, monospace; text-align: left; white-space: pre-wrap; overflow-wrap: anywhere; }
</style>
