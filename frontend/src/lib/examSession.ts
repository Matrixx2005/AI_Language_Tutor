/**
 * Đề luyện (thuần, test được): đồng hồ thi thử có giờ, câu đánh dấu xem lại, so điểm với lần trước.
 * Mốc hết giờ do máy chủ giữ (deadline_at); máy người học chỉ đếm ngược để hiện và tự nộp đúng lúc.
 */
import { tr } from '../i18n.ts'

/** "09:05", "1:02:03". */
export function clockText(seconds: number): string {
  const s = Math.max(0, Math.floor(seconds))
  const pad = (n: number) => String(n).padStart(2, '0')
  const h = Math.floor(s / 3600)
  const m = Math.floor((s % 3600) / 60)
  return h > 0 ? `${h}:${pad(m)}:${pad(s % 60)}` : `${pad(m)}:${pad(s % 60)}`
}

/** Chênh lệch (ms) cần cộng vào Date.now() để ra giờ máy chủ. Máy người học chạy nhanh/chậm vẫn đếm đúng mốc. */
export function clockOffset(serverNow: string | null | undefined, clientNow: number = Date.now()): number {
  const at = serverNow ? Date.parse(serverNow) : Number.NaN
  return Number.isNaN(at) ? 0 : at - clientNow
}

/** Mốc nhắc giờ cho trình đọc màn hình (giây còn lại). Chỉ báo lúc vừa vượt mốc, không đọc từng giây. */
const ALERTS = [300, 60] as const

export function crossedAlert(before: number | null, now: number): string | null {
  if (before === null) return null
  const mark = ALERTS.find((t) => before > t && now <= t)
  return mark === undefined ? null : tr('Còn {0} phút', mark / 60)
}

// ---------- Câu đánh dấu xem lại: chỉ là ghi chú trên máy này, không ảnh hưởng điểm ----------

const FLAG_PREFIX = 'alt_exam_flags_'

export function loadFlags(attemptId: string): string[] {
  try {
    const value: unknown = JSON.parse(globalThis.localStorage?.getItem(FLAG_PREFIX + attemptId) ?? '[]')
    return Array.isArray(value) ? value.filter((x): x is string => typeof x === 'string') : []
  } catch {
    return []
  }
}

export function saveFlags(attemptId: string, ids: readonly string[]): void {
  try {
    if (ids.length > 0) globalThis.localStorage?.setItem(FLAG_PREFIX + attemptId, JSON.stringify(ids))
    else globalThis.localStorage?.removeItem(FLAG_PREFIX + attemptId)
  } catch {
    // Bị chặn lưu trữ: đánh dấu chỉ còn trong lần mở trang này.
  }
}

export function toggled(ids: readonly string[], id: string): string[] {
  return ids.includes(id) ? ids.filter((x) => x !== id) : [...ids, id]
}

/** Vị trí câu đầu tiên trong `wanted` theo thứ tự đề; -1 nếu không có. */
export function firstIndexIn(questionIds: readonly string[], wanted: readonly string[]): number {
  const set = new Set(wanted)
  return questionIds.findIndex((id) => set.has(id))
}

/** Câu nói về điểm so với lần làm cả đề trước. Giọng khích lệ, không chê. */
export function scoreChange(score: number, previous: { score: number } | null): string | null {
  if (!previous) return null
  const diff = score - previous.score
  if (diff > 0) return tr('Hơn lần trước {0} câu đúng.', diff)
  if (diff === 0) return tr('Bằng lần trước.')
  return tr('Lần này ít hơn {0} câu đúng. Ôn phần gợi ý rồi thử lại nhé.', -diff)
}
