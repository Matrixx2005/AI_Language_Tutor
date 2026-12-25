/** Lối tắt cuộn ngang trên trang Học — chỉ dẫn tới route có sẵn. Dòng số chỉ hiện khi có số thật từ API. Vùng chạm ≥ 44 px. */
import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { api } from '../../api/client'
import { COPY } from '../../copy/vi'
import { IconTile, type IconName, type IconTone } from '../Icon'
import { tr } from '../../i18n.ts'

type Shortcut = { to: string; label: string; icon: IconName; tone: IconTone; note?: string }
export interface ShortcutCounts { due?: number | null; packs?: number | null }

export function shortcuts(hasDictation: boolean | null, counts: ShortcutCounts = {}): Shortcut[] {
  const all: (Shortcut | null)[] = [
    { to: '/review', label: tr('Ôn tập'), icon: 'cards', tone: 'blue', note: counts.due != null ? COPY.SHORTCUT_DUE(counts.due) : undefined },
    { to: '/packs', label: tr('Gói bài'), icon: 'box', tone: 'orange', note: counts.packs ? COPY.SHORTCUT_PACKS(counts.packs) : undefined },
    hasDictation === false ? null : { to: '/learn?tab=dictation', label: tr('Chính tả'), icon: 'headphones', tone: 'yellow' },
    { to: '/errors', label: tr('Lỗi của tôi'), icon: 'target', tone: 'red' },
    { to: '/vocab', label: tr('Từ vựng'), icon: 'book', tone: 'green' },
  ]
  return all.filter((s): s is Shortcut => s !== null)
}

/** `dueErrors`: số bài ôn đến hạn từ /dashboard; cộng số từ đến hạn để khớp trang Ôn tập. Thiếu một trong hai → không hiện số. */
export function ShortcutRow({ hasDictation, dueErrors }: { hasDictation: boolean | null; dueErrors?: number | null }) {
  const [dueWords, setDueWords] = useState<number | null>(null)
  const [packs, setPacks] = useState<number | null>(null)
  useEffect(() => {
    let active = true
    Promise.resolve().then(() => api.vocabSummary()).then((v) => { if (active && typeof v?.due_today === 'number') setDueWords(v.due_today) }).catch(() => {})
    Promise.resolve().then(() => api.listPacks()).then((p) => { if (active && Array.isArray(p)) setPacks(p.length) }).catch(() => {})
    return () => { active = false }
  }, [])
  const due = dueErrors != null && dueWords != null ? dueErrors + dueWords : null
  return (
    <nav aria-labelledby="learn-shortcuts-title">
      <h2 id="learn-shortcuts-title" className="mb-2 font-display text-lg font-extrabold">{tr('Lối tắt')}</h2>
      <ul className="shortcut-row">
        {shortcuts(hasDictation, { due, packs }).map(({ to, label, icon, tone, note }) => (
          <li key={to}>
            <Link to={to} className={`shortcut-card shortcut-card--${tone}`}>
              <IconTile name={icon} tone={tone} />
              <span>
                <span className="block font-display font-extrabold">{label}</span>
                {note && <span className="block text-sm">{note}</span>}
              </span>
            </Link>
          </li>
        ))}
      </ul>
    </nav>
  )
}
