/**
 * Tuần 14 – màn làm bài /lesson: một lượt 5 bài, không thanh điều hướng, nút chính ở đáy.
 * Dùng lại ExerciseRunner, ResultPanel, useAttemptFlow (không viết lại nộp/chấm, thử lại 2 lần, bài pending).
 * Máy chủ chọn bài (/exercises/next đã xen kẽ dạng bài); client chỉ đếm, không chọn lại.
 */
import { useCallback, useEffect, useRef, useState } from 'react'
import { Link, useNavigate, useSearchParams } from 'react-router-dom'
import { CheckCircle2, Clock, Dumbbell, Home, MessageCircleQuestion, X } from 'lucide-react'
import { api } from '../api/client'
import { ExerciseRunner } from '../components/ExerciseRunner'
import { QuickLessonCard } from '../components/QuickLessonCard'
import { ResultPanel } from '../components/ResultPanel'
import { EmptyState, ErrorState, LoadingState, toUiError, type UiError } from '../components/States'
import { BrickCard } from '../components/ui'
import { COPY } from '../copy/vi'
import { useAttemptFlow } from '../hooks/useAttemptFlow'
import { useLanguageInfo } from '../hooks/useLanguageInfo'
import { isTypingTarget, mayNeedAi, reasonText } from '../lib/exercises'
import {
  END_REASON_TEXT, isRepeat, LESSON_SIZE, lessonPathForTopic, practiceTopic, recordEntry, sessionErrorTypes, summarize,
  type EndReason, type LessonEntry,
} from '../lib/lessonSession'
import { lessonTitle } from '../lib/progress'
import { scrollAndFocus } from '../lib/scroll'
import type { Exercise, QuickLessonCard as QuickLessonCardData } from '../types'

type Phase = 'loading' | 'ready' | 'error' | 'empty' | 'unavailable' | 'summary'

const NOT_AVAILABLE = new Set(['exercise_not_available', 'exercise_not_found'])

export function LessonPage() {
  const [params] = useSearchParams()
  const topic = params.get('topic')
  const exerciseParam = params.get('exercise')
  const navigate = useNavigate()
  const { errorNames, lessons } = useLanguageInfo()
  const flow = useAttemptFlow()
  const { reset } = flow

  const [phase, setPhase] = useState<Phase>('loading')
  const [exercise, setExercise] = useState<Exercise | null>(null)
  const [entries, setEntries] = useState<LessonEntry[]>([])
  const [endReason, setEndReason] = useState<EndReason>('complete')
  const [loadError, setLoadError] = useState<UiError | null>(null)
  const [card, setCard] = useState<QuickLessonCardData | null>(null)
  const [cardStatus, setCardStatus] = useState<'idle' | 'loading' | 'error'>('idle')
  const cardSeq = useRef(0)
  const loadSeq = useRef(0)
  const headingRef = useRef<HTMLHeadingElement>(null)
  const cardRef = useRef<HTMLDivElement>(null)
  const summaryRef = useRef<HTMLHeadingElement>(null)

  /** Tải bài. `first`: bài mở đầu (có thể là ?exercise=). `done`: các bài đã làm trong phiên (để chặn lặp). */
  const loadExercise = useCallback(async (first: boolean, done: LessonEntry[]) => {
    const seq = ++loadSeq.current
    reset()
    setCard(null)
    setCardStatus('idle')
    setPhase('loading')
    try {
      const next = first && exerciseParam ? await api.getExercise(exerciseParam) : await api.nextExercise(done.length > 0 ? { topic, exclude: done.map((e) => e.exerciseId) } : { topic })
      if (seq !== loadSeq.current) return
      if (isRepeat(done, next.exercise_id)) {
        setEndReason('repeat')
        setPhase('summary')
        return
      }
      setExercise(next)
      setPhase('ready')
    } catch (caught) {
      if (seq !== loadSeq.current) return
      const ui = toUiError(caught)
      // Link mở bài sai mã (máy chủ trả 422) cũng coi là "không mở được", không báo lỗi kỹ thuật.
      if (first && exerciseParam && (NOT_AVAILABLE.has(ui.code) || ui.status === 422)) { setPhase('unavailable'); return }
      if (NOT_AVAILABLE.has(ui.code)) {
        if (first && exerciseParam) setPhase('unavailable')
        else if (done.length === 0) setPhase('empty')
        else { setEndReason('no_more'); setPhase('summary') }
        return
      }
      setLoadError(ui)
      setPhase('error')
    }
  }, [exerciseParam, topic, reset])

  useEffect(() => {
    setEntries([])
    setEndReason('complete')
    void loadExercise(true, [])
  }, [loadExercise])

  // Bài mới hiện ra: đưa focus về tiêu đề bài (trình đọc màn hình đọc "Bài 2/5").
  useEffect(() => { if (phase === 'ready') headingRef.current?.focus({ preventScroll: true }) }, [phase, exercise?.exercise_id])
  useEffect(() => { if (phase === 'summary') summaryRef.current?.focus() }, [phase])

  const goNext = useCallback(() => {
    if (!flow.result || !exercise) return
    const updated = recordEntry(entries, { exerciseId: exercise.exercise_id, documentId: exercise.document_id ?? null, attempt: flow.result })
    setEntries(updated)
    if (updated.length >= LESSON_SIZE) {
      reset()
      setEndReason('complete')
      setPhase('summary')
      return
    }
    void loadExercise(false, updated)
  }, [flow.result, exercise, entries, reset, loadExercise])

  // Phím N: bài tiếp theo (khi đã có kết quả và không đang gõ) — giống trang Học.
  useEffect(() => {
    if (!flow.result || phase !== 'ready') return
    function onKey(event: KeyboardEvent) {
      if ((event.key === 'n' || event.key === 'N') && !event.ctrlKey && !event.metaKey && !event.altKey && !isTypingTarget(event.target)) {
        event.preventDefault()
        goNext()
      }
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [flow.result, phase, goNext])

  async function openQuickCard(lessonId: string) {
    const seq = ++cardSeq.current
    setCard(null)
    setCardStatus('loading')
    try {
      const data = await api.getLessonCard(lessonId)
      if (seq !== cardSeq.current) return
      setCard(data)
      setCardStatus('idle')
    } catch {
      if (seq !== cardSeq.current) return
      setCardStatus('error')
    }
  }
  function closeQuickCard() { cardSeq.current += 1; setCard(null); setCardStatus('idle') }
  useEffect(() => { if (cardStatus !== 'idle' || card) scrollAndFocus(cardRef.current) }, [cardStatus, card])

  const doneCount = entries.length + (flow.result && phase === 'ready' ? 1 : 0)
  const position = Math.min(LESSON_SIZE, entries.length + 1)
  const isLast = entries.length + 1 >= LESSON_SIZE

  return (
    <div data-feature="learn" className="mx-auto flex min-h-[calc(100vh-3rem)] max-w-2xl flex-col gap-5">
      <header className="flex items-center gap-3">
        <Link to="/learn" className="ghost-button min-h-11 min-w-11 shrink-0" aria-label="Thoát lượt học, về trang Học">
          <X size={20} aria-hidden="true" />
        </Link>
        <div
          className="lesson-progress flex-1"
          role="progressbar"
          aria-label="Tiến độ lượt học"
          aria-valuemin={0}
          aria-valuemax={LESSON_SIZE}
          aria-valuenow={doneCount}
          aria-valuetext={`Đã làm ${doneCount}/${LESSON_SIZE} bài`}
        >
          <span style={{ width: `${(doneCount / LESSON_SIZE) * 100}%` }} />
        </div>
        <span className="shrink-0 text-sm font-extrabold text-[var(--base-text)]">{doneCount}/{LESSON_SIZE}</span>
      </header>

      {phase === 'loading' && <LoadingState label="Đang chọn bài cho bạn…" />}

      {phase === 'error' && loadError && (
        <ErrorState error={loadError} onRetry={() => void loadExercise(entries.length === 0, entries)} />
      )}

      {phase === 'empty' && (
        <EmptyState title="Chưa có bài phù hợp lúc này" action={<Link to="/learn" className="feature-button">Về trang Học</Link>}>
          Ngân hàng bài tập chưa có bài cho lựa chọn này. Hãy thử chủ điểm khác hoặc trò chuyện với gia sư AI.
        </EmptyState>
      )}

      {phase === 'unavailable' && (
        <EmptyState
          title="Bài này hiện không mở được"
          action={
            <div className="flex flex-wrap justify-center gap-3">
              <button type="button" className="feature-button" onClick={() => navigate(topic ? lessonPathForTopic(topic) : '/lesson', { replace: true })}>Làm bài khác</button>
              <Link to="/learn" className="ghost-button">Về trang Học</Link>
            </div>
          }
        >
          Có thể bài đã được ẩn hoặc không còn phù hợp. Bạn có thể học tiếp với bài khác.
        </EmptyState>
      )}

      {phase === 'ready' && exercise && (
        <>
          <div>
            <h1 ref={headingRef} tabIndex={-1} className="font-display text-xl font-extrabold text-[var(--base-text)] outline-none">
              Bài {position}/{LESSON_SIZE}
            </h1>
            <p className="text-sm muted-text">
              {lessonTitle(lessons, exercise.document_id) || exercise.topic} · Trình độ {exercise.level_code}
            </p>
            {exercise.reason && (
              <p className="mt-1 text-sm" role="note" aria-label="Vì sao có bài này">
                <span className="font-semibold strong-text">{reasonText(exercise.reason).title}</span>
                <span className="muted-text"> · {reasonText(exercise.reason).detail}</span>
              </p>
            )}
          </div>

          <section className="card px-5 pt-6 sm:px-7" aria-label="Bài tập">
            {flow.result ? (
              <ResultPanel
                attempt={flow.result}
                errorNames={errorNames}
                pending={flow.pending}
                withMascot
                stickyActions
                nextLabel={isLast ? 'Xem tổng kết' : 'Tiếp tục'}
                onNext={goNext}
                onRegrade={flow.regradeNow}
                onOpenLessonCard={() => void openQuickCard(exercise.document_id)}
                onAskTutor={() => navigate(`/chat?attempt=${encodeURIComponent(flow.result!.attempt_id)}`)}
              />
            ) : (
              <ExerciseRunner
                key={exercise.exercise_id}
                exercise={exercise}
                stickyActions
                submitting={flow.submitting}
                retryHint={flow.retryHint}
                focusSignal={flow.focusTick}
                onRetryClick={flow.triggerRetryFocus}
                onSubmit={(answer) => flow.submit(exercise.exercise_id, answer)}
                onSubmitPayload={
                  !mayNeedAi(exercise.exercise_type) && typeof api.submitRetryAttempt === 'function'
                    ? (payload, label) => flow.submitRetry(exercise.exercise_id, payload, label)
                    : undefined
                }
              />
            )}
            {flow.error && <div className="mt-4 pb-4"><ErrorState error={flow.error} compact /></div>}
          </section>

          {(cardStatus !== 'idle' || card) && (
            <div ref={cardRef} tabIndex={-1} aria-label="Thẻ học nhanh" className="outline-none">
              {cardStatus === 'loading' && <LoadingState label={COPY.QUICK_CARD_LOADING} />}
              {cardStatus === 'error' && (
                <ErrorState compact error={{ status: 0, code: 'quick_card_failed', message: COPY.QUICK_CARD_ERROR, busy: false }}
                  onRetry={() => void openQuickCard(exercise.document_id)} />
              )}
              {card && <QuickLessonCard card={card} onClose={closeQuickCard} />}
            </div>
          )}
        </>
      )}

      {phase === 'summary' && <LessonSummaryView entries={entries} endReason={endReason} topic={topic} headingRef={summaryRef} errorNames={errorNames} />}
    </div>
  )
}

function LessonSummaryView({ entries, endReason, topic, headingRef, errorNames }: {
  entries: LessonEntry[]
  endReason: EndReason
  topic: string | null
  headingRef: React.RefObject<HTMLHeadingElement | null>
  errorNames: Record<string, string>
}) {
  const s = summarize(entries)
  const errors = sessionErrorTypes(entries)
  const practice = practiceTopic(entries, topic)
  const graded = s.total - s.pending
  return (
    <BrickCard as="section" aria-label="Tổng kết lượt học" className="space-y-4 p-6 text-center">
      <h1 ref={headingRef} tabIndex={-1} className="font-display text-2xl font-extrabold text-[var(--base-text)] outline-none">
        {s.total === 0 ? 'Lượt học dừng lại' : 'Xong lượt học!'}
      </h1>
      {endReason !== 'complete' && <p role="status" className="text-sm font-semibold text-[var(--base-text)]">{END_REASON_TEXT[endReason]}</p>}
      {s.total > 0 && (
        <div className="flex flex-wrap justify-center gap-3">
          {graded > 0 && (
            <p className="inline-flex items-center gap-2 rounded-2xl status-correct px-4 py-3 text-lg font-extrabold">
              <CheckCircle2 size={20} aria-hidden="true" /> Đúng {s.correct}/{graded}
            </p>
          )}
          {s.pending > 0 && (
            <p className="inline-flex items-center gap-2 rounded-2xl status-info px-4 py-3 text-base font-bold">
              <Clock size={18} aria-hidden="true" /> {s.pending} bài đang chấm
            </p>
          )}
        </div>
      )}
      {s.pending > 0 && <p className="text-xs muted-text">Bài đang chấm không tính là chưa đúng. Kết quả sẽ có ở trang Lỗi của tôi khi chấm xong.</p>}
      {errors.length > 0 && (
        <section aria-label="Điểm cần luyện thêm" className="space-y-3 rounded-2xl border-2 border-[var(--base-border)] bg-[var(--base-page)] p-4 text-left">
          <h2 className="font-display text-lg font-extrabold text-[var(--base-text)]">Điểm cần luyện thêm</h2>
          <ul className="space-y-3">
            {errors.map((err) => (
              <li key={err.code} data-testid={`lesson-error-${err.code}`} className="space-y-2">
                <p className="font-bold text-[var(--base-text)]">
                  {errorNames[err.code] ?? err.code}
                  <span className="ml-2 text-sm font-semibold text-[var(--base-muted)]">{err.count} bài</span>
                </p>
                <div className="flex flex-wrap gap-2">
                  <Link to={`/practice?error=${encodeURIComponent(err.code)}&size=5`} className="feature-button min-h-11 text-sm"
                    aria-label={`Luyện 5 câu: ${errorNames[err.code] ?? err.code}`}>
                    <Dumbbell size={15} aria-hidden="true" /> Luyện 5 câu
                  </Link>
                  <Link to={`/chat?attempt=${encodeURIComponent(err.attemptId)}`} className="ghost-button min-h-11 text-sm"
                    aria-label={`Hỏi gia sư: ${errorNames[err.code] ?? err.code}`}>
                    <MessageCircleQuestion size={15} aria-hidden="true" /> Hỏi gia sư
                  </Link>
                </div>
              </li>
            ))}
          </ul>
        </section>
      )}
      <div className="flex flex-wrap justify-center gap-3 pt-2">
        {practice && (
          <Link to={`/practice?topic=${encodeURIComponent(practice)}&size=5`} className="feature-button">
            <Dumbbell size={16} aria-hidden="true" /> Luyện 5 câu cùng chủ điểm
          </Link>
        )}
        <Link to="/learn" className="ghost-button"><Home size={16} aria-hidden="true" /> Về trang Học</Link>
      </div>
    </BrickCard>
  )
}
