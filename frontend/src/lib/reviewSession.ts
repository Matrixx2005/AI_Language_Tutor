/** Phần thuần của Ôn tập (bản gộp mục 7): gom thẻ, xếp hàng một lượt ôn, đếm hộp. Lịch ôn do máy chủ quyết định. */
import type { Exercise, VocabCard, VocabWordRow } from '../types'

/** Báo cho thanh điều hướng cập nhật huy hiệu số bài ôn. */
export function notifyReviewChanged() {
  window.dispatchEvent(new Event('review-changed'))
}

export type ReviewCard =
  | { kind: 'word'; id: string; word: VocabCard }
  | { kind: 'error'; id: string; exercise: Exercise }

export type Rating = 'forgot' | 'near' | 'known'
/** `pending`: bài đã nộp nhưng máy chủ chưa chấm xong — không tính là nhớ hay quên. */
export type Outcome = Rating | 'pending'

export interface SessionState {
  queue: ReviewCard[]
  total: number
  /** Thẻ từng được chọn "Gần nhớ" trong lượt này. */
  near: string[]
  counts: Record<Outcome, number>
}

export function startSession(words: VocabCard[], exercises: Exercise[]): SessionState {
  const queue: ReviewCard[] = [
    ...words.map((word): ReviewCard => ({ kind: 'word', id: `w:${word.word}`, word })),
    ...exercises.map((exercise): ReviewCard => ({ kind: 'error', id: `e:${exercise.exercise_id}`, exercise })),
  ]
  return { queue, total: queue.length, near: [], counts: { forgot: 0, near: 0, known: 0, pending: 0 } }
}

/**
 * Ghi kết quả thẻ đầu hàng. "Gần nhớ" → thẻ quay lại cuối lượt (chưa đổi lịch); các mức khác → thẻ xong.
 * Thẻ từng "Gần nhớ" rồi mới nhớ được đếm vào "Gần nhớ". Mỗi thẻ chỉ đếm một lần nên tổng luôn bằng số thẻ.
 */
export function rate(s: SessionState, outcome: Outcome): SessionState {
  const [card, ...rest] = s.queue
  if (!card) return s
  if (outcome === 'near') return { ...s, queue: [...rest, card], near: s.near.includes(card.id) ? s.near : [...s.near, card.id] }
  const key: Outcome = outcome === 'known' && s.near.includes(card.id) ? 'near' : outcome
  return { ...s, queue: rest, counts: { ...s.counts, [key]: s.counts[key] + 1 } }
}

export const doneCount = (s: SessionState): number => s.total - s.queue.length

/** Số hộp Leitner của lịch ôn (nhãn "Hộp n/5" đã dùng ở kết quả bài). */
export const BOX_COUNT = 5

/** Số từ đang ở mỗi hộp 1–5 và số từ đã học xong (không còn lịch ôn). Từ chưa học không tính. */
export function boxCounts(words: VocabWordRow[]): { boxes: number[]; done: number } {
  const boxes = Array<number>(BOX_COUNT).fill(0)
  let done = 0
  for (const w of words) {
    if (w.status === 'new') continue
    if (!w.due_at) done += 1
    else if (w.box >= 1 && w.box <= BOX_COUNT) boxes[w.box - 1] += 1
  }
  return { boxes, done }
}

/** Từ đến hạn đúng ngày mai theo ngày của máy người học. */
export function isDueTomorrow(word: VocabWordRow, now: Date = new Date()): boolean {
  if (!word.due_at || word.due_today) return false
  const due = new Date(word.due_at)
  const t = new Date(now.getFullYear(), now.getMonth(), now.getDate() + 1)
  return due.getFullYear() === t.getFullYear() && due.getMonth() === t.getMonth() && due.getDate() === t.getDate()
}

/** Nội dung chưa được người duyệt (từ người học tự lưu thì không cần duyệt). */
export function isTrial(reviewStatus: string | null | undefined): boolean {
  return reviewStatus !== 'approved' && reviewStatus !== 'own'
}
