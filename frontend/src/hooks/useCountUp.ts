/**
 * Số chạy từ 0 tới giá trị thật trong ~1 giây, MỘT lần cho mỗi `id` kể từ khi mở ứng dụng (V2 mục 4).
 * Tải lại trang, giảm chuyển động, tab ẩn hay số 0/thiếu → hiện thẳng giá trị thật. Rời trang thì hủy.
 */
import { useLayoutEffect, useState } from 'react'
import { isReducedMotionPreferred } from '../lib/motion'

const DURATION_MS = 1000
const played = new Set<string>()

export function resetCountUp() { played.clear() }

function isReload(): boolean {
  const nav = typeof performance.getEntriesByType === 'function' ? performance.getEntriesByType('navigation')[0] : undefined
  return (nav as PerformanceNavigationTiming | undefined)?.type === 'reload'
}

export function useCountUp<T extends number | null | undefined>(value: T, id: string): T | number {
  const [shown, setShown] = useState<number | null>(null) // null = hiện giá trị thật
  // Layout effect: đặt số 0 trước khi trình duyệt vẽ nên không thấy số thật lóe lên rồi về 0.
  useLayoutEffect(() => {
    if (value == null || played.has(id)) return
    played.add(id)
    if (value <= 0 || document.hidden || isReload() || isReducedMotionPreferred()) return
    const start = performance.now()
    let frame = 0
    const tick = (now: number) => {
      const t = Math.min(1, (now - start) / DURATION_MS)
      if (t >= 1 || document.hidden) { setShown(null); return }
      setShown(Math.floor(value * (1 - (1 - t) ** 3)))
      frame = requestAnimationFrame(tick)
    }
    setShown(0)
    frame = requestAnimationFrame(tick)
    return () => { cancelAnimationFrame(frame); setShown(null) }
  }, [value, id])
  return shown ?? value
}
