/** Tuần 10 (C1): Thẻ "Bài hôm nay" (5–10 phút) — thanh tiến độ, thời gian ước tính, bước xen kẽ, huy hiệu nhẹ. */
import { useCallback, useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { Award, CheckCircle2, Clock, Sparkles } from 'lucide-react'
import { api } from '../api/client'
import type { DailyPlan } from '../types'

export function TodayCard({ onSelectTab }: { onSelectTab?: (tab: 'exercise' | 'dictation') => void }) {
  const [plan, setPlan] = useState<DailyPlan | null>(null)
  const [busy, setBusy] = useState(false)
  const [notice, setNotice] = useState('')

  const load = useCallback(async () => {
    try {
      setPlan(await api.todayPlan())
    } catch {
      setPlan(null)
    }
  }, [])

  useEffect(() => { void load() }, [load])

  if (!plan || plan.steps.length === 0) return null

  const pct = plan.total_steps > 0 ? Math.min(100, Math.round((plan.completed_steps / plan.total_steps) * 100)) : 0
  const canComplete = !plan.completed_today && plan.actual_actions_today >= plan.min_steps_to_complete

  async function markComplete() {
    setBusy(true)
    setNotice('')
    try {
      await api.todayComplete()
      setNotice('Tuyệt vời! Bạn đã hoàn thành Bài hôm nay!')
      await load()
    } catch (err) {
      setNotice(err instanceof Error ? err.message : 'Chưa đủ số bước để hoàn thành Bài hôm nay.')
    } finally {
      setBusy(false)
    }
  }

  return (
    <section aria-label="Bài hôm nay" className="feature-card space-y-4 px-5 py-5">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <p className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wide accent-text">
            <Sparkles size={14} aria-hidden="true" /> Bài hôm nay ({plan.plan_date})
          </p>
          <h2 className="mt-0.5 text-lg font-semibold strong-text">
            Vòng học nhẹ nhàng {plan.estimated_minutes} phút
          </h2>
        </div>
        <span className="inline-flex items-center gap-1 rounded-full bg-white px-3 py-1 text-xs font-medium text-[#28765c]">
          <Clock size={13} aria-hidden="true" /> {plan.completed_steps}/{plan.total_steps} bước
        </span>
      </div>

      <div className="h-2.5 overflow-hidden rounded-full bg-white/80" role="progressbar" aria-label="Tiến độ Bài hôm nay"
        aria-valuemin={0} aria-valuemax={plan.total_steps} aria-valuenow={plan.completed_steps}>
        <div className="h-full bg-[var(--accent)] transition-all" style={{ width: `${pct}%` }} />
      </div>

      <ul className="grid gap-2 sm:grid-cols-2">
        {plan.steps.slice(0, 6).map((step) => (
          <li key={step.step_id} className="flex items-center justify-between gap-2 rounded-xl bg-white px-3 py-2 text-xs">
            <span className="flex min-w-0 items-center gap-2">
              <CheckCircle2 size={15} aria-hidden="true" className={step.completed ? 'text-[#28765c]' : 'text-[#c2d0c8]'} />
              <span className={`truncate ${step.completed ? 'line-through text-[#74867e]' : 'font-medium text-[#19342d]'}`}>{step.title}</span>
            </span>
            {step.kind === 'dictation' && onSelectTab ? (
              <button type="button" onClick={() => onSelectTab('dictation')} className="shrink-0 font-semibold accent-text hover:underline">
                Mở
              </button>
            ) : (
              <Link to={step.target_path} className="shrink-0 font-semibold accent-text hover:underline">Mở</Link>
            )}
          </li>
        ))}
      </ul>

      <div className="flex flex-wrap items-center justify-between gap-3">
        {plan.completed_today ? (
          <p role="status" className="inline-flex items-center gap-1.5 rounded-full bg-[#e8f5ec] px-3 py-1.5 text-xs font-semibold text-[#28765c]">
            <Award size={15} aria-hidden="true" /> Huy hiệu hôm nay: Đã hoàn thành vòng học!
          </p>
        ) : (
          <button type="button" className="feature-button min-h-12" disabled={busy || !canComplete} onClick={markComplete}>
            {busy ? 'Đang ghi nhận…' : canComplete ? 'Hoàn thành Bài hôm nay' : `Làm ít nhất ${plan.min_steps_to_complete} bước để nhận huy hiệu (${plan.actual_actions_today}/${plan.min_steps_to_complete})`}
          </button>
        )}
        <Link to="/packs" className="secondary-button min-h-12">Gói bài ngắn</Link>
      </div>
      {notice && <p role="status" className="text-xs font-medium text-[#28765c]">{notice}</p>}
    </section>
  )
}
