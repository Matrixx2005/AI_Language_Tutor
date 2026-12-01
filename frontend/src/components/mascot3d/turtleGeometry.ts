/**
 * Hình học Rùa Bảo 3D nguyên bản (thấp poly chi tiết, dựng bằng hình khối cơ bản Three.js, KHÔNG tải tài nguyên mạng).
 * Gộp các chi tiết cùng vật liệu thành từng BufferGeometry để giàu chi tiết mà vẫn giữ ≤ 6.000 tam giác và 15 draw call.
 */
import * as THREE from 'three'
import { SCENE_BUDGET } from '../../lib/mascot3d'

/** Gộp nhiều BufferGeometry thành 1 geometry duy nhất để tiết kiệm draw call. */
function mergeGeometries(parts: THREE.BufferGeometry[]): THREE.BufferGeometry {
  const nonIndexed = parts.map((g) => {
    const out = g.index ? g.toNonIndexed() : g.clone()
    if (!out.getAttribute('normal')) out.computeVertexNormals()
    return out
  })
  const totalVerts = nonIndexed.reduce((sum, g) => sum + g.getAttribute('position').count, 0)
  const positions = new Float32Array(totalVerts * 3)
  const normals = new Float32Array(totalVerts * 3)
  let offset = 0
  for (const g of nonIndexed) {
    const pos = g.getAttribute('position')
    const norm = g.getAttribute('normal')
    positions.set(pos.array as Float32Array, offset * 3)
    if (norm) normals.set(norm.array as Float32Array, offset * 3)
    offset += pos.count
    g.dispose()
  }
  const merged = new THREE.BufferGeometry()
  merged.setAttribute('position', new THREE.BufferAttribute(positions, 3))
  merged.setAttribute('normal', new THREE.BufferAttribute(normals, 3))
  return merged
}

export interface TurtleGeometrySet {
  shadow: THREE.CircleGeometry
  shell: THREE.BufferGeometry
  shellAccent: THREE.BufferGeometry
  belly: THREE.SphereGeometry
  feet: THREE.BufferGeometry
  arm: THREE.BufferGeometry
  scarf: THREE.BufferGeometry
  head: THREE.BufferGeometry
  eyes: THREE.BufferGeometry
  eyeGlints: THREE.BufferGeometry
  faceInk: THREE.BufferGeometry
  cheeks: THREE.BufferGeometry
  glasses: THREE.BufferGeometry
  glassesLenses: THREE.BufferGeometry
  dispose: () => void
}

/** Tạo bộ geometry Rùa Bảo chi tiết (15 draw call, ≤ 6.000 tam giác). */
export function createTurtleGeometries(): TurtleGeometrySet {
  // 1. Bóng mờ giả dưới chân
  const shadow = new THREE.CircleGeometry(0.96, 20)

  // 2. Mai rùa vòm + viền mai bo tròn nổi (1 draw call)
  const shellDome = new THREE.SphereGeometry(0.84, 18, 10, 0, Math.PI * 2, 0, Math.PI * 0.56)
  shellDome.rotateX(-Math.PI / 2)
  shellDome.scale(1.02, 1.04, 0.92)
  shellDome.translate(0, -0.12, -0.08)
  const shellRim = new THREE.TorusGeometry(0.77, 0.075, 6, 18)
  shellRim.scale(1.02, 1.04, 0.9)
  shellRim.translate(0, -0.12, -0.11)
  const shell = mergeGeometries([shellDome, shellRim])
  shellDome.dispose()
  shellRim.dispose()

  // 3. Họa tiết mai nổi màu nâu hổ phách (các mảng nổi quanh vành mai nhìn thấy từ góc trước-nghiêng; 1 draw call)
  const shellSpots: THREE.BufferGeometry[] = []
  const spotCoords: [number, number, number, number][] = [
    [-0.68, 0.16, -0.26, 0.14],
    [0.68, 0.16, -0.26, 0.14],
    [-0.72, -0.2, -0.26, 0.15],
    [0.72, -0.2, -0.26, 0.15],
    [0, 0.42, -0.45, 0.18],
    [0, -0.1, -0.82, 0.22],
  ]
  for (const [x, y, z, r] of spotCoords) {
    const s = new THREE.SphereGeometry(r, 7, 5)
    s.scale(1, 1, 0.55)
    s.translate(x, y, z)
    shellSpots.push(s)
  }
  const shellAccent = mergeGeometries(shellSpots)
  for (const s of shellSpots) s.dispose()

  // 4. Bụng kem ấm mịn màng (1 draw call)
  const belly = new THREE.SphereGeometry(0.64, 16, 10)
  belly.scale(0.94, 0.96, 0.68)
  belly.translate(0, -0.14, 0.06)

  // 5. Hai bàn chân tròn + đuôi rùa nhỏ phía sau (1 draw call)
  const fL = new THREE.SphereGeometry(0.17, 10, 7)
  fL.scale(1.05, 0.72, 1.28)
  fL.translate(-0.35, -0.68, 0.18)
  const fR = new THREE.SphereGeometry(0.17, 10, 7)
  fR.scale(1.05, 0.72, 1.28)
  fR.translate(0.35, -0.68, 0.18)
  const tail = new THREE.ConeGeometry(0.09, 0.22, 6)
  tail.rotateX(-Math.PI * 0.65)
  tail.translate(0, -0.6, -0.68)
  const feet = mergeGeometries([fL, fR, tail])
  fL.dispose()
  fR.dispose()
  tail.dispose()

  // 6 & 7. Tay mập mạp + bàn tay bầu bĩnh (dùng chung cho trái & phải; 2 draw call)
  const armTube = new THREE.CapsuleGeometry(0.115, 0.22, 4, 8)
  const paw = new THREE.SphereGeometry(0.125, 8, 6)
  paw.scale(1.05, 0.9, 1.05)
  paw.translate(0, -0.16, 0.03)
  const arm = mergeGeometries([armTube, paw])
  armTube.dispose()
  paw.dispose()

  // 8. Khăn quàng xanh lam có nút thắt và 2 vạt khăn rủ trước ngực (1 draw call)
  const collar = new THREE.TorusGeometry(0.41, 0.095, 8, 18)
  collar.rotateX(Math.PI / 2 + 0.08)
  collar.translate(0, 0.26, 0.06)
  const knot = new THREE.SphereGeometry(0.105, 8, 6)
  knot.scale(1.1, 0.9, 0.8)
  knot.translate(0.14, 0.2, 0.44)
  const tailLong = new THREE.CapsuleGeometry(0.068, 0.22, 3, 6)
  tailLong.scale(1.15, 1, 0.42)
  tailLong.rotateZ(0.22)
  tailLong.rotateX(-0.18)
  tailLong.translate(0.2, 0.02, 0.48)
  const tailShort = new THREE.CapsuleGeometry(0.06, 0.14, 3, 6)
  tailShort.scale(1.1, 1, 0.42)
  tailShort.rotateZ(-0.28)
  tailShort.rotateX(-0.22)
  tailShort.translate(0.06, 0.06, 0.47)
  const scarf = mergeGeometries([collar, knot, tailLong, tailShort])
  collar.dispose()
  knot.dispose()
  tailLong.dispose()
  tailShort.dispose()

  // 9. Đầu tròn chibi mềm + chỏm tóc nhỏ xinh trên đỉnh đầu (1 draw call)
  const headSphere = new THREE.SphereGeometry(0.56, 20, 14)
  headSphere.scale(1.05, 0.96, 0.98)
  const tuft = new THREE.SphereGeometry(0.09, 7, 5)
  tuft.scale(0.8, 1.35, 0.8)
  tuft.rotateZ(-0.25)
  tuft.translate(0.04, 0.56, 0.02)
  const head = mergeGeometries([headSphere, tuft])
  headSphere.dispose()
  tuft.dispose()

  // 10. Đôi mắt đen to tròn (1 draw call, nằm trong group eyesRef để chớp mắt)
  const eL = new THREE.SphereGeometry(0.095, 10, 8)
  eL.scale(1, 1.08, 0.7)
  eL.translate(-0.195, 0.035, 0.51)
  const eR = new THREE.SphereGeometry(0.095, 10, 8)
  eR.scale(1, 1.08, 0.7)
  eR.translate(0.195, 0.035, 0.51)
  const eyes = mergeGeometries([eL, eR])
  eL.dispose()
  eR.dispose()

  // 11. 4 chấm sáng trắng lấp lánh trên 2 mắt (2 lớn + 2 nhỏ; 1 draw call)
  const gParts: THREE.BufferGeometry[] = [
    [-0.165, 0.075, 0.575, 0.032],
    [0.225, 0.075, 0.575, 0.032],
    [-0.225, -0.005, 0.572, 0.016],
    [0.165, -0.005, 0.572, 0.016],
  ].map(([x, y, z, r]) => {
    const s = new THREE.SphereGeometry(r, 6, 4)
    s.translate(x, y, z)
    return s
  })
  const eyeGlints = mergeGeometries(gParts)
  for (const s of gParts) s.dispose()

  // 12. Nụ cười cong + 2 lông mày thiện cảm (1 draw call)
  const smile = new THREE.TorusGeometry(0.105, 0.021, 6, 12, Math.PI)
  smile.rotateZ(Math.PI)
  smile.rotateX(0.12)
  smile.translate(0, -0.13, 0.525)
  const browL = new THREE.TorusGeometry(0.085, 0.018, 5, 8, Math.PI * 0.72)
  browL.rotateZ(0.32)
  browL.translate(-0.2, 0.21, 0.49)
  const browR = new THREE.TorusGeometry(0.085, 0.018, 5, 8, Math.PI * 0.72)
  browR.rotateZ(0.14)
  browR.translate(0.2, 0.21, 0.49)
  const faceInk = mergeGeometries([smile, browL, browR])
  smile.dispose()
  browL.dispose()
  browR.dispose()

  // 13. Hai má hồng mềm (1 draw call)
  const cL = new THREE.SphereGeometry(0.082, 8, 6)
  cL.scale(1.2, 0.72, 0.4)
  cL.translate(-0.34, -0.1, 0.45)
  const cR = new THREE.SphereGeometry(0.082, 8, 6)
  cR.scale(1.2, 0.72, 0.4)
  cR.translate(0.34, -0.1, 0.45)
  const cheeks = mergeGeometries([cL, cR])
  cL.dispose()
  cR.dispose()

  // 14. Gọng kính tròn học giả + cầu kính + 2 càng kính hai bên (1 draw call)
  const rimL = new THREE.TorusGeometry(0.155, 0.022, 6, 16)
  rimL.translate(-0.195, 0.035, 0.585)
  const rimR = new THREE.TorusGeometry(0.155, 0.022, 6, 16)
  rimR.translate(0.195, 0.035, 0.585)
  const bridge = new THREE.BoxGeometry(0.095, 0.024, 0.024)
  bridge.translate(0, 0.055, 0.592)
  const templeL = new THREE.BoxGeometry(0.024, 0.024, 0.44)
  templeL.rotateY(-0.32)
  templeL.translate(-0.44, 0.04, 0.36)
  const templeR = new THREE.BoxGeometry(0.024, 0.024, 0.44)
  templeR.rotateY(0.32)
  templeR.translate(0.44, 0.04, 0.36)
  const glasses = mergeGeometries([rimL, rimR, bridge, templeL, templeR])
  rimL.dispose()
  rimR.dispose()
  bridge.dispose()
  templeL.dispose()
  templeR.dispose()

  // 15. Hai tròng kính bán trong suốt (1 draw call)
  const lensL = new THREE.CircleGeometry(0.145, 14)
  lensL.translate(-0.195, 0.035, 0.582)
  const lensR = new THREE.CircleGeometry(0.145, 14)
  lensR.translate(0.195, 0.035, 0.582)
  const glassesLenses = mergeGeometries([lensL, lensR])
  lensL.dispose()
  lensR.dispose()

  const all: THREE.BufferGeometry[] = [
    shadow, shell, shellAccent, belly, feet, arm, scarf, head, eyes, eyeGlints, faceInk, cheeks, glasses, glassesLenses,
  ]
  return {
    shadow,
    shell,
    shellAccent,
    belly,
    feet,
    arm,
    scarf,
    head,
    eyes,
    eyeGlints,
    faceInk,
    cheeks,
    glasses,
    glassesLenses,
    dispose: () => {
      for (const g of all) g.dispose()
    },
  }
}

function triangleCount(geo: THREE.BufferGeometry): number {
  if (geo.index) return geo.index.count / 3
  const pos = geo.getAttribute('position')
  return pos ? pos.count / 3 : 0
}

/** Đếm chính xác số tam giác và số draw call của cảnh Rùa Bảo (dùng trong test và ghi vào docs). */
export function measureTurtleSceneBudget(): { triangles: number; drawCalls: number; withinBudget: boolean } {
  const g = createTurtleGeometries()
  // 15 mesh trong cảnh: shadow(1) + shell(1) + shellAccent(1) + belly(1) + feet(1) + arms(2) + scarf(1) + head(1) + eyes(1) + eyeGlints(1) + faceInk(1) + cheeks(1) + glasses(1) + glassesLenses(1)
  const instances: THREE.BufferGeometry[] = [
    g.shadow,
    g.shell,
    g.shellAccent,
    g.belly,
    g.feet,
    g.arm,
    g.arm,
    g.scarf,
    g.head,
    g.eyes,
    g.eyeGlints,
    g.faceInk,
    g.cheeks,
    g.glasses,
    g.glassesLenses,
  ]
  const triangles = Math.round(instances.reduce((sum, geo) => sum + triangleCount(geo), 0))
  const drawCalls = instances.length
  g.dispose()
  return {
    triangles,
    drawCalls,
    withinBudget: triangles <= SCENE_BUDGET.maxTriangles && drawCalls <= SCENE_BUDGET.maxDrawCalls,
  }
}
