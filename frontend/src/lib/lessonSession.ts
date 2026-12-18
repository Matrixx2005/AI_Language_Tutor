/** Tuần 14 – màn làm bài /lesson: logic phiên 5 bài (thuần, test được). Không chấm, không chọn bài: chỉ đếm và tổng kết. */
import type { RetryHintState } from '../hooks/useAttemptFlow'
import type { Attempt } from '../types'
import { resultTone } from './exercises'
import { tr } from '../i18n.ts'

export const LESSON_SIZE = 5

export interface LessonEntry {
  exerciseId: string
  documentId: string | null
  attempt: Attempt
}

/** Lý do phiên dừng trước khi đủ 5 bài. */
export type EndReason = 'complete' | 'no_more' | 'repeat' | 'unavailable'

export interface LessonSummary {
  total: number
  correct: number
  /** Đã chấm, chưa đúng hẳn (gồm cả "gần đúng"). */
  notYet: number
  /** Chờ AI chấm — không tính là chưa đúng. */
  pending: number
}

export function summarize(entries: LessonEntry[]): LessonSummary {
  let correct = 0
  let pending = 0
  for (const e of entries) {
    const tone = resultTone(e.attempt)
    if (tone === 'pending') pending += 1
    else if (tone === 'correct') correct += 1
  }
  return { total: entries.length, correct, pending, notYet: entries.length - correct - pending }
}

/** Ghi kết quả một bài. Bài đã có trong phiên thì cập nhật (ví dụ bài pending vừa chấm xong), không thêm mới. */
export function recordEntry(entries: LessonEntry[], entry: LessonEntry): LessonEntry[] {
  const idx = entries.findIndex((e) => e.exerciseId === entry.exerciseId)
  if (idx === -1) return [...entries, entry]
  const next = entries.slice()
  next[idx] = entry
  return next
}

/** Bài máy chủ vừa đưa có lặp lại bài đã làm trong phiên không. */
export function isRepeat(entries: LessonEntry[], exerciseId: string): boolean {
  return entries.some((e) => e.exerciseId === exerciseId)
}

export function sessionDone(entries: LessonEntry[]): boolean {
  return entries.length >= LESSON_SIZE
}

/** Chủ điểm cho nút "Luyện 5 câu": chủ điểm đang lọc, nếu không thì chủ điểm xuất hiện nhiều nhất trong phiên. */
export function practiceTopic(entries: LessonEntry[], topic: string | null): string | null {
  if (topic) return topic
  const counts = new Map<string, number>()
  for (const e of entries) if (e.documentId) counts.set(e.documentId, (counts.get(e.documentId) ?? 0) + 1)
  let best: string | null = null
  let bestCount = 0
  for (const [doc, n] of counts) if (n > bestCount) { best = doc; bestCount = n }
  return best
}

/** Mã lỗi xuất hiện trong các bài đã chấm chưa đúng, nhiều nhất trước (phần E dùng). */
export function sessionErrorTypes(entries: LessonEntry[]): { code: string; count: number; attemptId: string }[] {
  const out = new Map<string, { code: string; count: number; attemptId: string }>()
  for (const e of entries) {
    const tone = resultTone(e.attempt)
    if (tone === 'pending' || tone === 'correct') continue
    for (const code of e.attempt.error_types ?? []) {
      const cur = out.get(code)
      if (cur) cur.count += 1
      else out.set(code, { code, count: 1, attemptId: e.attempt.attempt_id })
    }
  }
  return [...out.values()].sort((a, b) => b.count - a.count || a.code.localeCompare(b.code))
}

export const END_REASON_TEXT: Record<EndReason, string> = {
  complete: '',
  no_more: tr('Hôm nay đã hết bài phù hợp cho lựa chọn này, nên lượt học dừng sớm.'),
  repeat: tr('Hệ thống không còn bài mới cho lượt này (bài tiếp theo trùng bài vừa làm), nên lượt học dừng sớm.'),
  unavailable: tr('Bài này hiện không mở được.'),
}

/** Đường dẫn cũ /learn?exercise=<id> → /lesson?exercise=<id>. */
export function lessonPathForExercise(exerciseId: string): string {
  return `/lesson?exercise=${encodeURIComponent(exerciseId)}`
}

export function lessonPathForTopic(topic: string): string {
  return `/lesson?topic=${encodeURIComponent(topic)}`
}

// ---------- Lưu phiên vào sessionStorage (quay lại từ /chat, /practice thì tiếp tục đúng chỗ) ----------
// Khóa theo người dùng + chủ điểm (+ bài mở đầu ?exercise=). KHÔNG lưu đáp án: bài làm chỉ giữ mã, trạng thái chấm, đúng/chưa, mã lỗi.

export const SESSION_PREFIX = 'lesson-session:v1:'

export interface StoredLesson {
  /** Ngày (giờ máy) lúc lưu; sang ngày mới thì bỏ. */
  day: string
  entries: LessonEntry[]
  /** Bài đang làm (và kết quả nếu đã nộp). */
  current: { exerciseId: string; attempt: Attempt | null; retry?: StoredRetry | null } | null
  /** Có giá trị = đang ở màn tổng kết. */
  endReason: EndReason | null
}

/** Đang ở giữa luồng thử lại: lần thử kế tiếp + gợi ý đang hiện (gợi ý, không phải đáp án). */
export interface StoredRetry { attemptIndex: number; hint: RetryHintState }

export function sessionKey(userId: string, topic: string | null, exercise: string | null): string {
  return `${SESSION_PREFIX}${userId}:${topic ?? ''}:${exercise ?? ''}`
}

export function localDay(d: Date = new Date()): string {
  const pad = (n: number) => String(n).padStart(2, '0')
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`
}

/** Bỏ đáp án, lời giải, nhận xét: chỉ giữ thứ cần cho tiến độ và tổng kết. */
export function slimAttempt(a: Attempt): Attempt {
  return {
    attempt_id: a.attempt_id, exercise_id: a.exercise_id, grading_status: a.grading_status, graded_by: a.graded_by,
    is_correct: a.is_correct, score: a.score, error_types: [...(a.error_types ?? [])], created_at: a.created_at,
    feedback: {}, answer: {}, solution: null,
  }
}

function storage(): Storage | null {
  try { return typeof window !== 'undefined' ? window.sessionStorage : null } catch { return null }
}

export function saveLesson(key: string, data: Omit<StoredLesson, 'day'>, day: string = localDay()): void {
  try {
    const slim: StoredLesson = {
      day,
      entries: data.entries.map((e) => ({ ...e, attempt: slimAttempt(e.attempt) })),
      current: data.current ? {
        exerciseId: data.current.exerciseId,
        attempt: data.current.attempt ? slimAttempt(data.current.attempt) : null,
        retry: !data.current.attempt && data.current.retry ? { attemptIndex: data.current.retry.attemptIndex, hint: { ...data.current.retry.hint } } : null,
      } : null,
      endReason: data.endReason,
    }
    storage()?.setItem(key, JSON.stringify(slim))
  } catch { /* hết chỗ / bị chặn: bỏ qua, lượt học vẫn chạy */ }
}

export function loadLesson(key: string, day: string = localDay()): StoredLesson | null {
  try {
    const raw = storage()?.getItem(key)
    if (!raw) return null
    const data = JSON.parse(raw) as StoredLesson
    if (!data || data.day !== day || !Array.isArray(data.entries)) { storage()?.removeItem(key); return null }
    return data
  } catch {
    try { storage()?.removeItem(key) } catch { /* bỏ qua */ }
    return null
  }
}

export function clearLesson(key: string): void {
  try { storage()?.removeItem(key) } catch { /* bỏ qua */ }
}

/** Đăng xuất / xóa tài khoản: xóa mọi lượt học đã lưu trong tab này. */
export function clearAllLessons(): void {
  try {
    const s = storage()
    if (!s) return
    const keys: string[] = []
    for (let i = 0; i < s.length; i += 1) { const k = s.key(i); if (k?.startsWith(SESSION_PREFIX)) keys.push(k) }
    keys.forEach((k) => s.removeItem(k))
  } catch { /* bỏ qua */ }
}
