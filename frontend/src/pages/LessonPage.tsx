/**
 * Tuần 14 – màn làm bài /lesson: một lượt 5 bài, không thanh điều hướng, nút chính ở đáy.
 * Dùng lại ExerciseRunner, ResultPanel, useAttemptFlow (không viết lại nộp/chấm, thử lại 2 lần, bài pending).
 * Máy chủ chọn bài (/exercises/next đã xen kẽ dạng bài); client chỉ đếm, không chọn lại.
 */
import { useCallback, useEffect, useRef, useState } from 'react'
import { Link, useLocation, useNavigate, useSearchParams } from 'react-router-dom'
import { CheckCircle2, Clock, Dumbbell, Home, MessageCircleQuestion, RefreshCw, X } from 'lucide-react'
import { api } from '../api/client'
import { ExerciseRunner } from '../components/ExerciseRunner'
import { QuickLessonCard } from '../components/QuickLessonCard'
import { ResultPanel } from '../components/ResultPanel'
import { EmptyState, ErrorState, LoadingState, toUiError, type UiError } from '../components/States'
import { BrickCard } from '../components/ui'
import { COPY } from '../copy/vi'
import { useAttemptFlow } from '../hooks/useAttemptFlow'
import { useLanguageInfo } from '../hooks/useLanguageInfo'
import { isTypingTarget, mayNeedAi, reasonText, resultTone } from '../lib/exercises'
import {
  clearLesson, END_REASON_TEXT, isRepeat, LESSON_SIZE, lessonPathForTopic, loadLesson, practiceTopic, recordEntry, saveLesson,
  sessionErrorTypes, sessionKey, summarize, type EndReason, type LessonEntry, type StoredLesson,
} from '../lib/lessonSession'
import { errorLabel, lessonTitle } from '../lib/progress'
import { scrollAndFocus } from '../lib/scroll'
import type { Attempt, Exercise, QuickLessonCard as QuickLessonCardData } from '../types'
import { tr } from '../i18n.ts'

type Phase = 'loading' | 'ready' | 'error' | 'empty' | 'unavailable' | 'summary'

const NOT_AVAILABLE = new Set(['exercise_not_available', 'exercise_not_found'])

export function LessonPage() {
  const [params] = useSearchParams()
  const topic = params.get('topic')
  const exerciseParam = params.get('exercise')
  const navigate = useNavigate()
  const location = useLocation()
  const { errorNames, lessons } = useLanguageInfo()
  const flow = useAttemptFlow()
  const { reset, restore, restoreRetry } = flow
  /** Khóa sessionStorage của lượt này (null = chưa biết người dùng → không lưu). */
  const [storeKey, setStoreKey] = useState<string | null>(null)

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

  /** Khôi phục lượt đã lưu: tổng kết, hoặc bài đang làm (kèm kết quả nếu đã nộp). Lời giải/nhận xét lấy lại từ lịch sử bài làm. */
  const restoreSession = useCallback(async (saved: StoredLesson) => {
    const seq = ++loadSeq.current
    reset()
    setPhase('loading')
    let entriesNow = saved.entries
    let attempt = saved.current?.attempt ?? null
    const needHistory = attempt !== null || entriesNow.some((e) => resultTone(e.attempt) === 'pending')
    if (needHistory) {
      try {
        const byId = new Map((await api.exerciseHistory()).map((a) => [a.attempt_id, a]))
        // Bài đang chấm có thể đã chấm xong ở nơi khác (trang Lỗi của tôi).
        entriesNow = entriesNow.map((e) => {
          const fresh = byId.get(e.attempt.attempt_id)
          return fresh && resultTone(e.attempt) === 'pending' ? { ...e, attempt: fresh } : e
        })
        if (attempt) attempt = byId.get(attempt.attempt_id) ?? attempt
      } catch { /* dùng bản đã lưu */ }
    }
    if (seq !== loadSeq.current) return
    setEntries(entriesNow)
    if (saved.endReason) { setEndReason(saved.endReason); setPhase('summary'); return }
    if (!saved.current) { void loadExercise(false, entriesNow); return }
    try {
      const ex = await api.getExercise(saved.current.exerciseId)
      if (seq !== loadSeq.current) return
      setExercise(ex)
      setPhase('ready')
      if (attempt) restore(attempt)
      else if (saved.current.retry) restoreRetry(saved.current.retry.attemptIndex, saved.current.retry.hint)
    } catch {
      if (seq !== loadSeq.current) return
      void loadExercise(false, entriesNow)
    }
  }, [reset, restore, restoreRetry, loadExercise])

  useEffect(() => {
    let active = true
    setEntries([])
    setEndReason('complete')
    // Quay lại bằng nút Back (từ /chat, /practice) hoặc tải lại trang: mục lịch sử này mang lessonResume → tiếp tục lượt cũ.
    // Mở mới từ một link: bắt đầu lượt mới và xóa lượt cũ cùng khóa.
    const resume = (location.state as { lessonResume?: boolean } | null)?.lessonResume === true
    if (!resume) {
      navigate({ pathname: location.pathname, search: location.search }, { replace: true, state: { lessonResume: true } })
      void loadExercise(true, [])
    }
    Promise.resolve().then(() => api.getMyProfile()).then((p) => p?.user_id ?? null).catch(() => null).then((userId) => {
      if (!active) return
      const key = userId ? sessionKey(userId, topic, exerciseParam) : null
      if (!resume) {
        if (key) clearLesson(key)
        setStoreKey(key)
        return
      }
      const saved = key ? loadLesson(key) : null
      setStoreKey(key)
      if (saved) void restoreSession(saved)
      else void loadExercise(true, [])
    })
    return () => { active = false }
    // Chỉ chạy lại khi đổi lượt (chủ điểm / bài mở đầu), không chạy lại khi thay state của mục lịch sử.
  }, [loadExercise])

  // Lưu tiến độ lượt (không lưu đáp án). Chỉ lưu khi đang làm bài hoặc ở tổng kết.
  useEffect(() => {
    if (!storeKey) return
    if (phase === 'summary') saveLesson(storeKey, { entries, current: null, endReason })
    else if (phase === 'ready' && exercise) {
      const retry = !flow.result && flow.retryHint ? { attemptIndex: flow.attemptIndex, hint: flow.retryHint } : null
      saveLesson(storeKey, { entries, current: { exerciseId: exercise.exercise_id, attempt: flow.result, retry }, endReason: null })
    }
  }, [storeKey, phase, exercise, entries, endReason, flow.result, flow.retryHint, flow.attemptIndex])

  const forget = useCallback(() => { if (storeKey) clearLesson(storeKey) }, [storeKey])

  /** Chấm lại các bài còn chờ chấm ở tổng kết. Trả về số bài vẫn chưa chấm được. */
  const regradePending = useCallback(async (): Promise<number> => {
    let next = entries
    let left = 0
    for (const e of entries) {
      if (resultTone(e.attempt) !== 'pending') continue
      try {
        const a: Attempt = await api.regradeAttempt(e.attempt.attempt_id)
        if (a.grading_status === 'graded') next = recordEntry(next, { ...e, attempt: a })
        else left += 1
      } catch {
        left += 1
      }
    }
    setEntries(next)
    return left
  }, [entries])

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

  // Bản gộp mục 6: đã làm dở thì hỏi trước khi thoát (thoát = bỏ lượt đang làm); chưa làm gì thì thoát luôn.
  const inProgress = phase === 'ready' && (entries.length > 0 || flow.result !== null || flow.retryHint !== null)
  const [confirmExit, setConfirmExit] = useState(false)
  const exitRef = useRef<HTMLButtonElement>(null)
  const stayRef = useRef<HTMLButtonElement>(null)
  useEffect(() => { if (confirmExit) stayRef.current?.focus() }, [confirmExit])
  function stay() { setConfirmExit(false); exitRef.current?.focus() }

  return (
    <div data-feature="learn" className="mx-auto flex min-h-[calc(100vh-3rem)] max-w-2xl flex-col gap-5">
      <header className="flex items-center gap-3">
        {inProgress ? (
          <button ref={exitRef} type="button" className="ghost-button min-h-11 min-w-11 shrink-0" aria-label={tr('Thoát lượt học')}
            aria-expanded={confirmExit} aria-controls="lesson-exit-confirm" onClick={() => setConfirmExit(true)}>
            <X size={20} aria-hidden="true" />
          </button>
        ) : (
          <Link to="/learn" onClick={forget} className="ghost-button min-h-11 min-w-11 shrink-0" aria-label={tr('Thoát lượt học, về trang Học')}>
            <X size={20} aria-hidden="true" />
          </Link>
        )}
        <div
          className="lesson-progress flex-1"
          role="progressbar"
          aria-label={tr('Tiến độ lượt học')}
          aria-valuemin={0}
          aria-valuemax={LESSON_SIZE}
          aria-valuenow={doneCount}
          aria-valuetext={tr('Đã làm {0}/{1} bài', doneCount, LESSON_SIZE)}
        >
          <span style={{ width: `${(doneCount / LESSON_SIZE) * 100}%` }} />
        </div>
        <span className="shrink-0 text-sm font-extrabold text-[var(--base-text)]">{doneCount}/{LESSON_SIZE}</span>
      </header>

      {confirmExit && inProgress && (
        <section id="lesson-exit-confirm" role="alertdialog" aria-labelledby="lesson-exit-title" aria-describedby="lesson-exit-desc"
          className="brick-card flex flex-col gap-3 p-4" onKeyDown={(e) => { if (e.key === 'Escape') stay() }}>
          <h2 id="lesson-exit-title" className="font-display text-lg font-extrabold">{tr('Thoát lượt học?')}</h2>
          <p id="lesson-exit-desc" className="text-sm muted-text">{tr('Các bài đã nộp vẫn được lưu. Lượt đang làm dở sẽ dừng ở đây.')}</p>
          <div className="flex flex-wrap gap-3">
            <button ref={stayRef} type="button" className="brick-btn brick-btn--green flex-1" onClick={stay}>{tr('Ở lại làm tiếp')}</button>
            <button type="button" className="brick-btn brick-btn--soft flex-1" onClick={() => { forget(); navigate('/learn') }}>{tr('Thoát')}</button>
          </div>
        </section>
      )}

      {phase === 'loading' && <LoadingState label={tr('Đang chọn bài cho bạn…')} />}

      {phase === 'error' && loadError && (
        <ErrorState error={loadError} onRetry={() => void loadExercise(entries.length === 0, entries)} />
      )}

      {phase === 'empty' && (
        <EmptyState title={tr('Chưa có bài phù hợp lúc này')} action={<Link to="/learn" onClick={forget} className="feature-button">{tr('Về trang Học')}</Link>}>
          {tr('Ngân hàng bài tập chưa có bài cho lựa chọn này. Hãy thử chủ điểm khác hoặc trò chuyện với gia sư AI.')}
        </EmptyState>
      )}

      {phase === 'unavailable' && (
        <EmptyState
          title={tr('Bài này hiện không mở được')}
          action={
            <div className="flex flex-wrap justify-center gap-3">
              <button type="button" className="feature-button" onClick={() => navigate(topic ? lessonPathForTopic(topic) : '/lesson', { replace: true })}>{tr('Làm bài khác')}</button>
              <Link to="/learn" onClick={forget} className="ghost-button">{tr('Về trang Học')}</Link>
            </div>
          }
        >
          {tr('Có thể bài đã được ẩn hoặc không còn phù hợp. Bạn có thể học tiếp với bài khác.')}
        </EmptyState>
      )}

      {phase === 'ready' && exercise && (
        <>
          <div>
            <h1 ref={headingRef} tabIndex={-1} className="font-display text-xl font-extrabold text-[var(--base-text)] outline-none">
              {tr('Bài {0}/{1}', position, LESSON_SIZE)}
            </h1>
            <p className="text-sm muted-text">
              {lessonTitle(lessons, exercise.document_id) ? tr('{0} · Trình độ {1}', lessonTitle(lessons, exercise.document_id), exercise.level_code) : tr('Trình độ {0}', exercise.level_code)}
            </p>
            {exercise.reason && (
              <p className="mt-1 text-sm" role="note" aria-label={tr('Vì sao có bài này')}>
                <span className="font-semibold strong-text">{reasonText(exercise.reason).title}</span>
                <span className="muted-text"> · {reasonText(exercise.reason).detail}</span>
              </p>
            )}
          </div>

          {/* Tối ưu giao diện mục 4: sai (kể cả lần thử lại) → viền đỏ, không rung. */}
          <section className={`card px-5 pt-6 sm:px-7${(flow.result && resultTone(flow.result) === 'wrong') || (!flow.result && flow.retryHint) ? ' lesson-card--wrong' : ''}`} aria-label={tr('Bài tập')}>
            {flow.result ? (
              <ResultPanel
                attempt={flow.result}
                errorNames={errorNames}
                pending={flow.pending}
                withMascot
                stickyActions
                nextLabel={isLast ? tr('Xem tổng kết') : tr('Tiếp tục')}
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
            <div ref={cardRef} tabIndex={-1} aria-label={tr('Thẻ học nhanh')} className="outline-none">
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

      {phase === 'summary' && (
        <LessonSummaryView entries={entries} endReason={endReason} topic={topic} headingRef={summaryRef} errorNames={errorNames}
          onLeave={forget} onRegradePending={regradePending} />
      )}
    </div>
  )
}

function LessonSummaryView({ entries, endReason, topic, headingRef, errorNames, onLeave, onRegradePending }: {
  entries: LessonEntry[]
  endReason: EndReason
  topic: string | null
  headingRef: React.RefObject<HTMLHeadingElement | null>
  errorNames: Record<string, string>
  onLeave: () => void
  onRegradePending: () => Promise<number>
}) {
  const [regrading, setRegrading] = useState(false)
  const [regradeNote, setRegradeNote] = useState('')
  async function regrade() {
    setRegrading(true)
    setRegradeNote('')
    const left = await onRegradePending()
    setRegrading(false)
    setRegradeNote(left > 0 ? tr('Còn {0} bài chưa chấm được. Bạn thử lại sau ít phút, hoặc chấm lại ở trang Lỗi của tôi.', left) : tr('Đã chấm xong.'))
  }
  const s = summarize(entries)
  const errors = sessionErrorTypes(entries)
  const practice = practiceTopic(entries, topic)
  const graded = s.total - s.pending
  return (
    <BrickCard as="section" aria-label={tr('Tổng kết lượt học')} className="space-y-4 p-6 text-center">
      <h1 ref={headingRef} tabIndex={-1} className="font-display text-2xl font-extrabold text-[var(--base-text)] outline-none">
        {s.total === 0 ? tr('Lượt học dừng lại') : tr('Xong lượt học!')}
      </h1>
      {endReason !== 'complete' && <p role="status" className="text-sm font-semibold text-[var(--base-text)]">{END_REASON_TEXT[endReason]}</p>}
      {s.total > 0 && (
        <div className="flex flex-wrap justify-center gap-3">
          {graded > 0 && (
            <p className="inline-flex items-center gap-2 rounded-2xl status-correct px-4 py-3 text-lg font-extrabold">
              <CheckCircle2 size={20} aria-hidden="true" />{' '}{tr('Đúng {0}/{1}', s.correct, graded)}
            </p>
          )}
          {s.pending > 0 && (
            <p className="inline-flex items-center gap-2 rounded-2xl status-info px-4 py-3 text-base font-bold">
              <Clock size={18} aria-hidden="true" />{' '}{tr('{0} bài đang chấm', s.pending)}
            </p>
          )}
        </div>
      )}
      {s.pending > 0 && (
        <div className="space-y-2">
          <p className="text-xs muted-text">
            {tr('Bài đang chấm chưa tính vào kết quả và sẽ không tự chấm khi bạn rời trang này. Bấm “Chấm lại” để chấm ngay; chưa được thì thử lại sau ở trang Lỗi của tôi.')}
          </p>
          <button type="button" className="secondary-button inline-flex min-h-11 items-center gap-1.5 text-sm" disabled={regrading} onClick={() => void regrade()}
            aria-label={tr('Chấm lại {0} bài đang chấm', s.pending)}>
            <RefreshCw size={15} aria-hidden="true" /> {regrading ? tr('Đang chấm lại…') : tr('Chấm lại')}
          </button>
        </div>
      )}
      {regradeNote && <p role="status" className="text-sm font-semibold text-[var(--base-text)]">{regradeNote}</p>}
      {errors.length > 0 && (
        <section aria-label={tr('Điểm cần luyện thêm')} className="space-y-3 rounded-2xl border-2 border-[var(--base-border)] bg-[var(--base-page)] p-4 text-left">
          <h2 className="font-display text-lg font-extrabold text-[var(--base-text)]">{tr('Điểm cần luyện thêm')}</h2>
          <ul className="space-y-3">
            {errors.map((err) => (
              <li key={err.code} data-testid={`lesson-error-${err.code}`} className="space-y-2">
                <p className="font-bold text-[var(--base-text)]">
                  {errorLabel(errorNames, err.code)}
                  <span className="ml-2 text-sm font-semibold text-[var(--base-muted)]">{tr('{0} bài', err.count)}</span>
                </p>
                <div className="flex flex-wrap gap-2">
                  <Link to={`/practice?error=${encodeURIComponent(err.code)}&size=5`} className="feature-button min-h-11 text-sm"
                    aria-label={tr('Luyện 5 câu: {0}', errorLabel(errorNames, err.code))}>
                    <Dumbbell size={15} aria-hidden="true" />{' '}{tr('Luyện 5 câu')}
                  </Link>
                  <Link to={`/chat?attempt=${encodeURIComponent(err.attemptId)}`} className="ghost-button min-h-11 text-sm"
                    aria-label={tr('Hỏi gia sư: {0}', errorLabel(errorNames, err.code))}>
                    <MessageCircleQuestion size={15} aria-hidden="true" />{' '}{tr('Hỏi gia sư')}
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
            <Dumbbell size={16} aria-hidden="true" />{' '}{tr('Luyện 5 câu cùng chủ điểm')}
          </Link>
        )}
        <Link to="/learn" onClick={onLeave} className="ghost-button"><Home size={16} aria-hidden="true" />{' '}{tr('Về trang Học')}</Link>
      </div>
    </BrickCard>
  )
}
