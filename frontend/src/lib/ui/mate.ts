import {
  ACESFilmicToneMapping, BoxGeometry, CanvasTexture, Color, DirectionalLight, ExtrudeGeometry, Group, InstancedMesh, LatheGeometry, Matrix4, Mesh, MeshBasicMaterial, MeshPhysicalMaterial, MeshStandardMaterial, OctahedronGeometry,
  PCFShadowMap, PerspectiveCamera, PlaneGeometry, PMREMGenerator, PointLight, Quaternion, RingGeometry, Scene, Shape, Vector2, Vector3, WebGLRenderer, type BufferGeometry,
} from 'three'
import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js'
import { RoundedBoxGeometry } from 'three/addons/geometries/RoundedBoxGeometry.js'
import { pieces } from '../course/set/pieces'

/** The corner of a board in three dimensions, for the page that shows an update (Updating.svelte says what is played). It has a small
 *  renderer of its own, which lives only as long as that page. How far the work is runs as a bright line round the frame. */
let shapes: Promise<Record<string, BufferGeometry>> | undefined
export const warm = () => (shapes ??= pieces().then(s => (have = s)))
let have: Record<string, BufferGeometry> = {}

type Man = { m: Mesh; from: Vector3; to: Vector3; t0: number; ms: number; hop: number; out: number }
const N = 5, TILE = 0.07, HALF = N / 2, EDGE = HALF + 0.19
const inOut = (t: number) => (t < 0.5 ? 4 * t ** 3 : 1 - (2 - 2 * t) ** 3 / 2), out = (t: number) => 1 - (1 - t) ** 3
const part = (now: number, t0: number, ms: number) => Math.min(1, Math.max(0, (now - t0) / ms))
const at = (sq: string) => new Vector3('defgh'.indexOf(sq[0]) - 2, 0, 6 - +sq[1])
const RED = new Color('#e2332b')

function shade() {
  const c = document.createElement('canvas'), x = c.getContext('2d')!
  c.width = c.height = 256; x.shadowColor = 'rgba(0,0,0,0.6)'; x.shadowBlur = 44; x.shadowOffsetX = 512
  x.fillRect(48 - 512, 48, 160, 160)
  return new CanvasTexture(c)
}

/** the medal of a brilliant move: a disc with a raised rim and !! standing out on both sides, facing z */
const disc = () => new LatheGeometry([[0, 0.055], [0.43, 0.055], [0.46, 0.12], [0.52, 0.135], [0.56, 0.1], [0.57, 0], [0.56, -0.1], [0.52, -0.135], [0.46, -0.12], [0.43, -0.055], [0, -0.055]].map(([x, y]) => new Vector2(x, y)).reverse(), 72).rotateX(Math.PI / 2)
function bangs() {
  const all = [-0.135, 0.135].flatMap(x => {
    const bar = new Shape(), dot = new Shape()
    bar.moveTo(x - 0.035, -0.06).lineTo(x + 0.035, -0.06).lineTo(x + 0.068, 0.25).quadraticCurveTo(x, 0.31, x - 0.068, 0.25).closePath()
    dot.absarc(x, -0.2, 0.055, 0, Math.PI * 2)
    return [bar, dot]
  })
  return new ExtrudeGeometry(all, { depth: 0.09, bevelEnabled: true, bevelThickness: 0.025, bevelSize: 0.018, bevelSegments: 4, curveSegments: 20 }).translate(0, 0, 0.05)
}

export class Mate {
  private gl: WebGLRenderer; private scene = new Scene(); private cam = new PerspectiveCamera(24, 1, 1, 60)
  private men = new Map<string, Man>(); private tiles: InstancedMesh; private base: Color[] = []; private lit: number[] = Array(N * N).fill(0); private mark: Color
  private last = new Set<number>(); private red = -1; private glow = 0; private line: Mesh[] = []; private p = 0; private want = 0
  private bits: InstancedMesh; private fly: { v: Vector3; s: number; ax: Vector3; w: number }[] = []; private wave: Mesh
  private white: MeshPhysicalMaterial; private black: MeshPhysicalMaterial; private own: { dispose(): void }[] = []
  private medal = new Group(); private lamp: PointLight; private ripple: Mesh; private sparks: InstancedMesh; private gem: Color; private shown = 0; private left = 0; private star = -1; private shine = 0
  private end = 0; private born = performance.now(); private was = this.born; private raf = 0; private ro: ResizeObserver; private w = 1; private h = 1

  constructor(private box: HTMLElement, c: { light: string; dark: string; mark: string; brilliant: string }, private moving: boolean) {
    const gl = (this.gl = new WebGLRenderer({ antialias: true, alpha: true })), { scene } = this       // throws where there is no WebGL
    gl.shadowMap.enabled = true; gl.shadowMap.type = PCFShadowMap; gl.toneMapping = ACESFilmicToneMapping; gl.toneMappingExposure = 1.05
    const pm = new PMREMGenerator(gl), room = pm.fromScene(new RoomEnvironment(), 0.04); pm.dispose()
    scene.environment = room.texture; scene.environmentIntensity = 0.55
    const sun = new DirectionalLight('#fff6e8', 2.8)
    sun.position.set(-5, 9, -1.5); sun.castShadow = true; sun.shadow.mapSize.set(1024, 1024); sun.shadow.radius = 3; sun.shadow.normalBias = 0.03
    Object.assign(sun.shadow.camera, { left: -5, right: 5, top: 5, bottom: -5, near: 1, far: 22 })
    this.mark = new Color(c.mark)

    const wood = new MeshStandardMaterial({ color: new Color(c.dark).lerp(new Color('#121113'), 0.72), roughness: 0.4 })
    const block = new Mesh(new RoundedBoxGeometry(N + 0.76, 0.5, N + 0.76, 5, 0.14), wood)
    block.position.y = -0.25 - TILE / 2; block.receiveShadow = true
    const soft = new MeshBasicMaterial({ map: shade(), transparent: true, depthWrite: false, toneMapped: false })
    const floor = new Mesh(new PlaneGeometry(9.4, 9.4).rotateX(-Math.PI / 2), soft); floor.position.y = -0.56
    const square = new BoxGeometry(1, TILE, 1), face = new MeshStandardMaterial({ roughness: 0.4 })
    this.tiles = new InstancedMesh(square, face, N * N); this.tiles.receiveShadow = true
    for (let i = 0; i < N * N; i++) this.base.push(new Color(((i % N) + Math.floor(i / N)) % 2 ? c.light : c.dark))       // d8 is dark
    // a groove round the frame, and the line that fills it: from the far left corner to the right and round
    const thin = new BoxGeometry(1, 0.03, 0.05), way = new MeshBasicMaterial({ color: '#ffffff', transparent: true, opacity: 0.13 }), full = new MeshBasicMaterial({ color: this.mark, toneMapped: false })
    for (let i = 0; i < 4; i++) {
      const g = new Mesh(thin, way), l = new Mesh(thin, full)
      g.scale.x = 2 * EDGE; g.rotation.y = l.rotation.y = (-i * Math.PI) / 2
      g.position.set(0, -TILE / 2, -EDGE).applyAxisAngle(new Vector3(0, 1, 0), g.rotation.y); l.position.y = g.position.y + 0.004
      l.visible = false; this.line.push(l); scene.add(g, l)
    }
    this.white = new MeshPhysicalMaterial({ color: '#e9e4d8', roughness: 0.34, clearcoat: 0.35, clearcoatRoughness: 0.3 })
    this.black = new MeshPhysicalMaterial({ color: '#2a292c', roughness: 0.3, clearcoat: 0.5, clearcoatRoughness: 0.25 })
    const cube = new BoxGeometry(1, 1, 1), paper = new MeshStandardMaterial({ roughness: 0.6 })
    this.bits = new InstancedMesh(cube, paper, 70); this.bits.visible = false; this.bits.frustumCulled = false
    for (let i = 0; i < 70; i++) {
      const a = i * 2.39996, r = 0.7 + ((i * 7) % 11) / 5
      this.fly.push({ v: new Vector3(Math.cos(a) * r - 0.5, 3.4 + ((i * 5) % 9) / 3, Math.sin(a) * r + 0.5), s: 0.07 + ((i * 5) % 7) / 90, ax: new Vector3(Math.sin(i), Math.cos(i * 3), Math.sin(i * 7)).normalize(), w: 4 + (i % 7) })
      this.bits.setColorAt(i, [this.mark, new Color(c.light), RED][i % 3])
    }
    const hoop = new RingGeometry(0.972, 1, 96).rotateX(-Math.PI / 2), light = new MeshBasicMaterial({ color: this.mark, transparent: true, depthWrite: false, toneMapped: false })
    this.wave = new Mesh(hoop, light); this.wave.visible = false; this.wave.position.copy(at('h8')).setY(0.03)
    this.gem = new Color(c.brilliant)
    const metal = new MeshPhysicalMaterial({ color: this.gem, emissive: this.gem, emissiveIntensity: 0.12, metalness: 0.3, roughness: 0.36, clearcoat: 0.6, clearcoatRoughness: 0.2, envMapIntensity: 0.55 })
    const enamel = new MeshPhysicalMaterial({ color: '#ffffff', emissive: '#ffffff', emissiveIntensity: 0.4, roughness: 0.3, clearcoat: 0.6 })
    const coin = disc(), signs = bangs(), front = new Mesh(signs, enamel), rear = new Mesh(signs, enamel), body = new Mesh(coin, metal)
    rear.rotation.y = Math.PI; body.castShadow = true; this.medal.add(body, front, rear); this.medal.visible = false
    // there from the start with no strength: a new light would have every material made again, in the middle of the show
    this.lamp = new PointLight(this.gem, 0, 6, 1.6)
    const beam = new MeshBasicMaterial({ color: this.gem, transparent: true, depthWrite: false, toneMapped: false }), chip = new OctahedronGeometry(1), glint = new MeshBasicMaterial({ color: this.gem.clone().lerp(new Color('#fff'), 0.35), toneMapped: false })
    this.ripple = new Mesh(hoop, beam); this.ripple.visible = false
    this.sparks = new InstancedMesh(chip, glint, 26); this.sparks.visible = false; this.sparks.frustumCulled = false
    scene.add(sun, floor, block, this.tiles, this.bits, this.wave, this.medal, this.lamp, this.ripple, this.sparks)
    gl.compile(scene, this.cam)
    this.own = [room, sun, wood, block.geometry, soft, soft.map!, floor.geometry, square, face, this.tiles, thin, way, full, this.white, this.black, cube, paper, this.bits, hoop, light, metal, enamel, coin, signs, beam, chip, glint, this.sparks]
    box.prepend(gl.domElement)
    this.ro = new ResizeObserver(() => this.size()); this.ro.observe(box); this.size()
    this.raf = requestAnimationFrame(this.tick)
  }
  add(id: string, code: string, sq: string) {
    const m = new Mesh(have[code[1]], code[0] === 'w' ? this.white : this.black), p = at(sq)
    m.castShadow = m.receiveShadow = true; m.position.copy(p)
    // each side looks at the other; the knight stands sideways, for that is how one knows it
    m.rotation.y = code === 'wN' ? Math.PI * 0.42 : code[0] === 'w' ? Math.PI : 0
    this.scene.add(m); this.men.set(id, { m, from: p.clone(), to: p, t0: 0, ms: 1, hop: 0, out: 0 })
  }
  private cell(sq: string) { const p = at(sq); return p.x + 2 + N * (p.z + 2) }
  move(id: string, to: string, takes: string | undefined, check: boolean, ms: number) {
    const x = this.men.get(id)!, now = performance.now()
    this.last = new Set([this.cell(this.name(x.to)), this.cell(to)])
    x.from = x.to; x.to = at(to); x.t0 = now; x.ms = this.moving ? ms : 1; x.hop = id === 'n' ? 1.25 : 0.16
    if (takes) this.men.get(takes)!.out = now + x.ms * 0.55
    const k = this.men.get('k')!
    this.red = check ? this.cell(this.name(k.to)) : -1
  }
  private name(p: Vector3) { return 'defgh'[p.x + 2] + (6 - p.z) }
  progress(p: number) { this.want = p }
  mate() { this.end = performance.now() }
  /** the medal comes up out of the piece that lands on a square after `wait`; without a square it goes again */
  brilliant(sq?: string, wait = 0) {
    if (!sq) { this.left = performance.now(); this.star = -1; return }
    this.shown = performance.now() + wait; this.left = 0; this.star = this.cell(sq)
    const p = at(sq); this.medal.userData.home = p; this.ripple.position.copy(p).setY(0.03)
  }
  private medalAt(now: number, dt: number) {
    const t = this.shown ? (now - this.shown) / 1000 : -1, gone = this.left ? part(now, this.left, 260) : 0, on = t >= 0 && gone < 1
    this.medal.visible = on; this.shine += ((on && !this.left ? 1 : 0) - this.shine) * Math.min(1, dt * 8); this.lamp.intensity = this.shine * 3.5
    const s = this.moving ? t : 9, home: Vector3 | undefined = this.medal.userData.home
    this.ripple.visible = this.sparks.visible = on && this.moving && t < 1.3
    if (!on || !home) return
    // up with a little too much swing, two and a half turns that slow down, then it hangs there a little turned away, so its edge is seen, and rocks
    const k = Math.min(1, s / 0.75), up = 1 + 2.4 * (k - 1) ** 3 + 1.4 * (k - 1) ** 2, turn = 5 * Math.PI * (1 - out(Math.min(1, s / 1.05))), rock = this.moving ? Math.sin(t * 2.6) : 0.4
    this.medal.position.copy(home).setY(0.9 + 1.75 * up + 0.05 * rock + 0.5 * gone)
    this.medal.quaternion.copy(this.cam.quaternion).multiply(new Quaternion().setFromAxisAngle(new Vector3(0, 1, 0), turn - 0.5 + 0.2 * rock + gone * 3)).multiply(new Quaternion().setFromAxisAngle(new Vector3(1, 0, 0), -0.16)); this.medal.scale.setScalar(Math.max(0.01, Math.min(1, s / 0.3) * (1 - gone)) * 1.45)
    this.lamp.position.copy(home).setY(0.75)
    if (!this.ripple.visible) return
    const w = part(t, 0, 0.9); this.ripple.scale.setScalar(0.3 + 2.6 * out(w)); (this.ripple.material as MeshBasicMaterial).opacity = 0.9 * (1 - w)
    const m = new Matrix4(), q = new Quaternion(), pos = new Vector3(), size = new Vector3()
    for (let i = 0; i < 26; i++) {
      const a = i * 2.39996, r = 0.35 + (0.55 + ((i * 7) % 10) / 11) * out(Math.min(1, t / 0.9)), z = 0.045 * (0.6 + ((i * 3) % 5) / 5) * (1 - part(t, 0.35 + ((i * 5) % 8) / 20, 0.5))
      pos.copy(home).add(new Vector3(Math.cos(a) * r, 0.3 + (1.1 + ((i * 5) % 9) / 5) * out(Math.min(1, t / 1.1)), Math.sin(a) * r))
      this.sparks.setMatrixAt(i, m.compose(pos, q.setFromAxisAngle(new Vector3(0, 1, 0), t * 4 + i), size.set(z, z * 1.7, z).addScalar(0.0001)))
    }
    this.sparks.instanceMatrix.needsUpdate = true
  }
  private size() {
    this.w = this.box.clientWidth || 1; this.h = this.box.clientHeight || 1
    this.gl.setPixelRatio(Math.min(2, Math.max(1.5, devicePixelRatio))); this.gl.setSize(this.w * 2, this.h * 2, false)
    this.cam.aspect = this.w / this.h; this.cam.updateProjectionMatrix()
  }
  /** from the front and a little to the left; it sways slowly, so the page is alive between two moves */
  private look(now: number) {
    const t = (now - this.born) / 1000, sway = this.moving ? 0.11 * Math.sin(t * 0.42) : 0, a = -0.5 + sway - (this.moving ? 0.5 * (1 - out(Math.min(1, t / 1.6))) : 0), low = 0.7
    const far = 33
    this.cam.position.set(Math.sin(a) * Math.cos(low) * far, Math.sin(low) * far, Math.cos(a) * Math.cos(low) * far); this.cam.lookAt(0, 0.15, 0); this.cam.updateMatrixWorld()
  }
  private tick = (now: number) => {
    this.raf = requestAnimationFrame(this.tick)
    const dt = Math.min(0.1, (now - this.was) / 1000); this.was = now
    this.look(now)
    for (const x of this.men.values()) {
      const t = part(now, x.t0, x.ms), e = inOut(t)
      x.m.position.lerpVectors(x.from, x.to, e); x.m.position.y = x.hop * Math.sin(Math.PI * e)
      if (x.out) { const s = 1 - out(part(now, x.out, 220)); x.m.visible = s > 0.02; x.m.scale.setScalar(Math.max(s, 0.02)) }
    }
    const late = this.end ? (now - this.end) / 1000 : -1, king = at('h8'), m4 = new Matrix4(), c = new Color()
    this.glow += ((this.red >= 0 ? 1 : 0) - this.glow) * Math.min(1, dt * 9)
    for (let i = 0; i < N * N; i++) {
      const x = (i % N) - 2, z = Math.floor(i / N) - 2
      let y = 0
      // mate: the squares jump one after another, from the king outwards, and what stands on them with them
      if (late >= 0 && this.moving) { const t = (late - Math.hypot(x - king.x, z - king.z) * 0.075) / 0.5; if (t > 0 && t < 1) y = 0.3 * Math.sin(Math.PI * t) }
      this.tiles.setMatrixAt(i, m4.makeTranslation(x, y - TILE / 2, z))
      if (y) for (const [id, p] of this.men) if (id !== 'k' && p.to.x === x && p.to.z === z) p.m.position.y += y
      this.lit[i] += ((this.last.has(i) ? 1 : 0) - this.lit[i]) * Math.min(1, dt * 10)
      c.copy(this.base[i]).lerp(this.mark, this.lit[i] * 0.62)
      if (i === this.star) c.lerp(this.gem, this.shine * 0.75)
      if (i === this.red) c.lerp(RED, this.glow * 0.88)
      this.tiles.setColorAt(i, c)
    }
    this.tiles.instanceMatrix.needsUpdate = true; this.tiles.instanceColor!.needsUpdate = true
    this.medalAt(now, dt)
    if (late >= 0) this.finale(late, king)
    this.p += (this.want - this.p) * Math.min(1, dt * 5)
    this.line.forEach((l, i) => {
      const s = Math.min(1, Math.max(0, this.p * 4 - i)), len = s * 2 * EDGE
      l.visible = s > 0.002; l.scale.x = Math.max(len, 0.001)
      const y = l.position.y; l.position.set(-EDGE + len / 2, 0, -EDGE).applyAxisAngle(new Vector3(0, 1, 0), l.rotation.y); l.position.y = y
    })
    this.gl.render(this.scene, this.cam)
  }
  /** the king tips over the edge of the board and is gone */
  private finale(t: number, home: Vector3) {
    const k = this.men.get('k')!.m, foot = 0.34
    const tip = this.moving ? Math.min(1, t / 0.62) ** 2.4 * 1.75 : 1.5, drop = this.moving ? Math.max(0, t - 0.62) : 0, a = tip + drop * 3.2
    k.rotation.set(0, 0, -a)
    // turned about the right edge of its foot
    k.position.set(home.x + foot - foot * Math.cos(a) + drop * 1.7, foot * Math.sin(a) - 5.5 * drop ** 2, home.z)
    const s = 1 - part(drop, 0.45, 0.35); k.visible = s > 0.02; k.scale.setScalar(Math.max(s, 0.02))
    if (!this.moving) return
    const w = part(t, 0, 1.1); this.wave.visible = w < 1; this.wave.scale.setScalar(0.3 + 6.5 * out(w)); (this.wave.material as MeshBasicMaterial).opacity = 0.9 * (1 - w)
    const b = t - 0.05, m = new Matrix4(), q = new Quaternion(), pos = new Vector3(), size = new Vector3()
    this.bits.visible = b > 0 && b < 2.4
    if (this.bits.visible) this.fly.forEach((f, i) => {
      pos.copy(home).addScaledVector(f.v, b); pos.y = 0.3 + f.v.y * b - 3.6 * b * b
      this.bits.setMatrixAt(i, m.compose(pos, q.setFromAxisAngle(f.ax, f.w * b), size.set(f.s, f.s, f.s * 0.25).multiplyScalar(1 - part(b, 1.3, 0.9) || 0.001)))
    })
    this.bits.instanceMatrix.needsUpdate = true
  }
  close() {
    cancelAnimationFrame(this.raf); this.ro.disconnect(); this.own.forEach(o => o.dispose())
    this.gl.domElement.remove(); this.gl.dispose(); this.gl.forceContextLoss()
  }
}
