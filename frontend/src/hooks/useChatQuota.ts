/** Lượt hỏi gia sư còn lại hôm nay (GET /chat/quota). Lỗi hoặc số không hợp lệ → null: ẩn thẻ và không chặn gì ở giao diện. */
import { useCallback, useEffect, useRef, useState } from 'react'
import { api } from '../api/client'
import { validQuota } from '../lib/chat'
import type { ChatQuota } from '../types'

const MIN_REFRESH_MS = 60_000

export function useChatQuota() {
  const [quota, setQuota] = useState<ChatQuota | null>(null)
  const latest = useRef(0)
  const refresh = useCallback(async () => {
    const call = ++latest.current // chỉ nhận kết quả của lần đọc mới nhất
    let next: ChatQuota | null = null
    try { next = validQuota(await api.chatQuota()) } catch { /* ẩn thẻ */ }
    if (call === latest.current) setQuota(next)
  }, [])
  useEffect(() => {
    void refresh()
    return () => { latest.current = -1 }
  }, [refresh])
  // Sang ngày mới (mốc do máy chủ trả) thì đọc lại để mở khóa ô hỏi.
  const resetsAt = quota?.resets_at
  useEffect(() => {
    if (!resetsAt) return
    const timer = window.setTimeout(() => void refresh(), Math.max(MIN_REFRESH_MS, Date.parse(resetsAt) - Date.now() + 1000))
    return () => window.clearTimeout(timer)
  }, [resetsAt, refresh])
  return { quota, exhausted: quota?.remaining === 0, refresh }
}
