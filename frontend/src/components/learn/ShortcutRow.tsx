/** Hàng lối tắt cuộn ngang trên trang Học — chỉ dẫn tới route có sẵn. Mỗi thẻ có ô biểu tượng; vùng chạm ≥ 44 px. */
import { Link } from 'react-router-dom'
import { AlertTriangle, BookMarked, Headphones, Package, Repeat } from 'lucide-react'
import { tr } from '../../i18n.ts'

type Shortcut = { to: string; label: string; icon: typeof Repeat; tone: 'blue' | 'orange' | 'green' | 'red' | 'yellow' }

export function shortcuts(hasDictation: boolean | null): Shortcut[] {
  const all: (Shortcut | null)[] = [
    { to: '/review', label: tr('Ôn tập'), icon: Repeat, tone: 'blue' },
    { to: '/packs', label: tr('Gói bài'), icon: Package, tone: 'orange' },
    hasDictation === false ? null : { to: '/learn?tab=dictation', label: tr('Chính tả'), icon: Headphones, tone: 'green' },
    { to: '/errors', label: tr('Lỗi của tôi'), icon: AlertTriangle, tone: 'red' },
    { to: '/vocab', label: tr('Từ vựng'), icon: BookMarked, tone: 'yellow' },
  ]
  return all.filter((s): s is Shortcut => s !== null)
}

export function ShortcutRow({ hasDictation }: { hasDictation: boolean | null }) {
  return (
    <nav aria-label={tr('Lối tắt')}>
      <ul className="shortcut-row">
        {shortcuts(hasDictation).map(({ to, label, icon: Icon, tone }) => (
          <li key={to}>
            <Link to={to} className="shortcut-card">
              <span className={`shortcut-card__icon shortcut-card__icon--${tone}`} aria-hidden="true"><Icon size={22} /></span>
              <span className="font-display font-extrabold">{label}</span>
            </Link>
          </li>
        ))}
      </ul>
    </nav>
  )
}
