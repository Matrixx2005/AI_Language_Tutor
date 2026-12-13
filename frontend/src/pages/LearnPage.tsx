/** "Học hôm nay" (Tuần 7A): bài tiếp theo + lý do đề xuất, làm bài 5 dạng, kết quả sau khi chấm, hỏi gia sư về bài này. */
import { useCallback, useEffect, useRef, useState } from 'react'
import { Link, useLocation, useNavigate, useSearchParams } from 'react-router-dom'
import { Check, Lightbulb, Lock, Sparkles, X } from 'lucide-react'
import { api } from '../api/client'
import { DictationPanel } from '../components/DictationPanel'
import { ExerciseRunner } from '../components/ExerciseRunner'
import { MascotSlot } from '../components/MascotSlot'
import { QuickLessonCard } from '../components/QuickLessonCard'
import { ResultPanel } from '../components/ResultPanel'
import { EmptyState, ErrorState, LoadingState, toUiError, type UiError } from '../components/States'
import { TodayCard } from '../components/TodayCard'
import { WeeklyLetterCard } from '../components/WeeklyLetterCard'
import { isTopicIconName, TopicBlockSvg } from '../components/buddy/TopicBlockSvg'
import { BrickBadge, BrickButton, BrickCard } from '../components/ui'
import { COPY } from '../copy/vi'
import { useAttemptFlow } from '../hooks/useAttemptFlow'
import { useLanguageInfo } from '../hooks/useLanguageInfo'
import { useBuddy } from '../lib/buddy'
import { isTypingTarget, mayNeedAi, reasonText } from '../lib/exercises'
import { directMascot, IDLE_LONG_MS } from '../lib/mascot'
import { useIdle } from '../hooks/useIdle'
import { lessonTitle } from '../lib/progress'
import { scrollAndFocus } from '../lib/scroll'
import type { DailyPlanStep, Dashboard, Exercise, KidsTopicItem, LessonRecommendationItem, QuickLessonCard as QuickLessonCardData, WeeklyLetterResponse } from '../types'

export function LearnPage() {
  const [params, setParams] = useSearchParams()
  const topic = params.get('topic')
  const exerciseParam = params.get('exercise')  // mở đúng bài từ bước "Bài hôm nay"
  const activeTab = params.get('tab') === 'dictation' ? 'dictation' : 'exercise'
  const navigate = useNavigate()
  const { errorNames, lessons } = useLanguageInfo()
  const [exercise, setExercise] = useState<Exercise | null>(null)
  const [masteryList, setMasteryList] = useState<Dashboard['mastery']>([])
  const [recommendations, setRecommendations] = useState<LessonRecommendationItem[]>([])
  const [kidsTopics, setKidsTopics] = useState<KidsTopicItem[]>([])
  const [weeklyLetter, setWeeklyLetter] = useState<WeeklyLetterResponse | null>(null)
  const [lessonCard, setLessonCard] = useState<QuickLessonCardData | null>(null)
  const [cardStatus, setCardStatus] = useState<'idle' | 'loading' | 'error'>('idle')
  const [cardLessonId, setCardLessonId] = useState<string | null>(null)
  const [cardFocusTick, setCardFocusTick] = useState(0)
  const cardSeq = useRef(0)
  const cardAreaRef = useRef<HTMLDivElement>(null)
  const cardHeadingRef = useRef<HTMLHeadingElement>(null)
  const exerciseAreaRef = useRef<HTMLDivElement>(null)
  // Mỗi lần bấm "Mở"/"Học tiếp"/"Bắt đầu làm bài" tăng tick -> cuộn tới vùng bài tập, kể cả khi URL không đổi.
  const [scrollTick, setScrollTick] = useState(() => (params.get('exercise') ? 1 : 0))
  const handledScroll = useRef(0)
  const loadSeq = useRef(0)
  const [state, setState] = useState<'loading' | 'ready' | 'empty' | 'error'>('loading')
  const [loadError, setLoadError] = useState<UiError | null>(null)
  const buddy = useBuddy()
  const flow = useAttemptFlow()
  const { reset } = flow

  useEffect(() => {
    let active = true
    Promise.resolve(api.dashboard?.()).then((d) => {
      if (active && Array.isArray(d?.mastery)) setMasteryList(d.mastery)
    }).catch(() => { /* bỏ qua nếu chưa tải được đường xếp khối */ })
    Promise.resolve(api.learnRecommendations?.()).then((res) => {
      if (active && Array.isArray(res?.recommendations)) setRecommendations(res.recommendations)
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
  // Cuộn cả thẻ (thấy cấp độ, nút Đóng), focus vào tiêu đề.
  useEffect(() => { if (cardFocusTick > 0) scrollAndFocus(cardAreaRef.current, cardHeadingRef.current) }, [cardFocusTick])

  const requestExerciseScroll = useCallback(() => setScrollTick((t) => t + 1), [])

  const load = useCallback(async () => {
    const seq = ++loadSeq.current
    reset()
    setState('loading')
    try {
      const next = exerciseParam ? await api.getExercise(exerciseParam) : await api.nextExercise({ topic })
      if (seq !== loadSeq.current) return
      setExercise(next)
      setState('ready')
    } catch (caught) {
      if (seq !== loadSeq.current) return
      const ui = toUiError(caught)
      if (ui.code === 'exercise_not_available' || ui.code === 'exercise_not_found') setState('empty')
      else { setLoadError(ui); setState('error') }
    }
  }, [topic, exerciseParam, reset])

  useEffect(() => { load() }, [load])

  // "Bài tiếp theo": bỏ tham số exercise (nếu có) để hệ thống chọn bài kế tiếp.
  const goNext = useCallback(() => {
    if (!exerciseParam) { load(); return }
    const next = new URLSearchParams(params)
    next.delete('exercise')
    setParams(next)
  }, [exerciseParam, params, setParams, load])

  // Cuộn khi bài cần mở đã tải xong (bỏ qua khung hình còn bài cũ).
  useEffect(() => {
    if (scrollTick === handledScroll.current) return
    if (activeTab === 'exercise') {
      if (state === 'loading') return
      if (exerciseParam && state === 'ready' && exercise?.exercise_id !== exerciseParam) return
    }
    handledScroll.current = scrollTick
    scrollAndFocus(exerciseAreaRef.current)
  }, [scrollTick, state, exercise, exerciseParam, activeTab])

  // Link từ nơi khác (ví dụ cột phải "Bài nên làm tiếp") gửi state.scrollToExercise: mỗi lần bấm là một location.key mới.
  const location = useLocation()
  const scrollFromLink = Boolean((location.state as { scrollToExercise?: boolean } | null)?.scrollToExercise)
  useEffect(() => { if (scrollFromLink) requestExerciseScroll() }, [location.key, scrollFromLink, requestExerciseScroll])

  function openStep(step: DailyPlanStep) {
    const target = new URL(step.target_path, window.location.origin).searchParams
    setParams(target, { replace: target.toString() === params.toString() })
    requestExerciseScroll()
  }

  function startTopic(lessonId: string) {
    setParams({ topic: lessonId })
    requestExerciseScroll()
  }

  // Phím N: bài tiếp theo (khi đã có kết quả và không đang gõ).
  useEffect(() => {
    if (!flow.result) return
    function onKey(event: KeyboardEvent) {
      if ((event.key === 'n' || event.key === 'N') && !event.ctrlKey && !event.metaKey && !event.altKey && !isTypingTarget(event.target)) {
        event.preventDefault()
        goNext()
      }
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [flow.result, goNext])

  const reason = reasonText(exercise?.reason)
  const idle = useIdle(IDLE_LONG_MS)
  const headerMascot = flow.submitting ? directMascot('thinking') : idle ? directMascot('idle_long')
    : { expression: 'idle' as const, reaction: null, bubble: exercise ? reason.title + '! Mình cùng làm nhé.' : `Chào bạn! Mình là ${buddy.name}.` }

  // Tìm chủ điểm đang học (chủ điểm đầu tiên chưa đạt >= 0.75) cho Đường xếp khối
  const activeStepIdx = masteryList.findIndex((m) => m.mastery < 0.75)

  return (
    <div data-feature="learn" className="mx-auto max-w-3xl space-y-6">
      <header className="flex flex-wrap items-center gap-4">
        <MascotSlot feature="learn" character={!flow.result} state={headerMascot} reactKey={flow.submitting ? 1 : 0} showBubble />
        <div className="min-w-0 flex-1 basis-56">
          <h1 className="text-2xl font-semibold tracking-tight strong-text">Bài tập hôm nay</h1>
          <p className="text-sm muted-text">Mỗi bài một chút, hệ thống chọn bài phù hợp với bạn.</p>
        </div>
      </header>

      {weeklyLetter && <WeeklyLetterCard letter={weeklyLetter} />}

      <TodayCard
        onSelectTab={(tab) => {
          const next = new URLSearchParams(params)
          if (tab === 'dictation') next.set('tab', 'dictation')
          else next.delete('tab')
          setParams(next)
        }}
        onOpenStep={openStep}
        refreshKey={flow.result?.attempt_id ?? null}
      />

      {recommendations.length > 0 && (
        <BrickCard as="section" aria-label={COPY.RECOMMENDED_HEADING} className="space-y-3 p-5">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h2 className="font-display text-lg font-extrabold text-[var(--base-text)]">{COPY.RECOMMENDED_HEADING}</h2>
            <BrickBadge variant="blue">{recommendations[0].level}</BrickBadge>
          </div>
          <p className="text-sm font-semibold text-[var(--base-text)]">{recommendations[0].title}</p>
          <p className="text-sm text-[var(--base-muted)]">{recommendations[0].reason_vi}</p>
          <div className="flex flex-wrap gap-2">
            <BrickButton variant="blue" onClick={() => openQuickCard(recommendations[0].lesson_id)}>
              {COPY.QUICK_CARD_OPEN}
            </BrickButton>
            <BrickButton variant="green" onClick={() => startTopic(recommendations[0].lesson_id)}>
              {COPY.QUICK_CARD_START_PRACTICE}
            </BrickButton>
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
              onStartPractice={() => {
                startTopic(lessonCard.lesson_id)
                closeQuickCard()
              }}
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
                    <p className="truncate text-xs text-[var(--base-muted)]">
                      {kt.words.slice(0, 3).map((w) => w.word).join(', ')}
                    </p>
                  </div>
                </div>
              )
            })}
          </div>
        </BrickCard>
      )}

      {masteryList.length > 0 && (
        <BrickCard studs as="section" aria-label="Đường xếp khối của mình" className="p-5">
          <div className="flex flex-wrap items-center justify-between gap-2 mb-4">
            <h2 className="text-xl font-extrabold text-[var(--base-text)]">Đường xếp khối của mình</h2>
            <span className="text-sm font-bold text-[var(--base-muted)]">
              Đã xong {masteryList.filter((m) => m.mastery >= 0.75).length}/{masteryList.length} chủ điểm
            </span>
          </div>
          <ol className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            {masteryList.slice(0, 8).map((item, idx) => {
              const done = item.mastery >= 0.75
              const isCurrent = !done && idx === (activeStepIdx === -1 ? 0 : activeStepIdx)
              const locked = !done && !isCurrent && item.mastery === 0
              return (
                <li key={item.document_id}>
                  <button
                    type="button"
                    disabled={locked}
                    onClick={() => startTopic(item.document_id)}
                    className={`flex w-full min-h-16 items-center justify-between gap-3 rounded-2xl border-2 px-4 py-3 text-left font-display font-extrabold ${
                      done
                        ? 'border-[var(--brick-green-shadow)] bg-[var(--brick-green)] text-white shadow-[0_5px_0_var(--brick-green-shadow)]'
                        : isCurrent
                          ? 'border-[var(--brick-orange-shadow)] bg-[var(--brick-orange)] text-[var(--base-text)] shadow-[0_5px_0_var(--brick-orange-shadow)]'
                          : 'border-[var(--brick-locked-shadow)] bg-[var(--brick-locked)] text-[var(--base-muted)] shadow-[0_4px_0_var(--brick-locked-shadow)]'
                    }`}
                  >
                    <span className="min-w-0">
                      <span className="block truncate text-base">{item.title}</span>
                      <span className={`block text-xs font-bold ${done ? 'text-white/90' : 'text-current opacity-85'}`}>
                        Trình độ {item.level} · {Math.round(item.mastery * 100)}%
                      </span>
                    </span>
                    <span className="shrink-0 inline-flex items-center gap-1 rounded-full bg-white/90 px-2.5 py-1 text-xs font-extrabold text-[var(--base-text)]">
                      {done ? (
                        <><Check size={14} aria-hidden="true" className="text-[var(--brick-green)]" /> Đã xong</>
                      ) : isCurrent ? (
                        <><Sparkles size={14} aria-hidden="true" className="text-[var(--brick-orange-shadow)]" /> Bắt đầu!</>
                      ) : (
                        <><Lock size={14} aria-hidden="true" /> Chưa mở</>
                      )}
                    </span>
                  </button>
                </li>
              )
            })}
          </ol>
        </BrickCard>
      )}

      <div ref={exerciseAreaRef} tabIndex={-1} aria-label="Vùng bài tập" className="scroll-mt-4 space-y-6 outline-none">
      <div className="flex flex-wrap items-center gap-2 border-b border-[var(--border)] pb-2" role="tablist" aria-label="Chế độ học">
        <button
          type="button"
          role="tab"
          aria-selected={activeTab === 'exercise'}
          className={`min-h-11 rounded-xl px-4 py-2 text-sm font-semibold ${activeTab === 'exercise' ? 'feature-button' : 'ghost-button'}`}
          onClick={() => {
            const next = new URLSearchParams(params)
            next.delete('tab')
            setParams(next)
          }}
        >
          Bài tập
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={activeTab === 'dictation'}
          className={`min-h-11 rounded-xl px-4 py-2 text-sm font-semibold ${activeTab === 'dictation' ? 'feature-button' : 'ghost-button'}`}
          onClick={() => {
            const next = new URLSearchParams(params)
            next.set('tab', 'dictation')
            setParams(next)
          }}
        >
          Chép chính tả
        </button>
        <Link to="/packs" className="ghost-button ml-auto min-h-11 text-sm font-semibold">
          Gói bài ngắn
        </Link>
      </div>

      {activeTab === 'dictation' ? (
        <DictationPanel />
      ) : (
        <>
          {topic && (
            <p className="flex flex-wrap items-center gap-2 text-sm">
              <span className="chip status-info">Đang luyện: {lessonTitle(lessons, topic)}</span>
              <button type="button" className="ghost-button" onClick={() => setParams({})}><X size={14} aria-hidden="true" />Bỏ lọc chủ đề</button>
            </p>
          )}

          {state === 'loading' && <LoadingState label="Đang chọn bài cho bạn…" />}
          {state === 'error' && loadError && <ErrorState error={loadError} onRetry={load} />}
          {state === 'empty' && (
            <EmptyState title="Chưa có bài phù hợp lúc này" action={exerciseParam ? <button type="button" className="feature-button" onClick={goNext}>Bài tiếp theo</button> : topic ? <button type="button" className="feature-button" onClick={() => setParams({})}>Học chủ đề khác</button> : undefined}>
              Ngân hàng bài tập chưa có bài cho lựa chọn này. Hãy thử lại sau hoặc trò chuyện với gia sư AI.
            </EmptyState>
          )}

          {state === 'ready' && exercise && (
            <>
              <div className="feature-card flex items-start gap-3 px-5 py-4" role="note" aria-label="Vì sao có bài này">
                <Lightbulb size={20} aria-hidden="true" className="mt-0.5 shrink-0 accent-text" />
                <div className="text-sm">
                  <p className="font-semibold strong-text">{reason.title}</p>
                  <p className="mt-0.5">{reason.detail}</p>
                  <p className="mt-1 muted-text">Chủ đề: {lessonTitle(lessons, exercise.document_id) || exercise.topic} · Trình độ {exercise.level_code}</p>
                </div>
              </div>

              <section className="card px-5 py-6 sm:px-7" aria-label="Bài tập">
                {flow.result ? (
                  <ResultPanel attempt={flow.result} errorNames={errorNames} pending={flow.pending} withMascot
                    onNext={goNext} onRegrade={flow.regradeNow}
                    onOpenLessonCard={() => openQuickCard(exercise.document_id)}
                    onAskTutor={() => navigate(`/chat?attempt=${encodeURIComponent(flow.result!.attempt_id)}`)} />
                ) : (
                  <ExerciseRunner
                    key={exercise.exercise_id}
                    exercise={exercise}
                    submitting={flow.submitting}
                    retryHint={flow.retryHint}
                    focusSignal={flow.focusTick}
                    onRetryClick={flow.triggerRetryFocus}
                    onSubmit={(answer) => flow.submit(exercise.exercise_id, answer)}
                    onSubmitPayload={
                      !mayNeedAi(exercise.exercise_type) && typeof api.submitRetryAttempt === 'function'
                        ? (payload, label) => flow.submitRetry(exercise.exercise_id, payload, label)
                        : undefined
                    }
                  />
                )}
                {flow.error && <div className="mt-4"><ErrorState error={flow.error} compact /></div>}
              </section>

              <p className="text-center text-sm muted-text">
                Muốn xem lại lỗi hay gặp?{' '}
                <Link to="/errors" className="inline-touch-link font-semibold accent-text underline-offset-2 hover:underline">
                  Lỗi của tôi
                </Link>
              </p>
            </>
          )}
        </>
      )}
      </div>
    </div>
  )
}
