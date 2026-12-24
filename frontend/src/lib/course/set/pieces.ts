import { BufferAttribute, Vector3, type BufferGeometry, type Mesh } from 'three'
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js'
import setUrl from './staunton.glb?url'

/** The shapes of the six pieces by their letter; one square is 1 wide and a piece stands on 0. */
export async function pieces(): Promise<Record<string, BufferGeometry>> {
  const file = await new GLTFLoader().loadAsync(setUrl), shapes: Record<string, BufferGeometry> = {}
  for (const o of file.scene.children) {
    const m = o as Mesh, pos = m.geometry.getAttribute('position'), v = new Vector3(), full = new Float32Array(pos.count * 3)
    m.updateMatrix()                                                      // the file keeps short numbers, which would overflow at full size
    for (let i = 0; i < pos.count; i++) v.fromBufferAttribute(pos, i).applyMatrix4(m.matrix).toArray(full, i * 3)
    shapes[m.name] = m.geometry.setAttribute('position', new BufferAttribute(full, 3))
    m.geometry.computeBoundingSphere(); m.geometry.computeBoundingBox()
  }
  return shapes
}
