/** Các mảnh giao diện của trang Gia sư (V2 mục 8). Chỉ hiển thị; không gọi LLM. */
import { useEffect, useRef, useState } from 'react'
import { api } from '../../api/client'
import { COPY } from '../../copy/vi'
import type { FollowUpChip } from '../../lib/chat'
import type { NotUnderstoodResponse } from '../../types'
import { FeedbackButtons } from '../FeedbackButtons'
import { Icon, IconTile, type IconName, type IconTone } from '../Icon'
import { QuickLessonCard } from '../QuickLessonCard'
import { tr } from '../../i18n.ts'

/** Dải nhắc + "Báo câu lạ" (mở 👍/👎 kèm góp ý của câu trả lời gần nhất; chưa có câu trả lời thì ẩn nút). */
export function TutorNotice({ latestAnswerId }: { latestAnswerId: string | null }) {
  const [open, setOpen] = useState(false)
  useEffect(() => setOpen(false), [latestAnswerId])
  return (
    <div className="tutor-notice">
      <Icon name="bulb" size={18} />
      <p className="min-w-0 flex-1">{COPY.TUTOR_NOTICE}</p>
      {latestAnswerId && <button type="button" aria-expanded={open} onClick={() => setOpen((v) => !v)} className="min-h-11 px-1 font-extrabold underline">{COPY.TUTOR_REPORT}</button>}
      {open && latestAnswerId && (
        <div className="w-full rounded-2xl bg-[var(--base-surface)] p-3 text-[var(--base-text)]">
          <p className="mb-2 font-bold">{COPY.TUTOR_REPORT_HINT}</p>
          <FeedbackButtons targetType="chat_message" targetId={latestAnswerId} />
        </div>
      )}
    </div>
  )
}

const CHIPS: Record<FollowUpChip, { label: string; icon: IconName; tone: IconTone }> = {
  examples: { label: tr('Thêm ví dụ'), icon: 'cards', tone: 'orange' },
  check: { label: tr('Kiểm tra câu của mình'), icon: 'pen', tone: 'yellow' },
  practice: { label: tr('Làm bài về chủ đề này'), icon: 'target', tone: 'red' },
}

export function TutorFollowUps({ chips, disabled, onChip, notUnderstood }: {
  chips: FollowUpChip[]; disabled: boolean; onChip: (chip: FollowUpChip) => void; notUnderstood: { label: string; onClick: () => void } | null
}) {
  return (
    <div className="mt-3 flex flex-wrap gap-2" role="group" aria-label={tr('Gợi ý hỏi tiếp')}>
      {chips.map((id) => (
        <button key={id} type="button" className="follow-chip" disabled={disabled} onClick={() => onChip(id)}>
          <IconTile name={CHIPS[id].icon} tone={CHIPS[id].tone} />{CHIPS[id].label}
        </button>
      ))}
      {notUnderstood && (
        <button type="button" className="follow-chip follow-chip--blue" disabled={disabled} onClick={notUnderstood.onClick}>
          <IconTile name="bulb" tone="blue" />{notUnderstood.label}
        </button>
      )}
    </div>
  )
}

/** Máy chủ viết sẵn ví dụ ngay trong câu nhắn: tầng 2 thì chỉ giữ lời dẫn (ví dụ hiện ở khung riêng), tầng khác bỏ ví dụ đã có trong câu. */
function preparedText({ tier, message_vi: message, examples }: NotUnderstoodResponse) {
  const all = examples ?? []
  const at = all.length > 0 ? message.indexOf(all[0].en) : -1
  if (tier === 2 && at > 0) return { message: message.slice(0, at).trim(), examples: all }
  return { message, examples: all.filter((ex) => !message.includes(ex.en)) }
}

/** Lời giải thích lại soạn sẵn: câu nhắn, ví dụ Anh–Việt, thẻ học nhanh. */
export function NotUnderstoodPanel({ data, onClose }: { data: NotUnderstoodResponse; onClose: () => void }) {
  const ref = useRef<HTMLDivElement>(null)
  const { message, examples } = preparedText(data)
  useEffect(() => { ref.current?.scrollIntoView?.({ block: 'nearest' }) }, [data])
  return (
    <div ref={ref} className="chat-end mt-3 space-y-2 rounded-2xl border-2 border-[var(--fborder)] bg-[var(--soft)] p-3 text-sm" role="status" data-testid="not-understood">
      <div className="flex items-start justify-between gap-2">
        <p className="font-bold text-[var(--base-text)]">{message}</p>
        <button type="button" onClick={onClose} className="min-h-11 px-2 text-xs font-bold text-[var(--base-muted)]">{tr('Đóng')}</button>
      </div>
      {examples.length > 0 && (
        <ul className="space-y-2" aria-label={tr('Ví dụ')}>
          {examples.map((ex) => (
            <li key={ex.en} className="rounded-xl bg-[var(--brick-chat-example-bg)] p-3">
              <p className="font-example font-bold" lang="en">{ex.en}</p>
              {ex.vi && <p className="text-[var(--base-muted)]">{ex.vi}</p>}
            </li>
          ))}
        </ul>
      )}
      {data.lesson_card && <QuickLessonCard card={data.lesson_card} />}
    </div>
  )
}

/** Cột phải (≥ 1100 px): bài vừa được trích dẫn, lỗi hay gặp thật. Không có gì thì chỉ còn câu riêng tư. */
export function TutorAside({ lesson, errorNames }: { lesson: string; errorNames: Record<string, string> }) {
  const [topError, setTopError] = useState('')
  useEffect(() => {
    let active = true
    Promise.resolve().then(() => api.errorSummary()).then((s) => { if (active) setTopError(s?.top_error_types?.[0]?.error_type ?? '') }).catch(() => {})
    return () => { active = false }
  }, [])
  const errorName = errorNames[topError] ?? '' // chưa có tên tiếng Việt thì ẩn, không hiện mã
  return (
    <aside className="learn-aside" aria-label={COPY.TUTOR_ASIDE}>
      {(lesson || errorName) && (
        <section className="card space-y-3 px-4 py-4">
          <h2 className="font-display text-lg font-extrabold">{COPY.TUTOR_ASIDE}</h2>
          {lesson && <p className="flex items-center gap-3 text-sm"><IconTile name="book" tone="green" />{COPY.TUTOR_ASIDE_LESSON(lesson)}</p>}
          {errorName && <p className="flex items-center gap-3 text-sm"><IconTile name="target" tone="red" />{COPY.TUTOR_ASIDE_ERROR(errorName)}</p>}
        </section>
      )}
      <p className="rounded-2xl border-2 border-[var(--chat-border)] bg-[var(--chat-soft)] p-4 text-sm text-[var(--base-text)]">{COPY.TUTOR_PRIVACY}</p>
    </aside>
  )
}
