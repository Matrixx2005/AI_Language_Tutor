/**
 * Thẻ nhắc ở trang Học (mẫu C): người lớn/teen chưa có lượt kiểm tra đầu vào nào hoàn thành.
 * Dùng API sẵn có (GET /profile/me, GET /placement/attempts); lỗi mạng → không hiện, trang vẫn chạy.
 */
import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { api } from '../api/client'
import { useBuddy } from '../lib/buddy'
import { dismissReminder, isReminderDismissed, shouldShowReminder } from '../lib/onboarding'
import { AnimatedBuddy } from './buddy/AnimatedBuddy'
import { tr } from '../i18n.ts'

export function PlacementReminderCard() {
  const buddy = useBuddy()
  const [state, setState] = useState<{ userId: string; level: string } | null>(null)

  useEffect(() => {
    let active = true
    Promise.all([Promise.resolve(api.getMyProfile?.()), Promise.resolve(api.listPlacementAttempts?.())])
      .then(([profile, attempts]) => {
        if (!active || !profile || !Array.isArray(attempts)) return
        if (shouldShowReminder(profile.age_group, attempts, isReminderDismissed(profile.user_id))) {
          setState({ userId: profile.user_id, level: profile.current_level_code })
        }
      })
      .catch(() => { /* thẻ nhắc là phụ: lỗi thì ẩn */ })
    return () => { active = false }
  }, [])

  if (!state) return null

  return (
    <section
      aria-labelledby="placement-reminder-title"
      className="onb-up flex flex-col gap-3 rounded-[20px] border-2 border-[var(--learn-border)] bg-[var(--learn-soft)] p-[18px] shadow-[0_4px_0_var(--base-border)]"
    >
      <div className="flex items-center gap-3">
        <AnimatedBuddy kind={buddy.kind} color={buddy.color} size={56} />
        <strong id="placement-reminder-title" className="font-display text-[19px] font-extrabold text-[var(--base-text)]">
          {tr('Mình chưa biết trình độ của bạn')}
        </strong>
      </div>
      <p className="text-[15px] leading-normal text-[var(--base-muted)]">{tr('Bạn đang học ở mức tự chọn: {0}.', state.level)}</p>
      <Link to="/placement" className="brick-btn brick-btn--green w-full">{tr('Kiểm tra ngay')}</Link>
      <button
        type="button"
        className="flex min-h-11 items-center justify-center font-extrabold text-[var(--base-muted)] underline"
        onClick={() => { dismissReminder(state.userId); setState(null) }}
      >
        {tr('Ẩn lời nhắc')}
      </button>
    </section>
  )
}
