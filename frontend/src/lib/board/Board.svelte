<script lang="ts">
  import { Chess, type Square } from 'chess.js'
  import { onDestroy, onMount, tick, untrack } from 'svelte'
  import { fade } from 'svelte/transition'
  import { Chessground } from '@lichess-org/chessground'
  import type { Api } from '@lichess-org/chessground/api'
  import type { Config } from '@lichess-org/chessground/config'
  import type { DrawShape } from '@lichess-org/chessground/draw'
  import type { Key, Piece, Role } from '@lichess-org/chessground/types'
  import { settings } from '../stores.svelte'
  import { piece } from '../art.svelte'
  import { labelLevel } from '../labels.svelte'
  import { play } from '../sound'
  import { prefs } from '../theme.svelte'
  import { dur, motionOk } from '../motion.svelte'
  import Icon from '../Icon.svelte'
  import Sign from './Sign.svelte'
  import type { Rating } from '../rating'
  import Arrows, { type Drawn } from './Arrows.svelte'

  /** The board is chessground (the open-source board behind Lichess) for dragging, animation,
   *  premoves and right-click drawing; this wrapper keeps the app's own props, colours and overlays. */
  export type Arrow = { from: string; to: string; kind?: ArrowKind }
  export type ArrowKind = 'played' | 'best' | 'threat' | 'line' | 'hint' | 'alt'
  export type Mark = { sq: string; kind: MarkKind }
  export type MarkKind = 'hanging' | 'attacked' | 'target' | 'good' | 'bad' | 'focus' | 'select' | 'hint'
  export type Badge = { sq: string; kind: 'good' | 'bad' | 'hint' }

  export type BoardProps = {
    fen: string
    orientation?: 'w' | 'b'
    arrows?: Arrow[]
    marks?: Mark[]
    lastMove?: [string, string] | null
    movable?: 'w' | 'b' | 'both' | 'none'
    /** return false to reject (the piece goes back) */
    onmove?: (m: { from: string; to: string; promotion?: string; san: string }) => boolean | void
    onsquare?: (sq: string) => void
    labels?: 'auto' | 'full' | 'edge' | 'faint' | 'off'
    check?: boolean
    flash?: { sq: string; kind: 'good' | 'bad' } | null
    badges?: Badge[]
    /** how good the last move was: its two squares take the colour and a sign sits on the corner of the second */
    rating?: Rating | null
    /** play move sounds when the position changes by one move */
    sound?: boolean
    /** the side that may queue a move (premove) while it cannot move yet */
    premove?: 'w' | 'b' | null
  }
  let {
    fen, orientation = 'w', arrows = [], marks = [], lastMove = null, movable = 'none',
    onmove, onsquare, labels = 'auto', check = true, flash = null, badges = [], rating = null, sound = true, premove = null,
  }: BoardProps = $props()

  const FILES = 'abcdefgh'
  const COLOR = { w: 'white', b: 'black' } as const
  const level = $derived(labels === 'auto' ? labelLevel(orientation) : labels)
  const pieceVars = $derived(['P', 'N', 'B', 'R', 'Q', 'K'].flatMap(p => ['w', 'b'].map(c =>
    `--p-${c}${p}: url(${piece(c + p)})`)).join(';'))

  function xy(sq: string): [number, number] {
    const f = FILES.indexOf(sq[0]), r = +sq[1] - 1
    return orientation === 'w' ? [f, 7 - r] : [7 - f, r]
  }

  // ------------------------------------------------------------ position, legal moves
  const chess = $derived.by(() => { try { return new Chess(fen) } catch { return null } })
  const turn = $derived(fen.split(' ')[1] as 'w' | 'b')
  const canMove = $derived(movable === 'both' || movable === turn)
  const preSide = $derived(!canMove && premove && prefs.v.premoves ? premove : null)
  const dests = $derived.by(() => {
    const m = new Map<Key, Key[]>()
    if (!chess || !canMove) return m
    for (const mv of chess.moves({ verbose: true })) {
      const k = mv.from as Key
      if (!m.has(k)) m.set(k, [])
      if (!m.get(k)!.includes(mv.to as Key)) m.get(k)!.push(mv.to as Key)
    }
    return m
  })

  // ------------------------------------------------------------ moves in advance
  /** Moves made while the other side thinks. Each piece stands at once where it will be, and the next one may start from there.
   *  Chessground knows only one, and leaves the piece where it was; it just tells which squares were chosen. */
  type Pre = { from: string; to: string }
  let queue = $state.raw<Pre[]>([])
  /** the pieces after the moves in advance; those that have lost their piece are left out, with all after them */
  function ahead(f: string, q: Pre[]) {
    const m = parse(f), kept: Pre[] = [], side = q.length && preColor
    for (const x of q) {
      const man = m.get(x.from)
      if (!man || man[0] !== side) break
      m.delete(x.from)
      m.set(x.to, man[1] === 'P' && /[18]$/.test(x.to) ? side + 'Q' : man)
      if (man[1] === 'K' && x.from[0] === 'e' && 'cg'.includes(x.to[0])) {
        const rook = (x.to[0] === 'g' ? 'h' : 'a') + x.to[1]
        if (m.get(rook) === side + 'R') { m.delete(rook); m.set((x.to[0] === 'g' ? 'f' : 'd') + x.to[1], side + 'R') }
      }
      kept.push(x)
    }
    return { m, kept }
  }
  let preColor: 'w' | 'b' = 'w'
  const write = (m: Map<string, string>) => [8, 7, 6, 5, 4, 3, 2, 1].map(n => [...FILES].map(f => { const x = m.get(f + n); return !x ? '1' : x[0] === 'w' ? x[1] : x[1].toLowerCase() }).join('')).join('/').replace(/1+/g, x => String(x.length))
  const ROLE: Record<string, Role> = { P: 'pawn', N: 'knight', B: 'bishop', R: 'rook', Q: 'queen', K: 'king' }
  /** shows the position with the moves in advance on it, without a glide */
  function paint(glide = false) {
    if (!cg) return
    const { m } = ahead(fen, queue), diff = new Map<Key, Piece | undefined>()
    for (const k of cg.state.pieces.keys()) if (!m.has(k)) diff.set(k, undefined)
    for (const [k, x] of m) { const is = cg.state.pieces.get(k as Key), role = ROLE[x[1]], color = COLOR[x[0] as 'w' | 'b']; if (is?.role !== role || is.color !== color) diff.set(k as Key, { role, color }) }
    if (!glide) cg.set({ animation: { enabled: false } })
    cg.setPieces(diff)
    cg.set({ animation: animCfg() })
  }
  function plan(from: Key, to: Key) {
    cg!.state.premovable.current = undefined
    if (!preSide) { cg!.redrawAll(); return }
    preColor = preSide
    const king = cg!.state.pieces.get(from)?.role === 'king', far = to.charCodeAt(0) - from.charCodeAt(0)
    if (king && Math.abs(far) > 1) {                       // castling, also by putting the king on the rook
      if (from[0] !== 'e') { cg!.redrawAll(); return }
      to = ((far > 0 ? 'g' : 'c') + from[1]) as Key
    }
    queue = [...queue, { from, to }]
    paint()
  }
  function forget() { if (queue.length) { queue = []; paint(true) } }
  const legalPre = (x: Pre) => { const l = chess?.moves({ square: x.from as Square, verbose: true }).filter(m => m.to === x.to) ?? []; return l.find(m => m.promotion === 'q') ?? l[0] }
  function playQueued() {
    if (!queue.length || !canMove) return
    const m = legalPre(queue[0])
    if (!m) { forget(); return }
    queue = queue.slice(1)
    byHand = played = true
    commit(m.from, m.to, m.san, m.promotion)
  }
  let played = false                            // the move being taken in now was made in advance: its piece stands there already

  // ------------------------------------------------------------ shapes: engine arrows + what the player draws
  // the player's right-click circles are shown as filled squares; chessground keeps them in its shape list
  let drawn: DrawShape[] = $state([])
  const BRUSH_RGB: Record<string, string> = {
    green: '232, 163, 42', red: '217, 74, 74', blue: '63, 168, 107', yellow: '224, 195, 65',
  }
  function hintRgb() {
    return getComputedStyle(document.documentElement).getPropertyValue('--hint-rgb').trim() || '224, 138, 203'
  }
  // the app's own arrows; the player's are amber, red with Shift, green with Alt, yellow with both
  const KIND_RGB: Record<ArrowKind, () => [string, number]> = {
    played: () => ['232, 132, 30', 0.88], best: () => ['38, 168, 98', 0.88], threat: () => ['217, 58, 68', 0.86],
    line: () => ['62, 62, 68', 0.76], hint: () => [hintRgb(), 0.9], alt: () => ['38, 168, 98', 0.45],
  }
  const SQUARES: Partial<Record<ArrowKind, MarkKind>> = { best: 'good', hint: 'hint', threat: 'bad' }
  /** what the player is drawing right now; chessground keeps track of it, Arrows.svelte draws everything */
  let drawing: { from: string; to: string; brush: string } | null = $state.raw(null)
  function draw(e: PointerEvent) {
    if (e.button !== 2 || !prefs.v.showDrawn) return
    const look = () => {
      const c = cg?.state.drawable.current
      if (!c) { drawing = null; return }
      if ((drawing?.to ?? c.orig) !== (c.dest ?? c.orig)) drawing = c.dest ? { from: c.orig, to: c.dest, brush: c.brush ?? 'green' } : null
      requestAnimationFrame(look)
    }
    requestAnimationFrame(look)
  }
  const shown = $derived.by((): Drawn[] => {
    settings.v
    const app = (prefs.v.showArrows ? arrows : []).map(a => { const [rgb, alpha] = KIND_RGB[a.kind ?? 'best'](); return { from: a.from, to: a.to, rgb, alpha, late: true } })
    const cur = drawing && { from: drawing.from, to: drawing.to, rgb: BRUSH_RGB[drawing.brush] }
    const same = (a: Drawn) => !!cur && a.from === cur.from && a.to === cur.to && a.rgb === cur.rgb
    const mine = drawn.filter(s => s.dest && s.dest !== s.orig).map((s): Drawn => ({ from: s.orig, to: s.dest!, rgb: BRUSH_RGB[s.brush ?? 'green'] }))
    // drawing the same arrow again takes it away: it goes pale to say so
    return [...app, ...mine.map(a => (same(a) ? { ...a, alpha: 0.35 } : a)), ...(cur && !mine.some(same) ? [cur] : [])]
  })

  /** An answer blinks where it was given. It belongs to that place on the screen, not to the square's name: in the squares
   *  drill the board may turn for the next question while the blink still fades. It is an element of its own, new for every
   *  answer, because chessground reuses square elements and a reused one does not play its animation again. */
  const answer = $derived(flash)
  const blink = $derived.by(() => (answer ? { kind: answer.kind, at: untrack(() => xy(answer.sq)) } : null))

  // a sign on the move just made (its rating, or whether an answer was right) colours the move's squares too
  const signs = $derived<{ sq: string; kind: string }[]>(rating && rating !== 'forced' && lastMove && !badges.length ? [{ sq: lastMove[1], kind: rating }] : badges)
  const tone = $derived(signs.find(s => s.sq === lastMove?.[1] && s.kind !== 'hint')?.kind)

  // square classes: app marks, the player's marked squares
  const custom = $derived.by(() => {
    const m = new Map<Key, string>()
    const add = (sq: string, cls: string) => m.set(sq as Key, ((m.get(sq as Key) ?? '') + ' ' + cls).trim())
    for (const sq of new Set(queue.flatMap(x => [x.from, x.to]))) add(sq, 'current-premove')
    for (const s of drawn) if (!s.dest || s.dest === s.orig) add(s.orig, `user-${s.brush ?? 'green'}`)
    for (const mk of marks) add(mk.sq, `mark-${mk.kind}`)
    if (tone && prefs.v.showLast && lastMove) for (const sq of lastMove) add(sq, `rated q-${tone}`)
    // arrows switched off: an answer that was asked for still shows, as its two squares
    if (!prefs.v.showArrows) for (const a of arrows) { const k = SQUARES[a.kind ?? 'best']; if (k) { add(a.from, `mark-${k}`); add(a.to, `mark-${k}`) } }
    return m
  })

  // ------------------------------------------------------------ chessground
  let el: HTMLDivElement | undefined = $state()
  let cg: Api | null = null
  let byHand = false
  let promo: { from: string; to: string } | null = $state(null)

  function config(): Config {
    return {
      orientation: COLOR[orientation], turnColor: COLOR[turn],
      lastMove: lastMove ? (lastMove as Key[]) : undefined,
      check: check && prefs.v.showCheck && !!chess?.inCheck(),
      coordinates: level !== 'off', coordinatesOnSquares: level === 'full',
      movable: {
        free: false, showDests: prefs.v.showDests, dests,
        color: canMove ? (movable === 'both' ? 'both' : COLOR[movable as 'w' | 'b']) : preSide ? COLOR[preSide] : undefined,
      },
      premovable: { enabled: !!preSide, showDests: prefs.v.showDests, castle: true },
      highlight: { lastMove: prefs.v.showLast, check: true, custom },
      draggable: { enabled: prefs.v.moveBy !== 'click' }, selectable: { enabled: prefs.v.moveBy !== 'drag' },
      drawable: { enabled: prefs.v.showDrawn },
    }
  }

  let ctrl = false                              // held while a pawn arrives: the choice opens although queens are automatic
  function afterMove(from: Key, to: Key) {
    if (!chess) return
    byHand = !!cg?.state.stats.dragged; queue = []
    const legal = chess.moves({ square: from as Square, verbose: true }).filter(m => m.to === to)
    if (!legal.length) { resync(); return }
    if (legal[0].promotion) {
      promo = { from, to }
      if (prefs.v.autoQueen && !ctrl) choosePromo('q')
      return
    }
    commit(from, to, legal[0].san)
  }
  async function commit(from: string, to: string, san: string, promotion?: string) {
    const before = fen
    const ok = onmove?.({ from, to, promotion, san })
    if (ok === false) { resync(); return }
    await tick()
    // the parent did not take the move: put the board back
    if (fen === before) resync()
  }
  function choosePromo(p: string | null) {
    const pr = promo!
    promo = null
    if (!p || !chess) { resync(); return }
    const m = chess.moves({ square: pr.from as Square, verbose: true }).find(x => x.to === pr.to && x.promotion === p)
    if (m) commit(pr.from, pr.to, m.san, p)
    else resync()
  }
  /** the piece goes back. Chessground has already passed the turn on and dropped the legal moves: they come back too,
   *  so the next try works at once */
  function resync() { queue = []; played = false; cg?.set({ ...config(), fen }) }

  // move glide: 240 ms, 150 ms on "fast", 420 ms on "slow", none on "off"
  function animCfg() {
    const a = prefs.v.animation
    return a === 'off' ? { enabled: false, duration: 0 } : { enabled: true, duration: a === 'fast' ? 150 : a === 'slow' ? 420 : 240 }
  }
  const fadeMs = () => (prefs.v.animation === 'off' ? 0 : prefs.v.animation === 'fast' ? 140 : prefs.v.animation === 'slow' ? 320 : 220)
  let mountedAt = 0
  let wrapEl: HTMLDivElement | undefined = $state()
  let shownOrient: 'w' | 'b' = 'w'

  /** a position that is not one move away (a jump in the move list, the next puzzle, a flip) would make
   *  every piece fly across the board at once; instead the old pieces fade out over the new ones */
  function crossfade(apply: () => void) {
    const ms = fadeMs()
    const board = el?.querySelector('cg-board')
    if (!ms || !board || !wrapEl) { apply(); return }
    const layer = document.createElement('div')
    layer.className = 'xfade'
    for (const p of board.querySelectorAll('piece:not(.ghost):not(.fading)')) {
      const c = p.cloneNode(false) as HTMLElement
      c.className = p.className.replace(/\b(anim|dragging)\b/g, '')
      layer.appendChild(c)
    }
    wrapEl.appendChild(layer)
    cg!.set({ animation: { enabled: false } })
    apply()
    cg!.set({ animation: animCfg() })
    wrapEl.classList.remove('fresh'); void wrapEl.offsetWidth; wrapEl.classList.add('fresh')
    // the old pieces leave quickly and the new ones arrive just after, so the two sets barely overlap
    layer.animate([{ opacity: 1 }, { opacity: 0 }], { duration: ms * 0.55, easing: 'cubic-bezier(0.4, 0, 1, 1)' }).onfinish = () => layer.remove()
    setTimeout(() => wrapEl?.classList.remove('fresh'), ms * 1.3 + 30)
  }
  /** after a move, arrows and the last-move squares fade in as the piece lands */
  function landing() {
    if (!wrapEl || !fadeMs()) return
    wrapEl.classList.remove('landing'); void wrapEl.offsetWidth; wrapEl.classList.add('landing')
    clearTimeout(landTimer); landTimer = setTimeout(() => wrapEl?.classList.remove('landing'), 600)
  }
  let landTimer: ReturnType<typeof setTimeout> | undefined

  onMount(() => {
    mountedAt = performance.now()
    shownOrient = orientation
    cg = Chessground(el!, {
      ...config(), fen,
      animation: animCfg(),
      draggable: { ...config().draggable, showGhost: false, distance: 0 },
      disableContextMenu: true,
      addDimensionsCssVarsTo: el,
      movable: { ...config().movable, events: { after: (o, d) => afterMove(o, d) } },
      premovable: { ...config().premovable, events: { set: plan } },
      drawable: {
        ...config().drawable, visible: false, defaultSnapToValidMove: true, eraseOnMovablePieceClick: true,
        onChange: shapes => { drawn = shapes.slice() },
      },
    })
  })
  onDestroy(() => cg?.destroy())

  // ------------------------------------------------------------ keep chessground in step with the props
  // the position that came about by playing the last move here, and when its piece lands. Known before the signs are drawn:
  // a move being made is announced, a position that was only opened is not
  let made = $state.raw({ fen: '', at: 0 }), cameFrom = ''
  $effect.pre(() => {
    const f = fen, lm = lastMove
    untrack(() => {
      if (f === cameFrom) return
      const was = parse(cameFrom), now = parse(f)
      if (cameFrom && lm && was.has(lm[0]) && !now.has(lm[0]) && now.get(lm[1])?.[0] === was.get(lm[0])![0] && isOneMove(was, now))
        made = { fen: f, at: performance.now() + (byHand || !motionOk() ? 0 : animCfg().duration * 0.85) }
      else made = { fen: '', at: 0 }
      cameFrom = f
    })
  })
  let shownFen = '', shownLevel = ''
  let couldMove = false
  let pieceMap = new Map<string, string>()
  function parse(f: string) {
    const out = new Map<string, string>()
    f.split(' ')[0].split('/').forEach((row, i) => {
      let file = 0
      for (const ch of row) {
        if (/\d/.test(ch)) { file += +ch; continue }
        out.set(FILES[file] + (8 - i), (ch === ch.toUpperCase() ? 'w' : 'b') + ch.toUpperCase())
        file++
      }
    })
    return out
  }
  /** one move: a piece left one square and arrived on another (castling and en passant included) */
  function isOneMove(prev: Map<string, string>, next: Map<string, string>) {
    let gone = 0, came = 0, changed = 0
    for (const [sq, p] of prev) { const n = next.get(sq); if (!n) gone++; else if (n !== p) changed++ }
    for (const sq of next.keys()) if (!prev.has(sq)) came++
    return gone + came + changed > 0 && gone <= 2 && came <= 2 && changed <= 1
  }
  function moveSound(prev: Map<string, string>, next: Map<string, string>) {
    if (!prev.size || !sound) return
    let gone = 0, came = 0, changed = 0
    for (const [sq, p] of prev) { const n = next.get(sq); if (!n) gone++; else if (n !== p) changed++ }
    for (const sq of next.keys()) if (!prev.has(sq)) came++
    let kind: Parameters<typeof play>[0] | null = null
    if (gone === 2 && came === 2 && !changed) kind = 'castle'
    else if (gone === 1 && came === 1 && !changed) kind = 'move'
    else if (gone === 1 && came === 0 && changed === 1) kind = 'capture'
    else if (gone === 2 && came === 0 && changed === 1) kind = 'capture'   // en passant
    else if (gone === 1 && (came === 1 || changed === 1)) kind = 'promote'
    if (!kind) return
    // a piece put down by hand is heard at once, a gliding one when it arrives
    const d = byHand || !motionOk() ? 0 : animCfg().duration * 0.5
    byHand = false
    play(chess?.inCheck() && kind !== 'promote' ? 'check' : kind, d)
  }

  $effect(() => {
    const c = config()
    if (!cg) return
    untrack(() => {
      const newPos = fen !== shownFen
      if (newPos) {
        const next = parse(fen)
        const oneMove = isOneMove(pieceMap, next)
        // what was planned stays as long as the game goes on move by move and its first move can be played
        if (queue.length && (!oneMove || !(canMove ? legalPre(queue[0]) : preSide))) queue = []
        const then = ahead(fen, queue)
        if (then.kept.length < queue.length) queue = then.kept
        const there = played
        played = false
        moveSound(pieceMap, next)
        const first = !pieceMap.size || performance.now() - mountedAt < 350
        pieceMap = next
        shownFen = fen
        promo = null
        // a new position clears the player's drawings (chessground drops them when given a fen)
        drawn = []
        const flipped = orientation !== shownOrient
        shownOrient = orientation
        // c was built with the old drawings: build it again without them
        const apply = () => {
          // a move made in advance changes nothing one can see, and what the other side has just moved glides on
          if (there) { cg!.set(config()); paint(true) } else cg!.set({ ...config(), fen: queue.length ? write(then.m) : fen })
        }
        if (first) { cg!.set({ animation: { enabled: false } }); apply(); cg!.set({ animation: animCfg() }) }
        else if (oneMove && !flipped) { apply(); landing() }
        else crossfade(apply)
      } else if (orientation !== shownOrient) { shownOrient = orientation; crossfade(() => cg!.set(c)) }
      else cg!.set(c)
      // chessground writes the coordinates only when it builds the board: without this the old ones stay when they are
      // turned off or moved, and lie on top of each other
      if (level !== shownLevel) { if (shownLevel) cg!.redrawAll(); shownLevel = level }
      // a queued premove is played the moment the player may move
      if (canMove) { if (newPos || !couldMove) setTimeout(playQueued, 0) }
      else if (!preSide) forget()
      couldMove = canMove
    })
  })
  // the hint colour follows the theme
  $effect(() => { prefs.v.animation; cg?.set({ animation: animCfg() }) })

  // ------------------------------------------------------------ carrying a piece
  /** chessground pins the carried piece to the pointer, with no delay. This adds what makes it feel solid: the square
   *  under it is framed, the piece leans into its movement (up to 8 degrees, without swinging), and when it is let go
   *  it is on its square within a few frames. Values measured from a recording of chess.com. */
  let under: string | null = $state(null)
  function carry(e: PointerEvent) {
    if (!cg || !el || e.button !== 0) return
    let node: HTMLElement | null = null, x = e.clientX, y = e.clientY, seen = x, v = 0, tilt = 0, t = performance.now(), done = false
    const lean = motionOk(), size = el.getBoundingClientRect().width / 8
    const move = (ev: PointerEvent) => { x = ev.clientX; y = ev.clientY }
    const up = () => { done = true; under = null }
    const frame = (now: number) => {
      const cur = cg?.state.draggable.current
      if (!done && cur?.started && !node) node = ((typeof cur.element === 'function' ? cur.element() : cur.element) as HTMLElement) ?? null
      if (!done && node) {
        under = cg!.getKeyAtDomPos([x, y]) ?? null
        const dt = Math.min(0.034, (now - t) / 1000)
        if (lean && dt > 0) {
          v += ((x - seen) / size / dt - v) * (1 - Math.exp(-dt / 0.04)); seen = x
          tilt += (Math.max(-8, Math.min(8, v * 0.9)) - tilt) * (1 - Math.exp(-dt / 0.05))
          node.style.setProperty('--tilt', `${tilt.toFixed(2)}deg`)
        }
      }
      t = now
      if (!done) { requestAnimationFrame(frame); return }
      removeEventListener('pointermove', move); removeEventListener('pointerup', up); removeEventListener('pointercancel', up)
      if (!node) return
      node.style.removeProperty('--tilt')
      // chessground has put it on its square by now; a piece that goes back from further away gets a little longer
      const q = node.getBoundingClientRect(), dx = x - q.left - q.width / 2, dy = y - q.top - q.height / 2
      if (lean && node.isConnected && q.width) node.animate([{ translate: `${dx}px ${dy}px` }, { translate: '0 0' }],
        { duration: Math.hypot(dx, dy) > size ? 140 : 50, easing: 'ease-out', pseudoElement: '::before' })
    }
    addEventListener('pointermove', move); addEventListener('pointerup', up); addEventListener('pointercancel', up)
    requestAnimationFrame(frame)
  }

  // ------------------------------------------------------------ pointing at a piece
  /** Every square answers to the mouse with the frame a carried piece has, empty or not and whoever's piece is on it.
   *  The open hand is only for a piece that can be picked up. A finger has no "over", so touch leaves this out. */
  let spot: [number, number] | null = $state.raw(null)      // column and row on the screen, so turning the board leaves the frame under the mouse
  const over = $derived(!spot ? null : orientation === 'w' ? FILES[spot[0]] + (8 - spot[1]) : FILES[7 - spot[0]] + (spot[1] + 1))
  function point(e: PointerEvent) {
    if (e.pointerType === 'touch' || !el) { spot = null; return }
    const b = el.getBoundingClientRect(), c = Math.floor((e.clientX - b.left) / b.width * 8), r = Math.floor((e.clientY - b.top) / b.height * 8)
    if (c < 0 || c > 7 || r < 0 || r > 7) spot = null
    else if (spot?.[0] !== c || spot[1] !== r) spot = [c, r]
  }
  const grab = $derived.by(() => {
    if (!over || promo || !chess) return false
    const side = canMove ? turn : preSide
    return !!side && (queue.length ? ahead(fen, queue).m.get(over)?.[0] : chess.get(over as Square)?.color) === side
  })
  const framed = $derived(prefs.v.showHover ? under ?? (promo ? null : over) : null)

  function down(e: PointerEvent) {
    // the board may have moved without changing its size; chessground would still measure from the old place
    cg?.state.dom.bounds.clear()
    if (cg && queue.length) {
      const at = cg.getKeyAtDomPos([e.clientX, e.clientY])
      if (e.button === 2) {                                  // takes them all back, and draws nothing
        forget()
        cg.state.drawable.enabled = false
        addEventListener('pointerup', () => setTimeout(() => { if (cg) cg.state.drawable.enabled = prefs.v.showDrawn }), { once: true })
        return
      }
      if (e.button === 0 && !cg.state.selected && at && cg.state.pieces.get(at)?.color !== COLOR[preColor]) forget()
    }
    draw(e)
    carry(e)
    if (!onsquare || !cg || e.button !== 0) return
    const k = cg.getKeyAtDomPos([e.clientX, e.clientY])
    if (k) onsquare(k)
  }
</script>

<svelte:window onkeydown={(e) => (ctrl = e.ctrlKey)} onkeyup={(e) => (ctrl = e.ctrlKey)} onblur={() => (ctrl = false)} />

<div class="board-wrap" style={pieceVars}>
  <div bind:this={wrapEl} class="board" class:faint={level === 'faint'} class:full={level === 'full'} class:grab class:carry={!!under} class:click={!!onsquare}
       role="presentation" onpointerdowncapture={down} onpointermove={point} onpointerleave={() => (spot = null)}>
    <div class="cg" bind:this={el}></div>
    {#each blink ? [blink] : [] as b (b)}
      <div class="flash {b.kind}" style="left:{b.at[0] * 12.5}%;top:{b.at[1] * 12.5}%"></div>
    {/each}
    {#each framed ? [framed] : [] as sq (sq)}
      {@const [c, r] = xy(sq)}
      <div class="under" style="left:{c * 12.5}%;top:{r * 12.5}%" transition:fade={{ duration: dur(70) }}></div>
    {/each}

    <Arrows arrows={shown} {orientation} />

    {#each signs as b (fen + b.sq + b.kind)}
      {@const [c, r] = xy(b.sq)}
      <Sign kind={b.kind} col={c} row={r} {sound} wait={made.fen === fen ? Math.max(0, made.at - performance.now()) : null} />
    {/each}

    {#if promo}
      {@const [c] = xy(promo.to)}
      <div class="promo" style="left:{c * 12.5}%">
        {#each ['q', 'r', 'b', 'n'] as p}
          <button onclick={() => choosePromo(p)}>
            <img src={piece(turn + p.toUpperCase())} alt={{ q: 'Queen', r: 'Rook', b: 'Bishop', n: 'Knight' }[p]} />
          </button>
        {/each}
        <button class="cancel" onclick={() => choosePromo(null)} aria-label="Cancel"><Icon name="close" size={16} /></button>
      </div>
    {/if}
  </div>
</div>

<style>
  .board-wrap { width: 100%; aspect-ratio: 1; container-type: inline-size; }
  .board {
    position: relative; width: 100%; height: 100%; user-select: none; touch-action: none;
    border-radius: 5px;
  }
  .cg { position: absolute; inset: 0; }

  /* ---------- chessground ---------- */
  .board :global(cg-container) { position: absolute; inset: 0; display: block; }
  .board :global(cg-board) {
    position: absolute; inset: 0; user-select: none; line-height: 0;
    border-radius: 5px; background: var(--board);
  }
  .board.click :global(cg-board), .board :global(square.move-dest), .board :global(square.premove-dest) { cursor: pointer; }
  .board.grab :global(cg-board), .board.grab :global(cg-board square) { cursor: grab; }
  .board.carry :global(cg-board), .board.carry :global(cg-board square) { cursor: grabbing; }
  .board :global(cg-board square) { transition: background-color var(--t-in) var(--ease-ui); position: absolute; top: 0; left: 0; width: 12.5%; height: 12.5%; pointer-events: none; }
  .board :global(cg-board square.move-dest), .board :global(cg-board square.premove-dest) { pointer-events: auto; }
  .board :global(piece) {
    position: absolute; top: 0; left: 0; width: 12.5%; height: 12.5%;
    z-index: 2; will-change: transform; pointer-events: none;
  }
  /* a piece at rest has no shadow. In the hand it is a tenth larger and drops its own outline, small and sharp, to the
     lower right; the shadow is on the piece and the lean on its picture, so the light does not turn with it */
  .board :global(piece::before) { content: ''; position: absolute; inset: 0; background: var(--art) center / 100% 100% no-repeat; transition: transform 50ms ease-out, rotate 50ms ease-out; }
  .board :global(piece.dragging) { cursor: grabbing; z-index: 11 !important; filter: drop-shadow(0.75cqw 0.7cqw 0.16cqw rgba(0, 0, 0, 0.42)); }
  .board :global(piece.dragging::before) { transform: scale(1.1); rotate: var(--tilt, 0deg); transition: none; }
  .board :global(piece.anim) { filter: drop-shadow(0.4cqw 0.38cqw 0.14cqw rgba(0, 0, 0, 0.34)); }
  :global([data-anim='off']) .board :global(piece::before) { transition: none; }
  .board :global(piece.anim) { z-index: 8; }
  .board :global(piece.fading) { z-index: 1; opacity: 0.5; }
  .board :global(piece.white.pawn) { --art: var(--p-wP); }
  .board :global(piece.white.knight) { --art: var(--p-wN); }
  .board :global(piece.white.bishop) { --art: var(--p-wB); }
  .board :global(piece.white.rook) { --art: var(--p-wR); }
  .board :global(piece.white.queen) { --art: var(--p-wQ); }
  .board :global(piece.white.king) { --art: var(--p-wK); }
  .board :global(piece.black.pawn) { --art: var(--p-bP); }
  .board :global(piece.black.knight) { --art: var(--p-bN); }
  .board :global(piece.black.bishop) { --art: var(--p-bB); }
  .board :global(piece.black.rook) { --art: var(--p-bR); }
  .board :global(piece.black.queen) { --art: var(--p-bQ); }
  .board :global(piece.black.king) { --art: var(--p-bK); }

  /* highlights */
  .board :global(square.last-move) { background: var(--sq-last); }
  .board :global(square.rated) { background: rgba(var(--q), 0.56); }
  .board :global(square.selected) { background: var(--sq-select); }
  .board :global(square.check) { background: radial-gradient(circle, rgba(232, 60, 70, 0.9) 0%, rgba(232, 60, 70, 0.45) 40%, transparent 70%); }
  .board :global(square.current-premove) { background: rgba(24, 22, 20, 0.34); box-shadow: inset 0 0 0 0.45cqw rgba(24, 22, 20, 0.3); }
  /* legal move dots: a third of the square wide; under the pointer the dot grows (by its size, which can
     animate, unlike the gradient) into a disc two thirds wide. Capture squares show a ring that fills. */
  .board :global(square.move-dest), .board :global(square.premove-dest) {
    background-image: radial-gradient(circle, rgba(0, 0, 0, 0.16) 0 23.2%, transparent 24.2%);
    background-repeat: no-repeat; background-position: center; background-size: 100% 100%;
    transition: background-size var(--t-out) var(--ease-ui), background-color var(--t-out) var(--ease-ui), box-shadow var(--t-out) var(--ease-ui);
  }
  .board :global(square.move-dest:hover), .board :global(square.premove-dest:hover) {
    background-size: 188% 188%; transition-duration: var(--t-in);
  }
  .board :global(square.move-dest.oc), .board :global(square.premove-dest.oc) {
    background-image: radial-gradient(circle closest-side, transparent 0 81.7%, rgba(0, 0, 0, 0.1) 82.7% 99.4%, transparent 100%);
    background-color: rgba(0, 0, 0, 0);
  }
  .board :global(square.move-dest.oc:hover), .board :global(square.premove-dest.oc:hover) {
    background-size: 100% 100%; background-color: rgba(0, 0, 0, 0.1);
  }
  /* the square under a carried piece, and the square under the mouse */
  .under { position: absolute; width: 12.5%; height: 12.5%; z-index: 1; pointer-events: none; box-shadow: inset 0 0 0 max(2px, 0.42cqw) #fff, 0 0 0.6cqw rgba(0, 0, 0, 0.3); }
  .board :global(square.premove-dest:not(.oc)) { background-image: radial-gradient(circle, rgba(24, 22, 20, 0.3) 0 23.2%, transparent 24.2%); }

  /* the app's square marks */
  .board :global(square.mark-hanging) { box-shadow: inset 0 0 0 0.5cqw rgba(236, 76, 86, 0.8); background: rgba(236, 76, 86, 0.18); }
  .board :global(square.mark-attacked) { box-shadow: inset 0 0 0 0.4cqw rgba(240, 160, 50, 0.8); }
  .board :global(square.mark-target) { background: radial-gradient(circle, rgba(240, 160, 50, 0.6) 0 22%, transparent 24%); }
  .board :global(square.mark-good) { background: rgba(60, 190, 120, 0.45); }
  .board :global(square.mark-bad) { background: rgba(232, 60, 70, 0.42); }
  .board :global(square.mark-focus) { box-shadow: inset 0 0 0 0.5cqw rgba(255, 255, 255, 0.75); }
  .board :global(square.mark-select) { background: rgba(var(--sq-rgb), 0.62); }
  .board :global(square.mark-hint) { box-shadow: inset 0 0 0 0.5cqw rgba(var(--hint-rgb), 0.85); background: rgba(var(--hint-rgb), 0.2); animation: hint-in calc(0.5s * var(--m)) var(--ease); }
  @keyframes -global-hint-in { from { box-shadow: inset 0 0 0 3cqw rgba(var(--hint-rgb), 0); } }
  .flash { position: absolute; width: 12.5%; height: 12.5%; z-index: 1; pointer-events: none; opacity: 0; animation: flash calc(0.7s * var(--m)) ease-out; }
  .flash.good { background: rgb(60, 190, 120); } .flash.bad { background: rgb(232, 60, 70); }
  @keyframes flash { from { opacity: 0.75; } }

  /* squares the player marked with a right-click (the circles chessground draws are hidden) */
  .board :global(square.user-green) { background: rgba(232, 163, 42, 0.62); }
  .board :global(square.user-red) { background: rgba(217, 74, 74, 0.66); }
  .board :global(square.user-blue) { background: rgba(63, 168, 107, 0.62); }
  .board :global(square.user-yellow) { background: rgba(224, 195, 65, 0.66); }


  /* coordinates, inside the board */
  .board :global(coords) { position: absolute; display: flex; pointer-events: none; font: 650 1.9cqw/1 var(--font); z-index: 1; }
  .board :global(coords.ranks) { left: 0; top: 0; height: 100%; width: 12.5%; flex-flow: column-reverse; }
  .board :global(coords.ranks.black) { flex-flow: column; }
  .board :global(coords.ranks coord) { flex: 1; padding: 0.6cqw 0 0 0.65cqw; }
  .board :global(coords.files) { left: 0; bottom: 0; width: 100%; height: 12.5%; flex-flow: row; align-items: flex-end; }
  .board :global(coords.files.black) { flex-flow: row-reverse; }
  .board :global(coords.files coord) { flex: 1; text-align: right; padding: 0 0.55cqw 0.35cqw 0; }
  .board :global(coord.coord-light) { color: var(--sq-dark); }
  .board :global(coord.coord-dark) { color: var(--sq-light); }
  .board.faint :global(coord) { opacity: 0.35; }
  .board.full :global(coords.squares) { left: 0; bottom: 0; top: 0; width: 12.5%; flex-flow: column-reverse; font-size: max(8px, 1.25cqw); }
  .board.full :global(coords.squares.black) { flex-flow: column; }
  .board.full :global(coords.squares coord) { flex: 1; display: flex; align-items: flex-start; padding: 0.4cqw 0 0 0.45cqw; opacity: 0.9; }
  .board.full :global(coords.squares.rank2) { transform: translateX(100%); }
  .board.full :global(coords.squares.rank3) { transform: translateX(200%); }
  .board.full :global(coords.squares.rank4) { transform: translateX(300%); }
  .board.full :global(coords.squares.rank5) { transform: translateX(400%); }
  .board.full :global(coords.squares.rank6) { transform: translateX(500%); }
  .board.full :global(coords.squares.rank7) { transform: translateX(600%); }
  .board.full :global(coords.squares.rank8) { transform: translateX(700%); }

  /* ---------- transitions ---------- */
  /* the outgoing pieces of a crossfade sit on top of the new ones, in the same place */
  .board :global(.xfade) { position: absolute; inset: 0; z-index: 4; pointer-events: none; }
  .board :global(.xfade piece) { position: absolute; top: 0; left: 0; width: 12.5%; height: 12.5%; }
  .board:global(.fresh) :global(cg-board piece) { animation: piece-in calc(var(--t) * 0.95) cubic-bezier(0, 0, 0.2, 1) calc(var(--t) * 0.3) both; }
  @keyframes -global-piece-in { from { opacity: 0; } }
  /* after a move: highlights and arrows arrive as the piece lands, not before it leaves */
  .board:global(.landing) :global(square.last-move) { animation: hl-land calc(var(--t) * 1.2) var(--ease) both; }
  @keyframes -global-hl-land { from { opacity: 0; } }

  /* ---------- overlays ---------- */
  /* the mouse frame would show through the colour of a brilliant move */
  .board:has(:global(.sign .fill)) .under { opacity: 0; transition: opacity 0.12s; }

  .promo {
    position: absolute; top: 0; width: 12.5%; z-index: 20; display: flex; flex-direction: column;
    background: var(--raised); border-radius: 0 0 var(--r) var(--r); box-shadow: var(--float); animation: promo var(--t-in) var(--out); transform-origin: top;
  }
  @keyframes promo { from { opacity: 0; transform: scaleY(0.9); } }
  .promo button { aspect-ratio: 1; background: none; box-shadow: none; padding: 0; border-radius: 0; min-height: 0; width: 100%; }
  .promo button:hover { background: var(--tint-2); }
  .promo img { width: 100%; }
  .promo .cancel { aspect-ratio: auto; color: var(--muted); font-size: 1.3rem; padding: 0.4rem 0; }
</style>
