/**
 * Luật tắt chuyển động dùng chung MỘT NƠI DUY NHẤT (Tuần 11B — Mục C.2).
 * Tắt chuyển động khi: prefers-reduced-motion: reduce, tùy chọn người dùng reducedMotion,
 * tab ẩn (document.hidden), hoặc phần tử nằm ngoài khung nhìn (IntersectionObserver).
 */
import { useEffect, useState, type RefObject } from 'react'
import { readFlag } from './prefs'

export function isReducedMotionPreferred(): boolean {
  if (readFlag('reducedMotion')) return true
  if (typeof window !== 'undefined' && typeof window.matchMedia === 'function') {
    return window.matchMedia('(prefers-reduced-motion: reduce)').matches
  }
  return false
}

export function useMotionAllowed(ref: RefObject<Element | null>, enabled = true): boolean {
  const [reduced, setReduced] = useState<boolean>(() => isReducedMotionPreferred())
  const [tabVisible, setTabVisible] = useState<boolean>(() =>
    typeof document === 'undefined' ? true : !document.hidden,
  )
  const [inView, setInView] = useState<boolean>(true)

  useEffect(() => {
    const updateReduced = () => setReduced(isReducedMotionPreferred())
    window.addEventListener('prefs-changed', updateReduced)
    const mq = typeof window.matchMedia === 'function' ? window.matchMedia('(prefers-reduced-motion: reduce)') : null
    mq?.addEventListener?.('change', updateReduced)

    const onVis = () => setTabVisible(!document.hidden)
    document.addEventListener('visibilitychange', onVis)

    let observer: IntersectionObserver | null = null
    if (typeof IntersectionObserver !== 'undefined' && ref.current) {
      observer = new IntersectionObserver(
        (entries) => {
          if (entries[0]) setInView(entries[0].isIntersecting)
        },
        { threshold: 0.05 },
      )
      observer.observe(ref.current)
    }

    return () => {
      window.removeEventListener('prefs-changed', updateReduced)
      mq?.removeEventListener?.('change', updateReduced)
      document.removeEventListener('visibilitychange', onVis)
      observer?.disconnect()
    }
  }, [ref])

  return enabled && !reduced && tabVisible && inView
}
