/** "Học hôm nay" (Tuần 7A): bài tiếp theo + lý do đề xuất, làm bài 5 dạng, kết quả sau khi chấm, hỏi gia sư về bài này. */
import { useCallback, useEffect, useState } from 'react'
import { Link, useNavigate, useSearchParams } from 'react-router-dom'
import { Lightbulb, X } from 'lucide-react'
import { api } from '../api/client'
import { DictationPanel } from '../components/DictationPanel'
import { ExerciseRunner } from '../components/ExerciseRunner'
import { MascotSlot } from '../components/MascotSlot'
import { ResultPanel } from '../components/ResultPanel'
import { EmptyState, ErrorState, LoadingState, toUiError, type UiError } from '../components/States'
import { TodayCard } from '../components/TodayCard'
import { useAttemptFlow } from '../hooks/useAttemptFlow'
import { useLanguageInfo } from '../hooks/useLanguageInfo'
import { isTypingTarget, reasonText } from '../lib/exercises'
import { directMascot, IDLE_LONG_MS } from '../lib/mascot'
import { useIdle } from '../hooks/useIdle'
import { lessonTitle } from '../lib/progress'
import type { Exercise } from '../types'

export function LearnPage() {
  const [params, setParams] = useSearchParams()
  const topic = params.get('topic')
  const activeTab = params.get('tab') === 'dictation' ? 'dictation' : 'exercise'
  const navigate = useNavigate()
  const { errorNames, lessons } = useLanguageInfo()
  const [exercise, setExercise] = useState<Exercise | null>(null)
  const [state, setState] = useState<'loading' | 'ready' | 'empty' | 'error'>('loading')
  const [loadError, setLoadError] = useState<UiError | null>(null)
  const flow = useAttemptFlow()
  const { reset } = flow

  const load = useCallback(async () => {
    reset()
    setState('loading')
    try {
      setExercise(await api.nextExercise({ topic }))
      setState('ready')
    } catch (caught) {
      const ui = toUiError(caught)
      if (ui.code === 'exercise_not_available') setState('empty')
      else { setLoadError(ui); setState('error') }
    }
  }, [topic, reset])

  useEffect(() => { load() }, [load])

  // Phím N: bài tiếp theo (khi đã có kết quả và không đang gõ).
  useEffect(() => {
    if (!flow.result) return
    function onKey(event: KeyboardEvent) {
      if ((event.key === 'n' || event.key === 'N') && !event.ctrlKey && !event.metaKey && !event.altKey && !isTypingTarget(event.target)) {
        event.preventDefault()
        load()
      }
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [flow.result, load])

  const reason = reasonText(exercise?.reason)
  const idle = useIdle(IDLE_LONG_MS)
  const headerMascot = flow.submitting ? directMascot('thinking') : idle ? directMascot('idle_long')
    : { expression: 'idle' as const, reaction: null, bubble: exercise ? reason.title + '! Mình cùng làm nhé.' : 'Chào bạn! Mình là Rùa Bảo.' }

  return (
    <div data-feature="learn" className="mx-auto max-w-3xl space-y-6">
      <header className="flex items-center gap-4">
        <MascotSlot feature="learn" character={!flow.result} state={headerMascot} reactKey={flow.submitting ? 1 : 0} showBubble />
        <div className="min-w-0">
          <h1 className="text-2xl font-semibold tracking-tight strong-text">Bài tập hôm nay</h1>
          <p className="text-sm muted-text">Mỗi bài một chút, hệ thống chọn bài phù hợp với bạn.</p>
        </div>
      </header>

      <TodayCard />

      <div className="flex flex-wrap items-center gap-2 border-b border-[var(--border)] pb-2" role="tablist" aria-label="Chế độ học">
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
          Bài tập
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={activeTab === 'dictation'}
          className={`min-h-11 rounded-xl px-4 py-2 text-sm font-semibold ${activeTab === 'dictation' ? 'feature-button' : 'ghost-button'}`}
          onClick={() => {
            const next = new URLSearchParams(params)
            next.set('tab', 'dictation')
            setParams(next)
          }}
        >
          Chép chính tả
        </button>
        <Link to="/packs" className="ghost-button ml-auto min-h-11 text-sm font-semibold">
          Gói bài ngắn
        </Link>
      </div>

      {activeTab === 'dictation' ? (
        <DictationPanel />
      ) : (
        <>
          {topic && (
            <p className="flex flex-wrap items-center gap-2 text-sm">
              <span className="chip status-info">Đang luyện: {lessonTitle(lessons, topic)}</span>
              <button type="button" className="ghost-button" onClick={() => setParams({})}><X size={14} aria-hidden="true" />Bỏ lọc chủ đề</button>
            </p>
          )}

          {state === 'loading' && <LoadingState label="Đang chọn bài cho bạn…" />}
          {state === 'error' && loadError && <ErrorState error={loadError} onRetry={load} />}
          {state === 'empty' && (
            <EmptyState title="Chưa có bài phù hợp lúc này" action={topic ? <button type="button" className="feature-button" onClick={() => setParams({})}>Học chủ đề khác</button> : undefined}>
              Ngân hàng bài tập chưa có bài cho lựa chọn này. Hãy thử lại sau hoặc trò chuyện với gia sư AI.
            </EmptyState>
          )}

          {state === 'ready' && exercise && (
            <>
              <div className="feature-card flex items-start gap-3 px-5 py-4" role="note" aria-label="Vì sao có bài này">
                <Lightbulb size={20} aria-hidden="true" className="mt-0.5 shrink-0 accent-text" />
                <div className="text-sm">
                  <p className="font-semibold strong-text">{reason.title}</p>
                  <p className="mt-0.5">{reason.detail}</p>
                  <p className="mt-1 muted-text">Chủ đề: {lessonTitle(lessons, exercise.document_id) || exercise.topic} · Trình độ {exercise.level_code}</p>
                </div>
              </div>

              <section className="card px-5 py-6 sm:px-7" aria-label="Bài tập">
                {flow.result ? (
                  <ResultPanel attempt={flow.result} errorNames={errorNames} pending={flow.pending} withMascot
                    onNext={load} onRegrade={flow.regradeNow}
                    onAskTutor={() => navigate(`/chat?attempt=${encodeURIComponent(flow.result!.attempt_id)}`)} />
                ) : (
                  <ExerciseRunner key={exercise.exercise_id} exercise={exercise} submitting={flow.submitting}
                    onSubmit={(answer) => flow.submit(exercise.exercise_id, answer)} />
                )}
                {flow.error && <div className="mt-4"><ErrorState error={flow.error} compact /></div>}
              </section>

              <p className="text-center text-sm muted-text">
                Muốn xem lại lỗi hay gặp? <Link to="/errors" className="font-semibold accent-text underline-offset-2 hover:underline">Lỗi của tôi</Link>
              </p>
            </>
          )}
        </>
      )}
    </div>
  )
}
