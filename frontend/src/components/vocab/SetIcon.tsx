/** Hình của bộ từ: khối màu, biểu tượng theo chủ đề. */
import { BookMarked, Briefcase, GraduationCap, Hand, HeartPulse, House, Laptop, Leaf, Palette, Plane, Star, Users, Utensils, type LucideIcon } from 'lucide-react'
import type { CSSProperties } from 'react'
import { isTopicIconName, TopicBlockSvg } from '../buddy/TopicBlockSvg'

const ICONS: Record<string, { Icon: LucideIcon; color: string }> = {
  plane: { Icon: Plane, color: 'review' },
  home: { Icon: House, color: 'learn' },
  utensils: { Icon: Utensils, color: 'progress' },
  heart: { Icon: HeartPulse, color: 'learn' },
  school: { Icon: GraduationCap, color: 'review' },
  laptop: { Icon: Laptop, color: 'chat' },
  briefcase: { Icon: Briefcase, color: 'tutor' },
  leaf: { Icon: Leaf, color: 'chat' },
  palette: { Icon: Palette, color: 'progress' },
  family: { Icon: Users, color: 'learn' },
  hand: { Icon: Hand, color: 'review' },
  common: { Icon: Star, color: 'review' },
  mine: { Icon: BookMarked, color: 'chat' },
}

/** Màu của bộ có hình khối xếp (bộ thiếu nhi). */
const BLOCK_COLORS: Record<string, string> = { cat: 'learn', apple: 'progress', book: 'chat', tree: 'chat', ball: 'tutor' }

/** Biến màu --set-* của một bộ từ: nền, viền, chữ cùng tông với hình. */
export function setTone(icon: string): CSSProperties {
  const color = ICONS[icon]?.color ?? BLOCK_COLORS[icon] ?? 'learn'
  return Object.fromEntries(['soft', 'border', 'accent', 'strong'].map((k) => [`--set-${k}`, `var(--${color}-${k})`])) as CSSProperties
}

export function SetIcon({ icon, className = '' }: { icon: string; className?: string }) {
  const Icon = ICONS[icon]?.Icon ?? BookMarked
  return (
    <div aria-hidden="true" className={`set-icon ${className}`} style={setTone(icon)}>
      {isTopicIconName(icon) ? <TopicBlockSvg name={icon} size={60} /> : <Icon size={44} strokeWidth={2.2} />}
    </div>
  )
}
