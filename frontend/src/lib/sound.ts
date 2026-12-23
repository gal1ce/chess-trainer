import { prefs } from './theme.svelte'

/** Six packs of the same events, each a material (mixed by tools/sounds.py). A single event can come from another pack or
 *  be silent. Moves and captures have several takes and a hair of random pitch, so a run of moves does not sound like a machine. */
export type Sfx = 'move' | 'capture' | 'castle' | 'check' | 'promote' | 'correct' | 'wrong' | 'hint' | 'done' | 'tick' | 'brilliant' | 'great' | 'low' | 'talk'
export const PACKS: { id: string; name: string; about: string }[] = [
  { id: 'wood', name: 'Wood', about: 'Pieces on a wooden board, marimba' },
  { id: 'felt', name: 'Felt', about: 'Soft and low, thumb piano' },
  { id: 'stone', name: 'Stone', about: 'A hard, dry clack, vibraphone' },
  { id: 'glass', name: 'Glass', about: 'Thin and bright, small bells' },
  { id: 'keys', name: 'Keys', about: 'Keyboard switches, plucked string' },
  { id: 'arcade', name: 'Arcade', about: 'An old game machine' },
]
export const EVENTS: { id: Sfx; name: string }[] = [
  { id: 'move', name: 'Move' }, { id: 'capture', name: 'Capture' }, { id: 'castle', name: 'Castling' }, { id: 'check', name: 'Check' },
  { id: 'promote', name: 'Promotion' }, { id: 'brilliant', name: 'Brilliant move' }, { id: 'great', name: 'Great move' }, { id: 'correct', name: 'Right answer' }, { id: 'wrong', name: 'Wrong answer' },
  { id: 'low', name: 'Little time left' }, { id: 'hint', name: 'Hint' }, { id: 'talk', name: 'A bot speaks' }, { id: 'tick', name: 'Right square in a drill' }, { id: 'done', name: 'Session finished' },
]
export const NONE = 'none'
const COUNT: Partial<Record<Sfx, number>> = { move: 4, capture: 3 }
const LOOSE = new Set<Sfx>(['move', 'capture', 'castle', 'tick'])
const takes = (k: Sfx) => (COUNT[k] ? Array.from({ length: COUNT[k]! }, (_, i) => k + i) : [k as string])
/** the pack an event is played from, or 'none' */
export const packOf = (k: Sfx) => {
  const id = prefs.v.sounds[k] || prefs.v.pack
  return id === NONE || PACKS.some(p => p.id === id) ? id : PACKS[0].id
}

let ctx: AudioContext | null = null
let master: GainNode | null = null
const ready = new Map<string, AudioBuffer>()
const asked = new Map<string, Promise<AudioBuffer | null>>()
const last = new Map<Sfx, string>()

function load(c: AudioContext, key: string) {
  if (!asked.has(key)) {
    asked.set(key, fetch(`/sounds/${key}.ogg`).then(r => { if (!r.ok) throw r; return r.arrayBuffer() }).then(b => c.decodeAudioData(b))
      .then(b => { ready.set(key, b); return b }).catch(() => { asked.delete(key); return null }))
  }
  return asked.get(key)!
}
function start(): AudioContext | null {
  if (!prefs.v.sound) return null
  try {
    if (!ctx) {
      ctx = new AudioContext({ latencyHint: 'interactive' })
      master = ctx.createGain()
      master.connect(ctx.destination)
      warm()
    }
    if (ctx.state === 'suspended') ctx.resume()
    return ctx
  } catch { return null }
}
/** fetch what the settings call for, so the first move is not late */
export function warm() {
  if (!ctx) return
  for (const { id } of EVENTS) { const p = packOf(id); if (p !== NONE) for (const t of takes(id)) load(ctx, `${p}/${t}`) }
}
// browsers let sound start with the first click or key: the samples are ready before the first move
if (typeof window !== 'undefined') for (const e of ['pointerdown', 'keydown']) window.addEventListener(e, () => start(), { once: true, capture: true })

/** after: ms to wait, so the knock comes when a gliding piece lands. from: try a pack without choosing it.
 *  Gives back a way to let the sound die away early, for the long ones */
export async function play(kind: Sfx, after = 0, from?: string): Promise<(() => void) | undefined> {
  const pack = from ?? packOf(kind)
  const c = pack === NONE ? null : start()
  if (!c) return
  const names = takes(kind), choice = names.length > 1 ? names.filter(n => n !== last.get(kind)) : names
  const name = choice[Math.floor(Math.random() * choice.length)], key = `${pack}/${name}`, t = c.currentTime
  last.set(kind, name)
  const b = ready.get(key) ?? await load(c, key)
  // a sound that was still loading is better left out than played long after its move
  if (!b || c.currentTime - t > 0.8) return
  // loudness is heard on a curve: half the slider sounds like half
  master!.gain.value = Math.max(0, Math.min(1, prefs.v.volume)) ** 1.6
  const s = c.createBufferSource()
  s.buffer = b
  if (LOOSE.has(kind)) s.playbackRate.value = 0.97 + Math.random() * 0.06
  const g = c.createGain()
  s.connect(g).connect(master!)
  s.start(Math.max(c.currentTime, t + after / 1000))
  return () => { g.gain.setTargetAtTime(0, c.currentTime, 0.05); s.stop(c.currentTime + 0.4) }
}
