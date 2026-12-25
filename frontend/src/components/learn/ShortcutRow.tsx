/** Hàng lối tắt cuộn ngang trên trang Học — chỉ dẫn tới route có sẵn. Mỗi thẻ có ô biểu tượng; vùng chạm ≥ 44 px. */
import { Link } from 'react-router-dom'
import { IconTile, type IconName, type IconTone } from '../Icon'
import { tr } from '../../i18n.ts'

type Shortcut = { to: string; label: string; icon: IconName; tone: IconTone }

export function shortcuts(hasDictation: boolean | null): Shortcut[] {
  const all: (Shortcut | null)[] = [
    { to: '/review', label: tr('Ôn tập'), icon: 'cards', tone: 'blue' },
    { to: '/packs', label: tr('Gói bài'), icon: 'box', tone: 'orange' },
    hasDictation === false ? null : { to: '/learn?tab=dictation', label: tr('Chính tả'), icon: 'headphones', tone: 'green' },
    { to: '/errors', label: tr('Lỗi của tôi'), icon: 'pen', tone: 'red' },
    { to: '/vocab', label: tr('Từ vựng'), icon: 'book', tone: 'yellow' },
  ]
  return all.filter((s): s is Shortcut => s !== null)
}

export function ShortcutRow({ hasDictation }: { hasDictation: boolean | null }) {
  return (
    <nav aria-label={tr('Lối tắt')}>
      <ul className="shortcut-row">
        {shortcuts(hasDictation).map(({ to, label, icon, tone }) => (
          <li key={to}>
            <Link to={to} className="shortcut-card">
              <IconTile name={icon} tone={tone} />
              <span className="font-display font-extrabold">{label}</span>
            </Link>
          </li>
        ))}
      </ul>
    </nav>
  )
}
