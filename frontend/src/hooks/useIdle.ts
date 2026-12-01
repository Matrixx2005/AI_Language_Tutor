/** true sau `ms` không có tương tác (chuột/chạm/phím/cuộn). Dùng setTimeout, không vòng lặp; tab ẩn không tính. */
import { useEffect, useState } from 'react'

export function useIdle(ms: number): boolean {
  const [idle, setIdle] = useState(false)
  useEffect(() => {
    let timer = setTimeout(() => setIdle(true), ms)
    const reset = () => {
      clearTimeout(timer)
      setIdle(false)
      timer = setTimeout(() => setIdle(true), ms)
    }
    const events = ['pointerdown', 'keydown', 'scroll', 'touchstart'] as const
    for (const e of events) window.addEventListener(e, reset, { passive: true })
    return () => {
      clearTimeout(timer)
      for (const e of events) window.removeEventListener(e, reset)
    }
  }, [ms])
  return idle
}
