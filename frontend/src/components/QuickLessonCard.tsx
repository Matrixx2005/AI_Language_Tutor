import type { Ref } from 'react'
import { BrickBadge, BrickButton, BrickCard } from './ui'
import { COPY } from '../copy/vi'
import type { QuickLessonCard as QuickLessonCardData } from '../types'
import { safeLessonTitle } from '../lib/progress'

interface Props {
  card: QuickLessonCardData
  onStartPractice?: () => void
  onClose?: () => void
  /** Để trang đưa focus vào tiêu đề sau khi mở thẻ. */
  headingRef?: Ref<HTMLHeadingElement>
}

/**
 * Thẻ học nhanh 2–3 phút (Tuần 12 — Mục 3B, rút gọn tất định từ corpus, 0 LLM).
 * Dùng hoàn toàn hệ thống Brick*, không nhãn "chưa duyệt"/"AI soạn".
 */
export function QuickLessonCard({ card, onStartPractice, onClose, headingRef }: Props) {
  return (
    <BrickCard
      studs
      as="section"
      className="space-y-3 p-5"
      aria-label={`Thẻ học nhanh: ${safeLessonTitle(card.title)}`}
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <BrickBadge variant="blue">{card.level}</BrickBadge>
          <BrickBadge variant="yellow">{card.estimated_minutes} phút</BrickBadge>
        </div>
        {onClose && (
          <button
            type="button"
            onClick={onClose}
            className="text-sm font-bold text-ink-soft hover:text-ink underline"
          >
            Đóng
          </button>
        )}
      </div>

      <h3 ref={headingRef} tabIndex={-1} className="font-display text-lg font-extrabold text-ink">{safeLessonTitle(card.title)}</h3>
      <p className="text-sm leading-relaxed text-ink">{card.explanation_vi}</p>

      {card.examples.length > 0 && (
        <ul className="space-y-1.5 rounded-xl bg-surface-soft p-3 text-sm">
          {card.examples.map((ex, idx) => (
            <li key={idx} className="leading-snug">
              <span className="font-bold text-ink">{ex.en}</span>
              {ex.vi && <span className="text-ink-soft"> — {ex.vi}</span>}
            </li>
          ))}
        </ul>
      )}

      {card.memory_tip_vi && (
        <p className="rounded-xl bg-surface-soft px-3 py-2 text-xs font-semibold text-ink-soft">
          Mẹo nhớ nhanh: {card.memory_tip_vi}
        </p>
      )}

      {onStartPractice && (
        <div className="pt-1">
          <BrickButton variant="green" onClick={onStartPractice}>
            {COPY.QUICK_CARD_START_PRACTICE}
          </BrickButton>
        </div>
      )}
    </BrickCard>
  )
}
