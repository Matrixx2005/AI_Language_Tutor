/**
 * Thẻ chính "Học tiếp" ở đầu trang Học (tối ưu giao diện mục 2 — sau đăng ký).
 * Dữ liệu thật: gợi ý bài học đầu tiên của /learn/recommendations (tên bài + lý do máy chủ viết cho người học).
 * Chưa có gợi ý → mở lượt 5 bài (/lesson) và ẩn dòng lý do. Buddy nhún nhẹ; tắt khi giảm chuyển động.
 */
import { Link } from 'react-router-dom'
import { ArrowRight } from 'lucide-react'
import { COPY } from '../../copy/vi'
import { Sparkles } from '../Sparkles'
import { Buddy } from '../buddy/Buddy'
import { useBuddy } from '../../lib/buddy'
import { lessonPathForTopic } from '../../lib/lessonSession'
import { humanizeLessonCodes, safeLessonTitle } from '../../lib/progress'
import type { LessonRecommendationItem } from '../../types'
import { tr } from '../../i18n.ts'

/** `mastery` (0–1): mức nắm chủ điểm thật từ /dashboard; null thì ẩn thanh. */
export function ContinueCard({ recommendation, mastery = null }: { recommendation: LessonRecommendationItem | null; mastery?: number | null }) {
  const buddy = useBuddy()
  const title = safeLessonTitle(recommendation?.title, tr('Lượt 5 bài hợp với bạn'))
  const reason = humanizeLessonCodes(recommendation?.reason_vi?.trim() ?? '', {})
  const to = recommendation ? lessonPathForTopic(recommendation.lesson_id) : '/lesson'
  return (
    <Link to={to} className="continue-card" aria-label={tr('Học tiếp: {0}', title)} data-testid="continue-card">
      <span className="continue-card__blob continue-card__blob--a" aria-hidden="true" />
      <span className="continue-card__blob continue-card__blob--b" aria-hidden="true" />
      <Sparkles />
      <span className="relative z-[1] min-w-0 flex-1">
        <span className="continue-card__eyebrow"><span aria-hidden="true">★ </span>{tr('TIẾP TỤC')}</span>
        <span className="mt-1 block font-display text-2xl font-extrabold leading-tight">{title}</span>
        {reason && <span className="mt-1 block text-sm font-semibold opacity-95">{reason}</span>}
        {mastery != null && (
          <span className="continue-card__mastery">
            <span className="continue-card__track" aria-hidden="true"><span style={{ width: `${Math.round(mastery * 100)}%` }} /></span>
            <span className="text-sm font-bold">{COPY.CONTINUE_MASTERY(Math.round(mastery * 100))}</span>
          </span>
        )}
        <span className="continue-card__cta">{tr('Học tiếp')}<ArrowRight size={18} aria-hidden="true" /></span>
      </span>
      <span className="continue-card__buddy" aria-hidden="true">
        <Buddy kind={buddy.kind} color={buddy.color} size={96} />
      </span>
    </Link>
  )
}
