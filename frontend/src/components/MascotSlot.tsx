/**
 * Chỗ gắn nhân vật (mascot) sau này. Hiện chỉ là khung có KÍCH THƯỚC CỐ ĐỊNH với biểu tượng đơn giản,
 * để khi gắn nhân vật thật không phải sửa bố cục trang. Thuần trang trí: aria-hidden, không nhận focus.
 */
import { BookOpenCheck, MessagesSquare, Repeat, Sprout } from 'lucide-react'
import type { Feature } from '../styles/tokens'

export const MASCOT_SLOT_SIZE = 56 // px — giữ nguyên khi thay bằng nhân vật thật

const ICONS = { chat: MessagesSquare, learn: BookOpenCheck, review: Repeat, progress: Sprout } as const

export function MascotSlot({ feature, mood = 'idle' }: { feature: Feature; mood?: 'idle' | 'happy' | 'think' | 'oops' }) {
  const Icon = ICONS[feature]
  return (
    <div
      aria-hidden="true"
      data-mascot-slot={feature}
      data-mood={mood}
      className="grid shrink-0 place-items-center rounded-2xl feature-card"
      style={{ width: MASCOT_SLOT_SIZE, height: MASCOT_SLOT_SIZE }}
    >
      <Icon size={26} className="accent-text" />
    </div>
  )
}
