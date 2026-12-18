/**
 * Logic THUẦN của nhân vật Rùa Bảo (Tuần 8 UI). Không phụ thuộc React/DOM — test bằng node:test.
 * Rùa Bảo là thiết kế nguyên bản của dự án.
 */
import { tr } from '../i18n.ts'

export type Expression = 'idle' | 'happy' | 'think' | 'oops' | 'sleepy' | 'cover_eyes'
export type MascotEvent =
  | 'thinking'
  | 'answer_correct'
  | 'answer_wrong'
  | 'level_up'
  | 'review_due'
  | 'idle'
  | 'idle_long'
  | 'auth_focus_password'
  | 'auth_error'
  | 'auth_success'
  | 'auth_idle'

export interface MascotState {
  expression: Expression
  /** Phản ứng chạy ĐÚNG 1 lần (≤ 700 ms) rồi về idle; null = không phản ứng. */
  reaction: 'hop' | 'tilt' | 'nod' | null
  /** Bong bóng lời thoại ngắn (tùy chọn). */
  bubble: string | null
}

/** MascotDirector: sự kiện → biểu cảm + phản ứng + lời nhắc. */
export function directMascot(event: MascotEvent, context: { dueCount?: number } = {}): MascotState {
  switch (event) {
    case 'thinking':
      return { expression: 'think', reaction: 'nod', bubble: tr('Để mình xem nào…') }
    case 'answer_correct':
      return { expression: 'happy', reaction: 'hop', bubble: tr('Giỏi lắm!') }
    case 'answer_wrong':
      // Thân thiện, không trừng phạt.
      return { expression: 'oops', reaction: 'tilt', bubble: tr('Suýt đúng rồi, mình xem lại nhé!') }
    case 'level_up':
      return { expression: 'happy', reaction: 'hop', bubble: tr('Bạn tiến bộ rồi đó!') }
    case 'review_due': {
      const n = context.dueCount ?? 0
      return { expression: 'idle', reaction: null, bubble: n > 0 ? tr('Có {0} bài cần ôn hôm nay.', n) : null }
    }
    case 'idle_long':
      return { expression: 'sleepy', reaction: null, bubble: null }
    case 'auth_focus_password':
      // Che mắt khi nhập mật khẩu: đổi biểu cảm tức thì, KHÔNG hoạt ảnh lặp.
      return { expression: 'cover_eyes', reaction: null, bubble: tr('Mình che mắt đây, bạn cứ nhập nhé!') }
    case 'auth_error':
      return { expression: 'oops', reaction: 'tilt', bubble: tr('Ôi, mình kiểm tra lại thông tin nhé!') }
    case 'auth_success':
      return { expression: 'happy', reaction: 'hop', bubble: tr('Chào mừng bạn vào học!') }
    case 'auth_idle':
      return { expression: 'sleepy', reaction: null, bubble: tr('Mình chờ bạn ở đây nhé…') }
    case 'idle':
    default:
      return { expression: 'idle', reaction: null, bubble: null }
  }
}

/** Sau bao lâu không tương tác thì Rùa Bảo buồn ngủ. */
export const IDLE_LONG_MS = 60_000
export const REACTION_MS = 600 // trong khoảng 400–700 ms

// ---------- Bật/tắt chuyển động lặp ----------

export interface MotionInputs {
  prefersReducedMotion: boolean
  documentHidden: boolean
  inViewport: boolean
  userReducedMotion: boolean
  lowEndDevice: boolean
}

/** Chuyển động LẶP (thở, chớp mắt) chỉ chạy khi KHÔNG có lý do nào để tắt. */
export function loopMotionAllowed(m: MotionInputs): boolean {
  return !m.prefersReducedMotion && !m.documentHidden && m.inViewport && !m.userReducedMotion && !m.lowEndDevice
}

/** Phản ứng một lần: tắt khi người dùng/hệ điều hành muốn giảm chuyển động hoặc máy yếu (vẫn đổi biểu cảm tức thì). */
export function reactionAllowed(m: Pick<MotionInputs, 'prefersReducedMotion' | 'userReducedMotion' | 'lowEndDevice'>): boolean {
  return !m.prefersReducedMotion && !m.userReducedMotion && !m.lowEndDevice
}

/** Máy yếu: ≤ 2 nhân CPU hoặc ≤ 2 GB RAM (deviceMemory chỉ có trên trình duyệt Chromium; thiếu thì bỏ qua). */
export function isLowEndDevice(nav: { hardwareConcurrency?: number; deviceMemory?: number }): boolean {
  const cores = nav.hardwareConcurrency
  const memory = nav.deviceMemory
  return (typeof cores === 'number' && cores > 0 && cores <= 2) || (typeof memory === 'number' && memory > 0 && memory <= 2)
}

// ---------- Chớp mắt tất định ----------

export const BLINK_MIN_MS = 3000
export const BLINK_MAX_MS = 6000

/** PRNG mulberry32: cùng hạt giống → cùng dãy (để test được). */
export function mulberry32(seed: number): () => number {
  let a = seed >>> 0
  return () => {
    a = (a + 0x6d2b79f5) >>> 0
    let t = a
    t = Math.imul(t ^ (t >>> 15), t | 1)
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61)
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296
  }
}

/** Bộ sinh khoảng chờ giữa hai lần chớp mắt, trong [3 s, 6 s]. */
export function blinkScheduler(seed: number): () => number {
  const rand = mulberry32(seed)
  return () => Math.round(BLINK_MIN_MS + rand() * (BLINK_MAX_MS - BLINK_MIN_MS))
}

// ---------- Quy tắc CSS nhẹ (dùng trong test quét file CSS) ----------

/** Thuộc tính duy nhất được phép animate/transition trong CSS của nhân vật. */
export const ALLOWED_ANIMATED_PROPERTIES = ['transform', 'opacity'] as const
export const MAX_WILL_CHANGE_GROUPS = 3
