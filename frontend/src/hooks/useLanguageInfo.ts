/** Cấu hình công khai của ngôn ngữ đang học (tên loại lỗi, tiêu đề bài học). Lưu tạm trong bộ nhớ; đăng xuất thì xóa. */
import { useEffect, useMemo, useState } from 'react'
import { api } from '../api/client'
import type { Language } from '../types'

let cache: Promise<Language | null> | null = null

export function clearLanguageCache() {
  cache = null
}

function load(): Promise<Language | null> {
  if (!cache) {
    cache = Promise.resolve().then(() => api.getMyProfile()) // lỗi đồng bộ cũng vào .catch, không làm sập trang
      .then((p) => api.getLanguage(p.language_code))
      .catch(() => { cache = null; return null }) // lỗi → lần sau thử lại; trang vẫn chạy với id thô
  }
  return cache
}

export function useLanguageInfo() {
  const [language, setLanguage] = useState<Language | null>(null)
  useEffect(() => {
    let active = true
    load().then((l) => { if (active) setLanguage(l) })
    return () => { active = false }
  }, [])
  // useMemo: giữ nguyên tham chiếu giữa các lần vẽ, vì các trang đặt chúng trong danh sách phụ thuộc của useEffect.
  return useMemo(() => {
    const errorTypes = language?.error_types ?? []
    const errorNames: Record<string, string> = Object.fromEntries(errorTypes.map((t) => [t.id, t.name_vi]))
    return { language, errorNames, lessons: language?.lessons ?? [], errorTypes }
  }, [language])
}
