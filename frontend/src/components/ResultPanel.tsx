/**
 * Kết quả sau khi nộp (Tuần 7A). Đáp án, giải thích và bài học nguồn CHỈ hiển thị khi bài đã chấm xong (visibleSolution).
 * Câu trả lời của người học và giải thích hiển thị dạng chữ thuần (React escape).
 */
import { ArrowRight, BookOpen, CheckCircle2, Clock, MessageCircleQuestion, RotateCcw, Star, XCircle } from 'lucide-react'
import { boxChangeText, RESULT_TITLES, resultTone, starsText, visibleSolution } from '../lib/exercises'
import { errorLabel, humanizeLessonCodes, uniqueAnswers } from '../lib/progress'
import { COPY } from '../copy/vi'
import type { Attempt } from '../types'
import { FeedbackButtons } from './FeedbackButtons'
import { MascotSlot } from './MascotSlot'
import { directMascot } from '../lib/mascot'
import { tr } from '../i18n.ts'

export interface PendingInfo {
  /** Đang chờ lần chấm lại tự động sau N giây (null = đã dừng tự động). */
  nextInSeconds: number | null
  autoTriesLeft: number
  checking: boolean
  message?: string
}

interface Props {
  attempt: Attempt
  errorNames?: Record<string, string>
  pending?: PendingInfo | null
  onNext?: () => void
  onAskTutor?: () => void
  onRegrade?: () => void
  onOpenLessonCard?: () => void
  nextLabel?: string
  /** Hiện Rùa Bảo phản ứng với kết quả (trang chỉ bật ở MỘT chỗ). */
  withMascot?: boolean
  /** Màn /lesson: hàng nút chính dính ở đáy màn hình. */
  stickyActions?: boolean
}

const TONE_CLASS = { correct: 'status-correct', partial: 'status-warning', wrong: 'status-wrong', pending: 'status-info' } as const
const TONE_ICON = { correct: CheckCircle2, partial: CheckCircle2, wrong: XCircle, pending: Clock } as const

export function ResultPanel({ attempt, errorNames = {}, pending, onNext, onAskTutor, onRegrade, onOpenLessonCard, nextLabel = tr('Bài tiếp theo'), withMascot = false, stickyActions = false }: Props) {
  const tone = resultTone(attempt)
  const Icon = TONE_ICON[tone]
  const solution = visibleSolution(attempt)
  const stars = starsText(attempt.stars_earned)
  const box = boxChangeText(attempt.review)
  // Tên bài học nguồn (máy chủ trả mã bài khi không tìm thấy tên → không hiện mã thô cho người học).
  const sourceId = solution?.source?.document_id ?? ''
  const rawTitle = solution?.source?.title ?? ''
  const sourceTitle = rawTitle && rawTitle !== sourceId ? humanizeLessonCodes(rawTitle, {}) : ''
  const titles: Record<string, string> = sourceId && sourceTitle ? { [sourceId]: sourceTitle } : {}
  const rawFeedback = typeof attempt.feedback?.feedback_vi === 'string' ? attempt.feedback.feedback_vi : null
  const feedback = rawFeedback ? humanizeLessonCodes(rawFeedback, titles) : null
  const answers = solution ? uniqueAnswers(solution.correct_answers) : []
  const explanation = solution?.explanation ? humanizeLessonCodes(solution.explanation, titles, !!sourceTitle) : ''
  const header = (
    <div className={`result-head flex items-start gap-3 rounded-2xl px-5 py-4 ${TONE_CLASS[tone]}`}>
      <Icon size={22} aria-hidden="true" className="mt-0.5 shrink-0" />
      <div className="min-w-0 flex-1">
        <h2 className={`text-lg font-semibold${stickyActions && tone === 'correct' ? ' result-pop' : ''}`}>{RESULT_TITLES[tone]}</h2>
        {tone === 'pending'
          ? <p className="mt-1 text-sm">{pending?.message ?? tr('Bài làm của bạn đã được lưu an toàn. Đáp án sẽ hiện khi chấm xong.')}</p>
          : feedback && <p className="mt-1 text-sm">{feedback}</p>}
      </div>
      {stars && <span className="chip status-correct" aria-label={tr('Bạn nhận được {0} sao', attempt.stars_earned)}><Star size={14} aria-hidden="true" />{stars}</span>}
    </div>
  )
  const actions = (
    <div className={`flex flex-wrap gap-3${stickyActions ? ' lesson-sticky-actions' : ''}`}>
      {onNext && <button type="button" className="feature-button" onClick={onNext} aria-keyshortcuts="N"><ArrowRight size={16} aria-hidden="true" />{nextLabel} <kbd aria-hidden="true" className="text-[var(--base-text)]">N</kbd></button>}
      {tone === 'pending' && onRegrade && (
        <button type="button" className="ghost-button" onClick={onRegrade} disabled={pending?.checking}><RotateCcw size={15} aria-hidden="true" />{tr('Chấm lại')}</button>
      )}
      {tone !== 'pending' && onAskTutor && (
        <button type="button" className="ghost-button" onClick={onAskTutor}><MessageCircleQuestion size={16} aria-hidden="true" />{tr('Hỏi gia sư về bài này')}</button>
      )}
    </div>
  )
  const mascot = directMascot(tone === 'pending' ? 'thinking' : tone === 'correct' ? 'answer_correct' : 'answer_wrong')

  return (
    <section aria-live="polite" aria-label={tr('Kết quả bài làm')} className="space-y-4">
      {withMascot && <MascotSlot feature="learn" character state={mascot} reactKey={1} showBubble />}
      {!stickyActions && header}
      {tone === 'pending' && pending && (
        <p className="text-sm muted-text" role="status">
          {pending.checking ? tr('Đang thử chấm lại…')
            : pending.nextInSeconds != null ? tr('Sẽ tự thử chấm lại sau {0} giây (còn {1} lần tự động).', pending.nextInSeconds, pending.autoTriesLeft)
              : tr('Đã dừng tự động chấm lại để tiết kiệm lượt AI. Bạn có thể bấm "Chấm lại" hoặc xem sau ở trang Lỗi của tôi.')}
        </p>
      )}

      {attempt.answer?.text && (
        <p className="text-sm"><span className="muted-text">{tr('Bạn trả lời:')}{' '}</span><span className="font-medium">{attempt.answer.text}</span></p>
      )}

      {solution && (
        <div className="card space-y-2 px-5 py-4 text-sm" data-testid="solution">
          {answers.length > 0 && (
            <p><span className="muted-text">{tr('Đáp án đúng:')}{' '}</span><strong>{answers.join(' / ')}</strong></p>
          )}
          {explanation && <p className="leading-relaxed">{explanation}</p>}
          {attempt.error_types.length > 0 && tone !== 'correct' && (
            <p className="flex flex-wrap gap-1.5"><span className="muted-text">{tr('Loại lỗi:')}</span>
              {attempt.error_types.map((t) => <span key={t} className="chip status-warning">{errorLabel(errorNames, t)}</span>)}</p>
          )}
          {sourceTitle && <p className="muted-text">{tr('Bài học liên quan: {0}', sourceTitle)}</p>}
          {onOpenLessonCard && (
            <button type="button" className="ghost-button mt-1 inline-flex items-center gap-1.5 text-xs font-semibold" onClick={onOpenLessonCard}>
              <BookOpen size={14} aria-hidden="true" />
              {COPY.QUICK_CARD_OPEN}
            </button>
          )}
        </div>
      )}

      {box && <p className="chip status-info">{box}</p>}
      {tone !== 'pending' && <FeedbackButtons targetType="exercise_attempt" targetId={attempt.attempt_id} />}

      {stickyActions ? (
        // Tối ưu giao diện mục 4: thanh phản hồi dính đáy, đổi màu theo kết quả; điện thoại trượt lên từ đáy.
        // Nút Tiếp tục ở đúng chỗ nút Nộp bài. Đúng → pháo giấy CSS ngắn (tắt khi giảm chuyển động).
        <div className={`lesson-feedback lesson-feedback--${tone}`} data-testid="lesson-feedback">
          {tone === 'correct' && <Confetti />}
          {header}
          {actions}
        </div>
      ) : actions}
    </section>
  )
}

/** Pháo giấy CSS thuần, < 2 giây, chỉ trang trí (aria-hidden). */
function Confetti() {
  return (
    <span className="confetti" aria-hidden="true">
      {Array.from({ length: 14 }, (_, i) => <span key={i} style={{ '--i': i } as React.CSSProperties} />)}
    </span>
  )
}
