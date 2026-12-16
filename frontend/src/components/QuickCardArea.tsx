/** Tuần 14: vùng "Thẻ học nhanh" dùng chung cho trang Học và Khám phá — đang tải / lỗi + thử lại / thẻ, cuộn và focus tiêu đề. */
import { useEffect, useRef, useState, type ReactNode } from 'react'
import { api } from '../api/client'
import { COPY } from '../copy/vi'
import { scrollAndFocus } from '../lib/scroll'
import type { QuickLessonCard as QuickLessonCardData } from '../types'
import { QuickLessonCard } from './QuickLessonCard'
import { ErrorState, LoadingState, toUiError } from './States'
import { tr } from '../i18n.ts'

export function useQuickCard(onStartPractice: (lessonId: string) => void): { openQuickCard: (lessonId: string) => void; area: ReactNode } {
  const [card, setCard] = useState<QuickLessonCardData | null>(null)
  const [status, setStatus] = useState<'idle' | 'loading' | 'error'>('idle')
  const [lessonId, setLessonId] = useState<string | null>(null)
  const [focusTick, setFocusTick] = useState(0)
  const seqRef = useRef(0)
  const areaRef = useRef<HTMLDivElement>(null)
  const headingRef = useRef<HTMLHeadingElement>(null)

  async function openQuickCard(id: string) {
    const seq = ++seqRef.current
    setLessonId(id)
    setCard(null)
    setStatus('loading')
    try {
      const data = await api.getLessonCard(id)
      if (seq !== seqRef.current) return
      setCard(data)
      setStatus('idle')
      setFocusTick((t) => t + 1)
    } catch (caught) {
      if (seq !== seqRef.current) return
      const ui = toUiError(caught)
      console.error('[thẻ học nhanh] chưa mở được', { lesson_id: id, code: ui.code, status: ui.status })
      setStatus('error')
    }
  }

  function close() {
    seqRef.current += 1
    setCard(null)
    setStatus('idle')
    setLessonId(null)
  }

  useEffect(() => { if (status === 'loading') scrollAndFocus(areaRef.current) }, [status])
  // Cuộn cả thẻ (thấy cấp độ, nút Đóng), focus vào tiêu đề.
  useEffect(() => { if (focusTick > 0) scrollAndFocus(areaRef.current, headingRef.current) }, [focusTick])

  const area = status !== 'idle' || card ? (
    <div ref={areaRef} tabIndex={-1} aria-label={tr('Thẻ học nhanh')} className="scroll-mt-4 outline-none">
      {status === 'loading' && <LoadingState label={COPY.QUICK_CARD_LOADING} />}
      {status === 'error' && (
        <ErrorState
          compact
          error={{ status: 0, code: 'quick_card_failed', message: COPY.QUICK_CARD_ERROR, busy: false }}
          onRetry={lessonId ? () => void openQuickCard(lessonId) : undefined}
        />
      )}
      {card && <QuickLessonCard card={card} headingRef={headingRef} onStartPractice={() => onStartPractice(card.lesson_id)} onClose={close} />}
    </div>
  ) : null

  return { openQuickCard: (id) => void openQuickCard(id), area }
}
