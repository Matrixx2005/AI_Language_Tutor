/** Logic thuần cho trình chạy bài tập và ôn tập (Tuần 7A). Không phụ thuộc React. */
import type { Attempt, ExerciseType, ReasonCode, ReviewResult } from '../types'
import { tr } from '../i18n.ts'

export const TYPE_LABELS: Record<ExerciseType, string> = {
  mcq: tr('Trắc nghiệm'),
  cloze: tr('Điền vào chỗ trống'),
  error_correction: tr('Sửa lỗi'),
  reorder: tr('Sắp xếp câu'),
  translate_vi_en: tr('Dịch sang tiếng Anh'),
  true_false: tr('Đúng hay Sai'),
  match_pairs: tr('Nối cặp từ'),
  listen_choose: tr('Nghe và chọn'),
  word_order_kids: tr('Xếp khối thành câu'),
  fix_the_sentence: tr('Bấm từ cần sửa'),
}

export const TYPE_HINTS: Record<ExerciseType, string> = {
  mcq: tr('Chọn một đáp án. Phím 1–4 để chọn nhanh.'),
  cloze: tr('Gõ từ còn thiếu vào chỗ trống.'),
  error_correction: tr('Viết lại cả câu sau khi đã sửa lỗi.'),
  reorder: tr('Bấm lần lượt các từ để ghép thành câu đúng.'),
  translate_vi_en: tr('Dịch câu sang tiếng Anh. Bài này do AI chấm nên có thể mất vài giây.'),
  true_false: tr('Đọc câu và chọn Đúng hoặc Sai.'),
  match_pairs: tr('Bấm một từ tiếng Anh rồi bấm nghĩa tiếng Việt tương ứng để nối cặp.'),
  listen_choose: tr('Bấm nghe rồi chọn đáp án đúng. Nếu máy chưa có giọng đọc, hệ thống sẽ hiện chữ.'),
  word_order_kids: tr('Bấm từng khối từ theo đúng thứ tự để ghép thành câu hoàn chỉnh.'),
  fix_the_sentence: tr('Bấm vào từ chưa đúng trong câu và chọn từ thay thế phù hợp.'),
}

/** Dạng bài có thể cần AI chấm (translate luôn; error_correction khi câu "gần đúng"). */
export function mayNeedAi(type: ExerciseType): boolean {
  return type === 'translate_vi_en' || type === 'error_correction'
}

const REASONS: Record<ReasonCode, { title: string; detail: string }> = {
  // Không dùng 'sai/kém/yếu' với người học (quy tắc cho trẻ em; dùng chung cho mọi nhóm tuổi).
  review_due: { title: tr('Đến hạn ôn lại'), detail: tr('Bạn từng vấp ở bài này. Ôn đúng lúc giúp nhớ lâu hơn.') },
  weak_topic: { title: tr('Chủ đề cần luyện thêm'), detail: tr('Gần đây bạn còn vấp ở chủ đề này, mình luyện thêm một chút nhé.') },
  new_topic: { title: tr('Chủ đề mới'), detail: tr('Một chủ đề mới đúng trình độ của bạn.') },
  practice: { title: tr('Luyện thêm'), detail: tr('Luyện thêm để giữ phong độ.') },
}

/** Lý do đề xuất bằng tiếng Việt. Mã lạ → dùng câu máy chủ gửi; không có gì → câu chung. */
export function reasonText(reason?: { code: string; message?: string } | null): { title: string; detail: string } {
  if (reason && reason.code in REASONS) return REASONS[reason.code as ReasonCode]
  // Mã lạ: không hiện câu máy chủ nguyên văn (tối ưu giao diện, mục 1b).
  return { title: tr('Bài luyện tập'), detail: tr('Bài được chọn cho bạn hôm nay.') }
}

/** Câu trả lời gửi lên máy chủ (một chuỗi). Reorder: ghép các từ đã chọn theo thứ tự. */
export function answerText(type: ExerciseType, input: { text?: string; choice?: string | null; order?: string[] }): string {
  if (type === 'mcq') return (input.choice ?? '').trim()
  if (type === 'reorder') return (input.order ?? []).join(' ').replace(/\s+([.,!?;:])/g, '$1').trim()
  return (input.text ?? '').trim()
}

/** Phím số 1–9 chọn phương án mcq; trả chỉ số hoặc null. */
export function optionIndexForKey(key: string, optionCount: number): number | null {
  if (!/^[1-9]$/.test(key)) return null
  const index = Number(key) - 1
  return index < optionCount ? index : null
}

/** Reorder: các ô từ còn lại sau khi đã chọn (theo CHỈ SỐ, vì có thể có từ trùng nhau). */
export function remainingTokens(tokens: string[], pickedIndexes: number[]): { token: string; index: number }[] {
  const used = new Set(pickedIndexes)
  return tokens.map((token, index) => ({ token, index })).filter((t) => !used.has(t.index))
}

/**
 * Đáp án/giải thích CHỈ hiển thị khi bài đã chấm xong (graded). Máy chủ đã không gửi `solution` cho bài pending;
 * đây là lớp chặn thứ hai ở giao diện.
 */
export function visibleSolution(attempt: Pick<Attempt, 'grading_status' | 'solution'> | null | undefined) {
  if (!attempt || attempt.grading_status !== 'graded') return null
  return attempt.solution ?? null
}

export type ResultTone = 'correct' | 'partial' | 'wrong' | 'pending'

export function resultTone(attempt: Pick<Attempt, 'grading_status' | 'is_correct' | 'score'>): ResultTone {
  if (attempt.grading_status !== 'graded') return 'pending'
  if (attempt.is_correct) return 'correct'
  return (attempt.score ?? 0) > 0 ? 'partial' : 'wrong'
}

export const RESULT_TITLES: Record<ResultTone, string> = {
  correct: tr('Chính xác!'),
  partial: tr('Gần đúng rồi'),
  wrong: tr('Chưa đúng — không sao, mình xem lại nhé'),
  pending: tr('Bài đã được lưu, đang chờ chấm'),
}

export function starsText(stars: number | null | undefined): string | null {
  if (stars == null) return null
  if (stars <= 0) return null
  return tr('+{0} sao', stars)
}

/** Mô tả thay đổi hộp Leitner sau khi chấm (null nếu bài không nằm trong lịch ôn). */
export function boxChangeText(review: ReviewResult | null | undefined): string | null {
  if (!review) return null
  if (review.completed) return tr('Bạn đã thuộc bài này — hoàn thành ôn tập!')
  if (review.box_before == null) return tr('Bài được thêm vào ôn tập (hộp {0}/5). Bạn sẽ gặp lại nó sau.', review.box)
  if (review.box > review.box_before) return tr('Lên hộp {0}/5 — lần ôn sau sẽ giãn ra.', review.box)
  if (review.box < review.box_before) return tr('Về hộp {0}/5 — bài sẽ quay lại sớm hơn để bạn ôn.', review.box)
  return tr('Vẫn ở hộp {0}/5.', review.box)
}

// ---------- Chấm lại bài pending: có giới hạn, không spam ----------

/** Tối đa số lần TỰ ĐỘNG chấm lại một bài pending trong một phiên xem. Hết lượt → người học bấm tay hoặc xem sau. */
export const MAX_AUTO_REGRADES = 3
export const REGRADE_BASE_SECONDS = 5
export const REGRADE_MAX_SECONDS = 60

/**
 * Số giây chờ trước lần chấm lại tự động tiếp theo; null = dừng (đã đủ lượt hoặc lỗi không nên thử lại).
 * Lùi theo cấp số nhân (5, 10, 20 giây), luôn tôn trọng Retry-After của máy chủ, tối đa 60 giây.
 */
export function nextRegradeDelay(attemptsDone: number, retryAfterSeconds?: number | null, retryable = true): number | null {
  if (!retryable || attemptsDone >= MAX_AUTO_REGRADES || attemptsDone < 0) return null
  const backoff = REGRADE_BASE_SECONDS * 2 ** attemptsDone
  return Math.min(REGRADE_MAX_SECONDS, Math.max(backoff, Math.ceil(retryAfterSeconds ?? 0)))
}

/** Lỗi khi nộp bài AI mà bài làm VẪN được lưu (máy chủ trả details[0].attempt_id). */
export function pendingAttemptId(details: unknown): string | null {
  if (!Array.isArray(details)) return null
  const first = details[0] as { attempt_id?: unknown } | undefined
  return typeof first?.attempt_id === 'string' ? first.attempt_id : null
}

/** Không tự chấm lại khi máy chủ chưa cấu hình AI (thử lại cũng vô ích). */
export function isRegradeRetryable(code: string): boolean {
  return code !== 'llm_not_configured' && code !== 'llm_content_blocked'
}

/** Bỏ qua phím tắt khi người dùng đang gõ trong ô nhập. */
export function isTypingTarget(target: EventTarget | null): boolean {
  const el = target as { tagName?: string; isContentEditable?: boolean } | null
  if (!el) return false
  return el.isContentEditable === true || ['INPUT', 'TEXTAREA', 'SELECT'].includes(el.tagName ?? '')
}

const SOFTEN: Record<string, string> = { sai: tr('chưa đúng'), kém: tr('chưa vững'), yếu: tr('cần luyện thêm') }

/** Văn bản có sẵn (ví dụ mô tả taxonomy trong languages/en.yaml — file đóng băng, không sửa được) khi HIỂN THỊ cho người học:
 *  thay nguyên từ 'sai/kém/yếu' bằng cách nói "cần luyện thêm"; giữ chữ hoa đầu. Không đụng từ chứa chúng (ví dụ "sailor"). */
export function softenFeedbackVi(text: string): string {
  return text.replace(/(^|[^\p{L}])(sai|kém|yếu)(?![\p{L}])/giu, (_m, pre: string, word: string) => {
    const soft = SOFTEN[word.toLowerCase()]
    return pre + (word[0] === word[0].toUpperCase() ? soft[0].toUpperCase() + soft.slice(1) : soft)
  })
}
