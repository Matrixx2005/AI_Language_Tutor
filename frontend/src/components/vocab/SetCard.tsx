/** Thẻ một bộ từ (trang Từ vựng và Khám phá): hình, số từ, đã học bao nhiêu, nhãn khi đã học hết. Cả thẻ là một link. */
import { Link } from 'react-router-dom'
import type { VocabSetSummary } from '../../types'
import { tr } from '../../i18n.ts'
import { ProgressBar } from '../ui'
import { SetIcon, setTone } from './SetIcon'

function badge(s: VocabSetSummary): string {
  if (s.total > 0 && s.mastered >= s.total) return `★ ${tr('Thuộc cả bộ')}`
  if (s.total > 0 && s.started >= s.total) return `✓ ${tr('Đã học hết')}`
  return ''
}

export function SetCard({ set: s }: { set: VocabSetSummary }) {
  const label = badge(s)
  return (
    <Link to={`/vocab/sets/${encodeURIComponent(s.id)}`} className="set-card" style={setTone(s.icon)}>
      <span className="set-card__top">
        <SetIcon icon={s.icon} className="set-card__icon" />
        {label && <span className="set-card__badge">{label}</span>}
      </span>
      <span className="flex flex-1 flex-col gap-1.5 p-3">
        <strong className="font-display text-base font-extrabold leading-tight">{s.title_vi}</strong>
        <span className="text-xs muted-text">{tr('{0} từ', s.total)} · {s.level}</span>
        <span className="mt-auto flex flex-col gap-1 pt-1">
          <ProgressBar value={s.percent} label={tr('Mức thuộc bộ {0}', s.title_vi)} />
          <span className="text-xs font-bold">{s.started > 0 ? tr('Đã học {0}/{1} từ', s.started, s.total) : tr('Bắt đầu học')}</span>
        </span>
      </span>
    </Link>
  )
}
