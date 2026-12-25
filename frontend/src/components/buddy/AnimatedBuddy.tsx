/**
 * Bọc Buddy SVG với 1 vòng lặp CSS transform duy nhất (thở 3,4s).
 * Dùng luật tắt chuyển động hợp nhất tại `lib/motion.ts` + ErrorBoundary riêng.
 */
import { Component, useRef, type ReactNode } from 'react'
import { isReducedMotionPreferred, useMotionAllowed } from '../../lib/motion'
import { Buddy, type BuddyColor, type BuddyKind, type BuddyMood } from './Buddy'

export { isReducedMotionPreferred }

export class BuddyBoundary extends Component<{ fallback: ReactNode; children: ReactNode }, { failed: boolean }> {
  state = { failed: false }
  static getDerivedStateFromError() { return { failed: true } }
  render() { return this.state.failed ? this.props.fallback : this.props.children }
}

export interface AnimatedBuddyProps {
  kind: BuddyKind
  color: BuddyColor
  size?: number
  title?: string
  className?: string
  animate?: boolean
  mood?: BuddyMood
}

export function AnimatedBuddy({
  kind,
  color,
  size = 180,
  title,
  className = '',
  animate = true,
  mood = 'neutral',
}: AnimatedBuddyProps) {
  const wrapRef = useRef<HTMLDivElement | null>(null)
  const shouldAnimate = useMotionAllowed(wrapRef, animate)
  const animClass = shouldAnimate ? 'buddy-animated' : 'buddy-paused'

  return (
    <div
      ref={wrapRef}
      data-buddy-animated={shouldAnimate ? 'true' : 'false'}
      className={`inline-flex shrink-0 items-center justify-center ${animClass} buddy-mood--${mood} ${className}`.trim()}
    >
      <Buddy kind={kind} color={color} size={size} title={title} mood={mood} />
    </div>
  )
}
