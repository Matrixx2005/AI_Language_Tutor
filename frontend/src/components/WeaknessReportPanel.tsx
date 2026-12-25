/**
 * Tuần 13 – Lượt 2 (C4 — sau đăng ký):
 * Thẻ "Điểm cần luyện" + Biểu đồ 5 trục (SVG kèm bảng chữ thay thế) + Bài học nhỏ từ lỗi.
 * - Thanh tiến độ màu dịu (xanh lam / vàng kem), KHÔNG dùng màu đỏ gắt; mỗi dòng luôn có chữ trạng thái.
 * - Nhóm `child`: tối đa 3 dòng, dùng "cần luyện thêm", mọi nút >= 48 px, không dùng chữ "sai/kém/yếu".
 * - Trục không có dữ liệu (`score === null`) hiển thị "Chưa có dữ liệu", KHÔNG biến thành 0.
 */
import { useState, type CSSProperties } from 'react'
import { useNavigate } from 'react-router-dom'
import { BookOpen, Play, Sparkles, X } from 'lucide-react'
import { api } from '../api/client'
import { CHAT_SCALES, readChatScale, stepChatScale, writeChatScale, type ChatScale } from '../lib/chatCards'
import { errorPhrase } from '../lib/errorPhrases'
import type { ErrorMiniLessonResponse, RadarAxisItem, WeaknessReportResponse } from '../types'
import { safeLessonTitle } from '../lib/progress'
import { tr } from '../i18n.ts'

interface Props {
  report: WeaknessReportResponse
}

function polarPoint(cx: number, cy: number, radius: number, index: number, total: number): [number, number] {
  const angle = -Math.PI / 2 + (index * 2 * Math.PI) / total
  return [
    Math.round((cx + radius * Math.cos(angle)) * 100) / 100,
    Math.round((cy + radius * Math.sin(angle)) * 100) / 100,
  ]
}

export function FiveAxisRadarChart({ axes }: { axes: RadarAxisItem[] }) {
  const cx = 120
  const cy = 110
  const maxR = 68
  const n = Math.max(1, axes.length)
  const rings = [0.25, 0.5, 0.75, 1.0]

  const measuredPoints = axes
    .map((ax, idx) => {
      if (ax.score === null || ax.score === undefined) return null
      const clamped = Math.max(0, Math.min(100, ax.score))
      const [x, y] = polarPoint(cx, cy, (clamped / 100) * maxR, idx, n)
      return { idx, x, y, score: clamped, name: ax.group_name_vi }
    })
    .filter((p): p is NonNullable<typeof p> => p !== null)

  return (
    <div className="grid gap-4 md:grid-cols-[240px_1fr] md:items-center">
      <figure className="mx-auto w-full max-w-[240px]">
        <svg
          viewBox="0 0 240 220"
          className="h-auto w-full"
          aria-hidden="true"
          focusable="false"
          data-testid="weakness-radar-svg"
        >
          {rings.map((ratio) => {
            const pts = axes
              .map((_, i) => polarPoint(cx, cy, maxR * ratio, i, n).join(','))
              .join(' ')
            return (
              <polygon
                key={ratio}
                points={pts}
                fill="none"
                stroke="var(--base-border)"
                strokeWidth="1"
              />
            )
          })}
          {axes.map((ax, i) => {
            const [ox, oy] = polarPoint(cx, cy, maxR, i, n)
            const [lx, ly] = polarPoint(cx, cy, maxR + 18, i, n)
            const hasData = ax.score !== null && ax.score !== undefined
            return (
              <g key={ax.group_id}>
                <line
                  x1={cx}
                  y1={cy}
                  x2={ox}
                  y2={oy}
                  stroke="var(--base-border)"
                  strokeWidth="1"
                  strokeDasharray={hasData ? undefined : '3 3'}
                />
                <text
                  x={lx}
                  y={ly}
                  textAnchor="middle"
                  dominantBaseline="middle"
                  fontSize="12"
                  fontWeight="700"
                  fill="var(--base-text)"
                >
                  {i + 1}
                </text>
              </g>
            )
          })}
          {measuredPoints.length >= 3 && (
            <polygon
              points={measuredPoints.map((p) => `${p.x},${p.y}`).join(' ')}
              fill="var(--review-soft)"
              fillOpacity="0.65"
              stroke="var(--review-accent)"
              strokeWidth="2"
            />
          )}
          {measuredPoints.length === 2 && (
            <line
              x1={measuredPoints[0].x}
              y1={measuredPoints[0].y}
              x2={measuredPoints[1].x}
              y2={measuredPoints[1].y}
              stroke="var(--review-accent)"
              strokeWidth="2"
            />
          )}
          {measuredPoints.map((p) => (
            <circle
              key={p.idx}
              cx={p.x}
              cy={p.y}
              r="4.5"
              fill="var(--review-accent)"
              stroke="var(--base-surface)"
              strokeWidth="1.5"
            />
          ))}
        </svg>
        <figcaption className="mt-1 text-center tscale-xs muted-text">
          {tr('5 nhóm gợi ý (trục nét đứt = chưa có dữ liệu)')}
        </figcaption>
      </figure>

      <div className="min-w-0 overflow-x-auto">
        <table className="w-full text-left tscale-sm" aria-label={tr('Bảng mức nắm bài theo 5 nhóm gợi ý')}>
          <caption className="sr-only">
            {tr('Bảng chữ thay thế cho biểu đồ 5 trục: mức nắm bài trung bình (0 đến 100) của từng nhóm gợi ý')}
          </caption>
          <thead>
            <tr className="border-b border-[var(--base-border)]">
              <th scope="col" className="py-1.5 pr-2 font-semibold muted-text">{tr('Nhóm (gợi ý)')}</th>
              <th scope="col" className="py-1.5 text-right font-semibold muted-text">{tr('Mức nắm bài')}</th>
            </tr>
          </thead>
          <tbody>
            {axes.map((ax, idx) => (
              <tr key={ax.group_id} className="border-b border-[var(--base-border)]/60">
                <td className="py-2 pr-2 font-medium text-[var(--base-text)]">
                  <span className="mr-1.5 inline-block rounded-md bg-[var(--progress-soft)] px-1.5 py-0.5 tscale-xs font-bold text-[var(--progress-strong)]">
                    {idx + 1}
                  </span>
                  {ax.group_name_vi}{' '}
                  <span className="tscale-xs muted-text">({ax.label_tag})</span>
                </td>
                <td className="py-2 text-right tabular-nums font-semibold text-[var(--base-text)]">
                  {ax.score !== null && ax.score !== undefined ? `${ax.score}%` : tr('Chưa có dữ liệu')}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  )
}

export function WeaknessReportPanel({ report }: Props) {
  const navigate = useNavigate()
  const [scale, setScale] = useState<ChatScale>(() => readChatScale())
  const [miniLesson, setMiniLesson] = useState<ErrorMiniLessonResponse | null>(null)
  const [loadingCode, setLoadingCode] = useState<string | null>(null)
  const [miniError, setMiniError] = useState<string | null>(null)

  const isChild = report.age_group === 'child'
  const maxRows = isChild ? 3 : 5
  const visibleWeaknesses = report.weaknesses.slice(0, maxRows)

  function changeScale(delta: -1 | 1) {
    setScale((prev) => {
      const next = stepChatScale(prev, delta)
      writeChatScale(next)
      return next
    })
  }

  async function openMiniLesson(code: string) {
    setLoadingCode(code)
    setMiniError(null)
    try {
      const data = await api.errorMiniLesson(code)
      setMiniLesson(data)
    } catch {
      setMiniError(tr('Chưa tải được bài học nhỏ lúc này. Bạn thử lại sau nhé.'))
    } finally {
      setLoadingCode(null)
    }
  }

  return (
    <section
      data-testid="weakness-report-card"
      aria-labelledby="weakness-report-heading"
      style={{ '--chat-scale': String(scale) } as CSSProperties}
      className="card focus-ring-zone space-y-5 px-4 py-5 sm:px-6"
    >
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-0 space-y-1">
          <div className="flex flex-wrap items-center gap-2">
            <h2 id="weakness-report-heading" className="font-display tscale-xl font-extrabold text-[var(--base-text)]">
              {tr('Điểm cần luyện')}
            </h2>
            <span className="chip status-info tscale-xs">{tr('gợi ý')}</span>
          </div>
          <p className="tscale-xs muted-text">{report.taxonomy_note}</p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <span
            data-testid="weakness-trend-badge"
            className="rounded-full border-2 border-[var(--review-border)] bg-[var(--review-soft)] px-3 py-1 tscale-xs font-bold text-[var(--review-strong)]"
          >
            {tr('So với 14 ngày trước: {0}', report.trend_14d.label_vi)}
          </span>
          <div className="inline-flex items-center gap-1" role="group" aria-label={tr('Cỡ chữ báo cáo')}>
            <button
              type="button"
              onClick={() => changeScale(-1)}
              disabled={scale <= CHAT_SCALES[0]}
              aria-label={tr('Giảm cỡ chữ báo cáo')}
              className="grid size-12 place-items-center rounded-xl border-2 border-[var(--base-border)] bg-[var(--base-page)] font-display text-sm font-extrabold text-[var(--base-text)] disabled:opacity-45"
            >
              A-
            </button>
            <button
              type="button"
              onClick={() => changeScale(1)}
              disabled={scale >= CHAT_SCALES[CHAT_SCALES.length - 1]}
              aria-label={tr('Tăng cỡ chữ báo cáo')}
              className="grid size-12 place-items-center rounded-xl border-2 border-[var(--base-border)] bg-[var(--base-page)] font-display text-sm font-extrabold text-[var(--base-text)] disabled:opacity-45"
            >
              A+
            </button>
          </div>
        </div>
      </div>

      {report.is_empty ? (
        <p data-testid="weakness-empty-msg" className="rounded-2xl bg-[var(--base-page)] p-4 tscale-base font-medium text-[var(--base-text)]">
          {report.empty_message_vi ?? tr('Mình chưa có đủ dữ liệu, hãy làm vài bài nhé')}
        </p>
      ) : visibleWeaknesses.length === 0 ? (
        <p className="rounded-2xl bg-[var(--correct-soft)] p-4 tscale-base font-semibold text-[var(--correct-text)]">
          {tr('Các chủ điểm gần đây của bạn đang ổn định. Hãy tiếp tục duy trì nhịp học nhé!')}
        </p>
      ) : (
        <ul className="space-y-3" aria-label={tr('Danh sách điểm cần luyện')}>
          {visibleWeaknesses.map((item) => {
            const statusText = isChild ? tr('Cần luyện thêm') : item.status_vi
            return (
              <li
                key={item.error_code}
                data-testid={`weakness-row-${item.error_code}`}
                className="rounded-2xl border-2 border-[var(--base-border)] bg-[var(--base-page)]/65 p-3.5 sm:p-4 space-y-2.5"
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="min-w-0">
                    <p className="font-display tscale-base font-extrabold text-[var(--base-text)] break-words">
                      {errorPhrase(item.error_code, item.name_vi)}{' '}
                      <span className="tscale-xs font-semibold muted-text">({item.label_tag})</span>
                    </p>
                    <p className="tscale-xs muted-text">{item.reason_vi}</p>
                  </div>
                  <span className="rounded-full border border-[var(--progress-border)] bg-[var(--progress-soft)] px-3 py-1 tscale-xs font-bold text-[var(--progress-strong)]">
                    {statusText}
                  </span>
                </div>

                {/* Thanh tiến độ màu dịu (xanh lam dịu trên nền kem, không đỏ gắt) */}
                <div
                  role="progressbar"
                  aria-label={tr('Mức độ nắm bài {0}: {1}', item.name_vi, statusText)}
                  aria-valuemin={0}
                  aria-valuemax={100}
                  aria-valuenow={item.progress_percent}
                  className="h-2.5 w-full overflow-hidden rounded-full bg-[var(--progress-soft)]"
                >
                  <div
                    className="h-full rounded-full bg-[var(--review-accent)]"
                    style={{ width: `${Math.max(8, Math.min(100, item.progress_percent))}%` }}
                  />
                </div>

                <div className="flex flex-wrap gap-2 pt-1">
                  <button
                    type="button"
                    onClick={() => navigate(item.practice_path)}
                    className="min-h-12 min-w-12 inline-flex items-center gap-1.5 rounded-xl bg-[var(--brick-green)] px-3.5 py-2 tscale-xs font-extrabold text-white shadow-[0_3px_0_var(--brick-green-shadow)]"
                  >
                    <Play size={14} aria-hidden="true" />
                    <span>{tr('Luyện 5 câu')}</span>
                  </button>
                  <button
                    type="button"
                    disabled={loadingCode === item.error_code}
                    onClick={() => void openMiniLesson(item.error_code)}
                    className="min-h-12 min-w-12 inline-flex items-center gap-1.5 rounded-xl border-2 border-[var(--base-border)] bg-[var(--base-surface)] px-3.5 py-2 tscale-xs font-bold text-[var(--base-text)]"
                  >
                    <BookOpen size={14} aria-hidden="true" />
                    <span>{loadingCode === item.error_code ? tr('Đang mở…') : tr('Xem bài học nhỏ')}</span>
                  </button>
                </div>
              </li>
            )
          })}
        </ul>
      )}

      {miniError && (
        <p role="status" className="rounded-xl bg-[var(--progress-soft)] px-3.5 py-2.5 tscale-sm text-[var(--progress-strong)]">
          {miniError}
        </p>
      )}

      {miniLesson && (
        <div
          data-testid="error-minilesson-panel"
          role="region"
          aria-label={tr('Bài học nhỏ: {0}', miniLesson.title_vi)}
          className="rounded-2xl border-2 border-[var(--review-border)] bg-[var(--review-soft)]/55 p-4 space-y-3"
        >
          <div className="flex items-start justify-between gap-2">
            <div>
              <p className="font-display tscale-lg font-extrabold text-[var(--base-text)]">
                {tr('Bài học nhỏ: {0}', miniLesson.title_vi)}{' '}
                <span className="tscale-xs font-semibold muted-text">({miniLesson.label_tag})</span>
              </p>
              <p className="tscale-xs muted-text">{miniLesson.taxonomy_note}</p>
            </div>
            <button
              type="button"
              onClick={() => setMiniLesson(null)}
              aria-label={tr('Đóng bài học nhỏ')}
              className="grid size-12 shrink-0 place-items-center rounded-xl border border-[var(--base-border)] bg-[var(--base-surface)] text-[var(--base-text)]"
            >
              <X size={16} aria-hidden="true" />
            </button>
          </div>

          <p className="tscale-sm font-semibold text-[var(--base-text)]">{miniLesson.rule_vi}</p>
          {miniLesson.tip_vi && (
            <p className="inline-flex items-start gap-1.5 tscale-xs text-[var(--review-strong)] font-bold">
              <Sparkles size={14} aria-hidden="true" className="mt-0.5 shrink-0" />
              <span>{tr('Mẹo nhỏ: {0}', miniLesson.tip_vi)}</span>
            </p>
          )}

          {miniLesson.examples.length > 0 && (
            <ul className="space-y-2" aria-label={tr('Ví dụ đối chiếu gợi ý')}>
              {miniLesson.examples.map((ex, idx) => (
                <li key={idx} className="rounded-xl bg-[var(--base-surface)] p-3 tscale-sm space-y-1">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="tscale-xs font-bold muted-text">{tr('Ví dụ {0} ({1})', idx + 1, ex.label_tag)}</span>
                  </div>
                  <p className="font-example text-[var(--base-muted)] line-through">{ex.wrong}</p>
                  <p className="font-example font-bold text-[var(--correct-text)]">→ {ex.right}</p>
                </li>
              ))}
            </ul>
          )}

          <div className="pt-1">
            <button
              type="button"
              onClick={() => navigate(miniLesson.practice_path)}
              className="min-h-12 min-w-12 inline-flex items-center gap-1.5 rounded-xl bg-[var(--brick-green)] px-4 py-2 tscale-sm font-extrabold text-white shadow-[0_3px_0_var(--brick-green-shadow)]"
            >
              <Play size={15} aria-hidden="true" />
              <span>{tr('Luyện 5 câu')}</span>
            </button>
          </div>
        </div>
      )}

      {!isChild && report.strengths.length > 0 && (
        <div className="rounded-2xl border border-[var(--correct-border)] bg-[var(--correct-soft)]/60 p-3.5 space-y-1.5">
          <h3 className="font-display tscale-sm font-extrabold text-[var(--correct-text)]">{tr('Điểm bạn đang nắm vững')}</h3>
          <ul className="space-y-1 tscale-xs text-[var(--base-text)]">
            {report.strengths.map((st) => (
              <li key={st.document_id}>
                <strong>{safeLessonTitle(st.title)}</strong> — {st.reason_vi}
              </li>
            ))}
          </ul>
        </div>
      )}

      <div className="border-t border-[var(--base-border)] pt-4 space-y-2">
        <h3 className="font-display tscale-base font-extrabold text-[var(--base-text)]">
          {tr('Biểu đồ 5 nhóm chủ điểm (gợi ý)')}
        </h3>
        <FiveAxisRadarChart axes={report.radar_axes} />
      </div>
    </section>
  )
}
