/**
 * Tuần 14 – sửa 7 lỗi: đếm lỗi theo bài, không lộ mã bài, ẩn ví dụ "-", bỏ đáp án trùng,
 * ẩn nội dung rỗng ở nhóm bé, nhãn loài "mèo", bước Bài hôm nay trùng tên được đánh số. API giả, không mạng.
 */
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { cleanup, render, screen, waitFor, within } from '@testing-library/react'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { api, ApiRequestError } from '../../src/api/client'
import { Buddy } from '../../src/components/buddy/Buddy'
import { ChatTutorCards } from '../../src/components/ChatTutorCards'
import { ResultPanel } from '../../src/components/ResultPanel'
import { clearLanguageCache } from '../../src/hooks/useLanguageInfo'
import { BuddyPickerPage } from '../../src/pages/BuddyPickerPage'
import { ErrorsPage } from '../../src/pages/ErrorsPage'
import { LearnPage } from '../../src/pages/LearnPage'
import type { Attempt, ChatSource, DailyPlan, DailyPlanStep } from '../../src/types'

const DOC = 'gram-en-a1-be-001'
const TITLE = 'The verb be: am, is, and are'

function graded(id: string, over: Partial<Attempt> = {}): Attempt {
  return {
    attempt_id: id, exercise_id: 'ex-1', grading_status: 'graded', graded_by: 'rule', is_correct: false, score: 0,
    feedback: {}, error_types: ['verb_be'], answer: { text: 'She are a teacher.' }, created_at: '2026-12-13T08:00:00Z',
    document_id: DOC, prompt: { sentence: 'She ___ a teacher.' },
    solution: { correct_answers: ['She is a teacher.'], explanation: '', source: { document_id: DOC, title: TITLE } }, ...over,
  }
}

beforeEach(() => {
  clearLanguageCache()
  Element.prototype.scrollIntoView = vi.fn()
  vi.spyOn(api, 'getMyProfile').mockResolvedValue({ language_code: 'en' } as never)
  vi.spyOn(api, 'getLanguage').mockResolvedValue({
    language_code: 'en', display_name: 'English', display_name_vi: 'Tiếng Anh', levels: [{ code: 'A1' }] as never,
    error_types: [
      { id: 'verb_be', name_vi: 'Động từ to be', description_vi: '', topics: [DOC], example_wrong: 'She are happy.', example_right: 'She is happy.' },
      { id: 'other', name_vi: 'Lỗi khác', description_vi: '', topics: [DOC], example_wrong: '-', example_right: '-' },
      { id: 'tense_form', name_vi: 'Thì động từ', description_vi: '', topics: [DOC], example_wrong: 'I go yesterday.', example_right: 'I went yesterday.' },
    ],
    lessons: [{ document_id: DOC, title: TITLE, level: 'A1' }],
  })
})

afterEach(() => { cleanup(); vi.restoreAllMocks() })

describe('1) Lỗi của tôi đếm mỗi bài 1 lần, khớp trang Tiến bộ', () => {
  it('3 lần thử lại sai cùng một bài → "1 lần" (đúng số máy chủ trả cho Tiến bộ), ví dụ không lặp', async () => {
    vi.spyOn(api, 'exerciseHistory').mockResolvedValue([
      graded('r3', { answer: { text: 'She be a teacher.' } }), graded('r2'), graded('r1'),
    ])
    vi.spyOn(api, 'errorSummary').mockResolvedValue({
      attempts: 1, graded: 1, correct: 0, top_error_types: [{ error_type: 'verb_be', count: 1 }],
      accuracy_by_topic: {}, accuracy_by_type: {}, needs_practice: [],
    } as never)
    render(<MemoryRouter><ErrorsPage /></MemoryRouter>)
    const box = await screen.findByRole('region', { name: 'Bạn hay nhầm: Động từ to be' })
    expect(within(box).getByText('1 lần')).toBeTruthy()
    expect(within(box).getAllByRole('listitem')).toHaveLength(1)
  })
})

describe('3) Loại "other": ẩn "Ví dụ chung" khi ví dụ là "-"', () => {
  it('nhóm "Lỗi khác" không có dòng Ví dụ chung; nhóm có ví dụ thật vẫn hiện', async () => {
    vi.spyOn(api, 'exerciseHistory').mockResolvedValue([graded('o1', { exercise_id: 'ex-o', error_types: ['other'] }), graded('v1')])
    vi.spyOn(api, 'errorSummary').mockResolvedValue({
      attempts: 2, graded: 2, correct: 0, top_error_types: [], accuracy_by_topic: {}, accuracy_by_type: {}, needs_practice: [],
    } as never)
    render(<MemoryRouter><ErrorsPage /></MemoryRouter>)
    const other = await screen.findByRole('region', { name: 'Một vài lỗi nhỏ khác' })
    expect(within(other).queryByText(/Ví dụ chung/)).toBeNull()
    expect(within(other).queryByText('-')).toBeNull()
    const be = await screen.findByRole('region', { name: 'Bạn hay nhầm: Động từ to be' })
    expect(within(be).getByText(/Ví dụ chung/)).toBeTruthy()
  })
})

describe('2) Không hiện mã bài trong lời giải và phần gia sư', () => {
  it('lời giải: "(Bài: gram-en-…)" bị bỏ, tên bài ở dòng "Bài học liên quan"', () => {
    render(<ResultPanel attempt={graded('s1', {
      solution: { correct_answers: ['She is a teacher.'], explanation: `Dùng 'is' với chủ ngữ số ít. (Bài: ${DOC})`, source: { document_id: DOC, title: TITLE } },
    })} />)
    const sol = screen.getByTestId('solution')
    expect(sol.textContent).not.toMatch(/gram-en-/)
    expect(within(sol).getByText("Dùng 'is' với chủ ngữ số ít.")).toBeTruthy()
    expect(within(sol).getByText(`Bài học liên quan: ${TITLE}`)).toBeTruthy()
  })

  it('máy chủ trả mã bài thay tên → không hiện dòng "Bài học liên quan" chứa mã', () => {
    render(<ResultPanel attempt={graded('s2', {
      solution: { correct_answers: ['is'], explanation: `Chọn 'is'. (Bài: ${DOC})`, source: { document_id: DOC, title: DOC } },
    })} />)
    const sol = screen.getByTestId('solution')
    expect(sol.textContent).not.toMatch(/gram-en-/)
    expect(within(sol).queryByText(/Bài học liên quan/)).toBeNull()
  })

  it('câu trả lời gia sư nhắc mã bài → đổi sang tên bài trong nguồn; nút luyện không chứa mã', () => {
    const src: ChatSource = { n: 1, document_id: DOC, title: TITLE, level: 'A1', rank: 1, score: 1, text: '', cited: true }
    render(<ChatTutorCards messageId="m1" content={`Bạn xem lại bài ${DOC} nhé: dùng "is" với "she".`} sources={[src]}
      topicLabel={DOC} onStartPractice5={() => {}} />)
    const cards = screen.getByTestId('tutor-cards')
    expect(cards.textContent).not.toMatch(/gram-en-/)
    expect(cards.textContent).toContain(TITLE)
  })
})

describe('4) "Đáp án đúng" bỏ đáp án trùng chỉ khác dấu câu', () => {
  it('"She is a teacher." / "She is a teacher" / "she is a teacher!" → hiện một lần', () => {
    render(<ResultPanel attempt={graded('d1', {
      solution: { correct_answers: ['She is a teacher.', 'She is a teacher', 'she is a teacher!', "She's a teacher."], explanation: '', source: {} },
    })} />)
    expect(screen.getByText("She is a teacher. / She's a teacher.")).toBeTruthy()
  })
})

function step(kind: DailyPlanStep['kind'], id: string, title: string, path: string): DailyPlanStep {
  return { step_id: `${kind}:${id}`, kind, ref_id: id, title, estimated_minutes: 1, target_path: path, completed: false }
}
const PLAN: DailyPlan = {
  plan_date: '2026-12-13', completed_today: false, actual_actions_today: 0, estimated_minutes: 5, min_steps_to_complete: 3,
  completed_steps: 0, total_steps: 4,
  steps: [
    step('exercise', 'e1', 'Bài luyện: modal verbs', '/learn?exercise=e1'),
    step('review', 'r1', 'Ôn lại: tense_form', '/review'),
    step('exercise', 'e2', 'Bài luyện: modal verbs', '/learn?exercise=e2'),
    step('vocab', 'cat', 'Từ mới: cat', '/review?tab=vocab'),
  ],
}

function renderLearn(path = '/learn') {
  return render(
    <MemoryRouter initialEntries={[path]}>
      <Routes><Route path="/learn" element={<LearnPage />} /></Routes>
    </MemoryRouter>,
  )
}

describe('5) Nhóm bé: ẩn "Gói bài ngắn" và tab "Chép chính tả" khi không có nội dung', () => {
  beforeEach(() => {
    vi.spyOn(api, 'todayPlan').mockResolvedValue(PLAN)
    vi.spyOn(api, 'dashboard').mockRejectedValue(new Error('x'))
    vi.spyOn(api, 'learnRecommendations').mockResolvedValue({ level: 'A1', lesson_statuses: {}, recommendations: [] })
    vi.spyOn(api, 'listKidsTopics').mockResolvedValue({ items: [] })
    vi.spyOn(api, 'weeklyLetter').mockResolvedValue(null as never)
  })

  it('không có gói bài và không có câu chép chính tả → không có nút, không có tab; ?tab=dictation quay về Bài tập', async () => {
    vi.spyOn(api, 'listPacks').mockResolvedValue([])
    vi.spyOn(api, 'dictationNext').mockRejectedValue(new ApiRequestError('Chưa có câu chép chính tả phù hợp.', 404, 'dictation_not_available'))
    renderLearn('/learn?tab=dictation')
    await screen.findByRole('region', { name: 'Bài hôm nay' })
    await waitFor(() => expect(screen.queryByRole('tab', { name: 'Chép chính tả' })).toBeNull())
    expect(screen.queryByRole('link', { name: 'Gói bài ngắn' })).toBeNull()
    expect(screen.getByRole('tab', { name: 'Bài tập' }).getAttribute('aria-selected')).toBe('true')
    expect(screen.getByRole('region', { name: 'Lượt 5 bài' })).toBeTruthy()
  })

  it('có nội dung → nút và tab vẫn hiện như cũ', async () => {
    vi.spyOn(api, 'listPacks').mockResolvedValue([{ pack_id: 'p1' }] as never)
    vi.spyOn(api, 'dictationNext').mockResolvedValue({ pair_id: 'd1', level: 'A1', vi_hint: 'x', speak_text: 'x', word_count: 1, source: 'x' } as never)
    renderLearn()
    expect(await screen.findByRole('link', { name: 'Gói bài ngắn' })).toBeTruthy()
    expect(screen.getByRole('tab', { name: 'Chép chính tả' })).toBeTruthy()
  })
})

describe('7) Bài hôm nay: bước trùng tên được phân biệt', () => {
  it('hai bước "Bài luyện: modal verbs" được đánh số; "Ôn lại: tense_form" hiện tên tiếng Việt', async () => {
    vi.spyOn(api, 'todayPlan').mockResolvedValue(PLAN)
    vi.spyOn(api, 'dashboard').mockRejectedValue(new Error('x'))
    vi.spyOn(api, 'learnRecommendations').mockResolvedValue({ level: 'A1', lesson_statuses: {}, recommendations: [] })
    vi.spyOn(api, 'listKidsTopics').mockResolvedValue({ items: [] })
    vi.spyOn(api, 'weeklyLetter').mockResolvedValue(null as never)
    vi.spyOn(api, 'listPacks').mockResolvedValue([])
    vi.spyOn(api, 'dictationNext').mockRejectedValue(new ApiRequestError('x', 404, 'dictation_not_available'))
    renderLearn()
    const card = await screen.findByRole('region', { name: 'Bài hôm nay' })
    expect(within(card).getByText('Bài luyện: modal verbs · bài 1')).toBeTruthy()
    expect(within(card).getByText('Bài luyện: modal verbs · bài 2')).toBeTruthy()
    expect(within(card).getByRole('button', { name: 'Mở: Bài luyện: modal verbs · bài 2' })).toBeTruthy()
    expect(await within(card).findByText('Ôn lại: Thì động từ')).toBeTruthy()
    expect(card.textContent).not.toContain('tense_form')
  })
})

describe('6) Nhãn loài của Bé Mèo khớp hình (mèo, không phải khủng long)', () => {
  it('ảnh và trang chọn bạn đồng hành ghi "mèo"', () => {
    render(<Buddy kind="dino" color="cam" />)
    expect(screen.getByRole('img', { name: 'Bạn đồng hành mèo màu cam' })).toBeTruthy()
    cleanup()
    render(<MemoryRouter><BuddyPickerPage /></MemoryRouter>)
    expect(document.body.textContent).toContain('Bé Mèo (mèo)')
    expect(document.body.textContent).not.toContain('khủng long')
  })
})
