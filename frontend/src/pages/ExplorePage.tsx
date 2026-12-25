/**
 * Khám phá (Tuần 14 – C): mọi chỗ học thêm gom một nơi.
 * Ô: Chủ điểm, Từ vựng, Chép chính tả, Gói bài, Luyện đề (luôn hiện; tài khoản trẻ em bấm vào thì trang Luyện đề tự giải thích), Giáo viên ảo (chỉ khi máy chủ bật), Lỗi của tôi, Tiến bộ.
 * Ô nào không có nội dung cho người này (ví dụ nhóm bé khi nội dung chưa duyệt) thì ghi "Đang chuẩn bị", không dẫn vào trang trống.
 * Gợi ý bài và Chủ đề trẻ em chuyển từ trang Học sang đây, giữ nguyên hành vi.
 */
import { useEffect, useState, type ComponentType } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { BarChart3, BookMarked, BookOpenText, ClipboardList, Compass, Ear, GraduationCap, Map, SearchCheck } from 'lucide-react'
import { api } from '../api/client'
import { useQuickCard } from '../components/QuickCardArea'
import { isTopicIconName, TopicBlockSvg } from '../components/buddy/TopicBlockSvg'
import { BrickBadge, BrickButton, BrickCard } from '../components/ui'
import { COPY } from '../copy/vi'
import { useTeacherFeature } from '../hooks/useFeatures'
import { lessonPathForTopic } from '../lib/lessonSession'
import type { KidsTopicItem, LessonRecommendationItem } from '../types'
import { humanizeLessonCodes, safeLessonTitle } from '../lib/progress'
import { tr } from '../i18n.ts'

/** null = đang kiểm tra (vẫn cho bấm); true = có nội dung; false = chưa có nội dung cho người này. */
type Availability = boolean | null

export const PREPARING = tr('Đang chuẩn bị')

interface Tile {
  id: string
  to: string
  title: string
  desc: string
  Icon: ComponentType<{ size?: number; 'aria-hidden'?: boolean | 'true'; className?: string }>
  available: Availability
}

function useContentAvailability() {
  const [vocab, setVocab] = useState<Availability>(null)
  const [dictation, setDictation] = useState<Availability>(null)
  const [packs, setPacks] = useState<Availability>(null)
  /** Lỗi khi kiểm tra (kể cả tài khoản trẻ em bị máy chủ từ chối) → null: vẫn hiện ô bình thường và cho bấm. */
  const [exams, setExams] = useState<Availability>(null)
  useEffect(() => {
    let active = true
    const set = (fn: (v: Availability) => void) => (v: Availability) => { if (active) fn(v) }
    // Từ vựng: có thẻ mới/đến hạn, hoặc đã từng học (hết hạn mức hôm nay vẫn tính là có).
    api.vocabHome()
      .then((home) => set(setVocab)(home.sets.length > 0 || home.summary.total_started > 0))
      .catch(() => set(setVocab)(null))
    api.dictationNext()
      .then(() => set(setDictation)(true))
      .catch((e: { status?: number }) => set(setDictation)(e?.status === 404 ? false : null))
    api.listPacks()
      .then((list) => set(setPacks)(Array.isArray(list) && list.length > 0))
      .catch(() => set(setPacks)(null))
    Promise.resolve(api.listExams?.())
      .then((list) => set(setExams)(Array.isArray(list) ? list.length > 0 : null))
      .catch(() => set(setExams)(null))
    return () => { active = false }
  }, [])
  return { vocab, dictation, packs, exams }
}

export function ExplorePage() {
  const navigate = useNavigate()
  const teacher = useTeacherFeature()
  const { vocab, dictation, packs, exams } = useContentAvailability()
  const [recommendations, setRecommendations] = useState<LessonRecommendationItem[]>([])
  const [kidsTopics, setKidsTopics] = useState<KidsTopicItem[]>([])
  const startTopic = (lessonId: string) => navigate(lessonPathForTopic(lessonId))
  const { openQuickCard, area } = useQuickCard(startTopic)

  useEffect(() => {
    let active = true
    Promise.resolve(api.learnRecommendations?.()).then((res) => {
      if (active && Array.isArray(res?.recommendations)) setRecommendations(res.recommendations)
    }).catch(() => { /* gợi ý bài học là bổ sung */ })
    Promise.resolve(api.listKidsTopics?.()).then((res) => {
      if (active && Array.isArray(res?.items)) setKidsTopics(res.items)
    }).catch(() => { /* chủ đề trẻ em tự rút gọn khi ẩn */ })
    return () => { active = false }
  }, [])

  const tiles: Tile[] = [
    { id: 'topics', to: '/learn?section=path', title: tr('Chủ điểm'), desc: tr('Đường học A1, A2, B1 — chọn bất kỳ chủ điểm.'), Icon: Map, available: true },
    { id: 'vocab', to: '/vocab', title: tr('Từ vựng'), desc: tr('Bộ từ theo chủ đề, ôn đúng lúc sắp quên.'), Icon: BookMarked, available: vocab },
    { id: 'dictation', to: '/learn?tab=dictation', title: tr('Chép chính tả'), desc: tr('Nghe câu tiếng Anh và chép lại.'), Icon: Ear, available: dictation },
    { id: 'packs', to: '/packs', title: tr('Gói bài'), desc: tr('Truyện và hội thoại ngắn kèm câu đố.'), Icon: BookOpenText, available: packs },
    { id: 'exams', to: '/exams', title: tr('Luyện đề'), desc: tr('Đề A1, A2, B1 — tự chọn trình độ.'), Icon: ClipboardList, available: exams },
    ...(teacher ? [{ id: 'teacher', to: '/teacher', title: tr('Giáo viên ảo'), desc: tr('Nói chuyện theo tình huống.'), Icon: GraduationCap, available: true as Availability }] : []),
    { id: 'errors', to: '/errors', title: tr('Lỗi của tôi'), desc: tr('Lỗi hay gặp và cách luyện lại.'), Icon: SearchCheck, available: true },
    { id: 'progress', to: '/dashboard', title: tr('Tiến bộ'), desc: tr('Biểu đồ, chuỗi ngày, mục tiêu.'), Icon: BarChart3, available: true },
  ]

  return (
    <div data-feature="explore" className="mx-auto max-w-3xl space-y-6">
      <header className="flex items-center gap-3">
        <Compass size={28} aria-hidden="true" className="accent-text" />
        <div>
          <h1 className="text-2xl font-semibold tracking-tight strong-text">{tr('Khám phá')}</h1>
          <p className="text-sm muted-text">{tr('Mọi cách học thêm ở một chỗ.')}</p>
        </div>
      </header>

      <ul className="grid grid-cols-1 gap-3 sm:grid-cols-2" aria-label={tr('Cách học thêm')}>
        {tiles.map(({ id, to, title, desc, Icon, available }) => (
          <li key={id} data-testid={`explore-tile-${id}`}>
            {available === false ? (
              <div className="flex min-h-20 items-center gap-3 rounded-2xl border-2 border-dashed border-[var(--base-border)] bg-[var(--base-page)] p-4" aria-label={`${title}: ${PREPARING}`}>
                <Icon size={26} aria-hidden="true" className="shrink-0 text-[var(--base-muted)]" />
                <div className="min-w-0">
                  <p className="font-display font-extrabold text-[var(--base-text)]">{title}</p>
                  <p className="text-sm font-bold text-[var(--base-muted)]">{PREPARING}</p>
                </div>
              </div>
            ) : (
              <Link to={to} className="feature-card flex min-h-20 items-center gap-3 p-4 hover:brightness-[1.02]">
                <Icon size={26} aria-hidden="true" className="shrink-0 accent-text" />
                <div className="min-w-0">
                  <p className="font-display font-extrabold text-[var(--base-text)]">{title}</p>
                  <p className="text-sm text-[var(--base-muted)]">{desc}</p>
                </div>
              </Link>
            )}
          </li>
        ))}
      </ul>

      {recommendations.length > 0 && (
        <BrickCard as="section" aria-label={COPY.RECOMMENDED_HEADING} className="space-y-3 p-5">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h2 className="font-display text-lg font-extrabold text-[var(--base-text)]">{COPY.RECOMMENDED_HEADING}</h2>
            <BrickBadge variant="blue">{recommendations[0].level}</BrickBadge>
          </div>
          <p className="text-sm font-semibold text-[var(--base-text)]">{safeLessonTitle(recommendations[0].title)}</p>
          <p className="text-sm text-[var(--base-muted)]">{humanizeLessonCodes(recommendations[0].reason_vi, {})}</p>
          <div className="flex flex-wrap gap-2">
            <BrickButton variant="blue" onClick={() => openQuickCard(recommendations[0].lesson_id)}>{COPY.QUICK_CARD_OPEN}</BrickButton>
            <BrickButton variant="green" onClick={() => startTopic(recommendations[0].lesson_id)}>{COPY.QUICK_CARD_START_PRACTICE}</BrickButton>
          </div>
        </BrickCard>
      )}

      {area}

      {kidsTopics.length > 0 && (
        <BrickCard as="section" aria-label={COPY.KIDS_TOPICS_HEADING} className="space-y-3 p-5">
          <h2 className="font-display text-lg font-extrabold text-[var(--base-text)]">{COPY.KIDS_TOPICS_HEADING}</h2>
          <div className="grid gap-3 sm:grid-cols-2">
            {kidsTopics.slice(0, 4).map((kt) => {
              const firstIcon = kt.words.find((w) => isTopicIconName(w.icon_key))?.icon_key
              return (
                <div key={kt.id} className="flex items-center gap-3 rounded-2xl border border-[var(--base-border)] bg-[var(--base-page)] p-3">
                  {isTopicIconName(firstIcon) && <TopicBlockSvg name={firstIcon} size={44} label={kt.title_vi} />}
                  <div className="min-w-0">
                    <p className="font-display font-bold text-[var(--base-text)]">{kt.title_vi}</p>
                    <p className="truncate text-xs text-[var(--base-muted)]">{kt.words.slice(0, 3).map((w) => w.word).join(', ')}</p>
                  </div>
                </div>
              )
            })}
          </div>
        </BrickCard>
      )}
    </div>
  )
}
