/** Thanh trên tối giản, cột phải (≥ 1100 px) và banner demo (Tuần 8 UI). Không mạng xã hội, không quảng cáo. */
import { Link } from 'react-router-dom'
import { CalendarCheck, Flame, Lightbulb, ShieldAlert, Target } from 'lucide-react'
import type { LearnerStatus } from '../../hooks/useLearnerStatus'
import { reasonText, TYPE_LABELS } from '../../lib/exercises'
import { readPref, writePref } from '../../lib/prefs'
import { MoreMenu } from './Navigation'

export function DemoBanner() {
  return (
    <p role="note" className="demo-banner">
      <ShieldAlert size={16} aria-hidden="true" className="shrink-0" />
      <span>
        Bản demo – đừng nhập thông tin cá nhân; gói miễn phí của Gemini có thể dùng dữ liệu.{' '}
        <Link to="/privacy" className="underline font-bold">Chính sách riêng tư</Link>
      </span>
    </p>
  )
}

export function TopBar({ status, narrow, onAction }: { status: LearnerStatus; narrow: boolean; onAction: (id: 'export' | 'logout') => void }) {
  return (
    <div className="top-bar">
      <div className="flex min-w-0 flex-wrap items-center gap-2 sm:gap-3">
        <span className="top-chip" title="Chuỗi ngày học liên tiếp">
          <Flame size={18} aria-hidden="true" className="text-[var(--learn-accent)]" />
          <span className="sr-only">Chuỗi ngày học: </span>{status.streak ?? '—'} ngày
        </span>
        <span className="top-chip" title="Mục tiêu hôm nay">
          <Target size={18} aria-hidden="true" className="text-[var(--chat-accent)]" />
          <span className="sr-only">Mục tiêu hôm nay: </span>{status.done ?? '—'}/{status.goal ?? '—'} bài
        </span>
      </div>
      <div className="flex items-center gap-2">
        <label className="sr-only" htmlFor="ui-language">Ngôn ngữ giao diện</label>
        <select id="ui-language" className="top-select" defaultValue={readPref('uiLanguage', 'vi') || 'vi'} onChange={(e) => writePref('uiLanguage', e.target.value)}>
          <option value="vi">Tiếng Việt</option>
          <option value="en" disabled>English (sắp có)</option>
        </select>
        {narrow && <MoreMenu onAction={onAction} compact placement="down" />}
      </div>
    </div>
  )
}

export function RightRail({ status }: { status: LearnerStatus }) {
  const goal = status.goal ?? 0
  const done = status.done ?? 0
  const pct = goal ? Math.min(100, Math.round((done / goal) * 100)) : 0
  const next = status.next
  return (
    <aside className="right-rail" aria-label="Tóm tắt hôm nay">
      <section className="card px-4 py-4" data-feature="chat">
        <h2 className="flex items-center gap-2 text-base font-bold"><Target size={18} aria-hidden="true" className="accent-text" />Mục tiêu hôm nay</h2>
        <p className="mt-1 text-sm">{status.done ?? '—'}/{status.goal ?? '—'} bài</p>
        <div className="mt-2 h-3 overflow-hidden rounded-full bg-[var(--soft)]" role="progressbar" aria-label="Tiến độ mục tiêu hôm nay"
          aria-valuemin={0} aria-valuemax={goal || 1} aria-valuenow={Math.min(done, goal)}>
          <div className="h-full rounded-full bg-[var(--accent)]" style={{ width: `${pct}%` }} />
        </div>
      </section>
      <section className="card px-4 py-4" data-feature="review">
        <h2 className="flex items-center gap-2 text-base font-bold"><CalendarCheck size={18} aria-hidden="true" className="accent-text" />Thẻ ôn đến hạn</h2>
        <p className="mt-1 text-sm">{status.dueToday == null ? '—' : status.dueToday === 0 ? 'Hôm nay không có bài ôn.' : `${status.dueToday} bài đang chờ bạn.`}</p>
        {!!status.dueToday && <Link to="/review" className="pill-button mt-3">Ôn ngay</Link>}
      </section>
      {next && (
        <section className="card px-4 py-4" data-feature="learn">
          <h2 className="flex items-center gap-2 text-base font-bold"><Lightbulb size={18} aria-hidden="true" className="accent-text" />Bài nên làm tiếp</h2>
          <p className="mt-1 text-sm font-semibold">{TYPE_LABELS[next.exercise_type] ?? next.exercise_type} · {next.topic}</p>
          <p className="mt-0.5 text-sm muted-text">{reasonText(next.reason).title}</p>
          <Link to="/learn" className="pill-button mt-3">Làm bài</Link>
        </section>
      )}
    </aside>
  )
}
