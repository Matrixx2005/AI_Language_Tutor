/**
 * Bọc Buddy SVG với 1 vòng lặp CSS transform duy nhất (thở 3,4s).
 * Tự động tắt khi: prefers-reduced-motion, tùy chọn giảm chuyển động, tab ẩn (visibilitychange), ngoài màn hình (IntersectionObserver).
 */
import { useEffect, useRef, useState } from 'react'
import { readFlag } from '../../lib/prefs'
import { Buddy, type BuddyColor, type BuddyKind } from './Buddy'

export function isReducedMotionPreferred(): boolean {
  if (readFlag('reducedMotion')) return true
  if (typeof window !== 'undefined' && typeof window.matchMedia === 'function') {
    return window.matchMedia('(prefers-reduced-motion: reduce)').matches
  }
  return false
}

export interface AnimatedBuddyProps {
  kind: BuddyKind
  color: BuddyColor
  size?: number
  title?: string
  className?: string
  animate?: boolean
}

export function AnimatedBuddy({
  kind,
  color,
  size = 180,
  title,
  className = '',
  animate = true,
}: AnimatedBuddyProps) {
  const wrapRef = useRef<HTMLDivElement | null>(null)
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
    if (typeof IntersectionObserver !== 'undefined' && wrapRef.current) {
      observer = new IntersectionObserver(
        (entries) => {
          if (entries[0]) setInView(entries[0].isIntersecting)
        },
        { threshold: 0.05 },
      )
      observer.observe(wrapRef.current)
    }

    return () => {
      window.removeEventListener('prefs-changed', updateReduced)
      mq?.removeEventListener?.('change', updateReduced)
      document.removeEventListener('visibilitychange', onVis)
      observer?.disconnect()
    }
  }, [])

  const shouldAnimate = animate && !reduced && tabVisible && inView
  const animClass = shouldAnimate ? 'buddy-animated' : 'buddy-paused'

  return (
    <div
      ref={wrapRef}
      data-buddy-animated={shouldAnimate ? 'true' : 'false'}
      className={`inline-flex shrink-0 items-center justify-center ${animClass} ${className}`.trim()}
    >
      <Buddy kind={kind} color={color} size={size} title={title} />
    </div>
  )
}
