/**
 * Rùa Bảo có chuyển động nhẹ (Tuần 8 UI): CSS keyframes + setTimeout cho chớp mắt. KHÔNG WebGL, KHÔNG requestAnimationFrame.
 * Khi không được chuyển động → hình tĩnh (cùng SVG, không gắn lớp animation), biểu cảm đổi tức thì.
 * Mọi lỗi của nhân vật bị chặn bởi MascotBoundary — trang không bao giờ hỏng vì nhân vật.
 */
import { Component, useEffect, useRef, useState, type ReactNode } from 'react'
import { useMotionGate } from '../../hooks/useMotionGate'
import { blinkScheduler, REACTION_MS, type Expression, type MascotState } from '../../lib/mascot'
import { MascotFigure } from './MascotFigure'
import './mascot.css'

export class MascotBoundary extends Component<{ children: ReactNode; fallback?: ReactNode }, { failed: boolean }> {
  state = { failed: false }
  static getDerivedStateFromError() {
    return { failed: true }
  }
  componentDidCatch() {
    // Nhân vật chỉ để trang trí: nuốt lỗi, không ghi nội dung.
  }
  render() {
    return this.state.failed ? (this.props.fallback ?? null) : this.props.children
  }
}

/** Hình tĩnh dự phòng: không lớp animation nào. */
export function MascotStatic({ expression = 'idle', size = 56 }: { expression?: Expression; size?: number }) {
  return <span className="mascot" data-testid="mascot-static" data-expression={expression}><MascotFigure expression={expression} size={size} /></span>
}

interface Props {
  state: MascotState
  /** Tăng số này để chạy lại phản ứng (mỗi sự kiện một lần). */
  reactKey?: number
  size?: number
  seed?: number
  forceReduced?: boolean
}

export function MascotSprite({ state, reactKey = 0, size = 56, seed = 20261201, forceReduced = false }: Props) {
  const ref = useRef<HTMLSpanElement>(null)
  const motion = useMotionGate(ref, forceReduced)
  const [blinking, setBlinking] = useState(false)
  const [reaction, setReaction] = useState<string | null>(null)

  // Chớp mắt: chuỗi setTimeout với khoảng 3–6 s theo hạt giống; dừng hẳn khi không được chuyển động lặp hoặc đang che mắt/ngủ/cười.
  useEffect(() => {
    if (!motion.loop || state.expression === 'sleepy' || state.expression === 'happy' || state.expression === 'cover_eyes') return
    const next = blinkScheduler(seed)
    let timer: ReturnType<typeof setTimeout>
    let off: ReturnType<typeof setTimeout>
    const schedule = () => {
      timer = setTimeout(() => {
        setBlinking(true)
        off = setTimeout(() => { setBlinking(false); schedule() }, 400)
      }, next())
    }
    schedule()
    return () => { clearTimeout(timer); clearTimeout(off); setBlinking(false) }
  }, [motion.loop, seed, state.expression])

  // Phản ứng: đúng 1 lần, ≤ 700 ms, rồi về trạng thái nghỉ.
  useEffect(() => {
    if (!state.reaction || !motion.reactions || reactKey === 0) return
    setReaction(state.reaction)
    const t = setTimeout(() => setReaction(null), REACTION_MS)
    return () => clearTimeout(t)
  }, [reactKey, state.reaction, motion.reactions])

  const animated = motion.loop || reaction !== null
  const classes = ['mascot', animated && 'is-animated', motion.loop && 'is-looping', blinking && 'is-blinking', reaction && `react-${reaction}`]
    .filter(Boolean).join(' ')
  return (
    <span ref={ref} className={classes} data-testid="mascot" data-expression={state.expression} data-loop={motion.loop ? 'on' : 'off'}>
      <MascotFigure expression={state.expression} size={size} />
    </span>
  )
}
