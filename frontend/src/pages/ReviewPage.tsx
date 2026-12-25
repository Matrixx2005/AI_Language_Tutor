/** Trang Ôn tập (bản gộp mục 7a): số thẻ đến hạn, hộp ôn tập, thẻ sắp đến hạn. Mọi con số lấy từ API; thiếu dữ liệu thì ẩn. */
import { useCallback, useEffect, useState } from 'react'
import { Link, Navigate, useSearchParams } from 'react-router-dom'
import { ArrowRight } from 'lucide-react'
import { api } from '../api/client'
import { Icon, IconTile, type IconName, type IconTone } from '../components/Icon'
import { GoalRing } from '../components/learn/GoalRing'
import { MascotSlot } from '../components/MascotSlot'
import { EmptyState, ErrorState, LoadingState, toUiError, type UiError } from '../components/States'
import { useLanguageInfo } from '../hooks/useLanguageInfo'
import { Sparkles } from '../components/Sparkles'
import { COPY } from '../copy/vi'
import { directMascot } from '../lib/mascot'
import { TYPE_LABELS } from '../lib/exercises'
import { lessonTitle } from '../lib/progress'
import { boxCounts, isDueTomorrow } from '../lib/reviewSession'
import type { Dashboard, Exercise, ReviewSummary, VocabWordRow } from '../types'
import { tr } from '../i18n.ts'

const UPCOMING_MAX = 3

interface ReviewData { due: Exercise[]; summary: ReviewSummary; words: VocabWordRow[] }
interface Upcoming { key: string; icon: IconName; tone: IconTone; title: string; kind: string; now: boolean }

export function ReviewPage() {
  const [params] = useSearchParams()
  // Đường dẫn cũ của thẻ từ vựng (kế hoạch ngày đã chốt, dấu trang): chuyển sang trang Từ vựng.
  return params.get('tab') === 'vocab' ? <Navigate to="/vocab" replace /> : <ReviewHome />
}

function ReviewHome() {
  const { lessons } = useLanguageInfo()
  const [data, setData] = useState<ReviewData | null>(null)
  const [dashboard, setDashboard] = useState<Dashboard | null>(null)
  const [error, setError] = useState<UiError | null>(null)

  const load = useCallback(async () => {
    setError(null)
    try {
      const [due, summary, words] = await Promise.all([api.reviewDue(), api.reviewSummary(), api.vocabWords()])
      setData({ due, summary, words })
    } catch (caught) {
      setError(toUiError(caught))
    }
  }, [])
  useEffect(() => { void load() }, [load])
  // Cột "Hôm nay" chỉ là phần phụ: lỗi thì ẩn, không chặn trang.
  useEffect(() => {
    let active = true
    api.dashboard().then((d) => { if (active) setDashboard(d) }, () => {})
    return () => { active = false }
  }, [])

  return (
    <div data-feature="review" className="mx-auto max-w-5xl space-y-6">
      <header className="flex items-center gap-4">
        <div className="min-w-0 flex-1">
          <h1 className="font-display text-2xl font-extrabold strong-text">{tr('Ôn tập')}</h1>
          <p className="text-sm muted-text">{COPY.REVIEW_SUBTITLE}</p>
        </div>
        <MascotSlot feature="review" character still state={directMascot('idle')} />
      </header>
      {error && <ErrorState error={error} onRetry={load} />}
      {!data && !error && <LoadingState label={tr('Đang tải thẻ ôn…')} />}
      {data && (
        <div className={dashboard ? 'learn-layout' : ''}>
          <div className="flex min-w-0 flex-col gap-6">
            <DueCard words={data.words.filter((w) => w.due_today).length} errors={data.due.length} />
            <Boxes words={data.words} summary={data.summary} />
            <UpcomingList items={upcoming(data, (id) => lessonTitle(lessons, id))} />
          </div>
          {dashboard && (
            <aside className="learn-aside" aria-label={tr('Hôm nay')}>
              <section className="card space-y-3 px-4 py-4" aria-labelledby="review-today-title">
                <h2 id="review-today-title" className="font-display text-lg font-extrabold">{tr('Hôm nay')}</h2>
                <p className="flex items-center gap-3"><IconTile name="flame" tone="orange" />{tr('Chuỗi {0} ngày', dashboard.streak_days)}</p>
              </section>
              <GoalRing done={dashboard.done_today} goal={dashboard.daily_goal} />
            </aside>
          )}
        </div>
      )}
    </div>
  )
}

function DueCard({ words, errors }: { words: number; errors: number }) {
  const total = words + errors
  if (total === 0) {
    return (
      <EmptyState title={tr('Hôm nay hết thẻ rồi, giỏi quá!')}
        action={(
          <div className="flex flex-wrap justify-center gap-3">
            <Link to="/vocab" className="ghost-button min-h-11"><Icon name="book" size={18} />{tr('Từ vựng')}</Link>
            <Link to="/packs" className="ghost-button min-h-11"><Icon name="box" size={18} />{tr('Gói bài')}</Link>
            <Link to="/exams" className="ghost-button min-h-11"><Icon name="trophy" size={18} />{tr('Luyện đề')}</Link>
          </div>
        )}>
        {tr('Muốn luyện thêm thì chọn một mục dưới đây nhé.')}
      </EmptyState>
    )
  }
  return (
    <section className="review-hero" aria-labelledby="review-due-title">
      <span className="continue-card__blob continue-card__blob--a" aria-hidden="true" />
      <span className="continue-card__blob continue-card__blob--b" aria-hidden="true" />
      <Sparkles />
      <div className="relative z-[1]">
        <span className="continue-card__eyebrow"><span aria-hidden="true">★ </span>{COPY.REVIEW_TODAY_TAG}</span>
        <h2 id="review-due-title" className="font-display text-3xl font-extrabold leading-tight">{tr('{0} thẻ đến hạn', total)}</h2>
        <p className="mt-1 font-semibold">
          {[words > 0 && tr('{0} từ vựng', words), errors > 0 && tr('{0} lỗi cần ôn', errors)].filter(Boolean).join(' · ')}
        </p>
        <Link to="/review/session" className="review-hero__cta">{tr('Ôn ngay')}<ArrowRight size={20} aria-hidden="true" /></Link>
      </div>
      <span className="review-hero__art" aria-hidden="true"><i /><i /><i /></span>
    </section>
  )
}

function Boxes({ words, summary }: { words: VocabWordRow[]; summary: ReviewSummary }) {
  const { boxes, done } = boxCounts(words, summary)
  // Khoảng ngày lấy từ cấu hình Leitner của máy chủ, không tự đặt.
  const gap = (i: number) => summary.box_intervals_days?.[i]
  const bars = [...boxes.map((n, i) => ({ label: tr('Hộp {0}', i + 1), n, days: gap(i) })), { label: tr('Đã thuộc'), n: done, days: undefined }]
  const top = Math.max(...bars.map((b) => b.n))
  if (top === 0) return null
  return (
    <section className="card px-4 py-5 sm:px-6" aria-labelledby="review-boxes-title">
      <h2 id="review-boxes-title" className="font-display text-lg font-extrabold">{tr('Hộp ôn tập của bạn')}</h2>
      <p className="text-sm muted-text">{tr('Nhớ được thì thẻ lên hộp kế tiếp, lâu hơn mới phải ôn lại.')}</p>
      <ul className="box-chart">
        {bars.map((b, i) => (
          <li key={b.label}>
            <span className="font-display font-extrabold">{b.n}</span>
            <span className="box-chart__track" aria-hidden="true">
              <span className={`box-chart__bar box-chart__bar--${i === bars.length - 1 ? 'done' : i + 1}`} style={{ height: `${(b.n / top) * 100}%` }} />
            </span>
            <span className="text-xs font-bold">{b.label}</span>
            {b.days != null && <span className="text-xs muted-text">{tr('{0} ngày', b.days)}</span>}
          </li>
        ))}
      </ul>
    </section>
  )
}

/** Tối đa 3 dòng: thẻ đến hạn hôm nay trước, rồi thẻ ngày mai. */
function upcoming({ due, summary, words }: ReviewData, titleOf: (documentId: string) => string): Upcoming[] {
  const word = (w: VocabWordRow, now: boolean): Upcoming => ({ key: `w:${w.word}`, icon: 'cards', tone: 'blue', title: w.word, kind: tr('Từ vựng'), now })
  const rows: Upcoming[] = [
    ...words.filter((w) => w.due_today).map((w) => word(w, true)),
    ...due.map((e): Upcoming => ({
      key: `e:${e.exercise_id}`, icon: 'pen', tone: 'red', title: titleOf(e.document_id) || TYPE_LABELS[e.exercise_type] || tr('Bài ôn'), kind: tr('Lỗi cần ôn'), now: true,
    })),
    ...words.filter((w) => isDueTomorrow(w)).map((w) => word(w, false)),
  ]
  // API chỉ trả số lượng bài lỗi của ngày mai, không trả từng bài.
  if (summary.due_tomorrow > 0) {
    rows.push({ key: 'e:tomorrow', icon: 'pen', tone: 'red', title: tr('{0} bài ôn', summary.due_tomorrow), kind: tr('Lỗi cần ôn'), now: false })
  }
  return rows.slice(0, UPCOMING_MAX)
}

function UpcomingList({ items }: { items: Upcoming[] }) {
  if (items.length === 0) return null
  return (
    <section aria-labelledby="review-upcoming-title" className="space-y-3">
      <h2 id="review-upcoming-title" className="font-display text-lg font-extrabold">{tr('Sắp đến hạn')}</h2>
      <ul className="space-y-2">
        {items.map((it) => (
          <li key={it.key} className="review-row">
            <IconTile name={it.icon} tone={it.tone} />
            <span className="min-w-0 flex-1">
              <span className="block truncate font-display font-extrabold">{it.title}</span>
              <span className="block text-sm muted-text">{it.kind}</span>
            </span>
            <span className={`review-row__when ${it.now ? 'is-now' : ''}`}>{it.now ? tr('Bây giờ') : tr('Ngày mai')}</span>
          </li>
        ))}
      </ul>
    </section>
  )
}
