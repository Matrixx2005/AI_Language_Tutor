/**
 * Logic THUẦN cho nhân vật 3D Rùa Bảo ở trang chưa đăng nhập (Tuần 8 UI).
 * KHÔNG import three/@react-three/fiber để chạy TRƯỚC khi tải động 3D và kiểm thử trực tiếp bằng node:test.
 */
import { isLowEndDevice } from './mascot.ts'

// ---------- 1. Quyết định dùng 3D hay 2D tĩnh ----------

export interface Mascot3DDecisionInputs {
  envEnable3d: boolean
  prefersReducedMotion: boolean
  userReducedMotion: boolean
  userDisabled3d: boolean
  sessionFallback2d: boolean
  webglSupported: boolean
  hardwareConcurrency?: number
  deviceMemory?: number
  coarsePointer: boolean
  viewportWidth: number
}

export type FallbackReason =
  | 'ok'
  | 'env_disabled'
  | 'reduced_motion'
  | 'user_disabled'
  | 'session_fallback'
  | 'no_webgl'
  | 'low_end_device'
  | 'small_touch_screen'

export interface Mascot3DDecision {
  use3d: boolean
  reason: FallbackReason
}

/** Chạy TRƯỚC khi import động three. Bất kỳ điều kiện loại nào đúng → dùng 2D tĩnh, không tải three. */
export function shouldUse3D(input: Mascot3DDecisionInputs): Mascot3DDecision {
  if (!input.envEnable3d) return { use3d: false, reason: 'env_disabled' }
  if (input.prefersReducedMotion || input.userReducedMotion) return { use3d: false, reason: 'reduced_motion' }
  if (input.userDisabled3d) return { use3d: false, reason: 'user_disabled' }
  if (input.sessionFallback2d) return { use3d: false, reason: 'session_fallback' }
  if (!input.webglSupported) return { use3d: false, reason: 'no_webgl' }
  if (isLowEndDevice({ hardwareConcurrency: input.hardwareConcurrency, deviceMemory: input.deviceMemory })) {
    return { use3d: false, reason: 'low_end_device' }
  }
  if (input.coarsePointer && input.viewportWidth < 768) {
    return { use3d: false, reason: 'small_touch_screen' }
  }
  return { use3d: true, reason: 'ok' }
}

/** Kiểm tra hỗ trợ WebGL an toàn (dùng canvas tạm rồi giải phóng ngay). */
export function detectWebGLSupport(): boolean {
  try {
    if (typeof document === 'undefined') return false
    const canvas = document.createElement('canvas')
    const gl = canvas.getContext('webgl2') || canvas.getContext('webgl')
    if (!gl) return false
    const lose = (gl as WebGLRenderingContext).getExtension?.('WEBGL_lose_context')
    lose?.loseContext()
    return true
  } catch {
    return false
  }
}

// ---------- 2. Bộ điều tiết hiệu năng (có độ trễ chống nhảy qua lại) ----------

export type QualityTier = 0 | 1 | 2 | 3 | 4

export interface QualityConfig {
  tier: QualityTier
  dpr: number
  gazeEnabled: boolean
  targetFps: number
  antialias: boolean
  fallback2d: boolean
}

export const QUALITY_TIERS: readonly QualityConfig[] = [
  { tier: 0, dpr: 1.25, gazeEnabled: true, targetFps: 30, antialias: true, fallback2d: false },
  { tier: 1, dpr: 1.0, gazeEnabled: true, targetFps: 30, antialias: false, fallback2d: false },
  { tier: 2, dpr: 1.0, gazeEnabled: false, targetFps: 30, antialias: false, fallback2d: false },
  { tier: 3, dpr: 1.0, gazeEnabled: false, targetFps: 15, antialias: false, fallback2d: false },
  { tier: 4, dpr: 1.0, gazeEnabled: false, targetFps: 0, antialias: false, fallback2d: true },
] as const

export interface GovernorState {
  tier: QualityTier
  lowSamples: number
  lastChangeMs: number
}

export const GOVERNOR_HYSTERESIS_SAMPLES = 2
export const GOVERNOR_COOLDOWN_MS = 2000

export function initialGovernorState(nowMs = 0): GovernorState {
  return { tier: 0, lowSamples: 0, lastChangeMs: nowMs }
}

/**
 * Hạ bậc chất lượng khi FPS thấp liên tiếp (≥ 2 mẫu) và đã qua thời gian trễ (2 s):
 * 0 (dpr 1.25, gaze, 30fps) → 1 (dpr 1.0) → 2 (tắt gaze) → 3 (15fps) → 4 (rơi về 2D tĩnh).
 */
export function stepGovernor(state: GovernorState, measuredFps: number, nowMs: number): GovernorState {
  if (state.tier >= 4) return state
  const current = QUALITY_TIERS[state.tier]
  const lowThreshold = current.targetFps <= 15 ? 10 : 18
  if (measuredFps >= lowThreshold) {
    return state.lowSamples === 0 ? state : { ...state, lowSamples: 0 }
  }
  const lowSamples = state.lowSamples + 1
  if (lowSamples < GOVERNOR_HYSTERESIS_SAMPLES || nowMs - state.lastChangeMs < GOVERNOR_COOLDOWN_MS) {
    return { ...state, lowSamples }
  }
  const nextTier = Math.min(4, state.tier + 1) as QualityTier
  return { tier: nextTier, lowSamples: 0, lastChangeMs: nowMs }
}

// ---------- 3. Giới hạn góc nhìn theo con trỏ ----------

export const MAX_GAZE_YAW_DEG = 20
export const MAX_GAZE_PITCH_DEG = 10
const DEG2RAD = Math.PI / 180
export const MAX_GAZE_YAW_RAD = MAX_GAZE_YAW_DEG * DEG2RAD
export const MAX_GAZE_PITCH_RAD = MAX_GAZE_PITCH_DEG * DEG2RAD

export function clamp(value: number, min: number, max: number): number {
  return Math.max(min, Math.min(max, value))
}

/** Nhận tọa độ chuẩn hóa [-1..1] (hoặc vượt biên) → góc nhìn bị kẹp chặt trong ±20° ngang, ±10° dọc. */
export function clampGaze(normX: number, normY: number): { yaw: number; pitch: number } {
  const yaw = clamp(normX * MAX_GAZE_YAW_RAD, -MAX_GAZE_YAW_RAD, MAX_GAZE_YAW_RAD)
  const pitch = clamp(normY * MAX_GAZE_PITCH_RAD, -MAX_GAZE_PITCH_RAD, MAX_GAZE_PITCH_RAD)
  return { yaw, pitch }
}

export function lerp(current: number, target: number, alpha: number): number {
  return current + (target - current) * clamp(alpha, 0, 1)
}

// ---------- 4. Máy trạng thái tư thế theo sự kiện form ----------

export type Pose3D = 'idle' | 'wave' | 'bounce' | 'cover_eyes' | 'shake' | 'cheer' | 'sleepy'

export interface PoseInputs {
  authEvent: 'none' | 'error' | 'success'
  passwordFocused: boolean
  idle: boolean
  welcoming: boolean
  bouncing: boolean
}

export const WAVE_MS = 1100 // ≤ 1,2 s
export const BOUNCE_MS = 550 // ≤ 600 ms
export const COVER_TRANSITION_MS = 260 // ≤ 300 ms
export const SHAKE_MS = 550 // ≤ 600 ms
export const CHEER_MS = 600 // ≤ 700 ms
export const IDLE_DRAW_PAUSE_MS = 3000 // tạm dừng vòng vẽ khi rảnh > 3 s
export const BREATHE_PERIOD_S = 4.0
export const BREATHE_AMPLITUDE = 0.025 // 2,5% (trong khoảng 2–3%)

/** Ưu tiên: thành công (cheer) > che mắt khi gõ mật khẩu > lỗi (shake) > chào (wave) > nhún (bounce) > buồn ngủ (sleepy) > nghỉ (idle). */
export function resolvePose3D(inputs: PoseInputs): Pose3D {
  if (inputs.authEvent === 'success') return 'cheer'
  if (inputs.passwordFocused) return 'cover_eyes'
  if (inputs.authEvent === 'error') return 'shake'
  if (inputs.welcoming) return 'wave'
  if (inputs.bouncing) return 'bounce'
  if (inputs.idle) return 'sleepy'
  return 'idle'
}

// ---------- 5. Dọn dẹp tài nguyên WebGL khi unmount ----------

export interface Disposable {
  dispose: () => void
}

export interface DisposableMaterial extends Disposable {
  map?: Disposable | null
  emissiveMap?: Disposable | null
}

export interface DisposableMeshLike {
  geometry?: Disposable
  material?: DisposableMaterial | DisposableMaterial[]
}

export interface DisposableSceneLike {
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  traverse: (cb: (obj: any) => void) => void
}

export interface DisposableRendererLike {
  dispose: () => void
  forceContextLoss?: () => void
}

/** Giải phóng toàn bộ geometry, material, renderer và mất WebGL context để không còn context nào sau khi rời trang. */
export function disposeSceneResources(
  scene: DisposableSceneLike | null | undefined,
  renderer: DisposableRendererLike | null | undefined,
): { geometries: number; materials: number; contextLost: boolean } {
  const seenGeo = new Set<Disposable>()
  const seenMat = new Set<DisposableMaterial>()

  scene?.traverse((obj) => {
    if (obj.geometry && !seenGeo.has(obj.geometry)) {
      seenGeo.add(obj.geometry)
      obj.geometry.dispose()
    }
    const mats = Array.isArray(obj.material) ? obj.material : obj.material ? [obj.material] : []
    for (const m of mats) {
      if (!seenMat.has(m)) {
        seenMat.add(m)
        m.map?.dispose()
        m.emissiveMap?.dispose()
        m.dispose()
      }
    }
  })

  let contextLost = false
  if (renderer) {
    renderer.dispose()
    if (typeof renderer.forceContextLoss === 'function') {
      renderer.forceContextLoss()
      contextLost = true
    }
  }
  return { geometries: seenGeo.size, materials: seenMat.size, contextLost }
}

/** Ngân sách cảnh 3D (được kiểm trong test và in vào tài liệu). */
export const SCENE_BUDGET = {
  maxTriangles: 6000,
  maxDrawCalls: 15,
  maxDpr: 1.25,
  maxFps: 30,
} as const
