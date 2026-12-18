/**
 * Chào mừng + kiểm tra đầu vào (mẫu B + C). Logic thuần, không import, để chạy được bằng node --test.
 * Không có trường nào mới trên máy chủ: "đã ẩn lời nhắc" lưu trong localStorage theo user_id.
 */
import { tr } from '../i18n.ts'

export type AgeGroupLike = 'child' | 'teen' | 'adult' | null | undefined

/** Màn chào mừng và thẻ nhắc chỉ dành cho người lớn/teen; nhóm bé giữ luồng cũ. */
export function onboardingEnabled(ageGroup: AgeGroupLike): boolean {
  return ageGroup !== 'child'
}

/** Đích sau khi đăng ký (người dùng đăng nhập xong sẽ tới đây). */
export function afterRegisterPath(ageGroup: AgeGroupLike): string {
  return onboardingEnabled(ageGroup) ? '/welcome' : '/buddy'
}

/** Câu ví dụ trên thẻ chọn bậc (mẫu Main). Bậc lạ: không có ví dụ. */
export const LEVEL_EXAMPLES: Record<string, string> = {
  A1: 'I am a student.',
  A2: 'I visited Hue last year.',
  B1: 'If I have time, I will join you.',
}

/** Nhãn ngắn trên thẻ chọn bậc (mẫu Main); bậc lạ dùng tên tiếng Việt trong cấu hình ngôn ngữ. */
export const LEVEL_SHORT_LABELS: Record<string, string> = {
  A1: tr('Mới bắt đầu'),
  A2: tr('Giao tiếp đơn giản'),
  B1: tr('Khá tự tin'),
}

export const UNKNOWN_LEVEL = '?'

/** /welcome có 5 bước: 1 bậc · 2 mục tiêu · 3 mỗi ngày · 4 riêng tư · (/buddy?first=1) · 5 mời làm bài. */
export const WELCOME_STEPS = 5

export function welcomeStep(raw: string | null): number {
  const n = Number(raw)
  return Number.isInteger(n) && n >= 1 && n <= WELCOME_STEPS ? n : 1
}

/** Không cho mở bước chưa tới (vd. gõ ?step=5 khi mới bắt đầu); tải lại trang thì giữ nguyên bước đang ở. */
export function allowedStep(requested: number, reached: number): number {
  return Math.min(requested, Math.max(1, reached))
}

/** Mục tiêu (mẫu MucTieu). Lưu vào learning_goal (chữ tự do sẵn có) bằng nhãn tiếng Việt. */
export const GOAL_OPTIONS = [
  { label: tr('Giao tiếp'), hint: tr('hằng ngày') },
  { label: tr('Du lịch'), hint: tr('hỏi đường, gọi món') },
  { label: tr('Học ở trường'), hint: tr('ngữ pháp, bài thi') },
  { label: tr('Công việc'), hint: tr('email, họp ngắn') },
] as const

/** Mục tiêu mỗi ngày (mẫu MoiNgay). Lưu vào daily_goal (1–50). */
export const DAILY_OPTIONS = [
  { value: 5, label: tr('Nhẹ nhàng') },
  { value: 10, label: tr('Đều đặn') },
  { value: 20, label: tr('Quyết tâm') },
] as const

/** Lựa chọn người dùng đã CHẠM vào trong lượt chào mừng này (chưa chạm = không ghi đè giá trị cũ). */
export interface WelcomeChoices {
  level?: string
  goal?: string
  daily?: number
  privacyRead?: boolean
  /** Bước xa nhất đã được phép mở. */
  reached: number
}

const WIZARD_KEY = 'alt_welcome_choices'

export function readChoices(userId: string): WelcomeChoices {
  try {
    const raw = globalThis.sessionStorage?.getItem(`${WIZARD_KEY}:${userId}`)
    const parsed = raw ? (JSON.parse(raw) as Partial<WelcomeChoices>) : {}
    const out: WelcomeChoices = { reached: Number.isInteger(parsed.reached) ? Math.min(Math.max(parsed.reached as number, 1), WELCOME_STEPS) : 1 }
    if (typeof parsed.level === 'string') out.level = parsed.level
    if (typeof parsed.goal === 'string') out.goal = parsed.goal
    if (typeof parsed.daily === 'number') out.daily = parsed.daily
    if (parsed.privacyRead === true) out.privacyRead = true
    return out
  } catch {
    return { reached: 1 }
  }
}

export function saveChoices(userId: string, next: WelcomeChoices): void {
  try {
    globalThis.sessionStorage?.setItem(`${WIZARD_KEY}:${userId}`, JSON.stringify(next))
  } catch {
    // sessionStorage bị chặn: vẫn đi tiếp được, chỉ mất khả năng giữ bước khi tải lại
  }
}

interface ProfileLike {
  current_level_code: string
  learning_goal: string | null
  daily_goal?: number
}

/** Những gì cần PATCH /profile/me: chỉ trường người dùng đã chọn và khác giá trị hiện có. */
export function profilePatch(choices: WelcomeChoices, profile: ProfileLike): { current_level_code?: string; learning_goal?: string; daily_goal?: number } {
  const patch: { current_level_code?: string; learning_goal?: string; daily_goal?: number } = {}
  if (choices.level && choices.level !== UNKNOWN_LEVEL && choices.level !== profile.current_level_code) patch.current_level_code = choices.level
  if (choices.goal && choices.goal !== profile.learning_goal) patch.learning_goal = choices.goal
  if (choices.daily && choices.daily !== profile.daily_goal) patch.daily_goal = choices.daily
  return patch
}

/** 3 thẻ tóm tắt ở mẫu B: lựa chọn vừa chọn; chưa chọn thì giá trị đang dùng; không có gì thì bỏ thẻ đó. */
export function summaryChips(choices: WelcomeChoices, profile: ProfileLike): string[] {
  const chips: string[] = []
  const level = choices.level ?? profile.current_level_code
  chips.push(level === UNKNOWN_LEVEL ? tr('Chưa biết trình độ') : tr('Trình độ {0}', level))
  const goal = choices.goal ?? profile.learning_goal
  if (goal) chips.push(goal)
  const daily = choices.daily ?? profile.daily_goal
  if (daily) chips.push(tr('{0} bài/ngày', daily))
  return chips
}

interface AttemptLike {
  status: string
}

const DISMISS_KEY = 'alt_placement_reminder_dismissed'

function dismissedIds(): string[] {
  try {
    const raw = globalThis.localStorage?.getItem(DISMISS_KEY)
    const parsed: unknown = raw ? JSON.parse(raw) : []
    return Array.isArray(parsed) ? parsed.filter((x): x is string => typeof x === 'string') : []
  } catch {
    return []
  }
}

export function isReminderDismissed(userId: string): boolean {
  return dismissedIds().includes(userId)
}

export function dismissReminder(userId: string): void {
  const ids = dismissedIds()
  if (ids.includes(userId)) return
  try {
    globalThis.localStorage?.setItem(DISMISS_KEY, JSON.stringify([...ids, userId].slice(-20)))
  } catch {
    // localStorage bị chặn: chỉ ẩn trong lần xem này
  }
}

/** Thẻ "Mình chưa biết trình độ của bạn": người lớn/teen, chưa có lượt kiểm tra nào hoàn thành (dù có dùng kết quả hay giữ mức cũ), chưa ẩn. */
export function shouldShowReminder(ageGroup: AgeGroupLike, attempts: readonly AttemptLike[], dismissed: boolean): boolean {
  if (!onboardingEnabled(ageGroup) || dismissed) return false
  return !attempts.some((a) => a.status === 'completed')
}
