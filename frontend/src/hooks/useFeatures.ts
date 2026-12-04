/** Tuần 13: cờ tính năng công khai từ /system/status (lưu đệm trong bộ nhớ; lỗi → coi như tắt). */
import { useEffect, useState } from 'react'
import { api } from '../api/client'

let cached: Promise<{ teacher: boolean }> | null = null

export function resetFeatureCache(): void {
  cached = null
}

export function useTeacherFeature(): boolean {
  const [enabled, setEnabled] = useState(false)
  useEffect(() => {
    let active = true
    if (!cached) {
      try {
        cached = typeof api.getFeatures === 'function' ? api.getFeatures() : Promise.resolve({ teacher: false })
      } catch {
        cached = Promise.resolve({ teacher: false })
      }
    }
    cached.then((f) => { if (active) setEnabled(f.teacher) }).catch(() => { if (active) setEnabled(false) })
    return () => { active = false }
  }, [])
  return enabled
}
