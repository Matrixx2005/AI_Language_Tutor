/**
 * Khám phá (Tuần 14 – C): mọi chỗ học thêm gom một nơi.
 * Ô: Chủ điểm, Từ vựng, Chép chính tả, Gói bài, Luyện đề (luôn hiện; tài khoản trẻ em bấm vào thì trang Luyện đề tự giải thích), Giáo viên ảo (chỉ khi máy chủ bật), Lỗi của tôi, Tiến bộ.
 * Ô nào không có nội dung cho người này (ví dụ nhóm bé khi nội dung chưa duyệt) thì ghi "Đang chuẩn bị", không dẫn vào trang trống.
 * V2 mục 9: lưới 2/3 cột, bộ chọn A1/A2/B1 với chủ điểm thật, thẻ gợi ý kèm lý do; Chủ đề cho bé chỉ hiện cho tài khoản trẻ em
 * (API trả danh sách cho mọi tài khoản nên chặn ở đây).
 */
import { useEffect, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { Check } from 'lucide-react'
import { api } from '../api/client'
import { useQuickCard } from '../components/QuickCardArea'
import { isTopicIconName, TopicBlockSvg } from '../components/buddy/TopicBlockSvg'
import { IconTile, type IconName, type IconTone } from '../components/Icon'
import { MascotSlot } from '../components/MascotSlot'
import { Sparkles } from '../components/Sparkles'
import { BrickCard } from '../components/ui'
import { COPY } from '../copy/vi'
import { useTeacherFeature } from '../hooks/useFeatures'
import { useLanguageInfo } from '../hooks/useLanguageInfo'
import { buildLearnPath, PATH_STATUS_TEXT } from '../lib/learnPath'
import { lessonPathForTopic } from '../lib/lessonSession'
import { directMascot } from '../lib/mascot'
import type { Dashboard, KidsTopicItem, LessonRecommendationsResponse } from '../types'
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
  icon: IconName
  tone: IconTone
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
  const [recs, setRecs] = useState<LessonRecommendationsResponse | null>(null)
  const [mastery, setMastery] = useState<Dashboard['mastery']>([])
  const [isChild, setIsChild] = useState(false)
  const [kidsTopics, setKidsTopics] = useState<KidsTopicItem[] | null>(null)
  const startTopic = (lessonId: string) => navigate(lessonPathForTopic(lessonId))
  const { openQuickCard, area } = useQuickCard(startTopic)

  useEffect(() => {
    let active = true
    Promise.resolve(api.learnRecommendations?.()).then((res) => {
      if (active && Array.isArray(res?.recommendations)) setRecs(res)
    }).catch(() => { /* gợi ý bài học là bổ sung */ })
    Promise.resolve(api.listKidsTopics?.()).then((res) => {
      if (active && Array.isArray(res?.items)) setKidsTopics(res.items)
    }).catch(() => { /* chủ đề trẻ em tự rút gọn khi ẩn */ })
    Promise.resolve(api.getMyProfile?.()).then((p) => { if (active) setIsChild(p?.age_group === 'child') }).catch(() => { /* không rõ nhóm tuổi → coi như không phải bé, ẩn mục cho bé */ })
    Promise.resolve().then(() => api.dashboard()).then((d) => { if (active && Array.isArray(d?.mastery)) setMastery(d.mastery) }).catch(() => { /* chỉ mất dấu "Đã xong" */ })
    return () => { active = false }
  }, [])

  const tiles: Tile[] = [
    { id: 'topics', to: '/learn?section=path', title: tr('Chủ điểm'), desc: tr('Đường học A1, A2, B1 — chọn bất kỳ chủ điểm.'), icon: 'book', tone: 'green', available: true },
    { id: 'vocab', to: '/vocab', title: tr('Từ vựng'), desc: tr('Bộ từ theo chủ đề, ôn đúng lúc sắp quên.'), icon: 'cards', tone: 'orange', available: vocab },
    { id: 'dictation', to: '/learn?tab=dictation', title: tr('Chép chính tả'), desc: tr('Nghe câu tiếng Anh và chép lại.'), icon: 'headphones', tone: 'yellow', available: dictation },
    { id: 'packs', to: '/packs', title: tr('Gói bài'), desc: tr('Truyện và hội thoại ngắn kèm câu đố.'), icon: 'box', tone: 'blue', available: packs },
    { id: 'exams', to: '/exams', title: tr('Luyện đề'), desc: tr('Đề A1, A2, B1 — tự chọn trình độ.'), icon: 'pen', tone: 'purple', available: exams },
    ...(teacher ? [{ id: 'teacher', to: '/teacher', title: tr('Giáo viên ảo'), desc: tr('Nói chuyện theo tình huống.'), icon: 'mic' as const, tone: 'purple' as const, available: true as Availability }] : []),
    { id: 'errors', to: '/errors', title: tr('Lỗi của tôi'), desc: tr('Lỗi hay gặp và cách luyện lại.'), icon: 'target', tone: 'red', available: true },
    { id: 'progress', to: '/dashboard', title: tr('Tiến bộ'), desc: tr('Biểu đồ, chuỗi ngày, mục tiêu.'), icon: 'trophy', tone: 'yellow', available: true },
  ]

  const suggestion = recs?.recommendations[0]
  return (
    <div data-feature="explore" className="mx-auto max-w-5xl space-y-6">
      <header className="flex items-center gap-4">
        <div className="min-w-0 flex-1">
          <h1 className="font-display text-2xl font-extrabold strong-text sm:text-3xl">{tr('Khám phá')}</h1>
          <p className="text-sm muted-text">{tr('Mọi cách học thêm ở một chỗ.')}</p>
        </div>
        <MascotSlot feature="learn" character still state={directMascot('idle')} />
      </header>

      <div className={suggestion ? 'learn-layout' : ''}>
        <div className="flex min-w-0 flex-col gap-6">
          <ul className="explore-grid" aria-label={tr('Cách học thêm')}>
            {tiles.map(({ id, to, title, desc, icon, tone, available }) => (
              <li key={id} data-testid={`explore-tile-${id}`}>
                {available === false ? (
                  <div className="explore-tile is-empty" aria-label={`${title}: ${PREPARING}`}>
                    <IconTile name={icon} tone={tone} />
                    <p className="font-display font-extrabold leading-tight">{title}</p>
                    <p className="text-sm font-bold">{PREPARING}</p>
                  </div>
                ) : (
                  <Link to={to} className="explore-tile">
                    <IconTile name={icon} tone={tone} />
                    <p className="font-display font-extrabold leading-tight">{title}</p>
                    <p className="text-sm muted-text">{desc}</p>
                  </Link>
                )}
              </li>
            ))}
          </ul>
          {area}
          <LevelTopics recs={recs} mastery={mastery} />
          {isChild && kidsTopics && <KidsTopics topics={kidsTopics} />}
        </div>

        {suggestion && (
          <aside className="learn-aside" aria-label={COPY.EXPLORE_ASIDE}>
            <section className="suggest-card" aria-label={COPY.RECOMMENDED_HEADING}>
              <span className="continue-card__blob continue-card__blob--a" aria-hidden="true" />
              <Sparkles />
              <div className="relative z-[1]">
                <span className="continue-card__eyebrow"><span aria-hidden="true">★ </span>{COPY.EXPLORE_SUGGEST_TAG}</span>
                <h2 className="mt-2 font-display text-xl font-extrabold leading-tight">{safeLessonTitle(suggestion.title)}</h2>
                <p className="mt-1 text-sm font-semibold">{humanizeLessonCodes(suggestion.reason_vi, {})}</p>
                <div className="mt-4 flex flex-wrap items-center gap-x-4 gap-y-2">
                  <button type="button" className="suggest-card__cta" onClick={() => startTopic(suggestion.lesson_id)}>{COPY.QUICK_CARD_START_PRACTICE}</button>
                  <button type="button" className="min-h-11 font-bold underline" onClick={() => openQuickCard(suggestion.lesson_id)}>{COPY.QUICK_CARD_OPEN}</button>
                </div>
              </div>
            </section>
          </aside>
        )}
      </div>
    </div>
  )
}

/** Chủ điểm theo cấp: tên bài thật từ API ngôn ngữ; thiếu danh mục bài thì ẩn cả mục. */
function LevelTopics({ recs, mastery }: { recs: LessonRecommendationsResponse | null; mastery: Dashboard['mastery'] }) {
  const { lessons, language } = useLanguageInfo()
  const [picked, setPicked] = useState<string | null>(null)
  if (lessons.length === 0) return null
  const path = buildLearnPath(lessons, mastery, recs?.recommendations ?? [], recs?.lesson_statuses ?? {}, (language?.levels ?? []).map((l) => l.code))
  const current = path.find((p) => p.level === picked) ?? path.find((p) => p.level === recs?.level) ?? path[0]
  return (
    <section aria-labelledby="explore-levels-title" className="space-y-3">
      <h2 id="explore-levels-title" className="font-display text-lg font-extrabold">{COPY.EXPLORE_LEVELS}</h2>
      <div className="flex flex-wrap gap-2" role="group" aria-label={COPY.EXPLORE_LEVELS_PICK}>
        {path.map((p) => (
          <button key={p.level} type="button" className="level-pill" aria-pressed={p.level === current.level} onClick={() => setPicked(p.level)}>
            {p.level}<span className="level-pill__count">{p.items.length}</span>
          </button>
        ))}
      </div>
      <ul className="flex flex-wrap gap-2" aria-label={COPY.EXPLORE_LEVELS_OF(current.level)}>
        {current.items.map((it) => (
          <li key={it.id}>
            <Link to={lessonPathForTopic(it.id)} className="topic-chip">
              {it.status === 'done' && <><Check size={16} aria-hidden="true" /><span className="sr-only">{PATH_STATUS_TEXT.done}: </span></>}
              {safeLessonTitle(it.title)}
            </Link>
          </li>
        ))}
      </ul>
    </section>
  )
}

function KidsTopics({ topics }: { topics: KidsTopicItem[] }) {
  if (topics.length === 0) {
    return (
      <div className="explore-tile is-empty" data-testid="kids-empty">
        <IconTile name="medal" tone="yellow" />
        <p className="font-display font-extrabold">{COPY.KIDS_TOPICS_HEADING}</p>
        <p className="text-sm font-bold">{PREPARING}</p>
      </div>
    )
  }
  return (
    <BrickCard as="section" aria-label={COPY.KIDS_TOPICS_HEADING} className="space-y-3 p-5">
      <h2 className="font-display text-lg font-extrabold text-[var(--base-text)]">{COPY.KIDS_TOPICS_HEADING}</h2>
      <div className="grid gap-3 sm:grid-cols-2">
        {topics.slice(0, 4).map((kt) => {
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
  )
}
