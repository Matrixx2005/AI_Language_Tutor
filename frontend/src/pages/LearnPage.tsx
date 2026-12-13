/**
 * Trang Học (Tuần 14 – B): một lối học rõ ràng.
 * Dải 7 ngày + chuỗi ngày, thư tuần, Bài hôm nay (đủ mọi bước, một nút "Học tiếp"), nút vào lượt 5 bài (/lesson),
 * tab chép chính tả, gợi ý bài, thẻ học nhanh, chủ đề trẻ em và đường học theo trình độ (không khóa cứng).
 * Làm bài diễn ra ở màn /lesson (dùng lại ExerciseRunner/ResultPanel/useAttemptFlow).
 */
import { useCallback, useEffect, useRef, useState } from 'react'
import { Link, useNavigate, useSearchParams } from 'react-router-dom'
import { BookOpen, Check, Flame, Play, Sparkles } from 'lucide-react'
import { api } from '../api/client'
import { DictationPanel } from '../components/DictationPanel'
import { MascotSlot } from '../components/MascotSlot'
import { QuickLessonCard } from '../components/QuickLessonCard'
import { ErrorState, LoadingState, toUiError } from '../components/States'
import { TodayCard } from '../components/TodayCard'
import { WeeklyLetterCard } from '../components/WeeklyLetterCard'
import { isTopicIconName, TopicBlockSvg } from '../components/buddy/TopicBlockSvg'
import { BrickBadge, BrickButton, BrickCard } from '../components/ui'
import { COPY } from '../copy/vi'
import { useIdle } from '../hooks/useIdle'
import { useLanguageInfo } from '../hooks/useLanguageInfo'
import { useBuddy } from '../lib/buddy'
import { buildLearnPath, PATH_STATUS_TEXT, weekStrip, type PathStatus } from '../lib/learnPath'
import { lessonPathForExercise, lessonPathForTopic } from '../lib/lessonSession'
import { directMascot, IDLE_LONG_MS } from '../lib/mascot'
import { scrollAndFocus } from '../lib/scroll'
import type {
  DailyPlanStep, Dashboard, KidsTopicItem, LessonRecommendationsResponse, QuickLessonCard as QuickLessonCardData, WeeklyLetterResponse,
} from '../types'

const STATUS_CLASS: Record<PathStatus, string> = {
  done: 'bg-[var(--brick-green)] text-white',
  suggested: 'bg-[var(--brick-orange)] text-[var(--base-text)]',
  learning: 'bg-[var(--brick-yellow)] text-[var(--base-text)]',
  later: 'bg-[var(--brick-locked)] text-[var(--base-text)]',
  todo: 'bg-[var(--base-page)] text-[var(--base-text)]',
}

export function LearnPage() {
  const [params, setParams] = useSearchParams()
  const activeTab = params.get('tab') === 'dictation' ? 'dictation' : 'exercise'
  const navigate = useNavigate()
  const { language, lessons } = useLanguageInfo()
  const [dashboard, setDashboard] = useState<Dashboard | null>(null)
  const [recs, setRecs] = useState<LessonRecommendationsResponse | null>(null)
  const [kidsTopics, setKidsTopics] = useState<KidsTopicItem[]>([])
  const [weeklyLetter, setWeeklyLetter] = useState<WeeklyLetterResponse | null>(null)
  const [lessonCard, setLessonCard] = useState<QuickLessonCardData | null>(null)
  const [cardStatus, setCardStatus] = useState<'idle' | 'loading' | 'error'>('idle')
  const [cardLessonId, setCardLessonId] = useState<string | null>(null)
  const [cardFocusTick, setCardFocusTick] = useState(0)
  const cardSeq = useRef(0)
  const cardAreaRef = useRef<HTMLDivElement>(null)
  const cardHeadingRef = useRef<HTMLHeadingElement>(null)
  const tabsAreaRef = useRef<HTMLDivElement>(null)
  const [scrollTick, setScrollTick] = useState(0)
  const buddy = useBuddy()

  useEffect(() => {
    let active = true
    Promise.resolve(api.dashboard?.()).then((d) => {
      if (active && d && Array.isArray(d.mastery)) setDashboard(d)
    }).catch(() => { /* lỗi thì ẩn dải 7 ngày, trang vẫn chạy */ })
    Promise.resolve(api.learnRecommendations?.()).then((res) => {
      if (active && res && Array.isArray(res.recommendations)) setRecs(res)
    }).catch(() => { /* gợi ý bài học là bổ sung */ })
    Promise.resolve(api.listKidsTopics?.()).then((res) => {
      if (active && Array.isArray(res?.items)) setKidsTopics(res.items)
    }).catch(() => { /* chủ đề trẻ em tự rút gọn khi ẩn */ })
    Promise.resolve(api.weeklyLetter?.()).then((letter) => {
      if (active && letter) setWeeklyLetter(letter)
    }).catch(() => { /* cờ tắt -> không hiện, không lỗi */ })
    return () => { active = false }
  }, [])

  async function openQuickCard(lessonId: string) {
    const seq = ++cardSeq.current
    setCardLessonId(lessonId)
    setLessonCard(null)
    setCardStatus('loading')
    try {
      const card = await api.getLessonCard(lessonId)
      if (seq !== cardSeq.current) return
      setLessonCard(card)
      setCardStatus('idle')
      setCardFocusTick((t) => t + 1)
    } catch (caught) {
      if (seq !== cardSeq.current) return
      const ui = toUiError(caught)
      console.error('[thẻ học nhanh] chưa mở được', { lesson_id: lessonId, code: ui.code, status: ui.status })
      setCardStatus('error')
    }
  }

  function closeQuickCard() {
    cardSeq.current += 1
    setLessonCard(null)
    setCardStatus('idle')
    setCardLessonId(null)
  }

  useEffect(() => { if (cardStatus === 'loading') scrollAndFocus(cardAreaRef.current) }, [cardStatus])
  useEffect(() => { if (cardFocusTick > 0) scrollAndFocus(cardAreaRef.current, cardHeadingRef.current) }, [cardFocusTick])
  useEffect(() => { if (scrollTick > 0) scrollAndFocus(tabsAreaRef.current) }, [scrollTick])

  const startTopic = useCallback((lessonId: string) => navigate(lessonPathForTopic(lessonId)), [navigate])

  function selectTab(tab: 'exercise' | 'dictation') {
    const next = new URLSearchParams(params)
    if (tab === 'dictation') next.set('tab', 'dictation')
    else next.delete('tab')
    setParams(next)
  }

  function openStep(step: DailyPlanStep) {
    const target = new URL(step.target_path, window.location.origin).searchParams
    // Bước bài tập mở màn làm bài /lesson (làm xong, bước được tích ở máy chủ).
    const exerciseId = target.get('exercise')
    if (exerciseId) { navigate(lessonPathForExercise(exerciseId)); return }
    setParams(target, { replace: target.toString() === params.toString() })
    setScrollTick((t) => t + 1)
  }

  const idle = useIdle(IDLE_LONG_MS)
  const headerMascot = idle ? directMascot('idle_long')
    : { expression: 'idle' as const, reaction: null, bubble: `Chào bạn! Mình là ${buddy.name}. Học tiếp nhé!` }

  const strip = weekStrip(dashboard?.activity_14d)
  const recommendations = recs?.recommendations ?? []
  const path = buildLearnPath(
    lessons, dashboard?.mastery ?? [], recommendations, recs?.lesson_statuses ?? {},
    (language?.levels ?? []).map((l) => l.code),
  )
  const myLevel = recs?.level ?? null

  return (
    <div data-feature="learn" className="mx-auto max-w-3xl space-y-6">
      <header className="flex flex-wrap items-center gap-4">
        <MascotSlot feature="learn" character state={headerMascot} reactKey={0} showBubble />
        <div className="min-w-0 flex-1 basis-56">
          <h1 className="text-2xl font-semibold tracking-tight strong-text">Học hôm nay</h1>
          <p className="text-sm muted-text">Mỗi ngày một chút: làm Bài hôm nay, rồi học tiếp theo đường học của bạn.</p>
        </div>
      </header>

      {dashboard && strip.length > 0 && (
        <section aria-label="Bảy ngày gần đây" className="feature-card flex flex-wrap items-center justify-between gap-3 px-4 py-3">
          <p className="inline-flex items-center gap-2 font-display text-base font-extrabold text-[var(--base-text)]">
            <Flame size={20} aria-hidden="true" className="text-[var(--learn-accent)]" />
            Chuỗi {dashboard.streak_days} ngày
          </p>
          <ol className="flex gap-1.5" aria-label="Học trong 7 ngày gần đây">
            {strip.map((d) => (
              <li key={d.date} className="flex flex-col items-center gap-1 text-xs font-bold text-[var(--base-muted)]">
                <span
                  className={`flex h-8 w-8 items-center justify-center rounded-full border-2 ${d.active
                    ? 'border-[var(--brick-green-shadow)] bg-[var(--brick-green)] text-white'
                    : 'border-[var(--base-border)] bg-[var(--base-surface)]'}`}
                >
                  {d.active ? <Check size={16} aria-hidden="true" /> : null}
                </span>
                <span aria-hidden="true">{d.label}</span>
                <span className="sr-only">{d.date}: {d.active ? `có học (${d.attempts} bài)` : 'chưa học'}</span>
              </li>
            ))}
          </ol>
        </section>
      )}

      {weeklyLetter && <WeeklyLetterCard letter={weeklyLetter} />}

      <TodayCard onSelectTab={selectTab} onOpenStep={openStep} />

      <div ref={tabsAreaRef} tabIndex={-1} aria-label="Vùng học" className="scroll-mt-4 space-y-4 outline-none">
        <div className="flex flex-wrap items-center gap-2 border-b border-[var(--border)] pb-2" role="tablist" aria-label="Chế độ học">
          <button
            type="button" role="tab" aria-selected={activeTab === 'exercise'}
            className={`min-h-11 rounded-xl px-4 py-2 text-sm font-semibold ${activeTab === 'exercise' ? 'feature-button' : 'ghost-button'}`}
            onClick={() => selectTab('exercise')}
          >
            Bài tập
          </button>
          <button
            type="button" role="tab" aria-selected={activeTab === 'dictation'}
            className={`min-h-11 rounded-xl px-4 py-2 text-sm font-semibold ${activeTab === 'dictation' ? 'feature-button' : 'ghost-button'}`}
            onClick={() => selectTab('dictation')}
          >
            Chép chính tả
          </button>
          <Link to="/packs" className="ghost-button ml-auto min-h-11 text-sm font-semibold">Gói bài ngắn</Link>
        </div>

        {activeTab === 'dictation' ? (
          <DictationPanel />
        ) : (
          <BrickCard as="section" aria-label="Lượt 5 bài" className="space-y-3 p-5">
            <h2 className="font-display text-lg font-extrabold text-[var(--base-text)]">Lượt 5 bài</h2>
            <p className="text-sm text-[var(--base-muted)]">Hệ thống chọn 5 bài hợp với bạn, xen kẽ nhiều dạng. Làm xong có tổng kết.</p>
            <div className="flex flex-wrap items-center gap-3">
              <Link to="/lesson" className="brick-btn brick-btn--green"><Play size={18} aria-hidden="true" /> Bắt đầu lượt 5 bài</Link>
              <Link to="/errors" className="inline-touch-link font-semibold accent-text underline-offset-2 hover:underline">
                Lỗi của tôi
              </Link>
            </div>
          </BrickCard>
        )}
      </div>

      {recommendations.length > 0 && (
        <BrickCard as="section" aria-label={COPY.RECOMMENDED_HEADING} className="space-y-3 p-5">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h2 className="font-display text-lg font-extrabold text-[var(--base-text)]">{COPY.RECOMMENDED_HEADING}</h2>
            <BrickBadge variant="blue">{recommendations[0].level}</BrickBadge>
          </div>
          <p className="text-sm font-semibold text-[var(--base-text)]">{recommendations[0].title}</p>
          <p className="text-sm text-[var(--base-muted)]">{recommendations[0].reason_vi}</p>
          <div className="flex flex-wrap gap-2">
            <BrickButton variant="blue" onClick={() => openQuickCard(recommendations[0].lesson_id)}>{COPY.QUICK_CARD_OPEN}</BrickButton>
            <BrickButton variant="green" onClick={() => startTopic(recommendations[0].lesson_id)}>{COPY.QUICK_CARD_START_PRACTICE}</BrickButton>
          </div>
        </BrickCard>
      )}

      {(cardStatus !== 'idle' || lessonCard) && (
        <div ref={cardAreaRef} tabIndex={-1} aria-label="Thẻ học nhanh" className="scroll-mt-4 outline-none">
          {cardStatus === 'loading' && <LoadingState label={COPY.QUICK_CARD_LOADING} />}
          {cardStatus === 'error' && (
            <ErrorState
              compact
              error={{ status: 0, code: 'quick_card_failed', message: COPY.QUICK_CARD_ERROR, busy: false }}
              onRetry={cardLessonId ? () => openQuickCard(cardLessonId) : undefined}
            />
          )}
          {lessonCard && (
            <QuickLessonCard
              card={lessonCard}
              headingRef={cardHeadingRef}
              onStartPractice={() => startTopic(lessonCard.lesson_id)}
              onClose={closeQuickCard}
            />
          )}
        </div>
      )}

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

      {path.length > 0 && (
        <BrickCard studs as="section" aria-label="Đường học theo trình độ" className="space-y-4 p-5">
          <div>
            <h2 className="text-xl font-extrabold text-[var(--base-text)]">Đường học của mình</h2>
            <p className="text-sm text-[var(--base-muted)]">Học theo thứ tự gợi ý, hoặc chọn bất kỳ chủ điểm nào bạn muốn.</p>
          </div>
          {path.map((lv) => (
            <details key={lv.level} open={lv.level === (myLevel ?? path[0].level)} className="rounded-2xl border-2 border-[var(--base-border)] bg-[var(--base-surface)]">
              <summary className="flex min-h-12 cursor-pointer items-center justify-between gap-3 px-4 py-2 font-display text-lg font-extrabold text-[var(--base-text)]">
                <span>Trình độ {lv.level}{lv.level === myLevel ? ' · trình độ của bạn' : ''}</span>
                <span className="text-sm font-bold text-[var(--base-muted)]">Đã xong {lv.done}/{lv.items.length}</span>
              </summary>
              <div className="px-3 pb-3">
              <ol className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                {lv.items.map((item) => (
                  <li key={item.id} className="flex flex-col gap-2 rounded-2xl border-2 border-[var(--base-border)] bg-[var(--base-page)] p-3">
                    <div className="flex items-start justify-between gap-2">
                      <p className="min-w-0 font-display font-extrabold text-[var(--base-text)]">{item.title}</p>
                      <span className={`shrink-0 inline-flex items-center gap-1 rounded-full px-2.5 py-1 text-xs font-extrabold ${STATUS_CLASS[item.status]}`}>
                        {item.status === 'done' ? <Check size={13} aria-hidden="true" /> : item.status === 'suggested' ? <Sparkles size={13} aria-hidden="true" /> : null}
                        {PATH_STATUS_TEXT[item.status]}
                      </span>
                    </div>
                    {item.mastery != null && <p className="text-xs font-bold text-[var(--base-muted)]">Nắm được {Math.round(item.mastery * 100)}%</p>}
                    <div className="flex flex-wrap gap-2">
                      <button
                        type="button"
                        className="ghost-button min-h-11 text-sm"
                        aria-label={`Xem thẻ học nhanh: ${item.title}`}
                        onClick={() => openQuickCard(item.id)}
                      >
                        <BookOpen size={15} aria-hidden="true" /> Thẻ học nhanh
                      </button>
                      <Link to={lessonPathForTopic(item.id)} className="feature-button min-h-11 text-sm" aria-label={`Bắt đầu: ${item.title}`}>
                        <Play size={15} aria-hidden="true" /> Bắt đầu
                      </Link>
                    </div>
                  </li>
                ))}
              </ol>
              </div>
            </details>
          ))}
        </BrickCard>
      )}
    </div>
  )
}
