import { Chess } from 'chess.js'
import { api } from '../api'
import { history } from '../history.svelte'
import { rate } from '../rating'

/** What the profile page needs besides the games: chess.com's public profile, the days with practice, the countries of the
 *  opponents, and the player's brilliant and great moves. */
export type Site = { url?: string; joined?: number; league?: string; best?: Record<string, number>; puzzles?: number }
export type About = { practice: Record<string, number>; puzzles: number[]; solved: number; squares: number }
export type Find = { g: string; ply: number; san: string; from: string; to: string; was: string; fen: string; kind: 'brilliant' | 'great' }
type Candidate = { g: string; ply: number; fen: string; san: string; cls: string; loss: number; options: { san: string; wp: number }[]; before: string | null }

class Profile {
  about = $state.raw<About | null>(null)
  site = $state.raw<Site>({})
  lands = $state.raw<Record<string, string>>({})
  landsLeft = $state(0)
  /** all opponents met on chess.com */
  landsOf = $state(0)
  finds = $state.raw<Find[]>([])
  /** every analysed game has been gone through */
  searched = $state(false)
  err = $state('')
}
export const profile = new Profile()

// the search takes a few seconds the first time, so what it found is kept; a change of the rules in rating.ts needs a new key
const LS = 'ct-finds-2'
let kept: { at: number; finds: Find[] } = { at: 0, finds: [] }
try { kept = JSON.parse(localStorage.getItem(LS) ?? 'null') ?? kept } catch { /* start over */ }
let searching = false

async function search() {
  if (searching) return
  searching = true
  try {
    const r = await api.get<{ at: number; moves: Candidate[] }>(`/api/profile/finds?after=${kept.at}`)
    // a game that was analysed again brings its moves again
    const again = new Set(r.moves.map(m => m.g)), found = kept.finds.filter(f => !again.has(f.g))
    let t = performance.now(), told = t
    for (const m of r.moves) {
      const kind = rate(m)
      if (kind === 'brilliant' || kind === 'great') {
        const c = new Chess(m.fen), v = c.move(m.san)
        found.push({ g: m.g, ply: m.ply, san: m.san, from: v.from, to: v.to, was: m.fen, fen: c.fen(), kind })
      }
      if (performance.now() - t > 12) {
        // the newest games come first, so what is found can be shown while the rest is gone through
        if (t - told > 400) { profile.finds = [...found]; told = t }
        await new Promise(f => setTimeout(f)); t = performance.now()
      }
    }
    kept = { at: r.at, finds: found }
    profile.finds = found
    try { localStorage.setItem(LS, JSON.stringify(kept)) } catch { /* no room: searched again next time */ }
    profile.searched = true
  } finally { searching = false }
}

/** `find`: also look up the opponents nobody has asked about yet, one after another, in the background */
async function lands(find = false) {
  const r = await api.get<{ lands: Record<string, string>; left: number; of?: number }>(`/api/profile/countries${find ? '?find=1' : ''}`)
  profile.lands = r.lands; profile.landsLeft = r.left; profile.landsOf = r.of ?? 0
}

/** the public profile of one of the player's accounts; none for all of them together */
let asked = ''
export function loadSite(account: string) {
  if (asked !== account) profile.site = {}
  asked = account
  if (account) api.get<Site>(`/api/profile/site?name=${encodeURIComponent(account)}`).then(v => { if (asked === account) profile.site = v }).catch(() => {})
}
/** called when the page opens, and again when games have arrived. Countries come in one by one, so they are asked for again. */
export function loadProfile() {
  profile.finds = kept.finds
  api.get<About>('/api/profile').then(v => { profile.about = v; profile.err = '' })
    .catch((e: any) => (profile.err = e.status === 404 || e.status === 405 || e instanceof SyntaxError ? 'The server is older than this page. Start the app again (run.sh).' : e.message))
  search().catch(() => {}); lands().catch(() => {})
}
export function followLands() {
  lands(true).catch(() => {})
  const t = setInterval(() => { if (profile.landsLeft) lands(true).catch(() => {}) }, 3000)
  return () => clearInterval(t)
}
export const gameOf = (id: string) => history.games.find(g => g.id === id)
