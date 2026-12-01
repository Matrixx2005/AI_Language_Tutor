/** Theo dõi media query bằng sự kiện 'change' (không vòng lặp). Không có matchMedia (jsdom cũ) → `fallback`. */
import { useEffect, useState } from 'react'

function query(q: string): MediaQueryList | null {
  try {
    return typeof window !== 'undefined' && typeof window.matchMedia === 'function' ? window.matchMedia(q) : null
  } catch {
    return null
  }
}

export function useMediaQuery(q: string, fallback = false): boolean {
  const [matches, setMatches] = useState(() => query(q)?.matches ?? fallback)
  useEffect(() => {
    const mq = query(q)
    if (!mq) return
    const on = () => setMatches(mq.matches)
    on()
    mq.addEventListener?.('change', on)
    return () => mq.removeEventListener?.('change', on)
  }, [q])
  return matches
}
