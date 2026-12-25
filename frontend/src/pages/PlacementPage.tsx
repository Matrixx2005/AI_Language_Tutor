import { useCallback, useEffect, useRef, useState } from 'react'
import { CheckCircle2, ClipboardCheck, RotateCcw, XCircle } from 'lucide-react'
import { Link, useNavigate } from 'react-router-dom'
import { ApiRequestError, api } from '../api/client'
import { FormMessage } from '../components/FormMessage'
import { Loading } from '../components/Loading'
import { messageForCode } from '../lib/apiErrors'
import {
  canApply, categoryLabel, countAnswered, filledBlocks, firstUnansweredIndex, inProgressId, latestCompletedId, ringDash,
} from '../lib/placement'
import type { PlacementAttempt, PlacementAttemptSummary, PlacementOutcome } from '../types'
import { dateLocale, tr } from '../i18n.ts'

/**
 * Kiểm tra đầu vào theo mẫu LamBai + KetQua (docs/design/onboarding-mau.zip).
 * Làm bài: mỗi màn một câu, có "Câu trước" để sửa; không báo đúng/sai khi đang làm; chỉ nộp khi đủ câu.
 * Đáp án chỉ nằm trong state của trang (không lưu localStorage/sessionStorage); máy chủ không gửi đáp án đúng trước khi nộp.
 * Không đổi API, cách chấm hay bộ câu hỏi.
 */
type View = 'loading' | 'intro' | 'taking' | 'result' | 'error'

const BLOCKS = 10
const CONFETTI = ['--brick-orange', '--brick-blue', '--brick-yellow', '--brick-red', '--brick-green', '--brick-blue']

function errorOf(caught: unknown): { code: string; message: string } {
  if (caught instanceof ApiRequestError) return { code: caught.code, message: messageForCode(caught.code, caught.message) }
  return { code: 'unknown', message: messageForCode(null) }
}

export function PlacementPage() {
  const navigate = useNavigate()
  const [view, setView] = useState<View>('loading')
  const [summaries, setSummaries] = useState<PlacementAttemptSummary[]>([])
  const [attempt, setAttempt] = useState<PlacementAttempt | null>(null)
  const [answers, setAnswers] = useState<Record<string, string>>({})
  const [index, setIndex] = useState(0)
  const [busy, setBusy] = useState(false)
  const [notice, setNotice] = useState('')
  const [error, setError] = useState('')
  const [appliedLevel, setAppliedLevel] = useState('')
  const promptRef = useRef<HTMLHeadingElement>(null)
  const movedRef = useRef(false)
  /** Hỏi xác nhận "Thoát" ngay trong trang (không dùng window.confirm) khi đã chọn ít nhất một đáp án. */
  const [confirmExit, setConfirmExit] = useState(false)
  const exitBtnRef = useRef<HTMLButtonElement>(null)
  const stayBtnRef = useRef<HTMLButtonElement>(null)
  const reopenExitRef = useRef(false)

  const refreshSummaries = useCallback(async () => {
    const list = await api.listPlacementAttempts()
    setSummaries(list)
    return list
  }, [])

  const showAttempt = useCallback(async (attemptId: string) => {
    const detail = await api.getPlacementAttempt(attemptId)
    setAttempt(detail)
    setView(detail.status === 'completed' ? 'result' : 'taking')
  }, [])

  useEffect(() => {
    (async () => {
      try {
        const list = await refreshSummaries()
        const latest = latestCompletedId(list)
        if (!inProgressId(list) && latest) await showAttempt(latest)
        else setView('intro')
      } catch (caught) {
        setError(errorOf(caught).message)
        setView('error')
      }
    })()
  }, [refreshSummaries, showAttempt])

  // Sang câu khác bằng nút: đưa focus tới đề câu mới để trình đọc màn hình đọc ngay.
  useEffect(() => {
    if (movedRef.current) { movedRef.current = false; promptRef.current?.focus() }
  }, [index])

  useEffect(() => {
    if (confirmExit) stayBtnRef.current?.focus()
    else if (reopenExitRef.current) { reopenExitRef.current = false; exitBtnRef.current?.focus() }
  }, [confirmExit])

  function stayInTest() {
    reopenExitRef.current = true
    setConfirmExit(false)
  }

  function goTo(next: number) {
    movedRef.current = true
    setIndex(next)
    window.scrollTo({ top: 0 })
  }

  /** `keepNotice`: thông báo hiển thị cùng bài mới (ví dụ bộ câu hỏi vừa đổi); mặc định xóa thông báo cũ. */
  async function start(keepNotice = '') {
    setBusy(true); setError(''); setNotice(keepNotice); setAppliedLevel('')
    try {
      const started = await api.startPlacement()
      setAttempt(started)
      setAnswers({})
      setIndex(0)
      setConfirmExit(false)
      setView('taking')
      window.scrollTo({ top: 0 })
      await refreshSummaries()
    } catch (caught) {
      setError(errorOf(caught).message)
    } finally {
      setBusy(false)
    }
  }

  async function submit() {
    if (!attempt?.questions) return
    const missing = firstUnansweredIndex(answers, attempt.questions.map((q) => q.question_id))
    if (missing >= 0) {
      goTo(missing)
      return
    }
    setBusy(true); setError(''); setNotice('')
    try {
      const done = await api.submitPlacement(attempt.attempt_id, answers)
      setAttempt(done)
      setAnswers({})
      setView('result')
      window.scrollTo({ top: 0 })
      await refreshSummaries()
    } catch (caught) {
      const { code, message } = errorOf(caught)
      if (code === 'placement_already_submitted') {
        setNotice(message)
        await showAttempt(attempt.attempt_id)
      } else if (code === 'placement_questions_changed') {
        // Bộ câu hỏi đổi: máy chủ thay lượt dở bằng lượt mới khi gọi lại POST /placement/attempts.
        await start(tr('{0} Đã tạo bài mới, các lựa chọn trước đó chưa được lưu.', message))
      } else {
        setError(message)
      }
    } finally {
      setBusy(false)
    }
  }

  /** "Dùng <bậc> và vào học": áp dụng kết quả rồi về trang Học. Lỗi thì ở lại trang kết quả. */
  async function applyAndLearn() {
    if (!attempt) return
    setBusy(true); setError(''); setNotice('')
    try {
      const profile = await api.applyPlacement(attempt.attempt_id)
      setAppliedLevel(profile.current_level_code)
      navigate('/learn')
    } catch (caught) {
      const { code, message } = errorOf(caught)
      if (code === 'placement_superseded') {
        const list = await refreshSummaries()
        const latest = latestCompletedId(list)
        setNotice(tr('{0} Đang hiển thị kết quả bài làm gần nhất.', message))
        if (latest) await showAttempt(latest)
      } else {
        setError(message)
      }
    } finally {
      setBusy(false)
    }
  }

  const header = <div className="mb-6"><p className="text-sm font-medium text-[var(--chat-strong)]">{tr('KIỂM TRA ĐẦU VÀO')}</p><h1 className="mt-1 text-3xl font-semibold tracking-tight">{tr('Xếp trình độ tiếng Anh')}</h1></div>
  const messages = <>
    {notice && <div role="status" className="mb-4 rounded-xl bg-[var(--chat-soft)] px-4 py-3 text-sm text-[var(--chat-accent)]">{notice}</div>}
    {error && <div className="mb-4"><FormMessage>{error}</FormMessage></div>}
  </>

  if (view === 'loading') return <div className="mx-auto max-w-[30rem]">{header}<Loading label={tr('Đang tải bài kiểm tra…')} /></div>
  if (view === 'error') return <div className="mx-auto max-w-[30rem]">{header}{messages}<button type="button" className="secondary-button" onClick={() => window.location.reload()}>{tr('Tải lại trang')}</button></div>

  if (view === 'intro') {
    const resuming = Boolean(inProgressId(summaries))
    return <div className="mx-auto max-w-[30rem]">{header}{messages}
      <section className="brick-card flex flex-col gap-3 p-6">
        <ClipboardCheck className="text-[var(--chat-accent)]" size={32} aria-hidden="true" />
        <h2 className="font-display text-xl font-extrabold">{resuming ? tr('Bạn đang có một bài làm dở') : tr('Bài kiểm tra 30 câu trắc nghiệm')}</h2>
        <p className="text-[15px] leading-normal text-[var(--base-muted)]">
          {tr('Ngữ pháp và từ vựng, khoảng 10–15 phút. Kết quả chỉ là')}{' '}<strong>{tr('đề xuất')}</strong>{tr(', bạn tự quyết định dùng hay không. Chấm tự động trên máy chủ, không dùng AI.{0}', resuming && tr(' Các lựa chọn chưa nộp không được lưu, bạn sẽ làm lại từ đầu với cùng bộ câu hỏi.'))}
        </p>
        <button type="button" className="brick-btn brick-btn--green w-full" onClick={() => start()} disabled={busy}>
          {busy ? tr('Đang chuẩn bị…') : resuming ? tr('Tiếp tục bài đang làm') : tr('Bắt đầu')}
        </button>
      </section>
      <History summaries={summaries} current={null} onView={(id) => showAttempt(id)} />
    </div>
  }

  if (view === 'taking' && attempt?.questions) {
    const questions = attempt.questions
    const total = questions.length
    const i = Math.min(index, total - 1)
    const q = questions[i]
    const questionIds = questions.map((x) => x.question_id)
    const answered = countAnswered(answers, questionIds)
    const unanswered = total - answered
    const isLast = i === total - 1
    const chosen = answers[q.question_id]
    const filled = filledBlocks(i, total, BLOCKS)
    return <div className="onb-shell" data-feature="learn">
      <div className="flex items-center justify-between font-extrabold">
        <span>{tr('Câu {0}/{1}', i + 1, total)}</span>
        {answered > 0 ? (
          <button ref={exitBtnRef} type="button" aria-expanded={confirmExit} aria-controls="placement-exit-confirm"
            className="inline-touch-link font-extrabold text-[var(--base-muted)] underline" onClick={() => setConfirmExit(true)}>
            {tr('Thoát')}
          </button>
        ) : <Link to="/learn" className="inline-touch-link text-[var(--base-muted)] underline">{tr('Thoát')}</Link>}
      </div>
      {confirmExit && (
        <section id="placement-exit-confirm" role="alertdialog" aria-labelledby="placement-exit-title" aria-describedby="placement-exit-desc"
          className="brick-card flex flex-col gap-3 p-[18px]"
          onKeyDown={(e) => { if (e.key === 'Escape') stayInTest() }}>
          <h2 id="placement-exit-title" className="font-display text-lg font-extrabold">{tr('Thoát bài kiểm tra?')}</h2>
          <p id="placement-exit-desc" className="text-[15px] text-[var(--base-muted)]">
            {tr('Bạn đã chọn {0}/{1} câu. Các lựa chọn chưa nộp sẽ không được lưu.', answered, total)}
          </p>
          <div className="flex flex-wrap gap-3">
            <button ref={stayBtnRef} type="button" className="brick-btn brick-btn--green flex-1" onClick={stayInTest}>{tr('Ở lại làm tiếp')}</button>
            <button type="button" className="brick-btn brick-btn--soft flex-1" onClick={() => navigate('/learn')}>{tr('Thoát')}</button>
          </div>
        </section>
      )}
      <div aria-hidden="true" className="grid gap-1.5" style={{ gridTemplateColumns: `repeat(${BLOCKS}, 1fr)` }}>
        {Array.from({ length: BLOCKS }, (_, b) => (
          <span key={b} className="h-3 rounded transition-colors duration-[400ms]" style={{ background: b < filled ? 'var(--brick-green)' : 'var(--base-border)' }} />
        ))}
      </div>
      <div className="sr-only" role="progressbar" aria-label={tr('Tiến độ làm bài')} aria-valuemin={0} aria-valuemax={total} aria-valuenow={answered}>
        {tr('Đã trả lời {0}/{1}', answered, total)}
      </div>
      {messages}
      <div key={q.question_id} className="flex flex-col gap-4">
        <h1 ref={promptRef} tabIndex={-1} id={`prompt-${q.question_id}`} className="onb-up font-display text-[26px] font-extrabold leading-tight outline-none">
          {q.prompt}
        </h1>
        <div role="group" aria-labelledby={`prompt-${q.question_id}`} className="flex flex-col gap-3">
          {q.options.map((option, k) => (
            <div key={option} className="onb-up" style={{ animationDelay: `${0.1 * (k + 1)}s` }}>
              <button
                type="button"
                aria-pressed={chosen === option}
                data-question-id={q.question_id}
                className="choice-card px-4 py-3 text-xl font-extrabold"
                onClick={() => setAnswers((current) => ({ ...current, [q.question_id]: option }))}
              >
                {option}
              </button>
            </div>
          ))}
        </div>
      </div>
      {isLast && unanswered > 0 && (
        <p role="status" data-testid="placement-unanswered-status" className="text-sm font-semibold text-[var(--warning-text)]">
          {tr('Còn {0} câu chưa trả lời', unanswered)}
        </p>
      )}
      <div className="flex gap-3">
        {i > 0 && (
          <button type="button" className="brick-btn brick-btn--soft" onClick={() => goTo(i - 1)} disabled={busy}>
            {tr('Câu trước')}
          </button>
        )}
        {isLast ? (
          <button type="button" data-testid="placement-submit-btn" className="brick-btn brick-btn--green flex-1" onClick={submit} disabled={busy || unanswered > 0}>
            {busy ? tr('Đang chấm…') : tr('Nộp bài')}
          </button>
        ) : (
          <button type="button" className="brick-btn brick-btn--green flex-1" onClick={() => goTo(i + 1)} disabled={!chosen}>
            {tr('Câu tiếp theo')}
          </button>
        )}
      </div>
    </div>
  }

  if (view === 'result' && attempt?.result) {
    const result = attempt.result
    const applicable = canApply(attempt.attempt_id, summaries, result.applied_at)
    const isLatest = latestCompletedId(summaries) === attempt.attempt_id
    return <div className="onb-shell" data-feature="learn">
      <div aria-hidden="true" className="flex h-4 justify-around">
        {CONFETTI.map((c, k) => <span key={k} className="onb-drop size-3.5 rounded" style={{ background: `var(${c})`, animationDelay: `${0.12 * k}s` }} />)}
      </div>
      {messages}
      <h1 className="onb-up font-display text-[28px] font-extrabold leading-tight">{tr('Bạn hợp với bậc {0}!', result.suggested_level_code)}</h1>
      <ScoreRing result={result} />
      <WeakGroups result={result} />
      <p className="text-[15px] leading-normal text-[var(--base-muted)]">{result.disclaimer}</p>
      {appliedLevel && <p role="status" className="rounded-xl bg-[var(--chat-soft)] px-4 py-3 text-sm">{tr('Đã cập nhật trình độ hồ sơ thành {0}.', appliedLevel)}</p>}
      {!appliedLevel && result.applied_at && <p className="text-sm text-[var(--base-muted)]">{tr('Bạn đã dùng trình độ này cho hồ sơ.')}</p>}
      {!isLatest && <p className="text-sm text-[var(--base-muted)]">{tr('Đây là kết quả cũ; chỉ kết quả mới nhất mới dùng để cập nhật hồ sơ.')}</p>}
      <div className="flex flex-col gap-4">
        {applicable ? <>
          <button type="button" className="brick-btn brick-btn--green w-full" onClick={applyAndLearn} disabled={busy}>
            {busy ? tr('Đang cập nhật…') : tr('Dùng {0} và vào học', result.suggested_level_code)}
          </button>
          <Link to="/learn" className="brick-btn brick-btn--soft w-full">{tr('Giữ mức tôi đã chọn')}</Link>
        </> : <Link to="/learn" className="brick-btn brick-btn--green w-full">{tr('Vào học')}</Link>}
      </div>

      <details className="brick-card p-5">
        <summary className="flex min-h-11 cursor-pointer items-center font-display text-lg font-extrabold">{tr('Xem chi tiết')}</summary>
        <div className="mt-3 space-y-6">
          <section>
            <h2 className="text-lg font-semibold">{tr('Chủ đề cần ôn')}</h2>
            {result.missed_topics.length === 0 ? <p className="mt-2 text-sm text-[var(--base-muted)]">{tr('Không có.')}</p>
              : <ul className="mt-3 flex flex-wrap gap-2">{result.missed_topics.map((t) => <li key={t} className="rounded-full bg-[var(--base-page)] px-3 py-1 text-xs">{t}</li>)}</ul>}
          </section>
          <section>
            <h2 className="text-lg font-semibold">{tr('Xem lại từng câu')}</h2>
            <ol className="mt-3 space-y-2">
              {result.review.map((item, k) => <li key={item.question_id}>
                <details className="rounded-xl border border-[var(--base-border)] px-4 py-3">
                  <summary className="flex cursor-pointer items-start gap-2 text-sm">
                    {item.is_correct ? <CheckCircle2 size={17} className="mt-0.5 shrink-0 text-[var(--chat-accent)]" aria-label={tr('Đúng')} /> : <XCircle size={17} className="mt-0.5 shrink-0 text-[var(--wrong-text)]" aria-label={tr('Chưa đúng')} />}
                    <span>{tr('Câu {0}: {1}', k + 1, item.prompt)}</span>
                  </summary>
                  <dl className="mt-3 space-y-1 pl-6 text-sm">
                    <div><dt className="inline text-[var(--base-muted)]">{tr('Bạn chọn:')}{' '}</dt><dd className="inline">{item.selected ?? tr('(bỏ trống)')}</dd></div>
                    <div><dt className="inline text-[var(--base-muted)]">{tr('Đáp án đúng:')}{' '}</dt><dd className="inline font-medium">{item.correct_answer}</dd></div>
                    {item.explanation && <div><dt className="inline text-[var(--base-muted)]">{tr('Giải thích:')}{' '}</dt><dd className="inline">{item.explanation}</dd></div>}
                  </dl>
                </details>
              </li>)}
            </ol>
          </section>
          <button type="button" className="secondary-button" onClick={() => start()} disabled={busy}><RotateCcw size={15} aria-hidden="true" />{' '}{tr('Làm lại bài kiểm tra')}</button>
          <History summaries={summaries} current={attempt.attempt_id} onView={(id) => { setNotice(''); setAppliedLevel(''); showAttempt(id) }} />
        </div>
      </details>
    </div>
  }

  return <div className="mx-auto max-w-[30rem]">{header}{messages}<button type="button" className="brick-btn brick-btn--green" onClick={() => start()}>{tr('Bắt đầu')}</button></div>
}

/** Vòng điểm (mẫu KetQua): bậc gợi ý ở giữa, số câu đúng bên dưới. */
function ScoreRing({ result }: { result: PlacementOutcome }) {
  const { filled, circumference } = ringDash(result.score, result.max_score)
  return <div className="onb-pop flex justify-center">
    <svg role="img" aria-label={tr('Đúng {0} trên {1} câu', result.score, result.max_score)} width="180" height="180" viewBox="0 0 120 120">
      <circle cx="60" cy="60" r="52" fill="var(--base-surface)" stroke="var(--base-border)" strokeWidth="12" />
      <circle cx="60" cy="60" r="52" fill="none" stroke="var(--brick-green)" strokeWidth="12" strokeLinecap="round"
        strokeDasharray={`${filled} ${circumference}`} transform="rotate(-90 60 60)" />
      <text x="60" y="66" textAnchor="middle" fontFamily="'Baloo 2', sans-serif" fontWeight="800" fontSize="36" fill="var(--chat-strong)">{result.suggested_level_code}</text>
      <text x="60" y="86" textAnchor="middle" fontSize="12" fontWeight="800" fill="var(--base-muted)">{result.score}/{result.max_score}</text>
    </svg>
  </div>
}

/** "Nên ôn trước": các nhóm dưới ngưỡng (API chỉ có điểm theo nhóm loại câu + bậc). */
function WeakGroups({ result }: { result: PlacementOutcome }) {
  return <section className="brick-card flex flex-col gap-3 p-[18px]">
    <h2 className="font-display text-lg font-extrabold">{tr('Nên ôn trước')}</h2>
    {result.weak_groups.length === 0 ? <p className="text-[15px] text-[var(--base-muted)]">{tr('Không có nhóm nào dưới 60%.')}</p>
      : result.weak_groups.map((g) => <div key={`${g.level_code}-${g.category}`} className="flex flex-col gap-1.5">
        <div className="flex justify-between gap-3 text-[15px]"><span>{categoryLabel(g.category)} {g.level_code}</span><strong>{g.correct}/{g.total}</strong></div>
        <div aria-hidden="true" className="h-[9px] rounded-full bg-[var(--base-border)]">
          <div className="h-[9px] rounded-full bg-[var(--brick-orange)]" style={{ width: `${g.percent}%` }} />
        </div>
      </div>)}
  </section>
}

function History({ summaries, current, onView }: { summaries: PlacementAttemptSummary[]; current: string | null; onView: (id: string) => void }) {
  const completed = summaries.filter((s) => s.status === 'completed')
  if (completed.length === 0) return null
  return <section className="mt-6 rounded-[1.5rem] bg-[var(--base-surface)] p-6">
    <h2 className="text-lg font-semibold">{tr('Các lần làm trước')}</h2>
    <ul className="mt-3 divide-y divide-[var(--base-border)]">
      {completed.map((s) => <li key={s.attempt_id} className="flex flex-wrap items-center justify-between gap-2 py-2.5 text-sm">
        <span>{s.completed_at ? new Date(s.completed_at).toLocaleString(dateLocale, { dateStyle: 'short', timeStyle: 'short' }) : ''} · {s.suggested_level_code} · {s.score}/{s.max_score}{s.applied_at ? tr(' · đã áp dụng') : ''}</span>
        {s.attempt_id === current ? <span className="text-xs text-[var(--base-muted)]">{tr('Đang xem')}</span>
          : <button type="button" className="text-xs font-semibold text-[var(--chat-accent)] underline" onClick={() => onView(s.attempt_id)}>{tr('Xem kết quả')}</button>}
      </li>)}
    </ul>
  </section>
}
