// Vá nút "Mở" / "Học tiếp" / "Xem thẻ học nhanh" trên trang Học: tải đúng bài, cuộn + focus, thẻ học nhanh có tải/lỗi (API giả, không mạng).
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { MemoryRouter, Route, Routes, useLocation } from 'react-router-dom'
import { RightRail } from '../../src/components/nav/Bars'
import { api, ApiRequestError } from '../../src/api/client'
import { COPY } from '../../src/copy/vi'
import { scrollAndFocus } from '../../src/lib/scroll'
import { ExplorePage } from '../../src/pages/ExplorePage'
import { LearnEntry } from '../../src/pages/LearnEntry'
import type { DailyPlan, Exercise, QuickLessonCard } from '../../src/types'

const PLAN_EX_ID = 'ex-plan-42'

function ex(id: string, statement: string): Exercise {
  return {
    exercise_id: id, language_code: 'en', level_code: 'A1', exercise_type: 'true_false', document_id: 'gram-en-a1-be-001',
    topic: 'verb be', prompt: { statement }, review_status: 'approved',
  }
}

const PLAN: DailyPlan = {
  plan_date: '2026-12-13', completed_today: false, actual_actions_today: 0, estimated_minutes: 5,
  min_steps_to_complete: 1, completed_steps: 0, total_steps: 1,
  steps: [{ step_id: `exercise:${PLAN_EX_ID}`, kind: 'exercise', ref_id: PLAN_EX_ID, title: 'Luyện lỗi: verb be',
    estimated_minutes: 1.5, target_path: `/learn?exercise=${PLAN_EX_ID}`, completed: false }],
}

const CARD: QuickLessonCard = {
  lesson_id: 'gram-en-a1-be-001', level: 'A1', title: 'Động từ to be', explanation_vi: 'I am, you are, she is.',
  examples: [{ en: 'She is happy.', vi: 'Cô ấy vui.' }], memory_tip_vi: '', estimated_minutes: 2,
}

let scrolled: Element[] = []
let scrollOpts: unknown[] = []

function LocationProbe() {
  const loc = useLocation()
  return <output data-testid="loc">{loc.pathname + loc.search}</output>
}

function renderAt(path = '/learn', rail = false) {
  const status = { streak: 1, done: 0, goal: 5, dueToday: 0, next: { ...ex('ex-rail-7', 'Rail exercise.'), reason: { code: 'new_topic', message: 'x' } } }
  return render(
    <MemoryRouter initialEntries={[path]}>
      <Routes>
        <Route path="/learn" element={<><LearnEntry /><LocationProbe />{rail && <RightRail status={status} />}</>} />
        <Route path="/explore" element={<><ExplorePage /><LocationProbe /></>} />
        <Route path="/lesson" element={<LocationProbe />} />
      </Routes>
    </MemoryRouter>,
  )
}

beforeEach(() => {
  scrolled = []
  scrollOpts = []
  Element.prototype.scrollIntoView = vi.fn(function (this: Element, opts?: unknown) { scrolled.push(this); scrollOpts.push(opts) })
  vi.spyOn(api, 'nextExercise').mockResolvedValue(ex('ex-random', 'Random exercise.'))
  vi.spyOn(api, 'getExercise').mockImplementation(async (id: string) => ex(id, `Plan exercise ${id}.`))
  vi.spyOn(api, 'todayPlan').mockResolvedValue(PLAN)
  vi.spyOn(api, 'dashboard').mockResolvedValue({ mastery: [], done_today: 0, daily_goal: 5 } as never)
  vi.spyOn(api, 'learnRecommendations').mockResolvedValue({
    level: 'A1', lesson_statuses: {},
    recommendations: [{ lesson_id: CARD.lesson_id, title: 'Động từ to be', level: 'A1', reason_vi: 'Bài nền tảng.' }],
  } as never)
  vi.spyOn(api, 'listKidsTopics').mockResolvedValue({ items: [] })
  vi.spyOn(api, 'weeklyLetter').mockResolvedValue(null as never)
  // Khám phá (Tuần 14 – C): kiểm tra có nội dung cho từng ô.
  vi.spyOn(api, 'vocabSummary').mockResolvedValue({ total_started: 0, mastered: 0, due_today: 0, daily_new_limit: 5, new_today: 0 })
  vi.spyOn(api, 'vocabNew').mockResolvedValue([])
  vi.spyOn(api, 'dictationNext').mockRejectedValue(new ApiRequestError('none', 404, 'not_found'))
  vi.spyOn(api, 'listPacks').mockResolvedValue([])
  vi.spyOn(api, 'getLanguage').mockResolvedValue({
    language_code: 'en', display_name: 'English', display_name_vi: 'Tiếng Anh', levels: [], error_types: [],
    lessons: [{ document_id: 'gram-en-a1-be-001', title: 'Động từ to be', level: 'A1' }],
  })
})

afterEach(() => {
  cleanup()
  vi.restoreAllMocks()
})

describe('Nút "Mở" và "Học tiếp" của Bài hôm nay', () => {
  it('bấm "Mở" chuyển sang màn làm bài /lesson với đúng mã bài', async () => {
    renderAt('/learn')
    fireEvent.click(await screen.findByRole('button', { name: 'Mở: Luyện lỗi: verb be' }))
    await waitFor(() => expect(screen.getByTestId('loc').textContent).toBe(`/lesson?exercise=${PLAN_EX_ID}`))
  })

  it('"Học tiếp" cũng mở đúng bài ở /lesson', async () => {
    renderAt('/learn')
    fireEvent.click(await screen.findByRole('button', { name: 'Học tiếp' }))
    await waitFor(() => expect(screen.getByTestId('loc').textContent).toBe(`/lesson?exercise=${PLAN_EX_ID}`))
  })

  it('link cũ /learn?exercise=… chuyển sang /lesson?exercise=…, trang Học không tự chọn bài', async () => {
    renderAt(`/learn?exercise=${PLAN_EX_ID}`)
    await waitFor(() => expect(screen.getByTestId('loc').textContent).toBe(`/lesson?exercise=${PLAN_EX_ID}`))
    expect(api.nextExercise).not.toHaveBeenCalled()
  })

  it('"Bắt đầu làm bài" của gợi ý (nay ở Khám phá) mở lượt học theo chủ điểm ở /lesson', async () => {
    renderAt('/explore')
    fireEvent.click(await screen.findByRole('button', { name: COPY.QUICK_CARD_START_PRACTICE }))
    await waitFor(() => expect(screen.getByTestId('loc').textContent).toBe(`/lesson?topic=${CARD.lesson_id}`))
  })
})

describe('Cột phải "Bài nên làm tiếp"', () => {
  it('"Làm bài" mở đúng bài được gợi ý ở /lesson', async () => {
    renderAt('/learn', true)
    const link = await screen.findByRole('link', { name: 'Làm bài' })
    expect(link.getAttribute('href')).toBe('/lesson?exercise=ex-rail-7')
    fireEvent.click(link)
    await waitFor(() => expect(screen.getByTestId('loc').textContent).toBe('/lesson?exercise=ex-rail-7'))
  })
})

// Tuần 14 – C: thẻ gợi ý bài chuyển sang Khám phá; thẻ học nhanh giữ nguyên hành vi (dùng chung useQuickCard).
describe('Thẻ học nhanh', () => {
  it('thành công: hiện đang tải, rồi cuộn tới thẻ và focus tiêu đề', async () => {
    let resolve!: (c: QuickLessonCard) => void
    vi.spyOn(api, 'getLessonCard').mockReturnValue(new Promise((r) => { resolve = r }))
    renderAt('/explore')
    fireEvent.click(await screen.findByRole('button', { name: COPY.QUICK_CARD_OPEN }))
    expect(await screen.findByText(COPY.QUICK_CARD_LOADING)).toBeTruthy()
    const area = screen.getByLabelText('Thẻ học nhanh')
    expect(scrolled).toContain(area)
    const before = scrolled.length
    resolve(CARD)
    const heading = await screen.findByRole('heading', { name: CARD.title })
    await waitFor(() => expect(document.activeElement).toBe(heading))
    expect(scrolled.slice(before)).toContain(area)  // cuộn lại cả thẻ sau khi tải xong, không chỉ tiêu đề
    expect(screen.queryByText(COPY.QUICK_CARD_LOADING)).toBeNull()
  })

  it('lỗi: báo "Chưa mở được thẻ…", ghi mã lỗi ra console, nút thử lại mở được thẻ', async () => {
    const logged = vi.spyOn(console, 'error').mockImplementation(() => {})
    const getCard = vi.spyOn(api, 'getLessonCard')
      .mockRejectedValueOnce(new ApiRequestError('Không tìm thấy bài học.', 404, 'lesson_not_found'))
      .mockResolvedValueOnce(CARD)
    renderAt('/explore')
    fireEvent.click(await screen.findByRole('button', { name: COPY.QUICK_CARD_OPEN }))
    expect(await screen.findByText(COPY.QUICK_CARD_ERROR)).toBeTruthy()
    expect(logged).toHaveBeenCalledWith(expect.stringContaining('thẻ học nhanh'), expect.objectContaining({ code: 'lesson_not_found', status: 404 }))
    fireEvent.click(screen.getByRole('button', { name: /Thử lại/ }))
    expect(await screen.findByRole('heading', { name: CARD.title })).toBeTruthy()
    expect(getCard).toHaveBeenCalledTimes(2)
    expect(screen.queryByText(COPY.QUICK_CARD_ERROR)).toBeNull()
  })
})

describe('Cuộn tôn trọng prefers-reduced-motion', () => {
  it.each([[true, 'auto'], [false, 'smooth']])('reduce=%s -> behavior %s', (reduce, behavior) => {
    vi.stubGlobal('matchMedia', (q: string) => ({ matches: reduce && q.includes('reduce'), media: q }))
    const el = document.createElement('div')
    el.tabIndex = -1
    document.body.appendChild(el)
    scrollAndFocus(el)
    expect(scrollOpts.at(-1)).toEqual({ behavior, block: 'start' })
    expect(document.activeElement).toBe(el)
    el.remove()
    vi.unstubAllGlobals()
  })
})
