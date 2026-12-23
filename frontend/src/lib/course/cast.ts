import type { Player } from '../stage.svelte'

/** The people of a course: the coach who talks beside the board, and whoever sits across it in each part. */
type Person = { name: string; face: string; title: string; elo: number; country: string }
type Host = Person & { hello: string; beaten: string }
export const COACH: Person = { name: 'Mira', face: 'Mira', title: 'WGM', elo: 2380, country: 'RS' }
const HOSTS: Host[] = [
  { name: 'Olive', face: 'Vera2', title: 'WCM', elo: 1250, country: 'GB', hello: 'Olive plays it safe and copies what she has seen. A good first opponent.', beaten: 'Wait, you knew that already?' },
  { name: 'Bruno', face: 'Ines', title: 'CM', elo: 1600, country: 'BR', hello: 'Bruno plays what most people play against you, and he plays it fast.', beaten: 'That usually works against others.' },
  { name: 'Ines', face: 'Ivan', title: 'WIM', elo: 2050, country: 'ES', hello: 'Ines has read the theory. She knows where this opening hurts.', beaten: 'Good. Next time I bring something new.' },
  { name: 'Femi', face: 'Femi', title: 'IM', elo: 2150, country: 'NG', hello: 'Femi waits for you to push one pawn too many. Know what each capture costs.', beaten: 'You saw that one coming.' },
  { name: 'Otto', face: 'Vera3', title: 'FM', elo: 2300, country: 'DE', hello: 'Otto likes a mess on the board. Stay calm and take what he gives.', beaten: 'Ha! Nobody gets out of that one.' },
  { name: 'Lena', face: 'Lena', title: 'WGM', elo: 2350, country: 'SE', hello: 'Lena never plays the same thing twice. You will see something new here.', beaten: 'I will have to look that up.' },
]
export type { Person }
export const host = (stage: number) => HOSTS[(stage - 1) % HOSTS.length]
export const seat = (h: Person, color: 'w' | 'b'): Player => ({ color, name: h.name, title: h.title, rating: h.elo, country: h.country, bot: `course-${h.name.toLowerCase()}`, face: h.face })
