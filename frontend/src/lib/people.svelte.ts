import { api } from './api'
import { crowd, own } from './art.svelte'
import { saveSetting, settings } from './stores.svelte'
import type { Player } from './stage.svelte'
import { currentClass, history, mainAccount, myElo, type Game } from './history.svelte'

/** Everyone who can sit at the board: the player, the bots, and the people met on chess.com. */
export type Bot = { id: string; name: string; title: string; elo: number; about: string
  /** what its drawn face is made from; the ones that came with the app have theirs below */
  face?: string
  /** its flag, a two-letter code */
  country?: string }
/** the bots that are real players: whose photo it is, what their rating is, and how fast they play (1 is as fast as the others).
 *  Licences: public/players/LICENSES.md */
export const REAL: Record<string, { by: string; url: string; elo: number; peak: string; pace: number }> = {
  fischer: { by: 'Bert Verhoeff for Anefo, CC0', url: 'https://commons.wikimedia.org/wiki/File:Bobby_Fischer_1972_(cropped).jpg', elo: 2785, peak: 'July 1972', pace: 0.9 },
  hikaru: { by: 'ChessKelly, CC BY 4.0, cropped', url: 'https://commons.wikimedia.org/wiki/File:Hikaru_Nakamura_at_the_2026_Naroditsky_Memorial_Rapid_and_Blitz_(v2).jpg', elo: 2816, peak: 'October 2015', pace: 0.5 },
  carlsen: { by: 'Frans Peeters, CC BY-SA 2.0, cropped', url: 'https://commons.wikimedia.org/wiki/File:Magnus_Carlsen_Tata_2023_-_71_(cropped_v4).jpg', elo: 2882, peak: 'May 2014', pace: 0.9 },
  tal: { by: 'Harry Pot for Anefo, CC BY-SA 3.0 NL, cropped', url: 'https://commons.wikimedia.org/wiki/File:Mikhail_Tal_1962.jpg', elo: 2705, peak: 'January 1980', pace: 0.8 },
  kasparov: { by: 'Rob Bogaerts for Anefo, CC0, cropped', url: 'https://commons.wikimedia.org/wiki/File:Kasparov_aan_zet_tegen_Jan_Timman_in_de_KRO-schaakweek,_Bestanddeelnr_933-5156.jpg', elo: 2851, peak: 'July 1999', pace: 0.9 },
  polgar: { by: 'Przemysław Jahr / Wikimedia Commons, CC BY-SA 3.0, cropped', url: 'https://commons.wikimedia.org/wiki/File:Judit_Polg%C3%A1r_2013.jpg', elo: 2735, peak: 'July 2005', pace: 0.8 },
}
export const bots = (): Bot[] => settings.v.bots ?? []

type Profile = { title: string | null; photo: string | null; country?: string; later?: boolean }
class People { v = $state.raw<Record<string, Profile>>({}) }
const people = new People()
const asked = new Set<string>()
/** the public chess.com profile of a name; the server keeps it, so each is fetched once a week at most */
export async function lookUp(name: string) {
  const k = name.toLowerCase()
  if (!k || asked.has(k)) return
  asked.add(k)
  try {
    const p = await api.get<Profile>(`/api/people/${encodeURIComponent(k)}`)
    people.v = { ...people.v, [k]: p }
    if (p.later) setTimeout(() => asked.delete(k), 60_000)
  } catch { setTimeout(() => asked.delete(k), 60_000) }
}
const profile = (p: Player) => (p.site ? people.v[p.site.toLowerCase()] : undefined)
/** the player's own file first, then the picture on chess.com, then one out of the player's folder. That one waits until it is known
 *  whether there is a picture on chess.com: nobody changes their face while one looks */
export function photoOf(p: Player): string | null {
  return theirs(p) ?? (crowd.v.v && !p.me && !mineToo(p) && !p.bot && !p.anon && (!p.site || p.site[0] === '@' || profile(p)) ? `/api/crowd/${keyOf(p)}?v=${crowd.v.v}` : null)
}
/** another account of the player's: not an opponent either */
const mineToo = (p: Player) => !!p.site && ((settings.v.accounts ?? []) as string[]).some(a => a.toLowerCase() === p.site!.toLowerCase())
function theirs(p: Player): string | null {
  const who = keyOf(p), mine = !p.anon && own.v.faces?.[who]
  return mine ? `/api/own/face-${who}?v=${mine}` : p.bot ? (p.bot in REAL ? `/players/${p.bot}.webp` : null) : profile(p)?.photo ?? null
}
/** the one on chess.com */
export const siteCountry = (p: Player) => profile(p)?.country
/** the player's own choice of a flag stands before the one from chess.com */
export function countryOf(p: Player): string | undefined {
  if (p.anon) return
  if (p.bot) return bots().find(b => b.id === p.bot)?.country || p.country
  const own = p.me && settings.v.country
  return own === 'none' ? undefined : own || siteCountry(p)
}
/** what the player's own choices about someone are kept under. People from a pasted game have names of any kind */
export function keyOf(p: Player): string {
  if (p.me) return 'me'
  if (p.bot) return p.bot
  if (p.site) return (p.site[0] === '@' ? 'l-' + p.site.slice(1) : 'u-' + p.site).toLowerCase()
  let h = 2166136261
  for (const c of p.name.trim().toLowerCase()) h = Math.imul(h ^ c.codePointAt(0)!, 16777619)
  return 'n-' + (h >>> 0).toString(16)
}
/** titles the player gave to themselves and to opponents; they stand before the one from chess.com */
export const titles = (): Record<string, string> => settings.v.titles ?? {}
export function setTitle(key: string, title: string) {
  const { [key]: _, ...rest } = titles()
  return saveSetting('titles', title ? { ...rest, [key]: title } : rest)
}
export const titleOf = (p: Player, theirs = false) => {
  if (p.anon) return ''
  if (p.bot) return (p.title ?? bots().find(b => b.id === p.bot)?.title) || ''
  return (!theirs && titles()[keyOf(p)]) || profile(p)?.title || ''
}

/** the window about one person or bot; done is told the id of a bot that was saved */
type Card = { player?: Player; bot?: Bot; fresh?: boolean; done?: (id: string) => void }
export const card = $state<{ v: Card | null }>({ v: null })
export const canEdit = (p: Player) => !p.anon && (!p.bot || bots().some(b => b.id === p.bot))
/** the profile of somebody met on Lichess or chess.com (play/Person.svelte) */
export const person = $state<{ v: Player | null }>({ v: null })
export const hasProfile = (p: Player) => !p.me && !p.bot && !p.anon && !!p.site
export const editPlayer = (p: Player) => { const b = p.bot && bots().find(x => x.id === p.bot); if (hasProfile(p)) person.v = p; else card.v = b ? { bot: b } : { player: p } }

/** the player's rating now: after the last rated game, in the speed they play these days.
 *  An account without rated games has the number chess.com wrote beside its name in the last one */
const myRating = $derived.by(() => {
  const main = settings.v.main_account || mainAccount(history.games), gs = history.games.filter(g => g.account === main), c = currentClass(gs)
  return gs.find(g => g.time_class === c && g.rated && myElo(g)) ?? gs.find(g => g.rated && myElo(g)) ?? gs.find(g => myElo(g))
})
export const mePlayer = (color: 'w' | 'b', name = settings.v.player_name || settings.v.main_account || 'You'): Player => ({ color, name, me: true, rating: myRating && myElo(myRating), site: settings.v.main_account })
export const botPlayer = (b: Bot, color: 'w' | 'b'): Player => ({ color, name: b.name, title: b.title, rating: b.elo, bot: b.id, face: b.face || FACES[b.id] })
const FACES: Record<string, string> = { pip: 'vik33', nora: 'vik3', viktor: 'vik31' }
type Sides = Pick<Game, 'source' | 'my_color' | 'white' | 'black' | 'white_elo' | 'black_elo'> & { bot?: string | null }
/** one side of a stored game. Names in a pasted game are not chess.com names, so nobody is looked up for them */
export function playerOf(g: Sides, color: 'w' | 'b'): Player {
  const name = color === 'w' ? g.white : g.black, me = g.my_color === color
  return { color, name, rating: color === 'w' ? g.white_elo : g.black_elo, me, bot: me ? undefined : g.bot ?? undefined, face: me || !g.bot ? undefined : bots().find(b => b.id === g.bot)?.face || FACES[g.bot],
    site: g.source === 'chesscom' ? name : g.source === 'lichess' && !me ? '@' + name : me ? settings.v.main_account : undefined }
}

/** A photo from the player's disk: the middle square of it, small enough to load at once. */
export async function putFace(who: string, file: File) {
  let pic: ImageBitmap
  try { pic = await createImageBitmap(file) } catch { throw new Error('This file is not a picture the browser can open.') }
  const s = Math.min(pic.width, pic.height), to = Math.min(512, s), c = document.createElement('canvas')
  c.width = c.height = to
  const x = c.getContext('2d')!
  x.imageSmoothingQuality = 'high'
  x.drawImage(pic, (pic.width - s) / 2, (pic.height - s) / 2, s, s, 0, 0, to, to)
  pic.close()
  const blob = await new Promise<Blob | null>(r => c.toBlob(r, 'image/webp', 0.92))
  if (!blob) throw new Error('This picture could not be read.')
  const f = new FormData()
  f.append('files', blob, 'face')
  own.v = await api.post(`/api/own/face/${who}`, f)
}
export async function dropFace(who: string) { own.v = await api.del(`/api/own/face/${who}`) }
