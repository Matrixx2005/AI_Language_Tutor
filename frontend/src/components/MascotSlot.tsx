/**
 * Chỗ gắn nhân vật (Tuần 7A → Tuần 8 UI). Khung KÍCH THƯỚC CỐ ĐỊNH 56 px nên bố cục không đổi khi có/không có nhân vật.
 * - `character` = true: hiển thị Rùa Bảo (chỉ đặt ở MỘT chỗ trên mỗi màn hình).
 * - Ngược lại, hoặc người dùng chọn "Ẩn nhân vật": biểu tượng tĩnh như Tuần 7A.
 * Thuần trang trí với trình đọc màn hình (aria-hidden); bong bóng lời thoại là chữ thường (aria-live polite).
 */
import { useEffect, useState } from 'react'
import { BookOpenCheck, MessagesSquare, Repeat, Sprout } from 'lucide-react'
import { useBuddy } from '../lib/buddy'
import type { MascotState } from '../lib/mascot'
import { readFlag } from '../lib/prefs'
import type { Feature } from '../styles/tokens'
import { AnimatedBuddy, BuddyBoundary } from './buddy/AnimatedBuddy'
import type { BuddyMood } from './buddy/Buddy'

export const MASCOT_SLOT_SIZE = 56 // px — giữ nguyên khi thay bằng nhân vật thật

const ICONS = { chat: MessagesSquare, learn: BookOpenCheck, review: Repeat, progress: Sprout } as const

function useHideMascot() {
  const [hidden, setHidden] = useState(() => readFlag('hideMascot'))
  useEffect(() => {
    const onPrefs = () => setHidden(readFlag('hideMascot'))
    window.addEventListener('prefs-changed', onPrefs)
    return () => window.removeEventListener('prefs-changed', onPrefs)
  }, [])
  return hidden
}

interface Props {
  feature: Feature
  /** Biểu cảm cũ của Tuần 7A (chỉ dùng cho khung không có nhân vật). */
  mood?: 'idle' | 'happy' | 'think' | 'oops'
  character?: boolean
  state?: MascotState
  reactKey?: number
  /** Hiện bong bóng lời thoại bên cạnh. */
  showBubble?: boolean
  /** Đứng yên (màn làm bài: chỉ chuyển động khi có phản hồi). */
  still?: boolean
}

function Placeholder({ feature, mood = 'idle' }: { feature: Feature; mood?: string }) {
  const Icon = ICONS[feature]
  return (
    <div aria-hidden="true" data-mascot-slot={feature} data-mood={mood} className="grid shrink-0 place-items-center rounded-2xl feature-card"
      style={{ width: MASCOT_SLOT_SIZE, height: MASCOT_SLOT_SIZE }}>
      <Icon size={26} className="accent-text" />
    </div>
  )
}

/** Biểu cảm của MascotDirector → nét mặt Buddy; các biểu cảm khác giữ hình gốc. */
function buddyMood(expression: MascotState['expression']): BuddyMood {
  return expression === 'happy' ? 'happy' : expression === 'oops' ? 'sad' : 'neutral'
}

/** Buddy lớn đứng yên dưới câu hỏi ở màn làm bài; chọn "Ẩn nhân vật" thì không hiện. */
export function LessonBuddy({ mood, size = 112 }: { mood: BuddyMood; size?: number }) {
  const hidden = useHideMascot()
  const buddy = useBuddy()
  if (hidden) return null
  return (
    <div aria-hidden="true" data-testid="lesson-buddy" className="lesson-buddy">
      <BuddyBoundary fallback={null}><AnimatedBuddy kind={buddy.kind} color={buddy.color} size={size} title={buddy.name} mood={mood} animate={false} /></BuddyBoundary>
    </div>
  )
}

export function MascotSlot({ feature, mood = 'idle', character = false, state, showBubble = false, still = false }: Props) {
  const hidden = useHideMascot()
  const buddy = useBuddy()
  if (!character || hidden || !state) return <Placeholder feature={feature} mood={mood} />
  return (
    <div className="flex min-w-0 items-center gap-3">
      <div aria-hidden="true" data-testid="mascot" data-mascot-slot={feature} className="grid shrink-0 place-items-center" style={{ width: MASCOT_SLOT_SIZE, height: MASCOT_SLOT_SIZE }}>
        <BuddyBoundary fallback={<Placeholder feature={feature} mood={mood} />}>
          <AnimatedBuddy kind={buddy.kind} color={buddy.color} size={MASCOT_SLOT_SIZE} title={buddy.name} mood={buddyMood(state.expression)} animate={!still} />
        </BuddyBoundary>
      </div>
      {showBubble && state.bubble && (
        <p key={state.bubble} className="speech-bubble text-sm" aria-live="polite">{state.bubble}</p>
      )}
    </div>
  )
}
