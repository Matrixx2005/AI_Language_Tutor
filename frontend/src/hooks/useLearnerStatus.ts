/**
 * Trạng thái hiển thị ở thanh trên / cột phải: chuỗi ngày, mục tiêu hôm nay, số thẻ ôn đến hạn, bài nên làm tiếp.
 * Chỉ dùng API sẵn có (/dashboard, /exercises/next). Tải khi đổi trang hoặc khi trang Ôn tập báo vừa làm xong bài.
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
      api.dashboard()
        .then((d: Dashboard) => { if (active) setStatus((s) => ({ ...s, streak: d.streak_days, done: d.done_today, goal: d.daily_goal, dueToday: d.review.due_today })) })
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
