/**
 * Làm một lượt ôn từ vựng. Chấm ở máy chủ; câu sai quay lại cuối lượt đến khi làm đúng (chỉ lần đầu tính vào lịch ôn).
 * Phím 1–4 chọn đáp án, Enter để kiểm tra và sang câu tiếp.
 */
import { useCallback, useState } from 'react'
import { QUESTION_LABELS } from '../../lib/vocab'
import type { VocabAnswerResult, VocabQuestion, VocabQuiz, VocabWordRow } from '../../types'
import { ProgressBar } from '../ui'
import { AnswerCard } from './AnswerCard'
import { MatchBoard } from './MatchBoard'
import { tr } from '../../i18n.ts'

export interface QuizOutcome { correct: number; total: number; missed: VocabWordRow[] }

export function QuizRunner({ quiz, onDone }: { quiz: VocabQuiz; onDone: (outcome: QuizOutcome) => void }) {
  const [queue, setQueue] = useState<{ question: VocabQuestion; attempt: number }[]>(() => quiz.questions.map((question) => ({ question, attempt: 0 })))
  const [finished, setFinished] = useState(0)
  const [outcome, setOutcome] = useState<QuizOutcome>({ correct: 0, total: 0, missed: [] })
  const current = queue[0]

  const next = useCallback((result: VocabAnswerResult | null) => {
    const [item, ...rest] = queue
    const missed = result !== null && result.status !== 'correct'
    let summary = outcome
    if (result && item.attempt === 0) {
      summary = {
        correct: outcome.correct + (missed ? 0 : 1),
        total: outcome.total + 1,
        missed: missed && result.word ? [...outcome.missed, result.word] : outcome.missed,
      }
      setOutcome(summary)
    }
    const left = missed ? [...rest, { question: item.question, attempt: item.attempt + 1 }] : rest
    setQueue(left)
    if (!missed) setFinished((n) => n + 1)
    if (left.length === 0) onDone(summary)
  }, [queue, outcome, onDone])

  if (!current) return null
  const { question, attempt } = current
  return (
    <section aria-label={tr('Câu hỏi từ vựng')} className="card space-y-5 p-5 sm:p-6">
      <div className="space-y-2">
        <p className="flex flex-wrap justify-between gap-2 text-sm font-semibold muted-text">
          <span>{tr('Câu {0}/{1}', finished + 1, quiz.questions.length)}</span>
          {attempt > 0 && <span className="text-[var(--warning-text)]">{tr('Làm lại câu chưa đúng')}</span>}
        </p>
        <ProgressBar value={finished} max={quiz.questions.length} label={tr('Tiến độ ôn từ')} />
      </div>
      <h2 className="text-lg font-bold text-[var(--base-text)]">{QUESTION_LABELS[question.type]}</h2>
      {question.type === 'match'
        ? <MatchBoard key={question.id} pairs={question.pairs ?? []} onDone={() => next(null)} />
        : <AnswerCard key={`${question.id}-${attempt}`} quizId={quiz.quiz_id} question={question} onNext={next} />}
    </section>
  )
}
