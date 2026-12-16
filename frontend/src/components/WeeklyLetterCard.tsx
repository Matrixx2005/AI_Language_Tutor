/**
 * Tuần 13 – Lượt 2 (C2, C4 — sau đăng ký):
 * Thẻ Thư bạn đồng hành hằng tuần trên trang Học.
 * - Đóng được; đã đóng trong ngày thì lưu `localStorage` (bọc try/catch) để không hiện lại trong ngày.
 * - Nút >= 48 px (`min-h-12 min-w-12`), tôn trọng reduced motion qua `AnimatedBuddy` và cỡ chữ `--chat-scale`.
 */
import { useState, type CSSProperties } from 'react'
import { useNavigate } from 'react-router-dom'
import { ArrowRight, Mail, X } from 'lucide-react'
import { AnimatedBuddy } from './buddy/AnimatedBuddy'
import { BrickCard } from './ui'
import { useBuddy } from '../lib/buddy'
import { readChatScale } from '../lib/chatCards'
import type { WeeklyLetterResponse } from '../types'
import { tr } from '../i18n.ts'

export const WEEKLY_LETTER_STORAGE_KEY = 'ai_tutor_weekly_letter_closed_date'

export function isWeeklyLetterDismissedToday(localDate: string): boolean {
  if (!localDate) return false
  try {
    return window.localStorage.getItem(WEEKLY_LETTER_STORAGE_KEY) === localDate
  } catch {
    return false
  }
}

export function dismissWeeklyLetterForToday(localDate: string): void {
  if (!localDate) return
  try {
    window.localStorage.setItem(WEEKLY_LETTER_STORAGE_KEY, localDate)
  } catch {
    /* bỏ qua khi trình duyệt chặn localStorage */
  }
}

export function WeeklyLetterCard({ letter }: { letter: WeeklyLetterResponse }) {
  const navigate = useNavigate()
  const buddy = useBuddy()
  const scale = readChatScale()
  const [closed, setClosed] = useState(() => isWeeklyLetterDismissedToday(letter.local_date))

  if (closed) return null

  function handleClose() {
    dismissWeeklyLetterForToday(letter.local_date)
    setClosed(true)
  }

  return (
    <div style={{ '--chat-scale': String(scale) } as CSSProperties}>
      <BrickCard
        as="section"
        data-testid="weekly-letter-card"
        aria-label={letter.title_vi}
        className="focus-ring-zone space-y-3 p-4 sm:p-5"
      >
      <div className="flex items-start justify-between gap-3">
        <div className="flex min-w-0 items-center gap-3">
          <span className="shrink-0" aria-hidden="true">
            <AnimatedBuddy kind={letter.buddy_kind} color={buddy.color} size={56} title={letter.buddy_name} />
          </span>
          <div className="min-w-0">
            <p className="inline-flex items-center gap-1.5 tscale-xs font-bold text-[var(--learn-accent)]">
              <Mail size={14} aria-hidden="true" />
              <span>{letter.iso_week_key}</span>
            </p>
            <h2 className="font-display tscale-lg font-extrabold text-[var(--base-text)] break-words">
              {letter.title_vi}
            </h2>
          </div>
        </div>
        <button
          type="button"
          onClick={handleClose}
          aria-label={tr('Đóng thư tuần')}
          data-testid="close-weekly-letter-btn"
          className="grid size-12 shrink-0 place-items-center rounded-xl border-2 border-[var(--base-border)] bg-[var(--base-page)] text-[var(--base-text)]"
        >
          <X size={18} aria-hidden="true" />
        </button>
      </div>

      <p className="tscale-base leading-relaxed text-[var(--base-text)] break-words">
        {letter.body_vi}
      </p>

      <div className="flex flex-wrap items-center justify-between gap-2 pt-1">
        <button
          type="button"
          onClick={() => navigate(letter.next_path)}
          className="min-h-12 min-w-12 inline-flex items-center gap-1.5 rounded-xl bg-[var(--brick-green)] px-4 py-2 tscale-sm font-extrabold text-white shadow-[0_3px_0_var(--brick-green-shadow)]"
        >
          <span>{letter.next_label_vi}</span>
          <ArrowRight size={15} aria-hidden="true" />
        </button>
      </div>
      </BrickCard>
    </div>
  )
}
