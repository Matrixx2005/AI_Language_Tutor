/** Logic thuần cho trang placement. Không phụ thuộc React. */
import { tr } from '../i18n.ts'

const CATEGORY_LABELS: Record<string, string> = { grammar: tr('Ngữ pháp'), vocabulary: tr('Từ vựng') }

export function categoryLabel(category: string): string {
  return CATEGORY_LABELS[category] ?? category
}

/** Số câu đã chọn đáp án (bỏ qua câu bỏ trống). */
export function countAnswered(answers: Readonly<Record<string, string | undefined>>, questionIds: readonly string[]): number {
  return questionIds.filter((id) => Boolean(answers[id])).length
}

/** ID câu đầu tiên chưa được chọn đáp án (theo đúng thứ tự đề); null khi đã trả lời đủ. */
export function firstUnansweredId(
  answers: Readonly<Record<string, string | undefined>>,
  questionIds: readonly string[],
): string | null {
  for (const id of questionIds) {
    if (!answers[id]) return id
  }
  return null
}

export interface AttemptSummaryLike {
  attempt_id: string
  status: string
  started_at: string
  completed_at: string | null
}

/** Lượt hoàn thành MỚI NHẤT (theo completed_at, rồi started_at) — chỉ lượt này được "Dùng trình độ này". */
export function latestCompletedId(summaries: readonly AttemptSummaryLike[]): string | null {
  const completed = summaries.filter((s) => s.status === 'completed' && s.completed_at)
  completed.sort((a, b) =>
    (b.completed_at ?? '').localeCompare(a.completed_at ?? '') || b.started_at.localeCompare(a.started_at),
  )
  return completed[0]?.attempt_id ?? null
}

export function inProgressId(summaries: readonly AttemptSummaryLike[]): string | null {
  return summaries.find((s) => s.status === 'in_progress')?.attempt_id ?? null
}

/** Chỉ cho xác nhận ở lượt mới nhất chưa áp dụng. */
export function canApply(attemptId: string, summaries: readonly AttemptSummaryLike[], appliedAt: string | null): boolean {
  return appliedAt === null && latestCompletedId(summaries) === attemptId
}

/** Thanh tiến độ khối (mẫu LamBai): số khối tô theo câu đang làm (`index` tính từ 0). */
export function filledBlocks(index: number, total: number, blocks = 10): number {
  if (total <= 0) return 0
  const current = Math.min(Math.max(index + 1, 1), total)
  return Math.min(blocks, Math.ceil((current * blocks) / total))
}

/** Vòng điểm (mẫu KetQua): độ dài nét xanh trên chu vi vòng tròn bán kính `r`. */
export function ringDash(score: number, maxScore: number, r = 52): { filled: number; circumference: number } {
  const circumference = 2 * Math.PI * r
  const ratio = maxScore > 0 ? Math.min(Math.max(score / maxScore, 0), 1) : 0
  return { filled: Math.round(ratio * circumference), circumference: Math.round(circumference) }
}

/** Vị trí câu đầu tiên chưa trả lời (để nhảy tới trước khi nộp); -1 khi đủ. */
export function firstUnansweredIndex(answers: Readonly<Record<string, string | undefined>>, questionIds: readonly string[]): number {
  const id = firstUnansweredId(answers, questionIds)
  return id === null ? -1 : questionIds.indexOf(id)
}
