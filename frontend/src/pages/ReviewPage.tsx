/** "Ôn tập hôm nay" (Tuần 7A): thẻ đến hạn (đã giới hạn số bài/ngày ở máy chủ), làm lần lượt, báo lên/xuống hộp Leitner. */
import { useCallback, useEffect, useState } from 'react'
import { Link, useNavigate, useSearchParams } from 'react-router-dom'
import { CalendarCheck } from 'lucide-react'
import { api } from '../api/client'
import { ExerciseRunner } from '../components/ExerciseRunner'
import { MascotSlot } from '../components/MascotSlot'
import { ResultPanel } from '../components/ResultPanel'
import { EmptyState, ErrorState, LoadingState, toUiError, type UiError } from '../components/States'
import { VocabDeck } from '../components/VocabDeck'
import { useAttemptFlow } from '../hooks/useAttemptFlow'
import { useLanguageInfo } from '../hooks/useLanguageInfo'
import { TYPE_LABELS } from '../lib/exercises'
import { lessonTitle } from '../lib/progress'
import type { Exercise, ReviewSummary } from '../types'
import { tr } from '../i18n.ts'

/** Báo cho thanh điều hướng cập nhật huy hiệu số bài ôn. */
export function notifyReviewChanged() {
  window.dispatchEvent(new Event('review-changed'))
}

export function ReviewPage() {
  const [params, setParams] = useSearchParams()
  const activeTab = params.get('tab') === 'vocab' ? 'vocab' : 'exercise'
  const navigate = useNavigate()
  const { errorNames, lessons } = useLanguageInfo()
  const [queue, setQueue] = useState<Exercise[]>([])
  const [summary, setSummary] = useState<ReviewSummary | null>(null)
  const [index, setIndex] = useState(0)
  const [done, setDone] = useState({ correct: 0, total: 0 })
  const [state, setState] = useState<'loading' | 'ready' | 'error'>('loading')
  const [loadError, setLoadError] = useState<UiError | null>(null)
  const flow = useAttemptFlow()
  const { reset } = flow

  const load = useCallback(async () => {
    reset()
    setState('loading')
    try {
      const [due, sum] = await Promise.all([api.reviewDue(), api.reviewSummary()])
      setQueue(due)
      setSummary(sum)
      setIndex(0)
      setDone({ correct: 0, total: 0 })
      setState('ready')
    } catch (caught) {
      setLoadError(toUiError(caught))
      setState('error')
    }
  }, [reset])

  useEffect(() => { load() }, [load])

  useEffect(() => {
    const r = flow.result
    if (r && r.grading_status === 'graded') {
      setDone((d) => ({ correct: d.correct + (r.is_correct ? 1 : 0), total: d.total + 1 }))
      notifyReviewChanged()
    }
  }, [flow.result])

  const current = queue[index]
  const finished = state === 'ready' && queue.length > 0 && index >= queue.length

  function next() {
    reset()
    setIndex((i) => i + 1)
  }

  return (
    <div data-feature="review" className="mx-auto max-w-3xl space-y-6">
      <header className="flex items-center gap-4">
        <MascotSlot feature="review" />
        <div className="min-w-0">
          <h1 className="text-2xl font-semibold tracking-tight strong-text">{tr('Ôn tập hôm nay')}</h1>
          <p className="text-sm muted-text">{tr('Ôn lại những bài từng vấp và thẻ từ vựng, đúng lúc sắp quên.')}</p>
        </div>
      </header>

      <div className="flex flex-wrap items-center gap-2 border-b border-[var(--border)] pb-2" role="tablist" aria-label={tr('Loại ôn tập')}>
        <button
          type="button"
          role="tab"
          aria-selected={activeTab === 'exercise'}
          className={`min-h-11 rounded-xl px-4 py-2 text-sm font-semibold ${activeTab === 'exercise' ? 'feature-button' : 'ghost-button'}`}
          onClick={() => {
            const next = new URLSearchParams(params)
            next.delete('tab')
            setParams(next)
          }}
        >
          {tr('Ôn bài tập')}
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={activeTab === 'vocab'}
          className={`min-h-11 rounded-xl px-4 py-2 text-sm font-semibold ${activeTab === 'vocab' ? 'feature-button' : 'ghost-button'}`}
          onClick={() => {
            const next = new URLSearchParams(params)
            next.set('tab', 'vocab')
            setParams(next)
          }}
        >
          {tr('Từ vựng')}
        </button>
      </div>

      {activeTab === 'vocab' ? (
        <VocabDeck />
      ) : (
        <>
          {summary && (
            <dl className="grid grid-cols-3 gap-3 text-center">
              {[[tr('Đến hạn hôm nay'), summary.due_today], [tr('Ngày mai'), summary.due_tomorrow], [tr('Đã thuộc'), summary.completed]].map(([label, value]) => (
                <div key={label} className="feature-card px-3 py-3">
                  <dt className="text-xs muted-text">{label}</dt>
                  <dd className="text-xl font-semibold strong-text">{value}</dd>
                </div>
              ))}
            </dl>
          )}

          {state === 'loading' && <LoadingState label={tr('Đang tải bài ôn…')} />}
          {state === 'error' && loadError && <ErrorState error={loadError} onRetry={load} />}

          {state === 'ready' && queue.length === 0 && (
            <EmptyState title={tr('Hôm nay không có bài ôn')} action={<Link to="/learn" className="feature-button">{tr('Học bài mới')}</Link>}>
              {summary && summary.due_tomorrow > 0 ? tr('Ngày mai có {0} bài đến hạn.', summary.due_tomorrow) : tr('Khi bạn vấp ở một bài, nó sẽ quay lại đây đúng lúc để ôn.')}
            </EmptyState>
          )}

          {finished && (
            <EmptyState title={tr('Xong bài ôn hôm nay! 🎉')} action={<button type="button" className="feature-button" onClick={load}>{tr('Tải lại danh sách')}</button>}>
              {tr('Bạn ôn đúng {0}/{1} bài. Bài đúng sẽ quay lại thưa hơn; bài chưa đúng sẽ gặp lại sớm.', done.correct, done.total)}
            </EmptyState>
          )}

          {state === 'ready' && current && (
            <>
              <div className="flex items-center justify-between gap-3 text-sm">
                <p className="flex items-center gap-2 font-semibold strong-text"><CalendarCheck size={16} aria-hidden="true" />{tr('Bài {0}/{1}', index + 1, queue.length)}</p>
                <p className="muted-text">{TYPE_LABELS[current.exercise_type]} · {lessonTitle(lessons, current.document_id) || current.topic}</p>
              </div>
              <div className="h-2 overflow-hidden rounded-full bg-[var(--soft)]" role="progressbar" aria-label={tr('Tiến độ ôn tập')}
                aria-valuemin={0} aria-valuemax={queue.length} aria-valuenow={index}>
                <div className="h-full bg-[var(--accent)]" style={{ width: `${(index / queue.length) * 100}%` }} />
              </div>
              <section className="card px-5 py-6 sm:px-7" aria-label={tr('Bài ôn')}>
                {flow.result ? (
                  <ResultPanel attempt={flow.result} errorNames={errorNames} pending={flow.pending} onRegrade={flow.regradeNow} withMascot
                    onNext={next} nextLabel={index + 1 < queue.length ? tr('Bài ôn tiếp theo') : tr('Xem tổng kết')}
                    onAskTutor={() => navigate(`/chat?attempt=${encodeURIComponent(flow.result!.attempt_id)}`)} />
                ) : (
                  <ExerciseRunner key={current.exercise_id} exercise={current} submitting={flow.submitting}
                    onSubmit={(answer) => flow.submit(current.exercise_id, answer)} />
                )}
                {flow.error && <div className="mt-4"><ErrorState error={flow.error} compact /></div>}
              </section>
            </>
          )}
        </>
      )}
    </div>
  )
}
