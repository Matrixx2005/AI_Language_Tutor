/**
 * Thẻ "Bài hôm nay" phong cách Khối xếp đồ chơi (Tuần 11 Mục 5.3 — dùng DailyPlan Tuần 10).
 * Khối xanh dương có núm, đủ mọi bước của kế hoạch, nhân vật nhỏ, một nút chính "Học tiếp". Dữ liệu thật từ /today.
 */
import { useCallback, useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { Award, CheckCircle2, Clock, Sparkles } from 'lucide-react'
import { api } from '../api/client'
import { useLanguageInfo } from '../hooks/useLanguageInfo'
import { messageForError } from '../lib/apiErrors'
import { useBuddy } from '../lib/buddy'
import { distinctStepTitles } from '../lib/progress'
import type { DailyPlan, DailyPlanStep } from '../types'
import { Buddy } from './buddy/Buddy'
import { BrickButton, BrickCard, ProgressBar } from './ui'
import { tr } from '../i18n.ts'

// Vùng chạm 44px (lề âm giữ nguyên độ cao dòng) + tên đầy đủ cho trình đọc màn hình (nhiều nút "Mở" cạnh nhau).
const OPEN_STEP_CLASS = '-my-2.5 -mr-2 inline-flex min-h-11 min-w-11 shrink-0 items-center justify-center rounded-xl px-2 font-extrabold text-[var(--review-accent)] underline-offset-2 hover:underline'

interface Props {
  onSelectTab?: (tab: 'exercise' | 'dictation') => void
  /** Có thì bước trỏ vào /learn mở ngay trên trang (đổi tham số + cuộn tới vùng bài), kể cả khi URL không đổi. */
  onOpenStep?: (step: DailyPlanStep) => void
  /** Đổi giá trị để tải lại kế hoạch (ví dụ sau khi nộp bài) cho bước vừa làm được tích. */
  refreshKey?: string | number | null
}

export function TodayCard({ onSelectTab, onOpenStep, refreshKey }: Props) {
  const [plan, setPlan] = useState<DailyPlan | null>(null)
  const [busy, setBusy] = useState(false)
  const [notice, setNotice] = useState('')
  const buddy = useBuddy()
  const { errorNames } = useLanguageInfo()
  /** Có gói bài nào cho tài khoản này không (nhóm bé chỉ thấy gói đã duyệt) — không có thì ẩn nút "Gói bài ngắn". */
  const [hasPacks, setHasPacks] = useState<boolean | null>(null)

  useEffect(() => {
    let active = true
    Promise.resolve(api.listPacks?.())
      .then((list) => { if (active) setHasPacks(Array.isArray(list) && list.length > 0) })
      .catch(() => { if (active) setHasPacks(null) })
    return () => { active = false }
  }, [])

  const load = useCallback(async () => {
    try {
      setPlan(await api.todayPlan())
    } catch {
      setPlan(null)
    }
  }, [])

  useEffect(() => { void load() }, [load, refreshKey])

  if (!plan || plan.steps.length === 0) return null

  const canComplete = !plan.completed_today && plan.completed_steps >= Math.max(1, plan.min_steps_to_complete)
  const nextStep = plan.steps.find((s) => !s.completed) ?? plan.steps[0]
  // Bước trùng tên (vd. hai bài cùng chủ điểm) được đánh số; mã loại lỗi đổi sang tên tiếng Việt.
  const titles = distinctStepTitles(plan.steps.map((s) => s.title), errorNames)

  function openControl(step: DailyPlanStep, label: string, className: string, ariaLabel?: string) {
    if (onOpenStep && step.target_path.startsWith('/learn')) {
      return <button type="button" onClick={() => onOpenStep(step)} aria-label={ariaLabel} className={className}>{label}</button>
    }
    if (step.kind === 'dictation' && onSelectTab) {
      return <button type="button" onClick={() => onSelectTab('dictation')} aria-label={ariaLabel} className={className}>{label}</button>
    }
    return <Link to={step.target_path} aria-label={ariaLabel} className={className}>{label}</Link>
  }

  async function markComplete() {
    setBusy(true)
    setNotice('')
    try {
      await api.todayComplete()
      setNotice(tr('Tuyệt vời! Bạn đã hoàn thành Bài hôm nay!'))
      await load()
    } catch (err) {
      // Không in err.message thô: chỉ "chưa đủ bước" có câu riêng, lỗi khác đi qua messageForCode.
      setNotice((err as { code?: string } | null)?.code === 'daily_plan_incomplete' ? tr('Chưa đủ số bước để hoàn thành Bài hôm nay.') : messageForError(err))
    } finally {
      setBusy(false)
    }
  }

  return (
    <BrickCard
      studs
      studColor="rgba(255,255,255,0.28)"
      as="section"
      aria-label={tr('Bài hôm nay')}
      className="border-[var(--brick-blue-shadow)] bg-[var(--brick-blue)] text-white shadow-[0_6px_0_var(--brick-blue-shadow)]"
    >
      <div className="space-y-4 px-5 py-5">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-3">
            <div className="rounded-2xl bg-white/95 p-1.5 shadow-[0_3px_0_var(--brick-blue-shadow)]" aria-hidden="true">
              <Buddy kind={buddy.kind} color={buddy.color} size={52} title={buddy.name} />
            </div>
            <div>
              <p className="flex items-center gap-1.5 text-xs font-extrabold uppercase tracking-wide text-white/95">
                <Sparkles size={14} aria-hidden="true" />{' '}{tr('Bài hôm nay · {0}', plan.plan_date)}
              </p>
              <h2 className="mt-0.5 text-2xl font-extrabold text-white">
                {tr('Vòng học {0} phút cùng {1}', plan.estimated_minutes, buddy.name)}
              </h2>
            </div>
          </div>
          <span className="inline-flex items-center gap-1.5 rounded-full bg-white px-3.5 py-1 text-sm font-extrabold text-[var(--brick-blue-shadow)]">
            <Clock size={15} aria-hidden="true" />{' '}{tr('{0}/{1} bước', plan.completed_steps, plan.total_steps)}
          </span>
        </div>

        <ProgressBar value={plan.completed_steps} max={Math.max(1, plan.total_steps)} label={tr('Tiến độ Bài hôm nay')} />

        {/* Tuần 14: hiện ĐỦ mọi bước (trước đây cắt còn 4, bước sau không có lối mở) */}
        <ul className="grid grid-cols-1 gap-2.5 sm:grid-cols-2">
          {plan.steps.map((step, i) => (
            <li
              key={step.step_id}
              className="flex items-center justify-between gap-2 rounded-2xl border-2 border-[var(--brick-blue-shadow)]/25 bg-[var(--base-surface)] px-3.5 py-2.5 text-sm text-[var(--base-text)] shadow-[0_3px_0_rgba(27,84,184,0.25)]"
            >
              <span className="flex min-w-0 items-center gap-2">
                <CheckCircle2
                  size={18}
                  aria-hidden="true"
                  className={step.completed ? 'shrink-0 text-[var(--chat-accent)]' : 'shrink-0 text-[var(--brick-locked-shadow)]'}
                />
                <span className={`truncate ${step.completed ? 'line-through text-[var(--base-muted)]' : 'font-extrabold'}`}>
                  {titles[i]}
                </span>
              </span>
              {openControl(step, tr('Mở'), OPEN_STEP_CLASS, tr('Mở: {0}', titles[i]))}
            </li>
          ))}
        </ul>

        <div className="flex flex-wrap items-center justify-between gap-3">
          {plan.completed_today ? (
            <p role="status" className="inline-flex items-center gap-2 rounded-full bg-white px-4 py-2 text-sm font-extrabold text-[var(--brick-green)]">
              <Award size={16} aria-hidden="true" />{' '}{tr('Huy hiệu hôm nay: Đã hoàn thành vòng học!')}
            </p>
          ) : canComplete ? (
            <BrickButton variant="yellow" disabled={busy} onClick={markComplete}>
              {busy ? tr('Đang ghi nhận…') : tr('Hoàn thành Bài hôm nay')}
            </BrickButton>
          ) : (
            openControl(nextStep, tr('Học tiếp'), 'brick-btn brick-btn--yellow')
          )}
          {hasPacks !== false && (
            <Link to="/packs" className="brick-btn brick-btn--soft text-base">
              {tr('Gói bài ngắn')}
            </Link>
          )}
        </div>
        {notice && (
          <p role="status" className="rounded-xl bg-white/95 px-3 py-2 text-sm font-extrabold text-[var(--brick-green)]">
            {notice}
          </p>
        )}
      </div>
    </BrickCard>
  )
}
