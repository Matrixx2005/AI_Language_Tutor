/**
 * Trạng thái hiển thị ở thanh trên / cột phải: chuỗi ngày, mục tiêu hôm nay, số thẻ ôn đến hạn, bài nên làm tiếp.
 * Chỉ dùng API sẵn có (/dashboard, /vocab/summary, /exercises/next). Tải khi đổi trang hoặc khi trang Ôn tập báo vừa làm xong bài.
 * Lỗi → ẩn phần tương ứng (không làm hỏng khung trang).
 */
import { useEffect, useState } from 'react'
import { useLocation } from 'react-router-dom'
import { api } from '../api/client'
import type { Dashboard, Exercise } from '../types'

export interface LearnerStatus {
  streak: number | null
  done: number | null
  goal: number | null
  dueToday: number | null
  next: Exercise | null
}

const EMPTY: LearnerStatus = { streak: null, done: null, goal: null, dueToday: null, next: null }

export function useLearnerStatus(enabled: boolean, withNext: boolean): LearnerStatus {
  const location = useLocation()
  const [status, setStatus] = useState<LearnerStatus>(EMPTY)

  useEffect(() => {
    if (!enabled) { setStatus(EMPTY); return }
    let active = true
    const refresh = () => {
      // Số ở mục Ôn tập = bài lỗi + từ vựng đến hạn, khớp trang Ôn tập; không đọc được phần từ vựng thì chỉ đếm bài lỗi.
      const words = Promise.resolve().then(() => api.vocabSummary()).then((v) => v?.due_today ?? 0).catch(() => 0)
      Promise.all([api.dashboard(), words])
        .then(([d, dueWords]: [Dashboard, number]) => { if (active) setStatus((s) => ({ ...s, streak: d.streak_days, done: d.done_today, goal: d.daily_goal, dueToday: d.review.due_today + dueWords })) })
        .catch(() => { if (active) setStatus((s) => ({ ...s, streak: null, done: null, goal: null, dueToday: null })) })
      if (withNext) {
        api.nextExercise().then((n) => { if (active) setStatus((s) => ({ ...s, next: n })) }).catch(() => { if (active) setStatus((s) => ({ ...s, next: null })) })
      }
    }
    refresh()
    window.addEventListener('review-changed', refresh)
    return () => { active = false; window.removeEventListener('review-changed', refresh) }
  }, [enabled, withNext, location.pathname])

  return status
}
