/**
 * Làm thẻ ôn (bản gộp mục 7b), toàn màn hình. Từ vựng: thẻ lật + tự đánh giá. Lỗi cần ôn: làm lại bài và máy chủ chấm,
 * vì đáp án chỉ được trả sau khi nộp. Lịch Leitner do máy chủ cập nhật như trước.
 */
import { useCallback, useEffect, useRef, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { X } from 'lucide-react'
import { api } from '../api/client'
import { Confetti } from '../components/Confetti'
import { ExerciseRunner } from '../components/ExerciseRunner'
import { ResultPanel } from '../components/ResultPanel'
import { EmptyState, ErrorState, LoadingState, toUiError, type UiError } from '../components/States'
import { FlipCard } from '../components/review/FlipCard'
import { TrialDot } from '../components/review/TrialDot'
import { useAttemptFlow } from '../hooks/useAttemptFlow'
import { useLanguageInfo } from '../hooks/useLanguageInfo'
import { doneCount, isTrial, notifyReviewChanged, rate, startSession, type Outcome, type Rating, type SessionState } from '../lib/reviewSession'
import type { Exercise } from '../types'
import { tr } from '../i18n.ts'

export function ReviewSessionPage() {
  const [session, setSession] = useState<SessionState | null>(null)
  const [loadError, setLoadError] = useState<UiError | null>(null)
  const [saveError, setSaveError] = useState<UiError | null>(null)
  const [busy, setBusy] = useState(false)
  const busyRef = useRef(false)
  /** Đổi mỗi lượt đánh giá để thẻ quay lại ("Gần nhớ") cũng úp xuống như mới. */
  const [turn, setTurn] = useState(0)

  const load = useCallback(async () => {
    setLoadError(null)
    try {
      const [words, exercises] = await Promise.all([api.vocabDue(), api.reviewDue()])
      setSession(startSession(words, exercises))
    } catch (caught) {
      setLoadError(toUiError(caught))
    }
  }, [])
  useEffect(() => { void load() }, [load])

  const finishCard = useCallback((outcome: Outcome) => {
    setSession((s) => s && rate(s, outcome))
    setTurn((t) => t + 1)
  }, [])

  const card = session?.queue[0]
  const rateWord = useCallback(async (r: Rating) => {
    if (busyRef.current || card?.kind !== 'word') return
    setSaveError(null)
    // "Gần nhớ": API chỉ nhận nhớ/chưa nhớ → chưa ghi lịch, thẻ quay lại cuối lượt.
    if (r === 'near') { finishCard('near'); return }
    busyRef.current = true
    setBusy(true)
    try {
      await api.vocabReview({ word: card.word.word, remembered: r === 'known', submission_key: `${card.word.word}-${Date.now()}`.slice(-64) })
      notifyReviewChanged()
      finishCard(r)
    } catch (caught) {
      setSaveError(toUiError(caught))
    } finally {
      busyRef.current = false
      setBusy(false)
    }
  }, [card, finishCard])

  const total = session?.total ?? 0
  const done = session ? doneCount(session) : 0
  return (
    <div data-feature="review" className="mx-auto flex min-h-[calc(100vh-3rem)] max-w-2xl flex-col gap-5">
      <header className="flex items-center gap-3">
        <Link to="/review" className="ghost-button min-h-11 min-w-11 shrink-0" aria-label={tr('Thoát, về trang Ôn tập')}><X size={20} aria-hidden="true" /></Link>
        <div className="lesson-progress review-progress flex-1" role="progressbar" aria-label={tr('Tiến độ ôn tập')} aria-valuemin={0} aria-valuemax={total} aria-valuenow={done}>
          <span style={{ width: `${total ? (done / total) * 100 : 0}%` }} />
        </div>
        {total > 0 && <span className="shrink-0 text-sm font-extrabold">{Math.min(done + 1, total)}/{total}</span>}
      </header>
      <h1 className="sr-only">{tr('Làm thẻ ôn')}</h1>
      {loadError && <ErrorState error={loadError} onRetry={load} />}
      {!session && !loadError && <LoadingState label={tr('Đang tải thẻ ôn…')} />}
      {session && total === 0 && (
        <EmptyState title={tr('Hôm nay hết thẻ rồi, giỏi quá!')} action={<Link to="/review" className="review-button">{tr('Về Ôn tập')}</Link>} />
      )}
      {card?.kind === 'word' && <FlipCard key={turn} card={card.word} busy={busy} onRate={rateWord} />}
      {card?.kind === 'error' && <ErrorCard key={turn} exercise={card.exercise} onDone={finishCard} />}
      {saveError && <ErrorState error={saveError} compact />}
      {session && total > 0 && !card && <Summary session={session} />}
    </div>
  )
}

function ErrorCard({ exercise, onDone }: { exercise: Exercise; onDone: (o: Outcome) => void }) {
  const navigate = useNavigate()
  const { errorNames } = useLanguageInfo()
  const flow = useAttemptFlow()
  const result = flow.result
  const graded = result?.grading_status === 'graded'
  useEffect(() => { if (graded) notifyReviewChanged() }, [graded])
  return (
    <section className={`card px-5 py-6 sm:px-7 ${graded && !result?.is_correct ? 'lesson-card--wrong' : ''}`} aria-label={tr('Bài ôn')}>
      {isTrial(exercise.review_status) && <div className="mb-3"><TrialDot /></div>}
      {result ? (
        <ResultPanel attempt={result} errorNames={errorNames} pending={flow.pending} onRegrade={flow.regradeNow} withMascot stickyActions
          onNext={() => onDone(!graded ? 'pending' : result.is_correct ? 'known' : 'forgot')} nextLabel={tr('Thẻ tiếp theo')}
          onAskTutor={() => navigate(`/chat?attempt=${encodeURIComponent(result.attempt_id)}`)} />
      ) : (
        <ExerciseRunner exercise={exercise} submitting={flow.submitting} stickyActions onSubmit={(answer) => flow.submit(exercise.exercise_id, answer)} />
      )}
      {flow.error && <div className="mt-4"><ErrorState error={flow.error} compact /></div>}
    </section>
  )
}

function Summary({ session }: { session: SessionState }) {
  const ref = useRef<HTMLHeadingElement>(null)
  useEffect(() => { ref.current?.focus() }, [])
  const { counts, total } = session
  const rows = [['known', tr('Nhớ rồi'), counts.known], ['near', tr('Gần nhớ'), counts.near], ['forgot', tr('Chưa nhớ'), counts.forgot]] as const
  return (
    <section className="card relative flex flex-col items-center gap-5 px-5 py-10 text-center" data-testid="review-summary">
      <Confetti />
      <h2 ref={ref} tabIndex={-1} className="result-pop font-display text-3xl font-extrabold outline-none">{tr('Xong lượt ôn!')}</h2>
      <p className="muted-text">{tr('Bạn đã ôn {0} thẻ.', total)}</p>
      <dl className="grid w-full max-w-md grid-cols-3 gap-3">
        {rows.map(([id, label, n]) => (
          <div key={id} className={`rate-stat rate-button--${id}`}><dt className="text-sm font-bold">{label}</dt><dd className="font-display text-3xl font-extrabold">{n}</dd></div>
        ))}
      </dl>
      {counts.pending > 0 && <p className="text-sm muted-text">{tr('{0} bài đang chờ chấm.', counts.pending)}</p>}
      <Link to="/review" className="review-button w-full max-w-md">{tr('Về Ôn tập')}</Link>
    </section>
  )
}
