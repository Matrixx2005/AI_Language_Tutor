/**
 * Tuần 12B (Mục 3): Phiên "Luyện 5 câu" chạy tuần tự đúng bộ bài từ POST /api/v1/practice/sets.
 * - Hiển thị tiến độ x/N (hoặc thu ngắn trung thực kèm notice_vi khi kho thiếu).
 * - Dùng luồng sửa lỗi 2 lần thử lại (useAttemptFlow.submitRetry + ExerciseRunner + ResultPanel).
 * - Cuối phiên: tóm tắt đúng x/N, các lỗi còn lại, gợi ý bài tiếp từ recommend_lessons, cập nhật mục tiêu ngày.
 */
import { useCallback, useEffect, useState } from 'react'
import { Link, useNavigate, useSearchParams } from 'react-router-dom'
import { api } from '../api/client'
import { AnimatedBuddy } from '../components/buddy/AnimatedBuddy'
import { ExerciseRunner } from '../components/ExerciseRunner'
import { QuickLessonCard } from '../components/QuickLessonCard'
import { ResultPanel } from '../components/ResultPanel'
import { EmptyState, ErrorState, LoadingState, toUiError, type UiError } from '../components/States'
import { BrickBadge, BrickButton, BrickCard, ProgressBar } from '../components/ui'
import { COPY } from '../copy/vi'
import { useAttemptFlow } from '../hooks/useAttemptFlow'
import { useLanguageInfo } from '../hooks/useLanguageInfo'
import { useBuddy } from '../lib/buddy'
import { mayNeedAi } from '../lib/exercises'
import { errorLabel, safeLessonTitle } from '../lib/progress'
import type {
  Dashboard,
  Exercise,
  ExerciseType,
  LessonRecommendationItem,
  PracticeSetResponse,
  QuickLessonCard as QuickLessonCardData,
} from '../types'
import { tr } from '../i18n.ts'

interface SessionOutcome {
  exerciseId: string
  isCorrect: boolean
  errorType: string | null
}

function toExercise(item: PracticeSetResponse['exercises'][number]): Exercise {
  return {
    exercise_id: item.exercise_id,
    language_code: item.language_code,
    level_code: item.level_code,
    exercise_type: item.exercise_type as ExerciseType,
    document_id: item.document_id,
    topic: item.document_id,
    prompt: item.prompt,
    review_status: 'unreviewed',
    reason: null,
  }
}

export function PracticeSetPage() {
  const [params] = useSearchParams()
  const navigate = useNavigate()
  const buddy = useBuddy()
  const { errorNames } = useLanguageInfo()

  const targetError = params.get('error') || null
  const targetTopic = params.get('topic') || null
  const requestedSize = Math.max(1, Math.min(10, Number(params.get('size')) || 5))

  const [setResp, setSetResp] = useState<PracticeSetResponse | null>(null)
  const [loading, setLoading] = useState(true)
  const [loadError, setLoadError] = useState<UiError | null>(null)
  const [index, setIndex] = useState(0)
  const [outcomes, setOutcomes] = useState<SessionOutcome[]>([])
  const [finished, setFinished] = useState(false)
  const [lessonCard, setLessonCard] = useState<QuickLessonCardData | null>(null)
  const [nextRec, setNextRec] = useState<LessonRecommendationItem | null>(null)
  const [todayGoal, setTodayGoal] = useState<Pick<Dashboard, 'done_today' | 'daily_goal'> | null>(null)

  const flow = useAttemptFlow()
  const { reset } = flow

  const loadSet = useCallback(async () => {
    reset()
    setLoading(true)
    setLoadError(null)
    setIndex(0)
    setOutcomes([])
    setFinished(false)
    setLessonCard(null)
    try {
      const res = await api.createPracticeSet({
        target_error_type: targetError,
        target_lesson_id: targetTopic,
        size: requestedSize,
      })
      setSetResp(res)
    } catch (caught) {
      setLoadError(toUiError(caught))
    } finally {
      setLoading(false)
    }
  }, [targetError, targetTopic, requestedSize, reset])

  useEffect(() => { loadSet() }, [loadSet])

  // Khi kết thúc phiên: tải gợi ý bài tiếp theo (recommend_lessons) và cập nhật mục tiêu ngày
  useEffect(() => {
    if (!finished) return
    let active = true
    Promise.resolve(api.learnRecommendations?.())
      .then((r) => {
        if (active && r?.recommendations?.length) setNextRec(r.recommendations[0])
      })
      .catch(() => {})
    Promise.resolve(api.dashboard?.())
      .then((d) => {
        if (active && d) setTodayGoal({ done_today: d.done_today, daily_goal: d.daily_goal })
      })
      .catch(() => {})
    return () => { active = false }
  }, [finished])

  const exercises = setResp?.exercises ?? []
  const total = exercises.length
  const currentItem = exercises[index] ?? null
  const currentExercise = currentItem ? toExercise(currentItem) : null

  function handleNext() {
    if (!currentItem || !flow.result) return
    const nextOutcomes: SessionOutcome[] = [
      ...outcomes,
      {
        exerciseId: currentItem.exercise_id,
        isCorrect: Boolean(flow.result.is_correct),
        errorType: flow.result.is_correct ? null : (flow.result.error_types[0] ?? currentItem.error_type),
      },
    ]
    setOutcomes(nextOutcomes)
    reset()
    setLessonCard(null)
    if (index + 1 >= total) {
      setFinished(true)
    } else {
      setIndex(index + 1)
    }
  }

  async function openCard(lessonId: string) {
    try {
      setLessonCard(await api.getLessonCard(lessonId))
    } catch {
      setLessonCard(null)
    }
  }

  const correctCount = outcomes.filter((o) => o.isCorrect).length
  const remainingErrors = Array.from(new Set(outcomes.map((o) => o.errorType).filter(Boolean))) as string[]

  return (
    <div data-feature="learn" className="mx-auto max-w-3xl space-y-6">
      <header className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="font-display text-2xl font-extrabold text-[var(--base-text)]">{COPY.PRACTICE_SESSION_TITLE}</h1>
          {targetError && (
            <p className="text-sm text-[var(--base-muted)]">
              {tr('Tập trung vào lỗi:')}{' '}<strong>{errorLabel(errorNames, targetError)}</strong>
            </p>
          )}
        </div>
        {total > 0 && !finished && (
          <BrickBadge variant="blue">
            {COPY.PRACTICE_PROGRESS(index + 1, total)}
          </BrickBadge>
        )}
      </header>

      {loading && <LoadingState label={tr('Đang chuẩn bị bộ câu hỏi cho bạn…')} />}
      {loadError && <ErrorState error={loadError} onRetry={loadSet} />}

      {!loading && !loadError && setResp?.notice_vi && (
        <div
          role="status"
          aria-live="polite"
          data-testid="practice-set-notice"
          className="rounded-2xl border border-[var(--base-border)] bg-[var(--chat-soft)] px-4 py-3 text-sm font-medium text-[var(--base-text)]"
        >
          {setResp.notice_vi}
        </div>
      )}

      {!loading && !loadError && total === 0 && (
        <EmptyState
          title={tr('Chưa có thêm câu mới cho phần này')}
          action={
            <div className="flex flex-wrap gap-2">
              <Link to="/errors" className="secondary-button">{COPY.PRACTICE_BACK_ERRORS}</Link>
              <Link to="/learn" className="feature-button">{COPY.PRACTICE_BACK_LEARN}</Link>
            </div>
          }
        >
          {setResp?.notice_vi ?? tr('Bạn đã hoàn thành hết các câu có sẵn trong 24 giờ qua.')}
        </EmptyState>
      )}

      {!loading && !loadError && total > 0 && !finished && currentExercise && (
        <>
          <ProgressBar
            value={index + (flow.result ? 1 : 0)}
            max={total}
            label={COPY.PRACTICE_PROGRESS(index + 1, total)}
          />

          <section className="card px-5 py-6 sm:px-7" aria-label={tr('Câu hỏi luyện tập')}>
            {flow.result ? (
              <ResultPanel
                attempt={flow.result}
                errorNames={errorNames}
                pending={flow.pending}
                nextLabel={index + 1 >= total ? tr('Xem tổng kết') : tr('Câu tiếp theo')}
                onNext={handleNext}
                onRegrade={flow.regradeNow}
                onOpenLessonCard={() => openCard(currentExercise.document_id)}
                onAskTutor={() => navigate(`/chat?attempt=${encodeURIComponent(flow.result!.attempt_id)}`)}
              />
            ) : (
              <ExerciseRunner
                key={currentExercise.exercise_id}
                exercise={currentExercise}
                submitting={flow.submitting}
                retryHint={flow.retryHint}
                focusSignal={flow.focusTick}
                onRetryClick={flow.triggerRetryFocus}
                onSubmit={(answer) => flow.submit(currentExercise.exercise_id, answer)}
                onSubmitPayload={
                  !mayNeedAi(currentExercise.exercise_type) && typeof api.submitRetryAttempt === 'function'
                    ? (payload, label) => flow.submitRetry(currentExercise.exercise_id, payload, label)
                    : undefined
                }
              />
            )}
            {flow.error && <div className="mt-4"><ErrorState error={flow.error} compact /></div>}
          </section>

          {lessonCard && <QuickLessonCard card={lessonCard} onClose={() => setLessonCard(null)} />}
        </>
      )}

      {finished && (
        <BrickCard studs as="section" aria-label={COPY.PRACTICE_SUMMARY_TITLE} className="space-y-4 p-6">
          <div className="flex flex-wrap items-center gap-4">
            <AnimatedBuddy kind={buddy.kind} color={buddy.color} size={76} title={buddy.name} />
            <div>
              <h2 className="font-display text-xl font-extrabold text-[var(--base-text)]">{COPY.PRACTICE_SUMMARY_TITLE}</h2>
              <p className="mt-1 text-base font-bold text-[var(--base-text)]">
                {COPY.PRACTICE_SUMMARY_SCORE(correctCount, total)}
              </p>
              {todayGoal && (
                <p className="mt-1 text-sm text-[var(--base-muted)]">
                  {tr('Mục tiêu hôm nay:')}{' '}<strong>{todayGoal.done_today}/{todayGoal.daily_goal}</strong>{' '}{tr('bài')}
                </p>
              )}
            </div>
          </div>

          {remainingErrors.length > 0 && (
            <div className="space-y-1.5">
              <p className="text-sm font-semibold text-[var(--base-text)]">{tr('Lỗi cần chú ý thêm:')}</p>
              <div className="flex flex-wrap gap-2">
                {remainingErrors.map((err) => (
                  <BrickBadge key={err} variant="yellow">{errorLabel(errorNames, err)}</BrickBadge>
                ))}
              </div>
            </div>
          )}

          {nextRec && (
            <div className="rounded-2xl bg-[var(--chat-soft)] p-4 text-sm space-y-1">
              <p className="font-bold text-[var(--base-text)]">{tr('Gợi ý học tiếp: {0} ({1})', safeLessonTitle(nextRec.title), nextRec.level)}</p>
              <p className="text-[var(--base-muted)]">{nextRec.reason_vi}</p>
            </div>
          )}

          <div className="flex flex-wrap gap-3 pt-1">
            <BrickButton variant="green" onClick={() => navigate(nextRec ? `/learn?topic=${encodeURIComponent(nextRec.lesson_id)}` : '/learn')}>
              {COPY.PRACTICE_BACK_LEARN}
            </BrickButton>
            <Link to="/errors" className="secondary-button">{COPY.PRACTICE_BACK_ERRORS}</Link>
          </div>
        </BrickCard>
      )}
    </div>
  )
}
