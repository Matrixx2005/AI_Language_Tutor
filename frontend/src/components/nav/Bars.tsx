/** Thanh trên tối giản (màn hẹp có nút avatar mở menu tài khoản) và cột phải (≥ 1100 px, trừ trang Học có cột riêng). Không mạng xã hội, không quảng cáo, không banner cảnh báo trên cùng. */
import { Link } from 'react-router-dom'
import type { LearnerStatus } from '../../hooks/useLearnerStatus'
import { reasonText, TYPE_LABELS } from '../../lib/exercises'
import { lessonPathForExercise } from '../../lib/lessonSession'
import { lessonTitle } from '../../lib/progress'
import { useLanguageInfo } from '../../hooks/useLanguageInfo'
import { useCountUp } from '../../hooks/useCountUp'
import { LanguageSelect } from '../LanguageSelect'
import { Icon } from '../Icon'
import { ProgressBar } from '../ui'
import { AccountMenu } from './Navigation'
import { tr } from '../../i18n.ts'

export function TopBar({ status, narrow, onAction }: { status: LearnerStatus; narrow: boolean; onAction: (id: 'export' | 'logout') => void }) {
  const streak = useCountUp(status.streak, 'bar-streak')
  const done = useCountUp(status.done, 'bar-done')
  return (
    <div className="top-bar">
      <div className="flex min-w-0 flex-wrap items-center gap-2 sm:gap-3">
        <span className="top-chip" title={tr('Chuỗi ngày học liên tiếp')}>
          <Icon name="flame" size={18} className="text-[var(--learn-accent)]" />
          <span className="sr-only">{tr('Chuỗi ngày học:')}{' '}</span>{tr('{0} ngày', streak ?? '—')}
        </span>
        <span className="top-chip" title={tr('Mục tiêu hôm nay')}>
          <Icon name="target" size={18} className="text-[var(--chat-accent)]" />
          <span className="sr-only">{tr('Mục tiêu hôm nay:')}{' '}</span>{tr('{0}/{1} bài', done ?? '—', status.goal ?? '—')}
        </span>
      </div>
      <div className="flex items-center gap-2">
        <LanguageSelect />
        {narrow && <AccountMenu onAction={onAction} variant="top" />}
      </div>
    </div>
  )
}

export function RightRail({ status }: { status: LearnerStatus }) {
  const { lessons } = useLanguageInfo()
  const goal = status.goal ?? 0
  const done = status.done ?? 0
  const next = status.next
  return (
    <aside className="right-rail" aria-label={tr('Tóm tắt hôm nay')}>
      <section className="card px-4 py-4" data-feature="learn">
        <h2 className="flex items-center gap-2 text-base font-bold"><Icon name="target" size={18} className="accent-text" />{tr('Mục tiêu hôm nay')}</h2>
        <p className="mt-1 text-sm font-bold">{tr('{0}/{1} bài', status.done ?? '—', status.goal ?? '—')}</p>
        <ProgressBar value={Math.min(done, goal)} max={goal || 1} label={tr('Tiến độ mục tiêu hôm nay')} className="mt-2" />
      </section>
      <section className="card px-4 py-4" data-feature="review">
        <h2 className="flex items-center gap-2 text-base font-bold"><Icon name="cards" size={18} className="accent-text" />{tr('Thẻ ôn đến hạn')}</h2>
        <p className="mt-1 text-sm">{status.dueToday == null ? '—' : status.dueToday === 0 ? tr('Hôm nay không có bài ôn.') : tr('{0} bài đang chờ bạn.', status.dueToday)}</p>
        {!!status.dueToday && <Link to="/review" className="pill-button mt-3">{tr('Ôn ngay')}</Link>}
      </section>
      {next && (
        <section className="card px-4 py-4" data-feature="learn">
          <h2 className="flex items-center gap-2 text-base font-bold"><Icon name="bulb" size={18} className="accent-text" />{tr('Bài nên làm tiếp')}</h2>
          <p className="mt-1 text-sm font-semibold">{[TYPE_LABELS[next.exercise_type], lessonTitle(lessons, next.document_id)].filter(Boolean).join(' · ')}</p>
          <p className="mt-0.5 text-sm muted-text">{reasonText(next.reason).title}</p>
          {/* Mở đúng bài được gợi ý; state báo trang Học cuộn tới bài (kể cả khi đang ở /learn). */}
          <Link to={lessonPathForExercise(next.exercise_id)} className="pill-button mt-3">{tr('Làm bài')}</Link>
        </section>
      )}
    </aside>
  )
}
