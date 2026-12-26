/** Hình của bộ từ: khối màu, biểu tượng theo chủ đề. */
import { BookMarked, Briefcase, GraduationCap, Hand, HeartPulse, House, Laptop, Leaf, Palette, Plane, Star, Users, Utensils, type LucideIcon } from 'lucide-react'
import { isTopicIconName, TopicBlockSvg } from '../buddy/TopicBlockSvg'

const ICONS: Record<string, { Icon: LucideIcon; color: string }> = {
  plane: { Icon: Plane, color: 'review' },
  home: { Icon: House, color: 'learn' },
  utensils: { Icon: Utensils, color: 'progress' },
  heart: { Icon: HeartPulse, color: 'learn' },
  school: { Icon: GraduationCap, color: 'review' },
  laptop: { Icon: Laptop, color: 'chat' },
  briefcase: { Icon: Briefcase, color: 'progress' },
  leaf: { Icon: Leaf, color: 'chat' },
  palette: { Icon: Palette, color: 'progress' },
  family: { Icon: Users, color: 'learn' },
  hand: { Icon: Hand, color: 'review' },
  common: { Icon: Star, color: 'review' },
  mine: { Icon: BookMarked, color: 'chat' },
}

export function SetIcon({ icon, className = '' }: { icon: string; className?: string }) {
  const { Icon, color } = ICONS[icon] ?? { Icon: BookMarked, color: 'learn' }
  return (
    <div aria-hidden="true" className={`grid place-items-center overflow-hidden ${className}`}
      style={{ background: `var(--${color}-soft)`, color: `var(--${color}-accent)` }}>
      {isTopicIconName(icon) ? <TopicBlockSvg name={icon} size={60} /> : <Icon size={44} strokeWidth={2.2} />}
    </div>
  )
}
