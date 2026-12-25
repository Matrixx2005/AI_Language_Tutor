/** "Tiến bộ" (Tuần 7A): chuỗi ngày, mục tiêu ngày (đổi được), hoạt động 14 ngày, độ chính xác + sao (lần làm đầu),
 * thành thạo theo chủ đề, lỗi hay gặp, đề xuất lên cấp (người học tự quyết). Chỉ dữ liệu của chính người dùng. */
import { useCallback, useEffect, useState, type FormEvent } from 'react'
import { Link } from 'react-router-dom'
import { Star, TrendingUp } from 'lucide-react'
import { api } from '../api/client'
import { ActivityChart, MasteryList } from '../components/Charts'
import { MascotSlot } from '../components/MascotSlot'
import { WeaknessReportPanel } from '../components/WeaknessReportPanel'
import { directMascot } from '../lib/mascot'
import { ErrorState, LoadingState, toUiError, type UiError } from '../components/States'
import { useLanguageInfo } from '../hooks/useLanguageInfo'
import { TYPE_LABELS } from '../lib/exercises'
import { clampGoal, errorLabel, goalText, percent, streakText } from '../lib/progress'
import type { Dashboard, ErrorSummary, ExerciseType, WeaknessReportResponse } from '../types'
import { Icon } from '../components/Icon'
import { tr } from '../i18n.ts'

export function DashboardPage() {
  const { errorNames } = useLanguageInfo()
  const [data, setData] = useState<Dashboard | null>(null)
  const [errors, setErrors] = useState<ErrorSummary | null>(null)
  const [weaknessReport, setWeaknessReport] = useState<WeaknessReportResponse | null>(null)
  const [loadError, setLoadError] = useState<UiError | null>(null)
  const [goal, setGoal] = useState('')
  const [goalMsg, setGoalMsg] = useState('')
  const [levelMsg, setLevelMsg] = useState<UiError | null>(null)
  const [levelDone, setLevelDone] = useState<string | null>(null)
  const [confirming, setConfirming] = useState(false)

  const load = useCallback(async () => {
    setLoadError(null)
    try {
      const [d, e] = await Promise.all([api.dashboard(), api.errorSummary()])
      setData(d)
      setErrors(e)
      setGoal(String(d.daily_goal))
      if (typeof api.weaknessReport === 'function') {
        api.weaknessReport().then((rep) => setWeaknessReport(rep)).catch(() => setWeaknessReport(null))
      }
    } catch (caught) {
      setLoadError(toUiError(caught))
    }
  }, [])

  useEffect(() => { load() }, [load])

  async function saveGoal(event: FormEvent) {
    event.preventDefault()
    const value = clampGoal(Number(goal))
    try {
      await api.updateMyProfile({ daily_goal: value })
      setGoalMsg(tr('Đã lưu mục tiêu {0} bài/ngày.', value))
      await load()
    } catch (caught) {
      setGoalMsg(toUiError(caught).message)
    }
  }

  async function confirmLevelUp() {
    setConfirming(true)
    setLevelMsg(null)
    try {
      const res = await api.levelUp()
      setLevelDone(res.current_level_code)
      await load()
    } catch (caught) {
      setLevelMsg(toUiError(caught))
    } finally {
      setConfirming(false)
    }
  }

  if (loadError) return <div data-feature="progress" className="mx-auto max-w-4xl"><ErrorState error={loadError} onRetry={load} /></div>
  if (!data) return <div data-feature="progress"><LoadingState label={tr('Đang tải tiến bộ của bạn…')} /></div>

  const topErrors = (errors?.top_error_types ?? []).slice(0, 5)
  const s = data.level_suggestion

  return (
    <div data-feature="progress" className="mx-auto max-w-4xl space-y-6">
      <header className="flex flex-wrap items-center gap-4">
        <MascotSlot feature="progress" character state={directMascot(data.level_suggestion ? 'level_up' : data.review.due_today ? 'review_due' : 'idle', { dueCount: data.review.due_today })} reactKey={data.level_suggestion ? 1 : 0} showBubble />
        <div className="min-w-0 flex-1 basis-56">
          <h1 className="text-2xl font-semibold tracking-tight strong-text">{tr('Tiến bộ của bạn')}</h1>
          <p className="text-sm muted-text">{tr('Số liệu chỉ tính lần làm đầu của mỗi bài, nên làm lại bài cũ không làm "đẹp" kết quả.')}</p>
        </div>
      </header>

      <dl className="grid gap-3 sm:grid-cols-3">
        <div className="feature-card px-4 py-4"><dt className="flex items-center gap-2 text-sm muted-text"><Icon name="flame" size={16} />{tr('Chuỗi ngày học')}</dt>
          <dd className="mt-1 text-lg font-semibold strong-text">{streakText(data.streak_days)}</dd></div>
        <div className="feature-card px-4 py-4"><dt className="flex items-center gap-2 text-sm muted-text"><Icon name="target" size={16} />{tr('Mục tiêu hôm nay')}</dt>
          <dd className="mt-1 text-lg font-semibold strong-text">{goalText(data.done_today, data.daily_goal)}
            <div className="mt-2 h-2 overflow-hidden rounded-full bg-[var(--base-surface)]" role="progressbar" aria-label={tr('Tiến độ mục tiêu ngày')}
              aria-valuemin={0} aria-valuemax={data.daily_goal} aria-valuenow={Math.min(data.done_today, data.daily_goal)}>
              <div className="h-full bg-[var(--accent)]" style={{ width: `${Math.round((data.goal_progress ?? 0) * 100)}%` }} />
            </div></dd></div>
        <div className="feature-card px-4 py-4"><dt className="flex items-center gap-2 text-sm muted-text"><Star size={16} aria-hidden="true" />{tr('Sao (đúng ngay lần đầu)')}</dt>
          <dd className="mt-1 text-lg font-semibold strong-text">{tr('{0} sao · {1} bài', data.stars, data.first_attempts)}</dd></div>
      </dl>

      {s && !levelDone && (
        <section className="card border-2 px-5 py-5" style={{ borderColor: 'var(--correct-border)' }} aria-labelledby="levelup-title">
          <h2 id="levelup-title" className="flex items-center gap-2 text-lg font-semibold"><TrendingUp size={18} aria-hidden="true" />{tr('Đề xuất: lên trình độ {0}', s.to_level)}</h2>
          <p className="mt-2 text-sm">{tr('Bạn đã vững {0} chủ đề ở trình độ {1} sau {2} bài. Đây chỉ là', s.strong_topics, s.from_level, s.attempts)}{' '}<strong>{tr('đề xuất')}</strong>{' '}{tr('— bạn tự quyết định có lên hay không. Ngưỡng hiện là tạm thời.')}</p>
          <div className="mt-3 flex flex-wrap gap-3">
            <button type="button" className="feature-button" onClick={confirmLevelUp} disabled={confirming}>{confirming ? tr('Đang cập nhật…') : tr('Tôi muốn lên {0}', s.to_level)}</button>
            <span className="self-center text-sm muted-text">{tr('Hoặc cứ học tiếp ở trình độ hiện tại.')}</span>
          </div>
          {levelMsg && <div className="mt-3"><ErrorState error={levelMsg} compact /></div>}
        </section>
      )}
      {levelDone && <p role="status" className="chip status-correct">{tr('Đã chuyển sang trình độ {0}.', levelDone)}</p>}

      <section className="card px-5 py-5" aria-labelledby="activity-title">
        <h2 id="activity-title" className="mb-3 text-lg font-semibold">{tr('Hoạt động')}</h2>
        <ActivityChart data={data.activity_14d} />
      </section>

      {weaknessReport && <WeaknessReportPanel report={weaknessReport} />}

      <div className="grid gap-6 md:grid-cols-2">
        <section className="card px-5 py-5" aria-labelledby="mastery-title">
          <h2 id="mastery-title" className="mb-3 text-lg font-semibold">{tr('Thành thạo theo chủ đề')}</h2>
          {data.mastery.length ? <MasteryList items={data.mastery} /> : <p className="text-sm muted-text">{tr('Làm vài bài để thấy mức thành thạo của từng chủ đề.')}</p>}
        </section>
        <section className="card px-5 py-5" aria-labelledby="accuracy-title">
          <h2 id="accuracy-title" className="mb-3 text-lg font-semibold">{tr('Độ chính xác theo dạng bài')}</h2>
          <table className="w-full text-left text-sm">
            <caption className="sr-only">{tr('Tỷ lệ đúng ở lần làm đầu theo dạng bài')}</caption>
            <thead><tr><th scope="col" className="py-1 muted-text font-medium">{tr('Dạng bài')}</th><th scope="col" className="text-right muted-text font-medium">{tr('Tỷ lệ đúng')}</th></tr></thead>
            <tbody>
              {Object.entries(data.accuracy_by_type).map(([t, v]) => (
                <tr key={t} className="border-t border-[var(--base-border)]"><td className="py-2">{TYPE_LABELS[t as ExerciseType] ?? t}</td><td className="text-right tabular-nums">{percent(v)}</td></tr>
              ))}
              {Object.keys(data.accuracy_by_type).length === 0 && <tr><td colSpan={2} className="py-2 muted-text">{tr('Chưa có dữ liệu.')}</td></tr>}
            </tbody>
          </table>
        </section>
      </div>

      <section className="card px-5 py-5" aria-labelledby="errors-title">
        <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
          <h2 id="errors-title" className="text-lg font-semibold">{tr('Lỗi hay gặp (30 ngày)')}</h2>
          <Link to="/errors" className="ghost-button">{tr('Xem chi tiết')}</Link>
        </div>
        {topErrors.length ? (
          <ol className="space-y-2 text-sm">
            {topErrors.map((e) => <li key={e.error_type} className="flex justify-between gap-3"><span>{errorLabel(errorNames, e.error_type)}</span><span className="tabular-nums muted-text">{tr('{0} lần', e.count)}</span></li>)}
          </ol>
        ) : <p className="text-sm muted-text">{tr('Chưa có lỗi nào được ghi nhận. Tuyệt!')}</p>}
      </section>

      <section className="card px-5 py-5" aria-labelledby="goal-title">
        <h2 id="goal-title" className="text-lg font-semibold">{tr('Mục tiêu mỗi ngày')}</h2>
        <form onSubmit={saveGoal} className="mt-3 flex flex-wrap items-end gap-3">
          <label className="field-label" htmlFor="daily-goal">{tr('Số bài mỗi ngày (1–50)')}
            <input id="daily-goal" type="number" min={1} max={50} inputMode="numeric" className="field-input w-32" value={goal} onChange={(e) => setGoal(e.target.value)} />
          </label>
          <button type="submit" className="feature-button">{tr('Lưu mục tiêu')}</button>
        </form>
        {goalMsg && <p role="status" className="mt-2 text-sm">{goalMsg}</p>}
      </section>
    </div>
  )
}
