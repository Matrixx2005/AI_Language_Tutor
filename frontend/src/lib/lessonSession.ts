/** Tuần 14 – màn làm bài /lesson: logic phiên 5 bài (thuần, test được). Không chấm, không chọn bài: chỉ đếm và tổng kết. */
import type { Attempt } from '../types'
import { resultTone } from './exercises'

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
  no_more: 'Hôm nay đã hết bài phù hợp cho lựa chọn này, nên lượt học dừng sớm.',
  repeat: 'Hệ thống không còn bài mới cho lượt này (bài tiếp theo trùng bài vừa làm), nên lượt học dừng sớm.',
  unavailable: 'Bài này hiện không mở được.',
}

/** Đường dẫn cũ /learn?exercise=<id> → /lesson?exercise=<id>. */
export function lessonPathForExercise(exerciseId: string): string {
  return `/lesson?exercise=${encodeURIComponent(exerciseId)}`
}

export function lessonPathForTopic(topic: string): string {
  return `/lesson?topic=${encodeURIComponent(topic)}`
}
