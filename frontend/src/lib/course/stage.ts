import {
  ACESFilmicToneMapping, BoxGeometry, BufferAttribute, CanvasTexture, Color, DirectionalLight, Group, InstancedMesh, Matrix4, Mesh, MeshBasicMaterial, MeshPhysicalMaterial, MeshStandardMaterial,
  PCFShadowMap, PerspectiveCamera, PlaneGeometry, PMREMGenerator, Scene, Vector3, WebGLRenderer, type BufferGeometry, type Texture,
} from 'three'
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js'
import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js'
import { RoundedBoxGeometry } from 'three/addons/geometries/RoundedBoxGeometry.js'
import setUrl from './set/staunton.glb?url'

/** The board of a course cover in three dimensions. One WebGL renderer draws for every cover on the page, because a browser only allows
 *  a handful of WebGL contexts. A cover at rest keeps a copy of its picture. The one that plays shows the canvas of the renderer itself:
 *  a copy takes Firefox about 17 ms, far too long for every frame. So only one plays at a time. Nothing is drawn while nothing moves. */

type Kit = { gl: WebGLRenderer; env: Texture; shapes: Record<string, BufferGeometry>; /** the cover that plays */ live?: Stage }
let kit: Promise<Kit> | undefined
const stages = new Set<Stage>()
async function load(): Promise<Kit> {
  const file = await new GLTFLoader().loadAsync(setUrl), shapes: Kit['shapes'] = {}
  const gl = new WebGLRenderer({ antialias: true, alpha: true })          // throws where there is no WebGL
  gl.shadowMap.enabled = true; gl.shadowMap.type = PCFShadowMap
  gl.toneMapping = ACESFilmicToneMapping; gl.toneMappingExposure = 1.05
  const room = () => { const pm = new PMREMGenerator(gl), t = pm.fromScene(new RoomEnvironment(), 0.04).texture; pm.dispose(); return t }
  const kit: Kit = { gl, env: room(), shapes }
  gl.domElement.style.cssText = 'position:absolute;inset:0;width:100%;height:100%;object-fit:cover'
  gl.domElement.addEventListener('webglcontextlost', () => kit.live?.leave())
  // the light of the room was drawn by the graphics card, so it is gone after the card was reset
  gl.domElement.addEventListener('webglcontextrestored', () => { kit.env = room(); stages.forEach(s => s.relight()) })
  for (const o of file.scene.children) {
    const m = o as Mesh, pos = m.geometry.getAttribute('position'), v = new Vector3(), full = new Float32Array(pos.count * 3)
    m.updateMatrix()                                                      // the file keeps short numbers, which would overflow at full size
    for (let i = 0; i < pos.count; i++) v.fromBufferAttribute(pos, i).applyMatrix4(m.matrix).toArray(full, i * 3)
    shapes[m.name] = m.geometry.setAttribute('position', new BufferAttribute(full, 3))
    m.geometry.computeBoundingSphere(); m.geometry.computeBoundingBox()
  }
  return kit
}
const lost = (k: Kit) => k.gl.getContext().isContextLost()
async function ready(): Promise<Kit> {
  const mine = (kit ??= load())
  try {
    const k = await mine
    if (!lost(k)) return k
  } catch (e) { if (kit === mine) kit = undefined; throw e }               // the next visit tries again
  if (kit === mine) kit = undefined                                       // the card was reset and has not come back: a new renderer
  return ready()
}

/** the covers are built one in a frame, so that the page stays responsive while they arrive */
let queue: Promise<unknown> = Promise.resolve()
const slot = () => (queue = queue.then(() => new Promise(requestAnimationFrame)))
/** when every cover asked for so far has its picture */
export async function settled() {
  for (let q; q !== queue;) { q = queue; await q; await new Promise(requestAnimationFrame) }
}
/** The cover closed last keeps what it holds, for the graphics card forgets its programs with the last one that uses them. */
let spare: Stage | undefined

/** any CSS colour, also a color-mix, as the browser itself would paint it */
const dot = document.createElement('canvas').getContext('2d', { willReadFrequently: true })!
function css(c: string) {
  dot.clearRect(0, 0, 1, 1); dot.fillStyle = c; dot.fillRect(0, 0, 1, 1)
  const [r, g, b] = dot.getImageData(0, 0, 1, 1).data
  return new Color(`rgb(${r},${g},${b})`)
}

export type Frame = { at: string[]; gone: boolean[]; last: string[] }
type Man = { m: Mesh; from: Vector3; to: Vector3; size0: number; size1: number; t0: number; hop: number }
const inOut = (t: number) => (t < 0.5 ? 4 * t ** 3 : 1 - (2 - 2 * t) ** 3 / 2)
const out = (t: number) => 1 - (1 - t) ** 3
const file = (sq: string) => sq.charCodeAt(0) - 97, rank = (sq: string) => +sq[1] - 1
const TILE = 0.06
const REST = Math.PI / 4 - 0.2                                           // just off the corner, or the diagonals hide behind each other

/** the soft shadow of the board on the table */
function shade() {
  const c = document.createElement('canvas'), x = c.getContext('2d')!
  c.width = c.height = 256; x.shadowColor = 'rgba(0,0,0,0.62)'; x.shadowBlur = 44; x.shadowOffsetX = 512
  x.fillRect(48 - 512, 48, 160, 160)
  return new CanvasTexture(c)
}

export class Stage {
  private scene = new Scene(); private cam = new PerspectiveCamera(24, 1, 1, 80); private men: Man[] = []
  private tiles: InstancedMesh; private paint: { base: Color; mark: number }[] = []; private mark: Color
  private raf = 0; private ms = 0; private turn = { t0: 0, ms: 0, back: 0 }; private ctx: CanvasRenderingContext2D
  private aim = new Vector3(); private far = 20; private low = 0.6; private own: { dispose(): void }[] = []

  static async on(canvas: HTMLCanvasElement, kinds: string[], side: 'w' | 'b', colour: string, mark: string) {
    await ready(); await slot()
    return new Stage(await ready(), canvas, kinds, side, colour, mark)
  }
  private constructor(private k: Kit, private canvas: HTMLCanvasElement, kinds: string[], side: 'w' | 'b', c: string, mark: string) {
    this.ctx = canvas.getContext('2d')!; this.mark = css(mark)
    const { scene } = this
    scene.environment = k.env; scene.environmentIntensity = 0.5
    const sun = new DirectionalLight('#fff3df', 3)
    sun.position.set(side === 'w' ? -7 : 7, 11, side === 'w' ? -3 : 3)    // from behind the far corner to the left, so shadows come forward
    sun.castShadow = true; sun.shadow.mapSize.set(2048, 2048); sun.shadow.radius = 3; sun.shadow.normalBias = 0.03
    Object.assign(sun.shadow.camera, { left: -7, right: 7, top: 7, bottom: -7, near: 1, far: 30 })
    scene.add(sun)

    const wood = new MeshStandardMaterial({ color: css(`color-mix(in oklab, ${c} 58%, #14110f)`), roughness: 0.42 })
    const block = new Mesh(new RoundedBoxGeometry(9, 0.62, 9, 5, 0.16), wood)
    block.position.y = -0.31 - TILE / 2; block.receiveShadow = true
    const soft = new MeshBasicMaterial({ map: shade(), transparent: true, depthWrite: false, toneMapped: false })
    const floor = new Mesh(new PlaneGeometry(14.4, 14.4).rotateX(-Math.PI / 2), soft); floor.position.y = -0.66
    const face = new MeshStandardMaterial({ roughness: 0.38 }), square = new BoxGeometry(1, TILE, 1)
    this.tiles = new InstancedMesh(square, face, 64); this.tiles.receiveShadow = true
    const light = css(`color-mix(in oklab, ${c} 20%, #ece2d0)`), dark = css(`color-mix(in oklab, ${c} 74%, #8f8372)`)
    for (let i = 0; i < 64; i++) {
      const f = i % 8, r = i >> 3
      this.tiles.setMatrixAt(i, new Matrix4().makeTranslation(f - 3.5, -TILE / 2, 3.5 - r))
      this.paint.push({ base: (f + r) % 2 ? light : dark, mark: 0 })
    }
    scene.add(floor, block, this.tiles)

    const ivory = new MeshPhysicalMaterial({ color: '#e6cfa0', roughness: 0.34, clearcoat: 0.35, clearcoatRoughness: 0.3 })
    const ebony = new MeshPhysicalMaterial({ color: '#2b2523', roughness: 0.3, clearcoat: 0.5, clearcoatRoughness: 0.25 })
    const group = new Group(); scene.add(group)
    for (const kind of kinds) {
      const m = new Mesh(k.shapes[kind[1]], kind[0] === 'w' ? ivory : ebony)
      m.castShadow = m.receiveShadow = true
      m.rotation.y = kind[0] === 'w' ? Math.PI : 0                        // each side looks at the other
      group.add(m); this.men.push({ m, from: new Vector3(), to: new Vector3(), size0: 1, size1: 1, t0: 0, hop: 0 })
    }
    this.side = side; this.own = [block.geometry, square, wood, floor.geometry, soft, soft.map!, face, ivory, ebony, this.tiles, sun]
    stages.add(this)
  }
  private side: 'w' | 'b'

  /** put every piece where the frame has it, within `ms`; 0 puts it there at once */
  show(f: Frame, ms: number) {
    if (!ms && this.k.live === this) this.fade()
    const now = performance.now(); this.ms = ms
    this.men.forEach((p, i) => {
      const to = new Vector3(file(f.at[i]) - 3.5, 0, 3.5 - rank(f.at[i])), size = f.gone[i] ? 0 : 1
      if (to.equals(p.to) && size === p.size1 && ms) return
      p.from.copy(p.m.position).setY(0); p.to = to; p.size0 = p.m.scale.x; p.size1 = size; p.t0 = now
      const kind = p.m.geometry === this.k.shapes.N
      p.hop = p.from.distanceTo(to) < 0.1 ? 0 : kind ? 1.5 : 0.22          // a knight jumps, the others are lifted a little
    })
    const on = new Set(f.last.map(s => file(s) + 8 * rank(s)))
    this.paint.forEach((t, i) => (t.mark = on.has(i) ? 1 : 0))
    this.wake()
  }
  /** the board turns to its place while the opening is played; `back` is the time it takes to turn away first, 0 where it is not seen yet */
  swing(ms: number, back: number) { this.turn = { t0: performance.now(), ms, back }; this.wake() }

  size(w: number, h: number) {
    if (!w || !h) return
    const r = Math.max(2, Math.min(devicePixelRatio, 3))
    this.canvas.width = Math.round(w * r); this.canvas.height = Math.round(h * r)
    this.cam.aspect = w / h; this.cam.updateProjectionMatrix(); this.fit()
    cancelAnimationFrame(this.raf); this.raf = 0
    if (this.draw(performance.now())) this.wake()
  }
  private look(angle: number) {
    const a = angle + (this.side === 'w' ? 0 : Math.PI)
    this.cam.position.set(Math.sin(a) * Math.cos(this.low), Math.sin(this.low), Math.cos(a) * Math.cos(this.low)).multiplyScalar(this.far).add(this.aim)
    this.cam.lookAt(this.aim); this.cam.updateMatrixWorld()
  }
  /** as near as the whole board, with the pieces on it, fits */
  private fit() {
    const ends = [-4.5, 4.5].flatMap(x => [-4.5, 4.5].flatMap(z => [new Vector3(x, -0.6, z), new Vector3(x * 0.8, 1.35, z * 0.8)]))
    this.aim.set(0, 0, 0); this.far = 20
    this.low = this.cam.aspect > 1.7 ? 0.5 : 0.62                         // the eye above the table, in radians: lower where the cover is wide
    for (let i = 0; i < 8; i++) {
      this.look(REST)
      const p = ends.map(e => e.clone().project(this.cam)), xs = p.map(v => v.x), ys = p.map(v => v.y)
      const mid = (Math.max(...ys) + Math.min(...ys)) / 2, tall = (Math.max(...ys) - Math.min(...ys)) / 2
      this.aim.y += mid * this.far * Math.tan((this.cam.fov * Math.PI) / 360) / Math.cos(this.low)
      this.far *= Math.max(Math.max(...xs), -Math.min(...xs), tall) / 0.93
    }
  }
  relight() { this.scene.environment = this.k.env; this.wake() }
  wake() { this.raf ||= requestAnimationFrame(t => { this.raf = 0; if (this.draw(t)) this.wake() }) }

  /** puts everything where it is at this time; true while something still moves */
  private pose(now: number) {
    let busy = false
    const part = (t0: number, ms: number) => { const t = ms ? Math.min(1, Math.max(0, (now - t0) / ms)) : 1; if (t < 1) busy = true; return t }
    for (const p of this.men) {
      const t = part(p.t0, this.ms), e = inOut(t)
      p.m.position.lerpVectors(p.from, p.to, e); p.m.position.y = p.hop * Math.sin(Math.PI * e)
      const s = p.size0 + (p.size1 - p.size0) * out(t)
      p.m.visible = s > 0.01; p.m.scale.setScalar(Math.max(s, 0.01))
    }
    const c = new Color()
    this.paint.forEach((t, i) => this.tiles.setColorAt(i, c.copy(t.base).lerp(this.mark, t.mark * 0.8)))
    this.tiles.instanceColor!.needsUpdate = true
    const { t0, ms, back } = this.turn, away = back ? inOut(part(t0, back)) : 1, home = part(t0 + back, ms - back)
    this.look(REST - 0.4 * away * (1 - (back ? inOut(home) : out(home))))
    return busy
  }
  private render() {
    const { width: w, height: h } = this.canvas, { gl } = this.k, was = gl.domElement
    if (was.width !== w || was.height !== h) gl.setSize(w, h, false)
    gl.render(this.scene, this.cam)
  }
  /** draws the picture and keeps a copy of it */
  private still(ctx = this.ctx) {
    this.render()
    ctx.clearRect(0, 0, this.canvas.width, this.canvas.height); ctx.drawImage(this.k.gl.domElement, 0, 0)
    if (this.k.live && this.k.live !== this) this.k.live.render()         // it was drawn over: put its picture back before anyone sees it
  }
  private draw(now: number) {
    if (lost(this.k)) return false                                        // the last picture stays
    const busy = this.pose(now), { k } = this
    if (busy) {
      if (k.live !== this) { k.live?.fade(); k.live = this; this.canvas.after(k.gl.domElement); this.canvas.style.visibility = 'hidden' }
      this.render()
    } else { this.still(); this.leave() }
    return busy
  }
  /** gives the canvas of the renderer back; the copy below it shows */
  leave() { if (this.k.live === this) { this.k.live = undefined; this.k.gl.domElement.remove(); this.canvas.style.visibility = '' } }
  /** another cover plays now: what was to be seen here fades into the picture at rest */
  private fade() {
    const c = document.createElement('canvas'), at = performance.now()
    c.width = this.canvas.width; c.height = this.canvas.height; c.style.cssText = this.k.gl.domElement.style.cssText
    this.pose(at); this.still(c.getContext('2d')!)
    this.canvas.after(c); this.leave()
    this.ms = this.turn.ms = 0; this.wake()
    this.canvas.animate({ opacity: [0, 1] }, { duration: 340, easing: 'ease' })
    c.animate({ opacity: [1, 0] }, { duration: 340, easing: 'ease' }).finished.catch(() => {}).then(() => c.remove())
  }
  /** the picture at rest is on the canvas, also when it is closed while something moves */
  rest(f: Frame) { if (this.raf || this.k.live === this) { this.leave(); this.ms = this.turn.ms = this.turn.back = 0; this.show(f, 0); if (!lost(this.k)) { this.pose(performance.now()); this.still() } } }
  close() {
    cancelAnimationFrame(this.raf); this.raf = 0; this.leave(); stages.delete(this)
    if (stages.size) return this.free()
    spare?.free(); spare = this
  }
  private free() { this.own.forEach(o => o.dispose()) }
}
