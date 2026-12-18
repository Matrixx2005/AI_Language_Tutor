/**
 * Một buổi từ vựng (?mode=learn|review|test|hard&set=…).
 * learn: ôn từ đến hạn trước (có thể "Để sau") → thẻ từ mới → kiểm tra cuối buổi (nối từ + vài từ cũ) → tổng kết.
 */
import { useCallback, useEffect, useRef, useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { X } from 'lucide-react'
import { api } from '../api/client'
import { EmptyState, ErrorState, LoadingState, toUiError, type UiError } from '../components/States'
import { FlashDeck } from '../components/vocab/FlashDeck'
import { QuizRunner, type QuizOutcome } from '../components/vocab/QuizRunner'
import { WordList } from '../components/vocab/WordList'
import { COPY } from '../copy/vi'
import { LEARN_BATCH, mergeMissed } from '../lib/vocab'
import type { VocabCard, VocabQuiz, VocabQuizKind } from '../types'
import { tr } from '../i18n.ts'

type Stage =
  | { name: 'loading' }
  | { name: 'offer'; due: number }
  | { name: 'quiz'; quiz: VocabQuiz }
  | { name: 'cards'; cards: VocabCard[] }
  | { name: 'nothing'; text: string }
  | { name: 'done'; due: number }

const EMPTY: QuizOutcome = { correct: 0, total: 0, missed: [] }
const QUIZ_TITLES: Record<VocabQuizKind, string> = {
  due: tr('Ôn từ hôm nay'), check: tr('Kiểm tra cuối buổi'), set: tr('Kiểm tra bộ từ'), hard: tr('Luyện từ hay quên'),
}

export function VocabStudyPage() {
  const [params] = useSearchParams()
  const mode = params.get('mode') ?? 'review'
  const setId = params.get('set') ?? undefined
  return <Study key={`${mode}-${setId ?? ''}`} mode={mode} setId={setId} />
}

function Study({ mode, setId }: { mode: string; setId?: string }) {
  const [stage, setStage] = useState<Stage>({ name: 'loading' })
  const [learned, setLearned] = useState(0)
  const [outcome, setOutcome] = useState<QuizOutcome>(EMPTY)
  const [error, setError] = useState<UiError | null>(null)
  const lastStep = useRef<() => Promise<void>>(async () => undefined)
  const back = setId ? `/vocab/sets/${encodeURIComponent(setId)}` : '/vocab'

  /** Chạy một bước có gọi máy chủ; lỗi thì "Thử lại" chạy lại đúng bước đó. */
  const run = useCallback(async (step: () => Promise<void>) => {
    lastStep.current = step
    setError(null)
    setStage({ name: 'loading' })
    try { await step() } catch (caught) { setError(toUiError(caught)) }
  }, [])

  const finish = useCallback(async () => {
    const summary = await api.vocabSummary()
    setStage({ name: 'done', due: summary.due_today })
  }, [])

  const startQuiz = useCallback(async (kind: VocabQuizKind, words?: string[]) => {
    const quiz = await api.vocabStartQuiz({ kind, ...(kind === 'set' ? { set_id: setId } : {}), ...(words ? { words } : {}) })
    if (quiz.questions.length > 0) setStage({ name: 'quiz', quiz })
    else if (kind === 'check') await finish()
    else setStage({ name: 'nothing', text: tr('Hiện không có từ nào cần ôn. Bạn học từ mới nhé!') })
  }, [setId, finish])

  const startCards = useCallback(async () => {
    const [cards, summary] = await Promise.all([api.vocabNew(LEARN_BATCH, setId), api.vocabSummary()])
    if (cards.length > 0) setStage({ name: 'cards', cards })
    else setStage({ name: 'nothing', text: (summary.new_today ?? 0) >= summary.daily_new_limit ? COPY.VOCAB_DAILY_DONE(summary.daily_new_limit) : tr('Không còn từ mới ở đây. Bạn chọn bộ khác nhé!') })
  }, [setId])

  useEffect(() => {
    void run(async () => {
      if (mode === 'test') return startQuiz('set')
      if (mode === 'hard') return startQuiz('hard')
      if (mode !== 'learn') return startQuiz('due')
      const { due_today: due } = await api.vocabSummary()
      if (due > 0) setStage({ name: 'offer', due })
      else await startCards()
    })
  }, [mode, run, startQuiz, startCards])

  function quizDone(kind: VocabQuizKind, o: QuizOutcome) {
    setOutcome((prev) => ({ correct: prev.correct + o.correct, total: prev.total + o.total, missed: mergeMissed(prev.missed, o.missed) }))
    void run(mode === 'learn' && kind === 'due' ? startCards : finish)
  }

  function cardsDone(words: string[]) {
    setLearned(words.length)
    void run(() => startQuiz('check', words))
  }

  const title = stage.name === 'quiz' ? QUIZ_TITLES[stage.quiz.kind] : stage.name === 'done' ? tr('Tổng kết') : mode === 'learn' ? tr('Học từ mới') : tr('Ôn từ vựng')
  const more = stage.name === 'done' && stage.due > 0 && mode === 'review'
  return (
    <div data-feature="progress" className="mx-auto max-w-2xl space-y-5">
      <header className="flex items-center justify-between gap-3">
        <h1 className="font-display text-2xl font-extrabold text-[var(--base-text)]">{title}</h1>
        <Link to={back} aria-label={tr('Thoát buổi học')} className="grid size-12 shrink-0 place-items-center rounded-xl border-2 border-[var(--base-border)] bg-[var(--base-surface)]"><X size={20} aria-hidden="true" /></Link>
      </header>

      {error && <ErrorState error={error} onRetry={() => void run(lastStep.current)} />}
      {stage.name === 'loading' && !error && <LoadingState label={tr('Đang chuẩn bị…')} />}

      {stage.name === 'offer' && (
        <section className="feature-card space-y-4 p-6 text-center">
          <h2 className="font-display text-xl font-extrabold text-[var(--base-text)]">{tr('Ôn {0} từ đã học trước nhé?', stage.due)}</h2>
          <p className="muted-text">{tr('Những từ này đang đến lúc dễ quên. Ôn xong mình học từ mới ngay.')}</p>
          <div className="flex flex-wrap justify-center gap-3">
            <button type="button" className="feature-button" onClick={() => void run(() => startQuiz('due'))}>{tr('Ôn ngay')}</button>
            <button type="button" className="ghost-button" onClick={() => void run(startCards)}>{tr('Để sau')}</button>
          </div>
        </section>
      )}

      {stage.name === 'cards' && <FlashDeck cards={stage.cards} onDone={cardsDone} />}
      {stage.name === 'quiz' && <QuizRunner key={stage.quiz.quiz_id} quiz={stage.quiz} onDone={(o) => quizDone(stage.quiz.kind, o)} />}
      {stage.name === 'nothing' && <EmptyState title={stage.text} action={<Link to="/vocab" className="feature-button">{tr('Về trang Từ vựng')}</Link>} />}

      {stage.name === 'done' && (
        <>
          <section className="feature-card space-y-3 p-6 text-center">
            <h2 className="font-display text-xl font-extrabold text-[var(--base-text)]">{tr('Bạn đã hoàn thành buổi từ vựng!')}</h2>
            {learned > 0 && <p>{tr('Bạn vừa học {0} từ mới. Ngày mai mình ôn lại nhé.', learned)}</p>}
            {outcome.total > 0 && <p>{tr('Đúng ngay lần đầu {0}/{1} câu.', outcome.correct, outcome.total)}</p>}
            <div className="flex flex-wrap justify-center gap-3 pt-1">
              {more && (
                <button type="button" className="feature-button" onClick={() => { setOutcome(EMPTY); void run(() => startQuiz('due')) }}>{tr('Ôn tiếp {0} từ', stage.due)}</button>
              )}
              <Link to={back} className={more ? 'ghost-button' : 'feature-button'}>{setId ? tr('Về bộ từ') : tr('Về trang Từ vựng')}</Link>
            </div>
          </section>
          {outcome.missed.length > 0 && (
            <section aria-label={tr('Từ cần để ý')} className="space-y-3">
              <h2 className="font-display text-lg font-extrabold text-[var(--base-text)]">{tr('Từ cần để ý')}</h2>
              <WordList words={outcome.missed} />
            </section>
          )}
        </>
      )}
    </div>
  )
}
