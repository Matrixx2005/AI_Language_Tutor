/**
 * Quyết định nhân vật có được chuyển động không (Tuần 8 UI). Dùng sự kiện của trình duyệt — không vòng lặp, không rAF.
 * Tắt chuyển động lặp khi: prefers-reduced-motion, tab ẩn, ngoài khung nhìn, người dùng bật "Giảm chuyển động", máy yếu.
 */
import { useEffect, useState, type RefObject } from 'react'
import { isLowEndDevice, loopMotionAllowed, reactionAllowed, type MotionInputs } from '../lib/mascot'
import { readFlag } from '../lib/prefs'

function mediaQuery(): MediaQueryList | null {
  try {
    return typeof window.matchMedia === 'function' ? window.matchMedia('(prefers-reduced-motion: reduce)') : null
  } catch {
    return null
  }
}

export function useMotionGate(ref: RefObject<Element | null>, forceReduced = false) {
  const [inputs, setInputs] = useState<MotionInputs>(() => ({
    prefersReducedMotion: mediaQuery()?.matches ?? false,
    documentHidden: typeof document !== 'undefined' && document.hidden,
    inViewport: true,
    userReducedMotion: readFlag('reducedMotion'),
    lowEndDevice: isLowEndDevice(navigator as Navigator & { deviceMemory?: number }),
  }))

  useEffect(() => {
    const update = (patch: Partial<MotionInputs>) => setInputs((s) => ({ ...s, ...patch }))
    const mq = mediaQuery()
    const onMq = () => update({ prefersReducedMotion: mq?.matches ?? false })
    const onVisibility = () => update({ documentHidden: document.hidden })
    const onPrefs = () => update({ userReducedMotion: readFlag('reducedMotion') })
    mq?.addEventListener?.('change', onMq)
    document.addEventListener('visibilitychange', onVisibility)
    window.addEventListener('prefs-changed', onPrefs)
    let observer: IntersectionObserver | null = null
    if (ref.current && typeof IntersectionObserver === 'function') {
      observer = new IntersectionObserver((entries) => update({ inViewport: entries.some((e) => e.isIntersecting) }))
      observer.observe(ref.current)
    }
    return () => {
      mq?.removeEventListener?.('change', onMq)
      document.removeEventListener('visibilitychange', onVisibility)
      window.removeEventListener('prefs-changed', onPrefs)
      observer?.disconnect()
    }
  }, [ref])

  const effective = forceReduced ? { ...inputs, userReducedMotion: true } : inputs
  return { loop: loopMotionAllowed(effective), reactions: reactionAllowed(effective), inputs: effective }
}
