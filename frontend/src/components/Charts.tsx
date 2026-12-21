/**
 * Biểu đồ gọn bằng SVG/CSS (Tuần 7A). Mỗi biểu đồ có nhãn chữ và BẢNG thay thế cho trình đọc màn hình —
 * không chỉ dựa vào màu (cột "đúng" có hoa văn sọc khác cột "đã làm").
 */
import { barHeights, isGettingFamiliar, masteryLabel, percent, safeLessonTitle, shortDate } from '../lib/progress'
import { COPY } from '../copy/vi'
import type { MasteryItem } from '../types'
import { tr } from '../i18n.ts'

export function ActivityChart({ data }: { data: { date: string; attempts: number; correct: number }[] }) {
  const H = 80
  const attempts = barHeights(data.map((d) => d.attempts), H)
  const max = Math.max(1, ...data.map((d) => d.attempts))
  const scale = (v: number) => (v <= 0 ? 0 : Math.max(2, Math.round((v / max) * H)))
  const total = data.reduce((s, d) => s + d.attempts, 0)
  const w = 100 / Math.max(1, data.length)
  return (
    <figure className="space-y-2">
      <figcaption className="text-sm muted-text">{tr('14 ngày gần nhất: tổng {0} bài. Cột nhạt = số bài đã làm, cột sọc đậm = số bài đúng.', total)}</figcaption>
      <svg viewBox={`0 0 100 ${H + 12}`} preserveAspectRatio="none" className="h-32 w-full" aria-hidden="true" focusable="false">
        <defs>
          <pattern id="stripe" width="2" height="2" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">
            <rect width="2" height="2" fill="var(--accent)" /><rect width="0.7" height="2" fill="var(--strong)" />
          </pattern>
        </defs>
        {data.map((d, i) => (
          <g key={d.date}>
            <rect x={i * w + w * 0.15} y={H - attempts[i]} width={w * 0.7} height={attempts[i]} rx="0.8" fill="var(--fborder)" />
            <rect x={i * w + w * 0.3} y={H - scale(d.correct)} width={w * 0.4} height={scale(d.correct)} rx="0.6" fill="url(#stripe)" />
          </g>
        ))}
        <line x1="0" x2="100" y1={H} y2={H} stroke="var(--base-border)" strokeWidth="0.3" />
      </svg>
      <div data-testid="activity-axis-labels" className="flex justify-between text-xs muted-text" aria-hidden="true">
        <span>{data[0] ? shortDate(data[0].date) : ''}</span><span>{tr('Hôm nay')}</span>
      </div>
      <details className="text-sm">
        <summary className="min-h-11 cursor-pointer py-3 font-medium accent-text">{tr('Xem dạng bảng')}</summary>
        <table className="mt-2 w-full text-left text-sm">
          <caption className="sr-only">{tr('Số bài làm và số bài đúng theo ngày')}</caption>
          <thead><tr><th scope="col" className="py-1">{tr('Ngày')}</th><th scope="col">{tr('Đã làm')}</th><th scope="col">{tr('Đúng')}</th></tr></thead>
          <tbody>{data.map((d) => <tr key={d.date}><td className="py-0.5">{shortDate(d.date)}</td><td>{d.attempts}</td><td>{d.correct}</td></tr>)}</tbody>
        </table>
      </details>
    </figure>
  )
}

export function MasteryList({ items }: { items: MasteryItem[] }) {
  return (
    <ul className="space-y-3" aria-label={tr('Mức thành thạo theo chủ đề')}>
      {items.map((m) => {
        if (isGettingFamiliar(m)) {
          return (
            <li key={m.document_id} data-testid="mastery-familiar">
              <div className="flex flex-wrap items-baseline justify-between gap-2 text-sm">
                <span className="font-medium">{safeLessonTitle(m.title)} <span className="muted-text">· {m.level}</span></span>
                <span className="chip">{COPY.MASTERY_GETTING_FAMILIAR}</span>
              </div>
              <p className="mt-1 text-xs muted-text">{COPY.MASTERY_GETTING_FAMILIAR_HINT}</p>
            </li>
          )
        }
        const l = masteryLabel(m.mastery)
        return (
          <li key={m.document_id}>
            <div className="flex flex-wrap items-baseline justify-between gap-2 text-sm">
              <span className="font-medium">{safeLessonTitle(m.title)} <span className="muted-text">· {m.level}</span></span>
              <span><span className={`chip status-${l.tone}`}>{l.label}</span> <span className="ml-1 tabular-nums">{percent(m.mastery)}</span></span>
            </div>
            <div className="mt-1 h-2.5 overflow-hidden rounded-full bg-[var(--soft)]" aria-hidden="true">
              <div className="h-full rounded-full bg-[var(--accent)]" style={{ width: `${Math.round(m.mastery * 100)}%` }} />
            </div>
          </li>
        )
      })}
    </ul>
  )
}
