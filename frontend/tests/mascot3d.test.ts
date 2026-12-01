// Tuần 8 UI — Nhân vật 3D Rùa Bảo: kiểm thử logic thuần quyết định 3D/2D, bộ điều tiết, góc nhìn, tư thế, dọn dẹp WebGL.
import { test } from 'node:test'
import assert from 'node:assert/strict'
import {
  clampGaze,
  disposeSceneResources,
  GOVERNOR_COOLDOWN_MS,
  initialGovernorState,
  lerp,
  MAX_GAZE_PITCH_RAD,
  MAX_GAZE_YAW_RAD,
  QUALITY_TIERS,
  resolvePose3D,
  shouldUse3D,
  stepGovernor,
  type Mascot3DDecisionInputs,
} from '../src/lib/mascot3d.ts'

const ALL_OK: Mascot3DDecisionInputs = {
  envEnable3d: true,
  prefersReducedMotion: false,
  userReducedMotion: false,
  userDisabled3d: false,
  sessionFallback2d: false,
  webglSupported: true,
  hardwareConcurrency: 8,
  deviceMemory: 8,
  coarsePointer: false,
  viewportWidth: 1280,
}

test('shouldUse3D: bật khi đủ điều kiện, rơi về 2D tĩnh ở MỌI điều kiện loại (mục 3)', () => {
  assert.deepEqual(shouldUse3D(ALL_OK), { use3d: true, reason: 'ok' })
  assert.equal(shouldUse3D({ ...ALL_OK, envEnable3d: false }).use3d, false)
  assert.equal(shouldUse3D({ ...ALL_OK, prefersReducedMotion: true }).use3d, false)
  assert.equal(shouldUse3D({ ...ALL_OK, userReducedMotion: true }).use3d, false)
  assert.equal(shouldUse3D({ ...ALL_OK, userDisabled3d: true }).use3d, false)
  assert.equal(shouldUse3D({ ...ALL_OK, sessionFallback2d: true }).use3d, false)
  assert.equal(shouldUse3D({ ...ALL_OK, webglSupported: false }).use3d, false)
  assert.equal(shouldUse3D({ ...ALL_OK, hardwareConcurrency: 2 }).use3d, false)
  assert.equal(shouldUse3D({ ...ALL_OK, deviceMemory: 2 }).use3d, false)
  assert.equal(shouldUse3D({ ...ALL_OK, coarsePointer: true, viewportWidth: 767 }).use3d, false)
  // Cảm ứng màn lớn hoặc chuột màn nhỏ vẫn đủ điều kiện 3D
  assert.equal(shouldUse3D({ ...ALL_OK, coarsePointer: true, viewportWidth: 800 }).use3d, true)
  assert.equal(shouldUse3D({ ...ALL_OK, coarsePointer: false, viewportWidth: 640 }).use3d, true)
})

test('stepGovernor: có độ trễ chống nhảy, hạ dần dpr → tắt gaze → 15 FPS → rơi về 2D tĩnh', () => {
  let g = initialGovernorState(0)
  // 1 mẫu FPS thấp chưa hạ bậc
  g = stepGovernor(g, 12, 2500)
  assert.equal(g.tier, 0)
  assert.equal(g.lowSamples, 1)
  // Mẫu tốt xóa bộ đếm thấp
  g = stepGovernor(g, 28, 3000)
  assert.equal(g.tier, 0)
  assert.equal(g.lowSamples, 0)
  // 2 mẫu thấp nhưng chưa đủ cooldown → chưa hạ
  g = stepGovernor(g, 12, 500)
  g = stepGovernor(g, 12, 1000)
  assert.equal(g.tier, 0)
  // Đủ cooldown + ≥ 2 mẫu thấp → hạ dần 0 → 1 → 2 → 3 → 4 (fallback2d)
  let t = 5000
  for (const expectedTier of [1, 2, 3, 4] as const) {
    g = stepGovernor(g, 8, t)
    g = stepGovernor(g, 8, t + GOVERNOR_COOLDOWN_MS + 100)
    assert.equal(g.tier, expectedTier)
    t += GOVERNOR_COOLDOWN_MS + 500
  }
  assert.equal(QUALITY_TIERS[1].dpr, 1.0)
  assert.equal(QUALITY_TIERS[2].gazeEnabled, false)
  assert.equal(QUALITY_TIERS[3].targetFps, 15)
  assert.equal(QUALITY_TIERS[4].fallback2d, true)
})

test('clampGaze: kẹp chặt trong ±20° ngang và ±10° dọc; lerp nội suy mượt', () => {
  const high = clampGaze(5, 5)
  const low = clampGaze(-5, -5)
  assert.ok(Math.abs(high.yaw - MAX_GAZE_YAW_RAD) < 1e-9)
  assert.ok(Math.abs(high.pitch - MAX_GAZE_PITCH_RAD) < 1e-9)
  assert.ok(Math.abs(low.yaw + MAX_GAZE_YAW_RAD) < 1e-9)
  assert.ok(Math.abs(low.pitch + MAX_GAZE_PITCH_RAD) < 1e-9)
  assert.equal(clampGaze(0, 0).yaw, 0)
  assert.equal(lerp(0, 10, 0.25), 2.5)
})

test('resolvePose3D: ánh xạ đúng thứ tự ưu tiên sự kiện form và tương tác', () => {
  const base = { authEvent: 'none' as const, passwordFocused: false, idle: false, welcoming: false, bouncing: false }
  assert.equal(resolvePose3D(base), 'idle')
  assert.equal(resolvePose3D({ ...base, welcoming: true }), 'wave')
  assert.equal(resolvePose3D({ ...base, bouncing: true }), 'bounce')
  assert.equal(resolvePose3D({ ...base, idle: true }), 'sleepy')
  assert.equal(resolvePose3D({ ...base, authEvent: 'error' }), 'shake')
  assert.equal(resolvePose3D({ ...base, passwordFocused: true, authEvent: 'error' }), 'cover_eyes')
  assert.equal(resolvePose3D({ ...base, passwordFocused: true, authEvent: 'success' }), 'cheer')
})

test('disposeSceneResources: gọi dispose cho mọi geometry/material/texture và forceContextLoss cho renderer', () => {
  let geoDisposed = 0
  let matDisposed = 0
  let texDisposed = 0
  let rendererDisposed = 0
  let contextLost = 0
  const sharedGeo = { dispose: () => { geoDisposed += 1 } }
  const map = { dispose: () => { texDisposed += 1 } }
  const matA = { dispose: () => { matDisposed += 1 }, map }
  const matB = { dispose: () => { matDisposed += 1 } }
  const scene = {
    traverse(cb: (o: { geometry?: typeof sharedGeo; material?: typeof matA | (typeof matA | typeof matB)[] }) => void) {
      cb({ geometry: sharedGeo, material: matA })
      cb({ geometry: sharedGeo, material: [matA, matB] })
    },
  }
  const renderer = {
    dispose: () => { rendererDisposed += 1 },
    forceContextLoss: () => { contextLost += 1 },
  }
  const res = disposeSceneResources(scene, renderer)
  assert.equal(geoDisposed, 1) // dùng chung chỉ dispose 1 lần
  assert.equal(matDisposed, 2)
  assert.equal(texDisposed, 1)
  assert.equal(rendererDisposed, 1)
  assert.equal(contextLost, 1)
  assert.deepEqual(res, { geometries: 1, materials: 2, contextLost: true })
})
