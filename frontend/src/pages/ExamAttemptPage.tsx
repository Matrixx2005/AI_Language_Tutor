/**
 * Một lượt làm đề (/exams/:attemptId), bố cục "phòng thi": đang làm thì mỗi lần một câu, đã nộp thì hiện kết quả.
 * Tải lại trang vẫn tiếp tục đúng chỗ vì câu trả lời được lưu ở máy chủ. Máy chủ không gửi đáp án trước khi nộp.
 * - Thanh trên cùng dính khi cuộn: tên đề, chế độ, đồng hồ thi thử, tiến độ, trạng thái lưu.
 * - Câu có đoạn văn (đọc hiểu, điền từ): đoạn văn hiện MỘT lần cho cả Phần, màn rộng đặt cạnh câu hỏi; chỗ trống đang hỏi được tô sáng.
 * - Sơ đồ câu chia theo Phần để nhảy tới câu bất kỳ; đánh dấu câu cần xem lại (lưu trên máy).
 * - Thi thử có giờ: hết giờ thì tự nộp; máy chủ cũng tự nộp nếu trang không gửi kịp.
 */
import { useCallback, useEffect, useRef, useState } from 'react'
import { CheckCircle2, Clock, Flag, History, Timer, XCircle } from 'lucide-react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { ApiRequestError, api } from '../api/client'
import { ExamText, LevelBadge, PassageText, sectionName } from '../components/ExamBits'
import { FormMessage } from '../components/FormMessage'
import { Loading } from '../components/Loading'
import { createAnswerSaver, type AnswerSaver, type Answers, type SaveState } from '../lib/answerSaver'
import { messageForCode } from '../lib/apiErrors'
import { blankNumber, layoutExam, optionLetter, sectionOf } from '../lib/examLayout'
import { clockOffset, clockText, crossedAlert, firstIndexIn, loadFlags, saveFlags, scoreChange, toggled } from '../lib/examSession'
import { lessonPathForTopic } from '../lib/lessonSession'
import { countAnswered, firstUnansweredIndex, ringDash } from '../lib/placement'
import { formatWait, secondsLeft } from '../lib/time'
import type { ExamAttempt, ExamResult } from '../types'
import { tr } from '../i18n.ts'

const SAVE_TEXT: Record<SaveState, string> = { saved: tr('Đã lưu'), pending: tr('Đang lưu…'), error: tr('Chưa lưu được, app sẽ thử lại') }
/** Lưu nháp bị từ chối vì bài đã đóng (hết giờ, hoặc đã nộp ở tab khác): tải lại để hiện kết quả. */
const CLOSED_CODES = new Set(['exam_time_up', 'exam_already_submitted'])

const listPath = (level: string) => `/exams?level=${encodeURIComponent(level)}`

const errorText = (e: unknown) => (e instanceof ApiRequestError ? messageForCode(e.code, e.message) : messageForCode(null))

/** "Câu 11–15", hoặc "Câu 7" nếu Phần chỉ có một câu. */
const rangeText = (start: number, end: number) => (start === end ? tr('Câu {0}', start + 1) : tr('Câu {0}–{1}', start + 1, end + 1))

export function ExamAttemptPage() {
  const { attemptId = '' } = useParams()
  const navigate = useNavigate()
  const [attempt, setAttempt] = useState<ExamAttempt | null>(null)
  const [answers, setAnswers] = useState<Answers>({})
  const [flags, setFlags] = useState<string[]>([])
  const [index, setIndex] = useState(0)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [saveState, setSaveState] = useState<SaveState>('saved')
  /** Màn hẹp: sơ đồ câu thu lại cho đỡ chiếm chỗ; màn rộng luôn hiện. */
  const [showMap, setShowMap] = useState(false)
  /** Màn hẹp: người học thu gọn đoạn văn để thấy câu hỏi ngay; giữ nguyên khi qua câu khác. */
  const [passageOpen, setPassageOpen] = useState(true)
  /** Giây còn lại khi thi thử có giờ; null = không tính giờ. */
  const [left, setLeft] = useState<number | null>(null)
  const [announce, setAnnounce] = useState('')
  /** Hộp hỏi ngay trong trang: nộp khi còn câu trống/đang đánh dấu, hoặc thoát khi chưa lưu được. */
  const [ask, setAsk] = useState<'submit' | 'exit' | null>(null)
  const saver = useRef<AnswerSaver | null>(null)
  const answersRef = useRef<Answers>({})
  const offset = useRef(0)
  const autoSubmitted = useRef(false)
  const promptRef = useRef<HTMLHeadingElement>(null)
  const askRef = useRef<HTMLButtonElement>(null)
  const passageRef = useRef<HTMLDivElement>(null)
  const moved = useRef(false)

  const show = useCallback((a: ExamAttempt) => {
    offset.current = clockOffset(a.server_now)
    setAttempt(a)
    setAnswers(a.answers)
    answersRef.current = a.answers
    if (a.questions) {
      setIndex(Math.max(0, firstUnansweredIndex(a.answers, a.questions.map((q) => q.question_id))))
      setFlags(loadFlags(a.attempt_id))
    } else {
      saveFlags(a.attempt_id, [])
      setFlags([])
      setLeft(null)
    }
  }, [])

  useEffect(() => {
    let active = true
    setAttempt(null); setError(''); setAsk(null); setSaveState('saved'); setShowMap(false); setPassageOpen(true); setLeft(null); setAnnounce('')
    autoSubmitted.current = false
    const reload = () => api.getExamAttempt(attemptId).then((a) => { if (active) show(a) }).catch((e) => { if (active) setError(errorText(e)) })
    const own = createAnswerSaver(
      (a) => api.saveExamAnswers(attemptId, a).catch((e: unknown) => {
        if (e instanceof ApiRequestError && CLOSED_CODES.has(e.code)) { void own.stop(); void reload() }
        throw e
      }),
      (s) => { if (active) setSaveState(s) },
    )
    saver.current = own
    void reload()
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
    // Điền từ: cuộn khung đoạn văn (chỉ khung đó, không cuộn cả trang) tới chỗ trống câu đang hỏi.
    const box = passageRef.current
    const mark = box?.querySelector<HTMLElement>('mark.is-current')
    if (box && mark) box.scrollTop = Math.max(0, mark.offsetTop - box.clientHeight / 3)
  }, [index, attempt])
  useEffect(() => { if (ask) askRef.current?.focus() }, [ask])

  const submit = useCallback(async () => {
    if (!attempt) return
    setBusy(true); setError(''); setAsk(null)
    try {
      await saver.current?.stop()
      show(await api.submitExam(attempt.attempt_id, answersRef.current))
      window.scrollTo({ top: 0 })
    } catch (e) {
      if (e instanceof ApiRequestError && e.code === 'exam_already_submitted') {
        // Đã nộp ở tab khác: hiện kết quả đó.
        try { show(await api.getExamAttempt(attempt.attempt_id)) } catch (again) { setError(errorText(again)) }
      } else {
        saver.current?.queue(answersRef.current) // nộp chưa được: giữ câu trả lời ở máy chủ để làm tiếp
        setError(errorText(e))
      }
    } finally {
      setBusy(false)
    }
  }, [attempt, show])

  // Đồng hồ thi thử: tính theo MỐC của máy chủ nên tab bị ẩn hay máy chạy chậm vẫn đúng.
  const deadline = attempt && !attempt.result && attempt.deadline_at ? Date.parse(attempt.deadline_at) : null
  useEffect(() => {
    if (deadline === null) return
    let before: number | null = null
    const tick = () => {
      const now = secondsLeft(deadline, Date.now() + offset.current)
      const said = crossedAlert(before, now)
      if (said) setAnnounce(said)
      before = now
      setLeft(now)
    }
    tick()
    const id = window.setInterval(tick, 1000)
    return () => window.clearInterval(id)
  }, [deadline])

  useEffect(() => {
    if (left === 0 && !autoSubmitted.current) {
      autoSubmitted.current = true
      setAnnounce(tr('Hết giờ, đang nộp bài…'))
      void submit()
    }
  }, [left, submit])

  function goTo(next: number) {
    moved.current = true
    setAsk(null)
    setShowMap(false)
    setIndex(next)
    window.scrollTo({ top: 0 })
  }

  function answer(questionId: string, value: string) {
    const next = { ...answersRef.current, [questionId]: value }
    answersRef.current = next
    setAnswers(next)
    saver.current?.queue(next)
  }

  function flag(questionId: string) {
    const next = toggled(flags, questionId)
    setFlags(next)
    if (attempt) saveFlags(attempt.attempt_id, next)
  }

  async function exit() {
    setBusy(true)
    const ok = await saver.current?.flush()
    setBusy(false)
    if (ok === false) setAsk('exit')
    else navigate(listPath(attempt?.level_code ?? ''))
  }

  async function start(make: () => Promise<ExamAttempt>) {
    setBusy(true); setError('')
    try {
      const next = await make()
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
    return (
      <Result attempt={attempt} result={attempt.result} error={error} busy={busy}
        onRetry={() => void start(() => api.startExam(attempt.paper_id))}
        onRetryIncorrect={() => void start(() => api.retryIncorrectExam(attempt.attempt_id))} />
    )
  }

  const questions = attempt.questions ?? []
  const total = questions.length
  const i = Math.min(index, total - 1)
  const q = questions[i]
  const ids = questions.map((x) => x.question_id)
  const trimmed = Object.fromEntries(Object.entries(answers).map(([k, v]) => [k, v.trim()]))
  const answered = countAnswered(trimmed, ids)
  const blank = total - answered
  const flagged = flags.filter((id) => ids.includes(id))
  const isLast = i === total - 1
  const value = answers[q.question_id] ?? ''
  const timeUp = left === 0
  const locked = busy || timeUp
  const { parts, sections } = layoutExam(questions.map((x) => x.prompt))
  const at = sectionOf(sections, i)
  const section = sections[at]
  const part = parts[i]
  const mode = attempt.kind === 'review' ? tr('Làm lại các câu chưa đúng') : attempt.deadline_at ? tr('Thi thử') : tr('Luyện tự do')
  const hint = !attempt.deadline_at && attempt.kind !== 'review' && attempt.duration_minutes ? tr('gợi ý {0} phút', attempt.duration_minutes) : ''
  const flaggedNow = flagged.includes(q.question_id)

  function trySubmit() {
    if (blank > 0 || flagged.length > 0) setAsk('submit')
    else void submit()
  }

  return (
    <div data-feature="learn" className="@container mx-auto flex w-full max-w-6xl flex-col gap-4">
      <header className="brick-card sticky top-2 z-20 flex flex-col gap-2.5 px-4 py-3">
        <div className="flex items-center gap-3">
          <LevelBadge level={attempt.level_code} size="sm" />
          <div className="min-w-0 flex-1">
            <p className="truncate font-display text-lg font-extrabold leading-tight">{attempt.title}</p>
            <p className="flex min-w-0 gap-1.5 text-xs font-bold muted-text">
              <span className="truncate">{[mode, hint].filter(Boolean).join(' · ')}</span>
              <span role="status" className="shrink-0">{answered > 0 || saveState !== 'saved' ? `· ${SAVE_TEXT[saveState]}` : ''}</span>
            </p>
          </div>
          <button type="button" className="inline-touch-link shrink-0 font-extrabold text-[var(--base-muted)] underline" disabled={busy} onClick={() => void exit()}>{tr('Thoát')}</button>
        </div>
        <div className="flex items-center gap-3">
          <div aria-hidden="true" className="h-2.5 flex-1 overflow-hidden rounded-full bg-[var(--base-border)]">
            <div className="h-full rounded-full bg-[var(--brick-green)]" style={{ width: `${total ? (100 * answered) / total : 0}%` }} />
          </div>
          <span aria-hidden="true" className="shrink-0 text-sm font-extrabold tabular-nums">{answered}/{total}</span>
          {left !== null && (
            <span role="timer" aria-label={tr('Thời gian còn lại')}
              className={`inline-flex shrink-0 items-center gap-1.5 rounded-full border-2 px-3 py-0.5 font-display text-lg font-extrabold tabular-nums ${left <= 60 ? 'border-[var(--warning-border)] bg-[var(--warning-soft)] text-[var(--warning-text)]' : 'border-[var(--base-border)]'}`}>
              <Timer size={18} aria-hidden="true" />{clockText(left)}
            </span>
          )}
        </div>
        <div className="sr-only" role="progressbar" aria-label={tr('Tiến độ làm đề')} aria-valuemin={0} aria-valuemax={total} aria-valuenow={answered}>{tr('Đã trả lời {0}/{1}', answered, total)}</div>
      </header>
      <p className="sr-only" aria-live="assertive">{announce}</p>

      {timeUp && (
        <div className="flex flex-col gap-2 rounded-xl border border-[var(--warning-border)] bg-[var(--warning-soft)] px-4 py-3 text-sm font-bold text-[var(--warning-text)]">
          <p>{busy || !error ? tr('Hết giờ, đang nộp bài…') : tr('Hết giờ. Các câu đã lưu vẫn được chấm, bạn bấm nộp lại khi có mạng nhé.')}</p>
          {!busy && error && <button type="button" className="brick-btn brick-btn--green w-full" onClick={() => void submit()}>{tr('Thử nộp lại')}</button>}
        </div>
      )}
      {error && <FormMessage>{error}</FormMessage>}

      {sections.length > 1 && (
        <p className="text-sm font-extrabold uppercase tracking-wide accent-text">{sectionName(sections, at)} · {rangeText(section.start, section.end)}</p>
      )}

      <div className={part.passage ? 'grid items-start gap-4 @3xl:grid-cols-[minmax(0,1.1fr)_minmax(0,1fr)]' : 'mx-auto flex w-full max-w-2xl flex-col'}>
        {part.passage && (
          <aside aria-labelledby="exam-passage-title" className="brick-card flex flex-col gap-3 p-5 @3xl:sticky @3xl:top-36">
            <div className="flex min-h-11 items-center justify-between gap-3">
              <h2 id="exam-passage-title" className="font-display text-lg font-extrabold">{tr('Đoạn văn')}</h2>
              {/* Bọc trong div: .inline-touch-link (CSS không theo layer) sẽ đè lớp ẩn của Tailwind nếu đặt thẳng lên nút. */}
              <div className="@3xl:hidden">
                <button type="button" className="inline-touch-link text-sm font-bold underline" aria-expanded={passageOpen} aria-controls="exam-passage"
                  onClick={() => setPassageOpen((v) => !v)}>
                  {passageOpen ? tr('Thu gọn') : tr('Xem đoạn văn')}
                </button>
              </div>
            </div>
            {/* Một vùng cuộn riêng: màn hẹp cao tối đa ~40% màn hình để câu hỏi vẫn ở gần; màn rộng cao gần hết màn hình. */}
            <div id="exam-passage" ref={passageRef} tabIndex={0} aria-label={tr('Nội dung đoạn văn')}
              className={`relative max-h-[40vh] flex-col gap-3 overflow-y-auto pr-1 @3xl:flex @3xl:max-h-[calc(100vh-15rem)] ${passageOpen ? 'flex' : 'hidden'}`}>
              {part.instruction && <p className="text-sm font-bold muted-text"><ExamText text={part.instruction} /></p>}
              <PassageText passage={part.passage} current={section.kind === 'cloze' ? blankNumber(part.question) : ''} />
            </div>
          </aside>
        )}

        <div className="flex min-w-0 flex-col gap-4">
          <form key={q.question_id} className="brick-card flex flex-col gap-4 p-5" onSubmit={(e) => { e.preventDefault(); if (!isLast) goTo(i + 1) }}>
            <div className="flex items-center justify-between gap-3">
              <span className="font-display text-base font-extrabold accent-text">{tr('Câu {0}/{1}', i + 1, total)}</span>
              <button type="button" aria-pressed={flaggedNow} disabled={locked} onClick={() => flag(q.question_id)}
                className={`inline-flex min-h-11 items-center gap-1.5 rounded-full border-2 px-3 text-sm font-bold ${flaggedNow ? 'border-[var(--warning-border)] bg-[var(--warning-soft)] text-[var(--warning-text)]' : 'border-[var(--base-border)]'}`}>
                <Flag size={16} aria-hidden="true" fill={flaggedNow ? 'currentColor' : 'none'} />{tr('Đánh dấu xem lại')}
              </button>
            </div>
            <h1 ref={promptRef} tabIndex={-1} id={`exam-q-${q.question_id}`}
              className={`whitespace-pre-line break-words font-display font-extrabold leading-tight outline-none ${part.question.length > 140 ? 'text-xl' : 'text-2xl sm:text-[26px]'}`}>
              <ExamText text={part.question} />
            </h1>
            {q.question_type === 'mcq' ? (
              <div role="group" aria-labelledby={`exam-q-${q.question_id}`} className="flex flex-col gap-3">
                {q.options.map((option, k) => (
                  <button key={option} type="button" aria-pressed={value === option} disabled={timeUp}
                    className="choice-card choice-card--compact flex items-center gap-3 px-4 py-2.5 text-left text-lg" onClick={() => answer(q.question_id, option)}>
                    <span className="choice-letter" aria-hidden="true">{optionLetter(k)}</span>
                    <strong className="min-w-0 break-words"><ExamText text={option} /></strong>
                  </button>
                ))}
              </div>
            ) : (
              <input type="text" aria-labelledby={`exam-q-${q.question_id}`} className="field-input min-h-14 text-lg" value={value} maxLength={500} readOnly={timeUp}
                placeholder={tr('Nhập câu trả lời')} autoComplete="off" autoCapitalize="off" spellCheck={false} onChange={(e) => answer(q.question_id, e.target.value)} />
            )}
            <div className="flex gap-3 pt-1">
              {i > 0 && <button type="button" className="brick-btn brick-btn--soft" disabled={locked} onClick={() => goTo(i - 1)}>{tr('Câu trước')}</button>}
              {isLast
                ? <button type="button" className="brick-btn brick-btn--green flex-1" disabled={locked} onClick={trySubmit}>{busy ? tr('Đang chấm…') : tr('Nộp bài')}</button>
                : <button type="button" className="brick-btn brick-btn--green flex-1" disabled={locked} onClick={() => goTo(i + 1)}>{value.trim() ? tr('Câu tiếp theo') : tr('Bỏ qua câu này')}</button>}
            </div>
          </form>

          {ask && (
            <section role="alertdialog" aria-labelledby="exam-ask-title" aria-describedby="exam-ask-desc" className="brick-card flex flex-col gap-3 p-[18px]"
              onKeyDown={(e) => { if (e.key === 'Escape') setAsk(null) }}>
              <h2 id="exam-ask-title" className="font-display text-lg font-extrabold">{ask === 'submit' ? tr('Nộp bài luôn?') : tr('Vẫn thoát?')}</h2>
              <p id="exam-ask-desc" className="text-[15px] muted-text">
                {ask === 'exit'
                  ? tr('App chưa lưu được câu trả lời mới nhất. Bạn kiểm tra kết nối mạng rồi thử lại nhé.')
                  : [blank > 0 ? tr('Còn {0} câu chưa trả lời. Câu bỏ trống không được tính điểm.', blank) : '',
                    flagged.length > 0 ? tr('Bạn đang đánh dấu {0} câu để xem lại.', flagged.length) : ''].filter(Boolean).join(' ')}
              </p>
              <div className="flex flex-wrap gap-3">
                <button ref={askRef} type="button" className="brick-btn brick-btn--green flex-1"
                  onClick={() => (ask === 'exit' ? setAsk(null) : goTo(blank > 0 ? firstUnansweredIndex(trimmed, ids) : firstIndexIn(ids, flagged)))}>
                  {ask === 'exit' ? tr('Ở lại') : blank > 0 ? tr('Làm câu còn trống') : tr('Xem câu đã đánh dấu')}
                </button>
                <button type="button" className="brick-btn brick-btn--soft flex-1" onClick={() => (ask === 'submit' ? void submit() : navigate(listPath(attempt.level_code)))}>
                  {ask === 'submit' ? tr('Vẫn nộp') : tr('Thoát')}
                </button>
              </div>
            </section>
          )}
        </div>
      </div>

      <div className="@3xl:hidden">
        <button type="button" className="secondary-button w-full" aria-expanded={showMap} aria-controls="exam-map" onClick={() => setShowMap((v) => !v)}>
          {tr('Danh sách câu ({0}/{1} đã trả lời)', answered, total)}
        </button>
      </div>
      <nav id="exam-map" aria-label={tr('Danh sách câu')} className={`brick-card flex-col gap-4 p-[18px] ${showMap ? 'flex' : 'hidden @3xl:flex'}`}>
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h2 className="font-display text-lg font-extrabold">{tr('Danh sách câu')}</h2>
          <p className="text-xs muted-text">{tr('Ô xanh: đã trả lời. Cờ cam: đang đánh dấu xem lại.')}</p>
        </div>
        {sections.map((s, n) => (
          <div key={s.start} className="flex flex-col gap-2">
            {sections.length > 1 && <p className="text-xs font-extrabold uppercase tracking-wide muted-text">{sectionName(sections, n)}</p>}
            <ol className="grid grid-cols-[repeat(auto-fill,minmax(2.75rem,1fr))] gap-2">
              {questions.slice(s.start, s.end + 1).map((x, j) => {
                const k = s.start + j
                const done = Boolean(trimmed[x.question_id])
                const marked = flagged.includes(x.question_id)
                const label = [tr('Câu {0}', k + 1), done ? tr('đã trả lời') : tr('chưa trả lời'), marked ? tr('đang đánh dấu') : ''].filter(Boolean).join(', ')
                return (
                  <li key={x.question_id}>
                    <button type="button" aria-label={label} aria-current={k === i ? 'step' : undefined} onClick={() => goTo(k)}
                      className={`relative flex min-h-11 w-full items-center justify-center rounded-lg border-2 font-extrabold ${done ? 'border-[var(--brick-green)] bg-[var(--brick-green)] text-white' : 'border-[var(--base-border)] bg-[var(--base-surface)]'} ${k === i ? 'outline outline-2 outline-offset-2 outline-[var(--base-text)]' : ''}`}>
                      {k + 1}
                      {marked && <Flag size={12} aria-hidden="true" fill="currentColor" className="absolute right-0.5 top-0.5 text-[var(--brick-orange)]" />}
                    </button>
                  </li>
                )
              })}
            </ol>
          </div>
        ))}
        <button type="button" className="brick-btn brick-btn--green w-full @3xl:w-auto @3xl:self-end" disabled={locked} onClick={trySubmit}>{tr('Nộp bài ngay')}</button>
      </nav>
    </div>
  )
}

interface ResultProps {
  attempt: ExamAttempt
  result: ExamResult
  error: string
  busy: boolean
  onRetry: () => void
  onRetryIncorrect: () => void
}

function Result({ attempt, result, error, busy, onRetry, onRetryIncorrect }: ResultProps) {
  const [onlyMissed, setOnlyMissed] = useState(false)
  const { filled, circumference } = ringDash(result.score, result.max_score)
  const missed = result.max_score - result.score
  const change = scoreChange(result.score, attempt.previous)
  const { parts, sections } = layoutExam(result.review.map((x) => x.prompt))
  const keep = (k: number) => !onlyMissed || !result.review[k].is_correct
  return (
    <div data-feature="learn" className="mx-auto flex w-full max-w-3xl flex-col gap-5">
      <p className="flex items-center gap-2 break-words text-sm font-bold muted-text">
        <LevelBadge level={attempt.level_code} size="sm" />
        <span className="min-w-0">{attempt.title}{attempt.kind === 'review' ? tr(' · làm lại các câu chưa đúng') : ''}</span>
      </p>

      <section className="brick-card flex flex-col items-center gap-5 p-5 sm:flex-row sm:items-center sm:p-6">
        <svg role="img" aria-label={tr('Đúng {0} trên {1} câu', result.score, result.max_score)} width="150" height="150" viewBox="0 0 120 120" className="shrink-0">
          <circle cx="60" cy="60" r="52" fill="var(--base-surface)" stroke="var(--base-border)" strokeWidth="12" />
          {result.score > 0 && <circle cx="60" cy="60" r="52" fill="none" stroke="var(--brick-green)" strokeWidth="12" strokeLinecap="round" strokeDasharray={`${filled} ${circumference}`} transform="rotate(-90 60 60)" />}
          <text x="60" y="70" textAnchor="middle" fontFamily="'Baloo 2', sans-serif" fontWeight="800" fontSize="30" fill="var(--base-text)">{Math.round(result.percent)}%</text>
        </svg>
        <div className="flex min-w-0 flex-col gap-2 text-center sm:text-left">
          <h1 className="font-display text-[28px] font-extrabold leading-tight">{tr('Bạn làm đúng {0}/{1} câu', result.score, result.max_score)}</h1>
          {(attempt.time_up || attempt.elapsed_seconds !== null || attempt.previous) && (
            <ul className="flex flex-col gap-1 text-[15px]">
              {attempt.time_up && <li className="font-bold text-[var(--warning-text)]">{tr('Hết giờ: bài được nộp tự động với các câu đã lưu.')}</li>}
              {attempt.elapsed_seconds !== null && (
                <li className="inline-flex items-center justify-center gap-1.5 sm:justify-start"><Clock size={16} aria-hidden="true" /><span>{tr('Thời gian làm bài: {0}', formatWait(attempt.elapsed_seconds))}</span></li>
              )}
              {attempt.previous && (
                <li className="inline-flex items-center justify-center gap-1.5 sm:justify-start"><History size={16} aria-hidden="true" /><span>{tr('Lần trước: {0}/{1}.', attempt.previous.score, attempt.previous.max_score)} {change}</span></li>
              )}
            </ul>
          )}
        </div>
      </section>
      {error && <FormMessage>{error}</FormMessage>}

      {sections.length > 1 && (
        <section className="brick-card flex flex-col gap-3 p-[18px]">
          <h2 className="font-display text-lg font-extrabold">{tr('Kết quả từng phần')}</h2>
          {sections.map((s, n) => {
            const items = result.review.slice(s.start, s.end + 1)
            const right = items.filter((x) => x.is_correct).length
            return (
              <div key={s.start} className="flex flex-col gap-1.5">
                <div className="flex justify-between gap-3 text-[15px]">
                  <span className="min-w-0 break-words">{sectionName(sections, n)} <span className="muted-text">· {rangeText(s.start, s.end)}</span></span>
                  <strong className="tabular-nums">{right}/{items.length}</strong>
                </div>
                <div aria-hidden="true" className="h-[9px] rounded-full bg-[var(--base-border)]"><div className="h-[9px] rounded-full bg-[var(--brick-green)]" style={{ width: `${(100 * right) / items.length}%` }} /></div>
              </div>
            )
          })}
        </section>
      )}

      {result.review_topics.length > 0 && (
        <section className="brick-card flex flex-col gap-3 p-[18px]">
          <h2 className="font-display text-lg font-extrabold">{tr('Nên ôn trước')}</h2>
          {result.review_topics.map((t) => (
            <div key={t.topic} className="flex flex-col gap-1.5">
              <div className="flex justify-between gap-3 text-[15px]"><span className="min-w-0 break-words">{t.topic}</span><strong>{t.correct}/{t.total}</strong></div>
              <div aria-hidden="true" className="h-[9px] rounded-full bg-[var(--base-border)]"><div className="h-[9px] rounded-full bg-[var(--brick-orange)]" style={{ width: `${t.percent}%` }} /></div>
              {t.lesson_id && (
                <Link to={lessonPathForTopic(t.lesson_id)} className="inline-touch-link self-start text-sm font-bold underline">
                  {tr('Học bài: {0}', t.lesson_name ?? t.topic)}
                </Link>
              )}
            </div>
          ))}
        </section>
      )}

      <section className="flex flex-col gap-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h2 className="font-display text-lg font-extrabold">{tr('Xem lại từng câu')}</h2>
          {missed > 0 && result.score > 0 && (
            <label className="inline-flex min-h-11 cursor-pointer items-center gap-2 text-sm font-bold">
              <input type="checkbox" checked={onlyMissed} onChange={(e) => setOnlyMissed(e.target.checked)} className="size-5" />
              {tr('Chỉ xem câu chưa đúng')}
            </label>
          )}
        </div>
        {sections.map((s, n) => {
          const shown = result.review.slice(s.start, s.end + 1).map((item, j) => ({ item, k: s.start + j })).filter(({ k }) => keep(k))
          if (shown.length === 0) return null
          return (
            <div key={s.start} className="flex flex-col gap-2">
              {sections.length > 1 && <h3 className="text-sm font-extrabold uppercase tracking-wide accent-text">{sectionName(sections, n)}</h3>}
              {s.passage && (
                <details className="rounded-xl border-2 border-[var(--base-border)] bg-[var(--base-page)] px-4 py-2">
                  <summary className="flex min-h-11 cursor-pointer items-center text-sm font-bold">{tr('Xem đoạn văn')}</summary>
                  <div className="pb-2"><PassageText passage={s.passage} /></div>
                </details>
              )}
              <ol className="flex flex-col gap-2">
                {shown.map(({ item, k }) => (
                  <li key={item.question_id}>
                    <details className="rounded-xl border border-[var(--base-border)] bg-[var(--base-surface)] px-4 py-3">
                      <summary className="flex min-h-11 cursor-pointer items-center gap-2 text-sm">
                        {item.is_correct ? <CheckCircle2 size={17} className="shrink-0 text-[var(--chat-accent)]" aria-label={tr('Đúng')} /> : <XCircle size={17} className="shrink-0 text-[var(--wrong-text)]" aria-label={tr('Chưa đúng')} />}
                        <span className="min-w-0 whitespace-pre-line break-words"><ExamText text={tr('Câu {0}: {1}', item.position, parts[k].question)} /></span>
                      </summary>
                      <dl className="mt-2 space-y-1 break-words pl-6 text-sm">
                        <div><dt className="inline muted-text">{tr('Bạn trả lời:')}{' '}</dt><dd className="inline"><ExamText text={item.answer ?? tr('(bỏ trống)')} /></dd></div>
                        <div><dt className="inline muted-text">{tr('Đáp án:')}{' '}</dt><dd className="inline font-bold"><ExamText text={item.correct_answers.join(tr(' hoặc '))} /></dd></div>
                        {item.explanation && <div><dt className="inline muted-text">{tr('Giải thích:')}{' '}</dt><dd className="inline whitespace-pre-line"><ExamText text={item.explanation} /></dd></div>}
                      </dl>
                    </details>
                  </li>
                ))}
              </ol>
            </div>
          )
        })}
      </section>

      <div className="grid gap-3 sm:grid-cols-2">
        {attempt.can_retry && missed > 0 && (
          <button type="button" className="brick-btn brick-btn--green w-full sm:col-span-2" disabled={busy} onClick={onRetryIncorrect}>
            {busy ? tr('Đang mở…') : tr('Làm lại {0} câu chưa đúng', missed)}
          </button>
        )}
        {attempt.can_retry && (
          <button type="button" className={`brick-btn w-full ${missed > 0 ? 'brick-btn--soft' : 'brick-btn--green'}`} disabled={busy} onClick={onRetry}>
            {busy && missed === 0 ? tr('Đang mở…') : tr('Làm lại đề này')}
          </button>
        )}
        <Link to={listPath(attempt.level_code)} className={`brick-btn brick-btn--soft w-full ${attempt.can_retry ? '' : 'sm:col-span-2'}`}>{tr('Chọn đề khác')}</Link>
      </div>
    </div>
  )
}
