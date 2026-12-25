// Tuần 14 – B: trang Học. Bài hôm nay hiện đủ bước, dải 7 ngày, đường học A1/A2/B1 không khóa cứng, lối vào /lesson,
// giữ tab chép chính tả và thư tuần (API giả, không mạng).
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import { MemoryRouter, Route, Routes, useLocation } from 'react-router-dom'
import { api } from '../../src/api/client'
import { clearLanguageCache } from '../../src/hooks/useLanguageInfo'
import { buildLearnPath, weekStrip } from '../../src/lib/learnPath'
import { LearnPage } from '../../src/pages/LearnPage'
import type { DailyPlan, DailyPlanStep, Dashboard, WeeklyLetterResponse } from '../../src/types'

function step(kind: DailyPlanStep['kind'], id: string, path: string, done = false): DailyPlanStep {
  return { step_id: `${kind}:${id}`, kind, ref_id: id, title: `${kind} ${id}`, estimated_minutes: 1, target_path: path, completed: done }
}

const STEPS: DailyPlanStep[] = [
  step('dictation', 'd1', '/learn?tab=dictation', true),
  step('vocab', 'the', '/review?tab=vocab'),
  step('exercise', 'e1', '/learn?exercise=e1'),
  step('review', 'r1', '/review'),
  step('dictation', 'd2', '/learn?tab=dictation'),
  step('vocab', 'to', '/review?tab=vocab'),
  step('exercise', 'e2', '/learn?exercise=e2'),
  step('vocab', 'be', '/review?tab=vocab'),
]
const PLAN: DailyPlan = {
  plan_date: '2026-12-13', completed_today: false, actual_actions_today: 1, estimated_minutes: 9,
  min_steps_to_complete: 3, completed_steps: 1, total_steps: STEPS.length, steps: STEPS,
}

function days(n: number, active: number[]): Dashboard['activity_14d'] {
  return Array.from({ length: n }, (_, i) => {
    const d = new Date(Date.UTC(2026, 10, 30 + i)) // 30/11 … 13/12
    return { date: d.toISOString().slice(0, 10), attempts: active.includes(i) ? 2 : 0, correct: 1 }
  })
}

const DASH = {
  streak_days: 3, daily_goal: 5, done_today: 1, goal_progress: 0.2, activity_14d: days(14, [11, 12, 13]),
  mastery: [{ document_id: 'a1-be', title: 'Be', level: 'A1', mastery: 0.9 }, { document_id: 'a1-art', title: 'Articles', level: 'A1', mastery: 0.4 }],
} as unknown as Dashboard

const LESSONS = [
  { document_id: 'a1-be', title: 'Be', level: 'A1' },
  { document_id: 'a1-art', title: 'Articles', level: 'A1' },
  { document_id: 'a1-can', title: 'Can', level: 'A1' },
  { document_id: 'a2-past', title: 'Past simple', level: 'A2' },
  { document_id: 'b1-cond', title: 'Conditionals', level: 'B1' },
]

const LETTER: WeeklyLetterResponse = {
  buddy_kind: 'dino', buddy_name: 'Bé Mèo', age_group: 'adult', iso_year: 2026, iso_week: 49, iso_week_key: '2026-W49',
  local_date: '2026-12-05', template_index: 0, has_activity: true, active_days_7d: 4, total_exercises_7d: 9,
  trend_status: 'improving', trend_label_vi: 'tiến bộ', title_vi: 'Thư tuần từ Bé Mèo', body_vi: 'Chào bạn, tuần qua bạn đã học 4 ngày.',
  word_count: 8, next_label_vi: 'Luyện gói câu ngắn', next_path: '/practice?error=article&size=5',
}

function LocationProbe() {
  const loc = useLocation()
  return <output data-testid="loc">{loc.pathname + loc.search}</output>
}

function renderLearn(path = '/learn') {
  return render(
    <MemoryRouter initialEntries={[path]}>
      <Routes>
        <Route path="/learn" element={<><LearnPage /><LocationProbe /></>} />
        <Route path="*" element={<LocationProbe />} />
      </Routes>
    </MemoryRouter>,
  )
}

beforeEach(() => {
  clearLanguageCache()
  Element.prototype.scrollIntoView = vi.fn()
  vi.spyOn(api, 'getMyProfile').mockResolvedValue({ language_code: 'en' } as never)
  vi.spyOn(api, 'getLanguage').mockResolvedValue({
    language_code: 'en', display_name: 'English', display_name_vi: 'Tiếng Anh', error_types: [], lessons: LESSONS,
    levels: [{ code: 'A1' }, { code: 'A2' }, { code: 'B1' }] as never,
  })
  vi.spyOn(api, 'todayPlan').mockResolvedValue(PLAN)
  vi.spyOn(api, 'dashboard').mockResolvedValue(DASH)
  vi.spyOn(api, 'learnRecommendations').mockResolvedValue({
    level: 'A1', lesson_statuses: { 'b1-cond': 'locked' },
    recommendations: [{ lesson_id: 'a1-can', title: 'Can', level: 'A1', reason_code: 'next_unlocked', reason_vi: 'Bài tiếp theo.', mastery: 0, due_count: 0 }],
  })
  vi.spyOn(api, 'listKidsTopics').mockResolvedValue({ items: [] })
  vi.spyOn(api, 'weeklyLetter').mockResolvedValue(LETTER)
  vi.spyOn(api, 'dictationNext').mockResolvedValue({ pair_id: 'd2', level: 'A1', vi_hint: 'Tôi thích táo.', speak_text: 'I like apples.', word_count: 3, source: 'Tatoeba' } as never)
  vi.spyOn(api, 'listPacks').mockResolvedValue([{ pack_id: 'p1' }] as never) // có gói bài → nút "Gói bài ngắn" hiện
})

afterEach(() => { cleanup(); vi.restoreAllMocks() })

describe('Trang Học – Bài hôm nay', () => {
  it('hiện ĐỦ 8 bước (không cắt còn 4), mỗi bước có lối mở, chỉ một nút chính "Học tiếp"', async () => {
    renderLearn()
    const card = await screen.findByRole('region', { name: 'Bài hôm nay' })
    for (const s of STEPS) expect(within(card).getByText(s.title)).toBeTruthy()
    expect(within(card).getAllByRole('button', { name: /^Mở: / }).length + within(card).getAllByRole('link', { name: /^Mở: / }).length).toBe(8)
    expect(within(card).getAllByText('Học tiếp')).toHaveLength(1)
    // "Gói bài ngắn" chỉ còn một lối trên trang (trong thẻ Bài hôm nay), không lặp ở hàng tab
    expect(screen.getAllByRole('link', { name: 'Gói bài ngắn' })).toHaveLength(1)
    expect(within(card).getByRole('link', { name: 'Gói bài ngắn' }).getAttribute('href')).toBe('/packs')
  })

  it('bước từ mới/ôn sang /review, bước bài tập sang /lesson, bước chính tả mở tab chép chính tả', async () => {
    renderLearn()
    const card = await screen.findByRole('region', { name: 'Bài hôm nay' })
    expect(within(card).getByRole('link', { name: 'Mở: vocab to' }).getAttribute('href')).toBe('/review?tab=vocab')
    expect(within(card).getByRole('link', { name: 'Mở: review r1' }).getAttribute('href')).toBe('/review')
    fireEvent.click(within(card).getByRole('button', { name: 'Mở: dictation d2' }))
    await waitFor(() => expect(screen.getByRole('tab', { name: 'Chép chính tả' }).getAttribute('aria-selected')).toBe('true'))
    expect(screen.getByTestId('loc').textContent).toBe('/learn?tab=dictation')
    fireEvent.click(within(card).getByRole('button', { name: 'Mở: exercise e2' }))
    await waitFor(() => expect(screen.getByTestId('loc').textContent).toBe('/lesson?exercise=e2'))
  })

  it('"Học tiếp" mở bước chưa làm đầu tiên', async () => {
    renderLearn()
    const card = await screen.findByRole('region', { name: 'Bài hôm nay' })
    expect(within(card).getByRole('link', { name: 'Học tiếp' }).getAttribute('href')).toBe('/review?tab=vocab')
  })
})

describe('Trang Học – dải 7 ngày, thư tuần, lượt 5 bài', () => {
  it('dải 7 ngày lấy activity_14d + streak_days; giữ thư tuần; nút lượt 5 bài sang /lesson', async () => {
    renderLearn()
    const strip = await screen.findByRole('region', { name: 'Bảy ngày gần đây' })
    expect(within(strip).getByText('Chuỗi 3 ngày')).toBeTruthy()
    const items = within(strip).getAllByRole('listitem')
    expect(items).toHaveLength(7)
    expect(items.at(-1)!.textContent).toContain('2026-12-13: có học')
    expect(items[0].textContent).toContain('2026-12-07: chưa học')
    expect(await screen.findByTestId('weekly-letter-card')).toBeTruthy()
    expect(screen.getByRole('link', { name: /Bắt đầu lượt 5 bài/ }).getAttribute('href')).toBe('/lesson')
  })

  it('API tiến bộ lỗi → ẩn dải, trang vẫn chạy', async () => {
    vi.mocked(api.dashboard).mockRejectedValue(new Error('500'))
    renderLearn()
    expect(await screen.findByRole('heading', { name: /hôm nay học gì nào\?/i })).toBeTruthy()
    await screen.findByRole('region', { name: 'Bài hôm nay' })
    expect(screen.queryByRole('region', { name: 'Bảy ngày gần đây' })).toBeNull()
  })

  it('tab chép chính tả vẫn có (mở thẳng /learn?tab=dictation)', async () => {
    renderLearn('/learn?tab=dictation')
    expect(await screen.findByText('Tôi thích táo.')).toBeTruthy()
  })
})

describe('Trang Học – đường học theo trình độ', () => {
  it('chia A1/A2/B1, trình độ của mình mở sẵn, mọi chủ điểm đều Bắt đầu được (kể cả "học sau"), có thẻ học nhanh', async () => {
    const getCard = vi.spyOn(api, 'getLessonCard').mockResolvedValue({
      lesson_id: 'b1-cond', level: 'B1', title: 'Câu điều kiện (thẻ)', explanation_vi: 'If…', examples: [], memory_tip_vi: '', estimated_minutes: 2,
    })
    renderLearn()
    const path = await screen.findByRole('region', { name: 'Đường học theo trình độ' })
    await waitFor(() => expect(within(path).getByText(/Trình độ A1 · trình độ của bạn/)).toBeTruthy())
    const groups = path.querySelectorAll('details')
    expect([...groups].map((g) => g.open)).toEqual([true, false, false])
    expect(within(path).getByText('Đã xong 1/3')).toBeTruthy()

    const locked = within(path).getByRole('link', { name: 'Bắt đầu: Conditionals' })
    expect(locked.getAttribute('href')).toBe('/lesson?topic=b1-cond')
    expect(within(path).getByText('Học sau cũng được')).toBeTruthy()
    expect(within(path).getByText('Nên học')).toBeTruthy()  // a1-can được gợi ý

    fireEvent.click(within(path).getByRole('button', { name: 'Xem thẻ học nhanh: Conditionals' }))
    expect(await screen.findByRole('heading', { name: 'Câu điều kiện (thẻ)' })).toBeTruthy()
    expect(getCard).toHaveBeenCalledWith('b1-cond')

    fireEvent.click(within(path).getByRole('link', { name: 'Bắt đầu: Past simple' }))
    await waitFor(() => expect(screen.getByTestId('loc').textContent).toBe('/lesson?topic=a2-past'))
  })
})

describe('Trang Học – lối vào từ ô "Chủ điểm" ở Khám phá', () => {
  it('/learn?section=path cuộn và focus vào đường học', async () => {
    renderLearn('/learn?section=path')
    const path = await screen.findByRole('region', { name: 'Đường học theo trình độ' })
    const anchor = path.parentElement!
    await waitFor(() => expect(vi.mocked(Element.prototype.scrollIntoView).mock.contexts).toContain(anchor))
    expect(document.activeElement).toBe(anchor)
  })

  it('trang Học có lối sang Khám phá', async () => {
    renderLearn()
    expect((await screen.findByRole('link', { name: /Khám phá thêm/ })).getAttribute('href')).toBe('/explore')
  })

  // Tối ưu giao diện mục 2: thẻ "Học tiếp" + vòng mục tiêu + lối tắt — dữ liệu thật, không có thì ẩn.
  it('thẻ Học tiếp dùng gợi ý thật (tên + lý do), vòng mục tiêu 1/5, lối tắt tới route có sẵn', async () => {
    renderLearn()
    const card = await screen.findByRole('link', { name: 'Học tiếp: Can' })
    expect(card.getAttribute('href')).toContain('a1-can')
    expect(within(card).getByText('Bài tiếp theo.')).toBeTruthy()
    expect(within(card).getByText('TIẾP TỤC')).toBeTruthy()
    const goal = await screen.findByRole('region', { name: 'Mục tiêu hôm nay' })
    expect(within(goal).getByRole('img', { name: 'Đã làm 1/5 bài' })).toBeTruthy()
    const nav = screen.getByRole('navigation', { name: 'Lối tắt' })
    const hrefs = within(nav).getAllByRole('link').map((a) => a.getAttribute('href'))
    expect(hrefs).toEqual(expect.arrayContaining(['/review', '/packs', '/errors', '/vocab']))
  })

  it('trẻ em: trang Học vẫn có thẻ Học tiếp + lối tắt; không có câu chép chính tả → ẩn lối tắt Chính tả; không lộ mã', async () => {
    vi.spyOn(api, 'getMyProfile').mockResolvedValue({ language_code: 'en', age_group: 'child' } as never)
    vi.spyOn(api, 'dictationNext').mockRejectedValue(Object.assign(new Error('x'), { status: 404 }))
    renderLearn()
    expect(await screen.findByRole('link', { name: 'Học tiếp: Can' })).toBeTruthy()
    const nav = screen.getByRole('navigation', { name: 'Lối tắt' })
    await waitFor(() => expect(within(nav).queryByRole('link', { name: /Chính tả/ })).toBeNull())
    for (const leak of ['gram-en-', 'llm_', 'unreviewed', 'document_id']) expect(document.body.textContent).not.toContain(leak)
  })

  it('không có gợi ý → thẻ Học tiếp mở lượt 5 bài, ẩn dòng lý do', async () => {
    vi.spyOn(api, 'learnRecommendations').mockResolvedValue({ level: 'A1', recommendations: [], lesson_statuses: {} } as never)
    renderLearn()
    const card = await screen.findByRole('link', { name: 'Học tiếp: Lượt 5 bài hợp với bạn' })
    expect(card.getAttribute('href')).toBe('/lesson')
    expect(within(card).queryByText('Bài tiếp theo.')).toBeNull()
  })
})

describe('learnPath (thuần)', () => {
  it('trạng thái chủ điểm và dải 7 ngày', () => {
    const path = buildLearnPath(LESSONS, DASH.mastery, [{ lesson_id: 'a1-can' } as never], { 'b1-cond': 'locked', 'a2-past': 'mastered' }, ['A1', 'A2', 'B1'])
    expect(path.map((p) => p.level)).toEqual(['A1', 'A2', 'B1'])
    expect(path[0].items.map((i) => i.status)).toEqual(['done', 'learning', 'suggested'])
    expect(path[1].items[0].status).toBe('done')
    expect(path[2].items[0].status).toBe('later')
    // Không có danh mục bài → dựng từ mastery
    expect(buildLearnPath([], DASH.mastery, []).flatMap((p) => p.items.map((i) => i.id))).toEqual(['a1-be', 'a1-art'])
    expect(weekStrip(null)).toEqual([])
    expect(weekStrip([{ date: '2026-12-13', attempts: 1, correct: 1 }])[0]).toMatchObject({ label: 'CN', active: true })
  })
})
