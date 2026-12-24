<script lang="ts">
  import { online as o } from './online.svelte'

  /** What the two players write to each other during a game on Lichess, and for a moment after it. It can be switched off for good. */
  const g = $derived(o.g!)
  let text = $state(''), box: HTMLElement | undefined = $state(), wait = $state(false)
  const EARLY = ['Hello!', 'Good luck!', 'Have fun!'], LATE = ['Good game!', 'Well played', 'Thank you!']
  const quick = $derived((g.end ? LATE : g.moves.length < 8 ? EARLY : []).filter(q => !g.chat.some(c => c.me && c.text === q)))
  async function send(t: string) {
    t = t.trim()
    if (!t || wait) return
    wait = true
    if (await o.do('chat', { text: t }) && t === text.trim()) text = ''
    wait = false
  }
  const n = (x: number) => (x > 0 ? `+${x}` : x < 0 ? `−${-x}` : '±0')
  $effect(() => { g.chat.length; g.stake; o.chatOn; requestAnimationFrame(() => { if (box) box.scrollTop = box.scrollHeight }) })
</script>

{#if !o.chatOn}
  <div class="off"><p class="muted">Chat is off. You see nothing of what opponents write.</p><button onclick={() => o.setChat(true)}>Turn it on</button></div>
{:else}
  <div class="lines" bind:this={box} aria-live="polite">
    {#if g.stake}<p class="sys stake">Win <b class="up">{n(g.stake.win)}</b>, draw <b>{n(g.stake.draw)}</b>, loss <b class="down">{n(g.stake.loss)}</b></p>{/if}
    {#each g.chat as c, i (i)}
      {#if c.sys}<p class="sys">{c.text}</p>{:else}<p class="msg" class:me={c.me}>{c.text}</p>{/if}
    {:else}<p class="muted none">Only you and {g[o.them].name} see this chat.</p>{/each}
  </div>
  <div class="write">
    {#if quick.length}<div class="quick">{#each quick as q (q)}<button class="small" onclick={() => send(q)} disabled={wait}>{q}</button>{/each}</div>{/if}
    <form onsubmit={(e) => { e.preventDefault(); send(text) }}><input type="text" maxlength="140" autocomplete="off" aria-label="Message" placeholder="Write a message" bind:value={text} onkeydown={(e) => { if (e.key === 'Escape') { e.preventDefault(); e.currentTarget.blur() } }} /><button disabled={wait || !text.trim()}>Send</button></form>
    <button class="text small hide" onclick={() => o.setChat(false)}>Turn chat off</button>
  </div>
{/if}

<style>
  .lines { flex: 1; min-height: 0; overflow: auto; display: flex; flex-direction: column; gap: 4px; padding: var(--in) var(--in) var(--s-3); } .lines > :first-child { margin-top: auto; }
  p { margin: 0; } .none { text-align: center; margin-bottom: auto; }
  .msg { align-self: flex-start; max-width: 82%; padding: 0.4rem 0.7rem; border-radius: var(--r-lg); background: var(--tint-2); line-height: 1.4; overflow-wrap: anywhere; } .msg.me { align-self: flex-end; background: var(--tint-3); }
  .msg:not(.me) + .msg.me, .msg.me + .msg:not(.me) { margin-top: var(--s-2); }
  .stake b { font-weight: 650; color: var(--text); } .stake .up { color: var(--c-win); } .stake .down { color: var(--c-loss); }
  .sys { align-self: center; padding: 0.2rem 0; color: var(--muted); font-size: var(--fs-sm); }
  .write { flex: none; display: flex; flex-direction: column; gap: var(--s-2); padding: 0 var(--in) var(--s-3); } form { display: flex; gap: 4px; } input { flex: 1; min-width: 0; } .quick { display: flex; flex-wrap: wrap; gap: 4px; }
  .hide { align-self: flex-start; } .off { flex: 1; display: flex; flex-direction: column; align-items: center; justify-content: center; gap: var(--s-3); padding: var(--in); text-align: center; }
  @media (max-width: 820px), (max-aspect-ratio: 1/1) { .lines { min-height: 12rem; max-height: 20rem; } }
</style>
