/** "Lỗi của tôi" (Tuần 7A): loại lỗi theo bảng phân loại, ví dụ từ CHÍNH bài làm đã chấm của người dùng, nút luyện lại. */
import { useCallback, useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { Clock, MessageCircle, RefreshCw } from 'lucide-react'
import { api } from '../api/client'
import { MascotSlot } from '../components/MascotSlot'
import { directMascot } from '../lib/mascot'
import { EmptyState, ErrorState, LoadingState, toUiError, type UiError } from '../components/States'
import { COPY } from '../copy/vi'
import { useLanguageInfo } from '../hooks/useLanguageInfo'
import { softenFeedbackVi } from '../lib/exercises'
import type { Attempt } from '../types'
import { groupErrors, lessonTitle, type ErrorGroup } from '../lib/progress'
import { Icon } from '../components/Icon'
import { errorPhrase, weekStats } from '../lib/errorPhrases'
import { dateLocale, tr } from '../i18n.ts'

/** Bài đúng/sai lưu đáp án dạng mã "true"/"false": hiện "Đúng"/"Sai" cho khớp nhau. */
const TRUE_FALSE = [{ value: 'true', text: tr('Đúng') }, { value: 'false', text: tr('Sai') }]
function trueFalseText(value: string): string {
  return TRUE_FALSE.find((o) => o.value === value)?.text ?? value
}

export function ErrorsPage() {
  const navigate = useNavigate()
  const { errorTypes, lessons } = useLanguageInfo()
  const [groups, setGroups] = useState<ErrorGroup[] | null>(null)
  const [raw, setRaw] = useState<Parameters<typeof groupErrors> | null>(null)
  const [loadError, setLoadError] = useState<UiError | null>(null)
  /** Bài còn chờ chấm (máy chủ không tự chấm lại khi người học đã rời bài). */
  const [pending, setPending] = useState<Attempt[]>([])
  const [regrading, setRegrading] = useState<string | null>(null)
  const [regradeNote, setRegradeNote] = useState<Record<string, string>>({})

  function startPractice5(errorId: string, practiceTopic: string | null) {
    const qs = new URLSearchParams({ error: errorId, size: '5' })
    if (practiceTopic) qs.set('topic', practiceTopic)
    navigate(`/practice?${qs.toString()}`)
  }

  const load = useCallback(async () => {
    setLoadError(null)
    try {
      const [history, summary] = await Promise.all([api.exerciseHistory(), api.errorSummary()])
      setRaw([history, [], summary.top_error_types])
      setPending(history.filter((a) => a.grading_status === 'pending'))
    } catch (caught) {
      setLoadError(toUiError(caught))
    }
  }, [])

  useEffect(() => { load() }, [load])
  const [week, setWeek] = useState<{ attempts: number; activeDays: number; streak: number } | null>(null)
  useEffect(() => {
    let active = true
    Promise.resolve().then(() => api.dashboard()).then((d) => {
      const s = weekStats(d?.activity_14d)
      if (active && s && typeof d?.streak_days === 'number') setWeek({ ...s, streak: d.streak_days })
    }).catch(() => { /* không có số liệu thì không hiện huy hiệu */ })
    return () => { active = false }
  }, [])

  async function regrade(attemptId: string) {
    setRegrading(attemptId)
    setRegradeNote((n) => ({ ...n, [attemptId]: '' }))
    try {
      const res = await api.regradeAttempt(attemptId)
      if (res.grading_status === 'graded') {
        setPending((list) => list.filter((a) => a.attempt_id !== attemptId))
        await load()
      } else {
        setRegradeNote((n) => ({ ...n, [attemptId]: tr('Chưa chấm được. Bạn thử lại sau ít phút nhé.') }))
      }
    } catch (caught) {
      setRegradeNote((n) => ({ ...n, [attemptId]: toUiError(caught).message }))
    } finally {
      setRegrading(null)
    }
  }
  // Tên loại lỗi có thể về sau lịch sử: nhóm lại khi đủ dữ liệu.
  useEffect(() => { if (raw) setGroups(groupErrors(raw[0], errorTypes, raw[2])) }, [raw, errorTypes])

  return (
    <div data-feature="learn" className="mx-auto max-w-3xl space-y-6">
      <header className="flex items-center gap-4">
        <MascotSlot feature="learn" character still state={directMascot('idle')} />
        <div>
          <h1 className="text-2xl font-semibold tracking-tight strong-text">{tr('Lỗi của tôi')}</h1>
          <p className="text-sm muted-text">{tr('Vấp là một phần của học. Đây là những lỗi bạn hay gặp và cách luyện lại.')}</p>
        </div>
      </header>

      {/* Huy hiệu tuần — chỉ số liệu thật của /dashboard; không tải được thì ẩn. */}
      {week && (
        <section className="week-badge" aria-label={tr('Tuần này của bạn')}>
          <span className="week-badge__icon" aria-hidden="true"><Icon name="medal" size={26} /></span>
          <div className="min-w-0">
            <h2 className="font-display text-base font-extrabold">{tr('Tuần này của bạn')}</h2>
            <p className="text-sm">{tr('{0} câu đã làm · {1}/7 ngày có học · chuỗi {2} ngày', week.attempts, week.activeDays, week.streak)}</p>
          </div>
        </section>
      )}

      {loadError && <ErrorState error={loadError} onRetry={load} />}

      {pending.length > 0 && (
        <section className="card space-y-3 px-5 py-5" aria-labelledby="pending-heading">
          <h2 id="pending-heading" className="flex items-center gap-2 text-lg font-semibold"><Clock size={18} aria-hidden="true" />{' '}{tr('Bài đang chờ chấm')}</h2>
          <p className="text-sm muted-text">{tr('Bài làm đã được lưu nhưng chưa chấm xong. Bấm “Chấm lại” để chấm ngay.')}</p>
          <ul className="space-y-2">
            {pending.map((a) => {
              const label = lessonTitle(lessons, a.document_id ?? '') || tr('Bài tập')
              return (
                <li key={a.attempt_id} data-testid={`pending-${a.attempt_id}`} className="feature-card flex flex-wrap items-center justify-between gap-2 px-3 py-2 text-sm">
                  <span className="min-w-0">
                    <span className="font-medium">{label}</span>
                    <span className="muted-text"> · {new Date(a.created_at).toLocaleString(dateLocale)}</span>
                  </span>
                  <button type="button" className="secondary-button inline-flex min-h-11 items-center gap-1.5 text-sm"
                    disabled={regrading === a.attempt_id} onClick={() => void regrade(a.attempt_id)} aria-label={tr('Chấm lại: {0}', label)}>
                    <RefreshCw size={15} aria-hidden="true" /> {regrading === a.attempt_id ? tr('Đang chấm lại…') : tr('Chấm lại')}
                  </button>
                  {regradeNote[a.attempt_id] && <p role="status" className="w-full text-sm">{regradeNote[a.attempt_id]}</p>}
                </li>
              )
            })}
          </ul>
        </section>
      )}
      {!loadError && !groups && <LoadingState />}
      {groups && groups.length === 0 && (
        <EmptyState title={tr('Chưa có lỗi nào')} action={<button type="button" className="feature-button" onClick={() => navigate('/learn')}>{tr('Làm bài ngay')}</button>}>
          {tr('Khi bạn vấp ở một bài đã chấm, lỗi sẽ được ghi lại ở đây kèm ví dụ của chính bạn.')}
        </EmptyState>
      )}

      {groups?.map((g) => (
        <section key={g.id} className="card px-5 py-5" aria-labelledby={`err-${g.id}`}>
          <div className="flex flex-wrap items-start justify-between gap-3">
            <div className="min-w-0">
              {/* Tối ưu giao diện mục 5: câu thường ("Bạn hay nhầm giới từ"), không hiện tên loại lỗi kỹ thuật. */}
              <h2 id={`err-${g.id}`} className="text-lg font-semibold">{errorPhrase(g.id, g.name)}</h2>
              {g.description && <p className="mt-1 text-sm muted-text">{softenFeedbackVi(g.description)}</p>}
            </div>
            <span className="chip status-warning">{tr('{0} lần', g.count)}</span>
          </div>
          {g.example && <p className="mt-3 text-sm"><span className="muted-text">{tr('Ví dụ chung:')}{' '}</span><s>{g.example.wrong}</s> → <strong>{g.example.right}</strong></p>}
          {g.examples.length > 0 && (
            <ul className="mt-3 space-y-2 text-sm" aria-label={tr('Ví dụ từ bài làm của bạn')}>
              {g.examples.map((e, i) => (
                <li key={`${e.at}-${i}`} className="feature-card px-3 py-2">
                  {e.prompt && <p className="muted-text">{e.prompt}</p>}
                  <p>{tr('Bạn viết:')}{' '}<span className="font-medium">{trueFalseText(e.answer)}</span>{e.correct && <>{' '}{tr('· Đúng là:')}{' '}<strong>{trueFalseText(e.correct)}</strong></>}</p>
                </li>
              ))}
            </ul>
          )}
          <div className="mt-4 flex flex-wrap gap-2">
            {g.practiceTopic && (
              <button
                type="button"
                className="feature-button"
                onClick={() => startPractice5(g.id, g.practiceTopic)}
              >
                <RefreshCw size={15} aria-hidden="true" />
                {COPY.PRACTICE_5_FOR_ERROR}
                <span className="sr-only"> ({lessonTitle(lessons, g.practiceTopic)})</span>
              </button>
            )}
            <button
              type="button"
              className="secondary-button inline-flex items-center gap-1.5 text-sm"
              onClick={() => navigate(`/chat?mode=explain`)}
            >
              <MessageCircle size={15} aria-hidden="true" />
              {COPY.ASK_TUTOR_ABOUT_ERROR}
            </button>
          </div>
        </section>
      ))}
    </div>
  )
}
