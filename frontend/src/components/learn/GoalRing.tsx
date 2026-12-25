/** Vòng tiến độ mục tiêu hôm nay (SVG thuần) — số liệu thật từ /dashboard: done_today / daily_goal. */
import { useCountUp } from '../../hooks/useCountUp'
import { Icon } from '../Icon'
import { tr } from '../../i18n.ts'

export function goalFraction(done: number | null | undefined, goal: number | null | undefined): number {
  if (!goal || goal <= 0 || done == null || !Number.isFinite(done)) return 0
  return Math.max(0, Math.min(1, done / goal))
}

export function GoalRing({ done, goal }: { done: number; goal: number }) {
  const r = 26
  const c = 2 * Math.PI * r
  const f = goalFraction(done, goal)
  const shown = useCountUp(done, 'goal-done')
  const reached = goal > 0 && done >= goal
  return (
    <section className="goal-card" aria-label={tr('Mục tiêu hôm nay')}>
      <svg viewBox="0 0 64 64" width="64" height="64" role="img" aria-label={tr('Đã làm {0}/{1} bài', done, goal)}>
        <circle cx="32" cy="32" r={r} fill="none" stroke="var(--base-border)" strokeWidth="8" />
        <circle cx="32" cy="32" r={r} fill="none" stroke="var(--brick-green)" strokeWidth="8" strokeLinecap="round"
          strokeDasharray={`${c * f} ${c}`} transform="rotate(-90 32 32)" className="goal-card__arc" />
      </svg>
      <div className="min-w-0">
        <h2 className="flex items-center gap-1.5 font-display text-base font-extrabold"><Icon name="target" size={16} />{tr('Mục tiêu hôm nay')}</h2>
        <p className="text-sm font-bold">{tr('{0}/{1} bài', shown, goal)}</p>
        <p className="text-xs muted-text">{reached ? tr('Xong mục tiêu rồi, giỏi quá!') : tr('Còn {0} bài nữa thôi.', Math.max(0, goal - done))}</p>
      </div>
    </section>
  )
}
