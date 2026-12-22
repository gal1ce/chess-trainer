import { createAvatar } from '@dicebear/core'
import * as lorelei from '@dicebear/lorelei'

/** A drawn face for a bot (Lorelei by Lisa Wischofsky, CC0), always the same one for the same seed. */
const GROUNDS = ['d9d2c0', 'cbd6bf', 'e6cfa8', 'dcc3b4', 'd3cbd6', 'cfcfca']
export const face = (seed: string) => createAvatar(lorelei, { seed, backgroundColor: GROUNDS, backgroundType: ['solid'], scale: 104 }).toDataUri()
