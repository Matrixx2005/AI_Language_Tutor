/**
 * Mẹo nhỏ ở cột phải trang Học (tối ưu giao diện mục 3). Nội dung thật: memory_tip_vi của thẻ học nhanh
 * (/lessons/{id}/card) cho bài đang được gợi ý — máy chủ chỉ trả bản đã duyệt hoặc rút từ corpus. Không có → ẩn.
 */
import { useEffect, useState } from 'react'
import { Lightbulb } from 'lucide-react'
import { api } from '../../api/client'
import { tr } from '../../i18n.ts'

export function TipCard({ lessonId }: { lessonId: string | null }) {
  const [tip, setTip] = useState('')
  useEffect(() => {
    setTip('')
    if (!lessonId) return
    let active = true
    Promise.resolve().then(() => api.getLessonCard(lessonId))
      .then((card) => { if (active) setTip(card?.memory_tip_vi?.trim() ?? '') })
      .catch(() => { /* không có mẹo thì ẩn */ })
    return () => { active = false }
  }, [lessonId])
  if (!tip) return null
  return (
    <section className="goal-card items-start" aria-label={tr('Mẹo nhỏ')}>
      <span className="shortcut-card__icon shortcut-card__icon--yellow" aria-hidden="true"><Lightbulb size={22} /></span>
      <div className="min-w-0">
        <h2 className="font-display text-base font-extrabold">{tr('Mẹo nhỏ')}</h2>
        <p className="text-sm">{tip}</p>
      </div>
    </section>
  )
}
