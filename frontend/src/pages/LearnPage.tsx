/**
 * Trang Học (Tuần 14 – B): một lối học rõ ràng.
 * Dải 7 ngày + chuỗi ngày, thư tuần, Bài hôm nay (đủ mọi bước, một nút "Học tiếp"), nút vào lượt 5 bài (/lesson),
 * tab chép chính tả, gợi ý bài, thẻ học nhanh, chủ đề trẻ em và đường học theo trình độ (không khóa cứng).
 * Làm bài diễn ra ở màn /lesson (dùng lại ExerciseRunner/ResultPanel/useAttemptFlow).
 */
import { useCallback, useEffect, useRef, useState } from 'react'
import { Link, useNavigate, useSearchParams } from 'react-router-dom'
import { BookOpen, Check, Compass, Play, Sparkles } from 'lucide-react'
import { api } from '../api/client'
import { DictationPanel } from '../components/DictationPanel'
import { MascotSlot } from '../components/MascotSlot'
import { PlacementReminderCard } from '../components/PlacementReminderCard'
import { useQuickCard } from '../components/QuickCardArea'
import { TodayCard } from '../components/TodayCard'
import { WeeklyLetterCard } from '../components/WeeklyLetterCard'
import { ContinueCard } from '../components/learn/ContinueCard'
import { GoalRing } from '../components/learn/GoalRing'
import { ShortcutRow } from '../components/learn/ShortcutRow'
import { TipCard } from '../components/learn/TipCard'
import { BrickCard } from '../components/ui'
import { COPY } from '../copy/vi'
import { useIdle } from '../hooks/useIdle'
import { useLanguageInfo } from '../hooks/useLanguageInfo'
import { useMediaQuery } from '../hooks/useMediaQuery'
import { NARROW_MAX_PX } from '../lib/nav'
import { useCountUp } from '../hooks/useCountUp'
import { useBuddy } from '../lib/buddy'
import { buildLearnPath, PATH_STATUS_TEXT, weekStrip, type PathStatus } from '../lib/learnPath'
import { safeLessonTitle } from '../lib/progress'
import { lessonPathForExercise, lessonPathForTopic } from '../lib/lessonSession'
import { directMascot, IDLE_LONG_MS } from '../lib/mascot'
import { scrollAndFocus } from '../lib/scroll'
import type { DailyPlanStep, Dashboard, LessonRecommendationsResponse, WeeklyLetterResponse } from '../types'
import { Icon } from '../components/Icon'
import { tr } from '../i18n.ts'

const STATUS_CLASS: Record<PathStatus, string> = {
  done: 'bg-[var(--brick-green)] text-white',
  suggested: 'bg-[var(--brick-orange)] text-[var(--ink-on-brick)]',
  learning: 'bg-[var(--brick-yellow)] text-[var(--ink-on-brick)]',
  later: 'bg-[var(--brick-locked)] text-[var(--ink-on-brick)]',
  todo: 'bg-[var(--base-page)] text-[var(--base-text)]',
}

export function LearnPage() {
  const [params, setParams] = useSearchParams()
  /** Có câu chép chính tả cho tài khoản này không (null = chưa biết / lỗi mạng → vẫn hiện tab). Nhóm bé chỉ thấy nội dung đã duyệt. */
  const [hasDictation, setHasDictation] = useState<boolean | null>(null)
  const activeTab = params.get('tab') === 'dictation' && hasDictation !== false ? 'dictation' : 'exercise'
  const navigate = useNavigate()
  const { language, lessons } = useLanguageInfo()
  const [dashboard, setDashboard] = useState<Dashboard | null>(null)
  const [recs, setRecs] = useState<LessonRecommendationsResponse | null>(null)
  const [weeklyLetter, setWeeklyLetter] = useState<WeeklyLetterResponse | null>(null)
  const tabsAreaRef = useRef<HTMLDivElement>(null)
  const [scrollTick, setScrollTick] = useState(0)
  const pathRef = useRef<HTMLDivElement>(null)
  const buddy = useBuddy()
  const [name, setName] = useState('')
  const streakShown = useCountUp(dashboard?.streak_days, 'learn-streak')

  useEffect(() => {
    let active = true
    Promise.resolve(api.dashboard?.()).then((d) => {
      if (active && d && Array.isArray(d.mastery)) setDashboard(d)
    }).catch(() => { /* lỗi thì ẩn dải 7 ngày, trang vẫn chạy */ })
    Promise.resolve(api.learnRecommendations?.()).then((res) => {
      if (active && res && Array.isArray(res.recommendations)) setRecs(res)
    }).catch(() => { /* gợi ý bài học là bổ sung */ })
    Promise.resolve(api.dictationNext?.()).then(() => {
      if (active) setHasDictation(true)
    }).catch((e: { status?: number }) => { if (active) setHasDictation(e?.status === 404 ? false : null) })
    Promise.resolve(api.weeklyLetter?.()).then((letter) => {
      if (active && letter) setWeeklyLetter(letter)
    }).catch(() => { /* cờ tắt -> không hiện, không lỗi */ })
    return () => { active = false }
  }, [])

  useEffect(() => {
    let active = true
    Promise.resolve(api.getMyProfile?.()).then((p) => { if (active) setName(p?.display_name?.trim() ?? '') }).catch(() => { /* không có tên thì chào chung */ })
    return () => { active = false }
  }, [])

  useEffect(() => { if (scrollTick > 0) scrollAndFocus(tabsAreaRef.current) }, [scrollTick])

  const startTopic = useCallback((lessonId: string) => navigate(lessonPathForTopic(lessonId)), [navigate])
  const { openQuickCard, area: quickCardArea } = useQuickCard(startTopic)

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
    : { expression: 'idle' as const, reaction: null, bubble: tr('Chào bạn! Mình là {0}. Học tiếp nhé!', buddy.name) }

  const strip = weekStrip(dashboard?.activity_14d)
  const recommendations = recs?.recommendations ?? []
  const path = buildLearnPath(
    lessons, dashboard?.mastery ?? [], recommendations, recs?.lesson_statuses ?? {},
    (language?.levels ?? []).map((l) => l.code),
  )
  const myLevel = recs?.level ?? null
  const continueItem = path.flatMap((l) => l.items).find((i) => i.id === recommendations[0]?.lesson_id)
  const continueMastery = continueItem && !continueItem.familiar ? continueItem.mastery : null
  // Mục tiêu hôm nay: điện thoại ngay dưới thẻ Học tiếp; máy tính (≥ 1024 px) ở cột phải.
  const wide = useMediaQuery(`(min-width: ${NARROW_MAX_PX + 1}px)`)
  const goalRing = dashboard && dashboard.daily_goal > 0 ? <GoalRing done={dashboard.done_today} goal={dashboard.daily_goal} /> : null

  // Ô "Chủ điểm" ở Khám phá mở /learn?section=path → cuộn tới đường học khi đã có dữ liệu.
  const wantPath = params.get('section') === 'path'
  const pathReady = path.length > 0
  useEffect(() => { if (wantPath && pathReady) scrollAndFocus(pathRef.current) }, [wantPath, pathReady])

  return (
    <div data-feature="learn" className="learn-layout mx-auto max-w-6xl">
      <div className="min-w-0 space-y-6">
      <header className="flex flex-wrap items-center gap-4">
        <MascotSlot feature="learn" character still state={headerMascot} reactKey={0} showBubble={idle} />
        <div className="min-w-0 flex-1 basis-56">
          <p className="text-sm muted-text">{COPY.GREETING(new Date().getHours())}</p>
          <h1 className="font-display text-2xl font-extrabold leading-tight sm:text-3xl">{name ? COPY.LEARN_HEADING_NAME(name) : COPY.LEARN_HEADING}</h1>
        </div>
      </header>

      {/* Mẫu C: nhắc làm bài kiểm tra đầu vào (người lớn/teen chưa làm xong lượt nào); ẩn được. */}
      <PlacementReminderCard />

      {/* Tối ưu giao diện mục 2: thẻ chính "Học tiếp" → mục tiêu hôm nay → lối tắt. Dữ liệu thật, không có thì ẩn. */}
      <ContinueCard recommendation={recommendations[0] ?? null} mastery={continueMastery} />
      {!wide && goalRing}
      <ShortcutRow hasDictation={hasDictation} dueErrors={dashboard?.review?.due_today} />

      {weeklyLetter && <WeeklyLetterCard letter={weeklyLetter} />}

      <TodayCard onSelectTab={selectTab} onOpenStep={openStep} />

      <div ref={tabsAreaRef} tabIndex={-1} aria-label={tr('Vùng học')} className="scroll-mt-4 space-y-4 outline-none">
        <div className="flex flex-wrap items-center gap-2 border-b border-[var(--border)] pb-2" role="tablist" aria-label={tr('Chế độ học')}>
          <button
            type="button" role="tab" aria-selected={activeTab === 'exercise'}
            className={`min-h-11 rounded-xl px-4 py-2 text-sm font-semibold ${activeTab === 'exercise' ? 'feature-button' : 'ghost-button'}`}
            onClick={() => selectTab('exercise')}
          >
            {tr('Bài tập')}
          </button>
          {/* Không có câu chép chính tả nào cho tài khoản này (thường gặp ở nhóm bé) → ẩn tab, không để tab rỗng. */}
          {hasDictation !== false && (
            <button
              type="button" role="tab" aria-selected={activeTab === 'dictation'}
              className={`min-h-11 rounded-xl px-4 py-2 text-sm font-semibold ${activeTab === 'dictation' ? 'feature-button' : 'ghost-button'}`}
              onClick={() => selectTab('dictation')}
            >
              {tr('Chép chính tả')}
            </button>
          )}
        </div>

        {activeTab === 'dictation' ? (
          <DictationPanel />
        ) : (
          <BrickCard as="section" aria-label={tr('Lượt 5 bài')} className="space-y-3 p-5">
            <h2 className="font-display text-lg font-extrabold text-[var(--base-text)]">{tr('Lượt 5 bài')}</h2>
            <p className="text-sm text-[var(--base-muted)]">{tr('Hệ thống chọn 5 bài hợp với bạn, xen kẽ nhiều dạng. Làm xong có tổng kết.')}</p>
            <div className="flex flex-wrap items-center gap-3">
              <Link to="/lesson" className="brick-btn brick-btn--green"><Play size={18} aria-hidden="true" />{' '}{tr('Bắt đầu lượt 5 bài')}</Link>
              <Link to="/explore" className="inline-touch-link inline-flex items-center gap-1 font-semibold accent-text underline-offset-2 hover:underline">
                <Compass size={15} aria-hidden="true" />{' '}{tr('Khám phá thêm')}
              </Link>
            </div>
          </BrickCard>
        )}
      </div>

      {quickCardArea}

      {path.length > 0 && (
        <div ref={pathRef} tabIndex={-1} className="scroll-mt-4 outline-none">
        <BrickCard studs as="section" aria-label={tr('Đường học theo trình độ')} className="space-y-4 p-5">
          <div>
            <h2 className="text-xl font-extrabold text-[var(--base-text)]">{tr('Đường học của mình')}</h2>
            <p className="text-sm text-[var(--base-muted)]">{tr('Học theo thứ tự gợi ý, hoặc chọn bất kỳ chủ điểm nào bạn muốn.')}</p>
          </div>
          {path.map((lv) => (
            <details key={lv.level} open={lv.level === (myLevel ?? path[0].level)} className="rounded-2xl border-2 border-[var(--base-border)] bg-[var(--base-surface)]">
              <summary className="flex min-h-12 cursor-pointer items-center justify-between gap-3 px-4 py-2 font-display text-lg font-extrabold text-[var(--base-text)]">
                <span>{tr('Trình độ {0}{1}', lv.level, lv.level === myLevel ? tr(' · trình độ của bạn') : '')}</span>
                <span className="text-sm font-bold text-[var(--base-muted)]">{tr('Đã xong {0}/{1}', lv.done, lv.items.length)}</span>
              </summary>
              <div className="px-3 pb-3">
              <ol className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                {lv.items.map((item) => (
                  <li key={item.id} className="flex flex-col gap-2 rounded-2xl border-2 border-[var(--base-border)] bg-[var(--base-page)] p-3">
                    <div className="flex items-start justify-between gap-2">
                      <p className="min-w-0 font-display font-extrabold text-[var(--base-text)]">{safeLessonTitle(item.title)}</p>
                      <span className={`shrink-0 inline-flex items-center gap-1 rounded-full px-2.5 py-1 text-xs font-extrabold ${STATUS_CLASS[item.status]}`}>
                        {item.status === 'done' ? <Check size={13} aria-hidden="true" /> : item.status === 'suggested' ? <Sparkles size={13} aria-hidden="true" /> : null}
                        {PATH_STATUS_TEXT[item.status]}
                      </span>
                    </div>
                    {item.mastery != null && (
                      <p className="text-xs font-bold text-[var(--base-muted)]">
                        {item.familiar ? COPY.MASTERY_GETTING_FAMILIAR : tr('Nắm được {0}%', Math.round(item.mastery * 100))}
                      </p>
                    )}
                    <div className="flex flex-wrap gap-2">
                      <button
                        type="button"
                        className="ghost-button min-h-11 text-sm"
                        aria-label={tr('Xem thẻ học nhanh: {0}', item.title)}
                        onClick={() => openQuickCard(item.id)}
                      >
                        <BookOpen size={15} aria-hidden="true" />{' '}{tr('Thẻ học nhanh')}
                      </button>
                      <Link to={lessonPathForTopic(item.id)} className="feature-button min-h-11 text-sm" aria-label={tr('Bắt đầu: {0}', item.title)}>
                        <Play size={15} aria-hidden="true" />{' '}{tr('Bắt đầu')}
                      </Link>
                    </div>
                  </li>
                ))}
              </ol>
              </div>
            </details>
          ))}
        </BrickCard>
        </div>
      )}
      </div>

      {/* Tối ưu giao diện mục 3: cột phải (≥ 1024 px) — mục tiêu, chuỗi 7 ngày, mẹo; màn hẹp rơi xuống dưới. */}
      <aside className="learn-aside" aria-label={tr('Hôm nay của bạn')}>
        {wide && goalRing}
        {dashboard && strip.length > 0 && (
          <section aria-label={tr('Bảy ngày gần đây')} className="feature-card flex flex-wrap items-center justify-between gap-3 px-4 py-3">
            <p className="inline-flex items-center gap-2 font-display text-base font-extrabold text-[var(--base-text)]">
              <Icon name="flame" size={20} className="text-[var(--learn-accent)]" />
              {tr('Chuỗi {0} ngày', streakShown ?? 0)}
            </p>
            <ol className="grid w-full max-w-xs grid-cols-7 gap-1" aria-label={tr('Học trong 7 ngày gần đây')}>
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
                  <span className="sr-only">{d.date}: {d.active ? tr('có học ({0} bài)', d.attempts) : tr('chưa học')}</span>
                </li>
              ))}
            </ol>
          </section>
        )}
        <TipCard lessonId={recommendations[0]?.lesson_id ?? null} />
      </aside>
    </div>
  )
}
