/**
 * 12 hình minh họa SVG khối xếp vẽ tay cho từ vựng trẻ em (Tuần 12 Mục 3).
 * Không tải ảnh ngoài, không dùng emoji làm hình chính.
 */
import type { ReactElement } from 'react'

export type TopicIconName =
  | 'cat' | 'dog' | 'bird' | 'fish' | 'apple' | 'sun'
  | 'book' | 'ball' | 'car' | 'house' | 'tree' | 'star'

export const TOPIC_ICON_NAMES: ReadonlySet<string> = new Set<TopicIconName>([
  'cat', 'dog', 'bird', 'fish', 'apple', 'sun',
  'book', 'ball', 'car', 'house', 'tree', 'star',
])

export function isTopicIconName(value: unknown): value is TopicIconName {
  return typeof value === 'string' && TOPIC_ICON_NAMES.has(value)
}

export function TopicBlockSvg({ name, size = 56, label }: { name: TopicIconName; size?: number; label?: string }): ReactElement {
  return (
    <svg width={size} height={size} viewBox="0 0 64 64" role="img" aria-label={label ?? name}>
      {name === 'cat' && (<g><rect x="14" y="20" width="36" height="30" rx="10" fill="#FFA024"/><polygon points="16,22 22,8 30,22" fill="#D9741A"/><polygon points="34,22 42,8 48,22" fill="#D9741A"/><circle cx="25" cy="34" r="3.5" fill="#2B2A33"/><circle cx="39" cy="34" r="3.5" fill="#2B2A33"/><path d="M27 42 Q32 46 37 42" fill="none" stroke="#2B2A33" strokeWidth="2.5" strokeLinecap="round"/></g>)}
      {name === 'dog' && (<g><rect x="14" y="20" width="36" height="30" rx="10" fill="#C47410"/><rect x="8" y="20" width="10" height="22" rx="5" fill="#7A3800"/><rect x="46" y="20" width="10" height="22" rx="5" fill="#7A3800"/><circle cx="25" cy="33" r="3.5" fill="#2B2A33"/><circle cx="39" cy="33" r="3.5" fill="#2B2A33"/><rect x="28" y="38" width="8" height="5" rx="2.5" fill="#2B2A33"/></g>)}
      {name === 'bird' && (<g><rect x="14" y="22" width="32" height="24" rx="12" fill="#2E8CFF"/><polygon points="46,30 56,34 46,38" fill="#FFC800"/><circle cx="36" cy="30" r="3" fill="#2B2A33"/></g>)}
      {name === 'fish' && (<g><ellipse cx="30" cy="32" rx="18" ry="12" fill="#4A90FF"/><polygon points="46,32 58,20 58,44" fill="#2B63C9"/><circle cx="20" cy="30" r="3" fill="#fff"/></g>)}
      {name === 'apple' && (<g><rect x="16" y="20" width="32" height="30" rx="14" fill="#F0483E"/><rect x="30" y="10" width="4" height="12" rx="2" fill="#7A3800"/><ellipse cx="40" cy="14" rx="7" ry="4" fill="#17803A"/></g>)}
      {name === 'sun' && (<g><circle cx="32" cy="32" r="14" fill="#FFC800"/><g stroke="#FFA024" strokeWidth="4" strokeLinecap="round"><line x1="32" y1="6" x2="32" y2="12"/><line x1="32" y1="52" x2="32" y2="58"/><line x1="6" y1="32" x2="12" y2="32"/><line x1="52" y1="32" x2="58" y2="32"/></g></g>)}
      {name === 'book' && (<g><rect x="12" y="14" width="40" height="36" rx="6" fill="#17803A"/><rect x="18" y="18" width="28" height="28" rx="3" fill="#FFF3DC"/><line x1="32" y1="18" x2="32" y2="46" stroke="#17803A" strokeWidth="3"/></g>)}
      {name === 'ball' && (<g><circle cx="32" cy="32" r="20" fill="#F0483E"/><path d="M16 24 Q32 32 48 24" fill="none" stroke="#FFC800" strokeWidth="5"/></g>)}
      {name === 'car' && (<g><rect x="10" y="28" width="44" height="16" rx="6" fill="#2E8CFF"/><rect x="18" y="18" width="24" height="14" rx="5" fill="#9CC2FF"/><circle cx="20" cy="46" r="6" fill="#2B2A33"/><circle cx="44" cy="46" r="6" fill="#2B2A33"/></g>)}
      {name === 'house' && (<g><polygon points="10,30 32,12 54,30" fill="#F0483E"/><rect x="16" y="30" width="32" height="24" rx="4" fill="#FFC800"/><rect x="27" y="38" width="10" height="16" rx="2" fill="#7A3800"/></g>)}
      {name === 'tree' && (<g><rect x="27" y="36" width="10" height="18" rx="3" fill="#7A3800"/><rect x="14" y="12" width="36" height="28" rx="14" fill="#17803A"/></g>)}
      {name === 'star' && (<polygon points="32,8 39,24 56,26 43,38 47,54 32,46 17,54 21,38 8,26 25,24" fill="#FFC800" stroke="#C79A00" strokeWidth="2.5"/>)}
    </svg>
  )
}
