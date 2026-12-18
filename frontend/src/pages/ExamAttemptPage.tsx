/**
 * Một lượt làm đề (/exams/:attemptId): đang làm thì mỗi màn một câu, đã nộp thì hiện kết quả. Tải lại trang vẫn tiếp tục đúng chỗ
 * vì câu trả lời được lưu ở máy chủ. Máy chủ không gửi đáp án trước khi nộp.
 */
import { useCallback, useEffect, useRef, useState } from 'react'
import { CheckCircle2, XCircle } from 'lucide-react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { ApiRequestError, api } from '../api/client'
import { FormMessage } from '../components/FormMessage'
import { Loading } from '../components/Loading'
import { createAnswerSaver, type AnswerSaver, type Answers, type SaveState } from '../lib/answerSaver'
import { messageForCode } from '../lib/apiErrors'
import { countAnswered, filledBlocks, firstUnansweredIndex, ringDash } from '../lib/placement'
import type { ExamAttempt, ExamResult } from '../types'
import { tr } from '../i18n.ts'

const BLOCKS = 10
const SAVE_TEXT: Record<SaveState, string> = { saved: tr('Đã lưu'), pending: tr('Đang lưu…'), error: tr('Chưa lưu được, app sẽ thử lại') }

const listPath = (level: string) => `/exams?level=${encodeURIComponent(level)}`

const errorText = (e: unknown) => (e instanceof ApiRequestError ? messageForCode(e.code, e.message) : messageForCode(null))

export function ExamAttemptPage() {
  const { attemptId = '' } = useParams()
  const navigate = useNavigate()
  const [attempt, setAttempt] = useState<ExamAttempt | null>(null)
  const [answers, setAnswers] = useState<Answers>({})
  const [index, setIndex] = useState(0)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [saveState, setSaveState] = useState<SaveState>('saved')
  /** Hộp hỏi ngay trong trang: nộp khi còn câu trống, hoặc thoát khi chưa lưu được. */
  const [ask, setAsk] = useState<'submit' | 'exit' | null>(null)
  const saver = useRef<AnswerSaver | null>(null)
  const promptRef = useRef<HTMLHeadingElement>(null)
  const askRef = useRef<HTMLButtonElement>(null)
  const moved = useRef(false)

  const show = useCallback((a: ExamAttempt) => {
    setAttempt(a)
    setAnswers(a.answers)
    if (a.questions) setIndex(Math.max(0, firstUnansweredIndex(a.answers, a.questions.map((q) => q.question_id))))
  }, [])

  useEffect(() => {
    let active = true
    setAttempt(null); setError(''); setAsk(null); setSaveState('saved')
    const own = createAnswerSaver((a) => api.saveExamAnswers(attemptId, a), (s) => { if (active) setSaveState(s) })
    saver.current = own
    api.getExamAttempt(attemptId).then((a) => { if (active) show(a) }).catch((e) => { if (active) setError(errorText(e)) })
    const onHide = () => { if (document.visibilityState === 'hidden') void own.flush() }
    document.addEventListener('visibilitychange', onHide)
    return () => {
      active = false
      document.removeEventListener('visibilitychange', onHide)
      void own.flush() // rời trang bằng nút Back của trình duyệt: vẫn lưu câu cuối
    }
  }, [attemptId, show])

  useEffect(() => {
    if (moved.current) { moved.current = false; promptRef.current?.focus() }
  }, [index])
  useEffect(() => { if (ask) askRef.current?.focus() }, [ask])

  function goTo(next: number) {
    moved.current = true
    setAsk(null)
    setIndex(next)
    window.scrollTo({ top: 0 })
  }

  function answer(questionId: string, value: string) {
    const next = { ...answers, [questionId]: value }
    setAnswers(next)
    saver.current?.queue(next)
  }

  async function exit() {
    setBusy(true)
    const ok = await saver.current?.flush()
    setBusy(false)
    if (ok === false) setAsk('exit')
    else navigate(listPath(attempt?.level_code ?? ''))
  }

  async function submit() {
    if (!attempt) return
    setBusy(true); setError(''); setAsk(null)
    try {
      await saver.current?.stop()
      show(await api.submitExam(attempt.attempt_id, answers))
      window.scrollTo({ top: 0 })
    } catch (e) {
      if (e instanceof ApiRequestError && e.code === 'exam_already_submitted') {
        // Đã nộp ở tab khác: hiện kết quả đó.
        try { show(await api.getExamAttempt(attempt.attempt_id)) } catch (again) { setError(errorText(again)) }
      } else {
        saver.current?.queue(answers) // nộp chưa được: giữ câu trả lời ở máy chủ để làm tiếp
        setError(errorText(e))
      }
    } finally {
      setBusy(false)
    }
  }

  async function retry() {
    if (!attempt) return
    setBusy(true); setError('')
    try {
      const next = await api.startExam(attempt.paper_id)
      navigate(`/exams/${next.attempt_id}`)
      window.scrollTo({ top: 0 })
    } catch (e) {
      setError(errorText(e))
    } finally {
      setBusy(false)
    }
  }

  if (!attempt) {
    return error
      ? <div className="onb-shell"><FormMessage>{error}</FormMessage><Link to="/exams" className="brick-btn brick-btn--green w-full">{tr('Về Luyện đề')}</Link></div>
      : <Loading label={tr('Đang tải đề…')} />
  }

  if (attempt.result) {
    return <Result attempt={attempt} result={attempt.result} error={error} busy={busy} onRetry={() => void retry()} />
  }

  const questions = attempt.questions ?? []
  const total = questions.length
  const i = Math.min(index, total - 1)
  const q = questions[i]
  const ids = questions.map((x) => x.question_id)
  const trimmed = Object.fromEntries(Object.entries(answers).map(([k, v]) => [k, v.trim()]))
  const answered = countAnswered(trimmed, ids)
  const blank = total - answered
  const isLast = i === total - 1
  const value = answers[q.question_id] ?? ''
  const filled = filledBlocks(i, total, BLOCKS)

  return (
    <div className="onb-shell" data-feature="learn">
      <div className="flex items-center justify-between gap-3 font-extrabold">
        <span>{tr('Câu {0}/{1}', i + 1, total)}</span>
        <span role="status" className="text-xs font-bold muted-text">{answered > 0 || saveState !== 'saved' ? SAVE_TEXT[saveState] : ''}</span>
        <button type="button" className="inline-touch-link font-extrabold text-[var(--base-muted)] underline" disabled={busy} onClick={() => void exit()}>{tr('Thoát')}</button>
      </div>
      <p className="break-words text-sm font-bold muted-text">{attempt.title} · {attempt.level_code}{attempt.duration_minutes ? tr(' · gợi ý {0} phút', attempt.duration_minutes) : ''}</p>

      <div aria-hidden="true" className="grid gap-1.5" style={{ gridTemplateColumns: `repeat(${BLOCKS}, 1fr)` }}>
        {Array.from({ length: BLOCKS }, (_, b) => (
          <span key={b} className="h-3 rounded" style={{ background: b < filled ? 'var(--brick-green)' : 'var(--base-border)' }} />
        ))}
      </div>
      <div className="sr-only" role="progressbar" aria-label={tr('Tiến độ làm đề')} aria-valuemin={0} aria-valuemax={total} aria-valuenow={answered}>{tr('Đã trả lời {0}/{1}', answered, total)}</div>
      {error && <FormMessage>{error}</FormMessage>}

      <form key={q.question_id} className="flex flex-col gap-4" onSubmit={(e) => { e.preventDefault(); if (!isLast) goTo(i + 1) }}>
        <h1 ref={promptRef} tabIndex={-1} id={`exam-q-${q.question_id}`}
          className={`whitespace-pre-line break-words font-display font-extrabold leading-tight outline-none ${q.prompt.length > 140 ? 'text-lg' : 'text-[26px]'}`}>
          {q.prompt}
        </h1>
        {q.question_type === 'mcq' ? (
          <div role="group" aria-labelledby={`exam-q-${q.question_id}`} className="flex flex-col gap-3">
            {q.options.map((option) => (
              <button key={option} type="button" aria-pressed={value === option} className="choice-card break-words px-4 py-3 text-xl" onClick={() => answer(q.question_id, option)}>
                <strong>{option}</strong>
              </button>
            ))}
          </div>
        ) : (
          <input type="text" aria-labelledby={`exam-q-${q.question_id}`} className="field-input min-h-14 text-lg" value={value} maxLength={500}
            placeholder={tr('Nhập câu trả lời')} autoComplete="off" autoCapitalize="off" spellCheck={false} onChange={(e) => answer(q.question_id, e.target.value)} />
        )}
      </form>

      {ask && (
        <section role="alertdialog" aria-labelledby="exam-ask-title" aria-describedby="exam-ask-desc" className="brick-card flex flex-col gap-3 p-[18px]"
          onKeyDown={(e) => { if (e.key === 'Escape') setAsk(null) }}>
          <h2 id="exam-ask-title" className="font-display text-lg font-extrabold">{ask === 'submit' ? tr('Nộp bài luôn?') : tr('Vẫn thoát?')}</h2>
          <p id="exam-ask-desc" className="text-[15px] muted-text">
            {ask === 'submit' ? tr('Còn {0} câu chưa trả lời. Câu bỏ trống không được tính điểm.', blank) : tr('App chưa lưu được câu trả lời mới nhất. Bạn kiểm tra kết nối mạng rồi thử lại nhé.')}
          </p>
          <div className="flex flex-wrap gap-3">
            <button ref={askRef} type="button" className="brick-btn brick-btn--green flex-1"
              onClick={() => (ask === 'submit' ? goTo(firstUnansweredIndex(trimmed, ids)) : setAsk(null))}>
              {ask === 'submit' ? tr('Làm câu còn trống') : tr('Ở lại')}
            </button>
            <button type="button" className="brick-btn brick-btn--soft flex-1" onClick={() => (ask === 'submit' ? void submit() : navigate(listPath(attempt.level_code)))}>
              {ask === 'submit' ? tr('Vẫn nộp') : tr('Thoát')}
            </button>
          </div>
        </section>
      )}

      <div className="flex gap-3">
        {i > 0 && <button type="button" className="brick-btn brick-btn--soft" disabled={busy} onClick={() => goTo(i - 1)}>{tr('Câu trước')}</button>}
        {isLast
          ? <button type="button" className="brick-btn brick-btn--green flex-1" disabled={busy} onClick={() => (blank > 0 ? setAsk('submit') : void submit())}>{busy ? tr('Đang chấm…') : tr('Nộp bài')}</button>
          : <button type="button" className="brick-btn brick-btn--green flex-1" disabled={busy} onClick={() => goTo(i + 1)}>{value.trim() ? tr('Câu tiếp theo') : tr('Bỏ qua câu này')}</button>}
      </div>
    </div>
  )
}

function Result({ attempt, result, error, busy, onRetry }: { attempt: ExamAttempt; result: ExamResult; error: string; busy: boolean; onRetry: () => void }) {
  const { filled, circumference } = ringDash(result.score, result.max_score)
  return (
    <div className="onb-shell" data-feature="learn">
      <p className="break-words text-sm font-bold muted-text">{attempt.title} · {attempt.level_code}</p>
      <h1 className="font-display text-[28px] font-extrabold leading-tight">{tr('Bạn làm đúng {0}/{1} câu', result.score, result.max_score)}</h1>
      <div className="flex justify-center">
        <svg role="img" aria-label={tr('Đúng {0} trên {1} câu', result.score, result.max_score)} width="180" height="180" viewBox="0 0 120 120">
          <circle cx="60" cy="60" r="52" fill="var(--base-surface)" stroke="var(--base-border)" strokeWidth="12" />
          {result.score > 0 && <circle cx="60" cy="60" r="52" fill="none" stroke="var(--brick-green)" strokeWidth="12" strokeLinecap="round" strokeDasharray={`${filled} ${circumference}`} transform="rotate(-90 60 60)" />}
          <text x="60" y="70" textAnchor="middle" fontFamily="'Baloo 2', sans-serif" fontWeight="800" fontSize="30" fill="var(--base-text)">{Math.round(result.percent)}%</text>
        </svg>
      </div>
      {error && <FormMessage>{error}</FormMessage>}

      {result.review_topics.length > 0 && (
        <section className="brick-card flex flex-col gap-3 p-[18px]">
          <h2 className="font-display text-lg font-extrabold">{tr('Nên ôn trước')}</h2>
          {result.review_topics.map((t) => (
            <div key={t.topic} className="flex flex-col gap-1.5">
              <div className="flex justify-between gap-3 text-[15px]"><span className="min-w-0 break-words">{t.topic}</span><strong>{t.correct}/{t.total}</strong></div>
              <div aria-hidden="true" className="h-[9px] rounded-full bg-[var(--base-border)]"><div className="h-[9px] rounded-full bg-[var(--brick-orange)]" style={{ width: `${t.percent}%` }} /></div>
            </div>
          ))}
        </section>
      )}

      <section>
        <h2 className="font-display text-lg font-extrabold">{tr('Xem lại từng câu')}</h2>
        <ol className="mt-3 space-y-2">
          {result.review.map((item) => (
            <li key={item.question_id}>
              <details className="rounded-xl border border-[var(--base-border)] bg-[var(--base-surface)] px-4 py-3">
                <summary className="flex min-h-11 cursor-pointer items-start gap-2 text-sm">
                  {item.is_correct ? <CheckCircle2 size={17} className="mt-0.5 shrink-0 text-[var(--chat-accent)]" aria-label={tr('Đúng')} /> : <XCircle size={17} className="mt-0.5 shrink-0 text-[var(--wrong-text)]" aria-label={tr('Chưa đúng')} />}
                  <span className="min-w-0 break-words">{tr('Câu {0}: {1}', item.position, item.prompt)}</span>
                </summary>
                <dl className="mt-2 space-y-1 break-words pl-6 text-sm">
                  <div><dt className="inline muted-text">{tr('Bạn trả lời:')}{' '}</dt><dd className="inline">{item.answer ?? tr('(bỏ trống)')}</dd></div>
                  <div><dt className="inline muted-text">{tr('Đáp án:')}{' '}</dt><dd className="inline font-bold">{item.correct_answers.join(tr(' hoặc '))}</dd></div>
                  {item.explanation && <div><dt className="inline muted-text">{tr('Giải thích:')}{' '}</dt><dd className="inline whitespace-pre-line">{item.explanation}</dd></div>}
                </dl>
              </details>
            </li>
          ))}
        </ol>
      </section>

      <div className="flex flex-col gap-4">
        {attempt.can_retry && <button type="button" className="brick-btn brick-btn--green w-full" disabled={busy} onClick={onRetry}>{busy ? tr('Đang mở…') : tr('Làm lại đề này')}</button>}
        <Link to={listPath(attempt.level_code)} className="brick-btn brick-btn--soft w-full">{tr('Chọn đề khác')}</Link>
      </div>
    </div>
  )
}
