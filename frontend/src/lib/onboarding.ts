/**
 * Chào mừng + kiểm tra đầu vào (mẫu B + C). Logic thuần, không import, để chạy được bằng node --test.
 * Không có trường nào mới trên máy chủ: "đã ẩn lời nhắc" lưu trong localStorage theo user_id.
 */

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
  A1: 'Mới bắt đầu',
  A2: 'Giao tiếp đơn giản',
  B1: 'Khá tự tin',
}

export const UNKNOWN_LEVEL = '?'

/** Bước của /welcome: 1 = chọn bậc, 3 = mời làm bài (bước 2 là /buddy). */
export function welcomeStep(raw: string | null): 1 | 3 {
  return raw === '3' ? 3 : 1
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
