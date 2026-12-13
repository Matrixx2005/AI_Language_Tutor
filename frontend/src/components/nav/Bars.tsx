/** Thanh trên tối giản và cột phải (≥ 1100 px). Không mạng xã hội, không quảng cáo, không banner cảnh báo trên cùng. */
import { Link } from 'react-router-dom'
import { CalendarCheck, Flame, Lightbulb, Target } from 'lucide-react'
import type { LearnerStatus } from '../../hooks/useLearnerStatus'
import { reasonText, TYPE_LABELS } from '../../lib/exercises'
import { lessonPathForExercise } from '../../lib/lessonSession'
import { readPref, writePref } from '../../lib/prefs'
import { ProgressBar } from '../ui'
import { MoreMenu } from './Navigation'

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
  const next = status.next
  return (
    <aside className="right-rail" aria-label="Tóm tắt hôm nay">
      <section className="card px-4 py-4" data-feature="chat">
        <h2 className="flex items-center gap-2 text-base font-bold"><Target size={18} aria-hidden="true" className="accent-text" />Mục tiêu hôm nay</h2>
        <p className="mt-1 text-sm font-bold">{status.done ?? '—'}/{status.goal ?? '—'} bài</p>
        <ProgressBar value={Math.min(done, goal)} max={goal || 1} label="Tiến độ mục tiêu hôm nay" className="mt-2" />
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
          {/* Mở đúng bài được gợi ý; state báo trang Học cuộn tới bài (kể cả khi đang ở /learn). */}
          <Link to={lessonPathForExercise(next.exercise_id)} className="pill-button mt-3">Làm bài</Link>
        </section>
      )}
    </aside>
  )
}
