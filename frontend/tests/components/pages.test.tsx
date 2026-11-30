// A7: test trang với API giả (không mạng): lý do đề xuất, pending → chấm lại CÓ GIỚI HẠN, ôn tập trống, tiến bộ, đăng xuất.
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { act, cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import type { Attempt, Dashboard, Exercise } from '../../src/types'

const mockApi = vi.hoisted(() => ({
  hasToken: true,
  clearToken: vi.fn(),
  nextExercise: vi.fn(),
  submitAttempt: vi.fn(),
  regradeAttempt: vi.fn(),
  reviewDue: vi.fn(),
  reviewSummary: vi.fn(),
  dashboard: vi.fn(),
  errorSummary: vi.fn(),
  levelUp: vi.fn(),
  updateMyProfile: vi.fn(),
  getMyProfile: vi.fn(),
  getLanguage: vi.fn(),
}))

vi.mock('../../src/api/client', async (importOriginal) => {
  const actual = await importOriginal<typeof import('../../src/api/client')>()
  return { ...actual, api: mockApi }
})

const { ApiRequestError } = await import('../../src/api/client')
const { LearnPage } = await import('../../src/pages/LearnPage')
const { ReviewPage } = await import('../../src/pages/ReviewPage')
const { DashboardPage } = await import('../../src/pages/DashboardPage')
const { AppLayout } = await import('../../src/components/AppLayout')
const { clearLanguageCache } = await import('../../src/hooks/useLanguageInfo')

const EXERCISE: Exercise = {
  exercise_id: 'ex1', language_code: 'en', level_code: 'A2', exercise_type: 'translate_vi_en', document_id: 'gram-en-a2-past-simple-006',
  topic: 'past simple', prompt: { source_vi: 'Hôm qua tôi đã đi chợ.' }, review_status: 'unreviewed', reason: { code: 'new_topic', message: 'x' },
}
const SUMMARY = { due_today: 0, due_tomorrow: 2, active: 2, completed: 1, daily_cap: 15, due_by_topic: {} }

function at(path: string, element: React.ReactNode) {
  return render(<MemoryRouter initialEntries={[path]}><Routes><Route path="*" element={element} /></Routes></MemoryRouter>)
}

beforeEach(() => {
  clearLanguageCache()
  for (const fn of Object.values(mockApi)) if (typeof fn === 'function' && 'mockReset' in fn) fn.mockReset()
  mockApi.getMyProfile.mockResolvedValue({ language_code: 'en' })
  mockApi.getLanguage.mockResolvedValue({ language_code: 'en', display_name: 'English', display_name_vi: 'Tiếng Anh', levels: [], error_types: [], lessons: [] })
  mockApi.reviewSummary.mockResolvedValue(SUMMARY)
})
afterEach(() => { cleanup(); vi.useRealTimers() })

describe('LearnPage', () => {
  it('hiện lý do đề xuất bằng tiếng Việt', async () => {
    mockApi.nextExercise.mockResolvedValue(EXERCISE)
    at('/learn', <LearnPage />)
    expect(await screen.findByText('Chủ đề mới')).toBeTruthy()
    expect(screen.getByText('Hôm qua tôi đã đi chợ.')).toBeTruthy()
  })

  it('AI chưa chấm được → "đang chờ chấm", tự chấm lại ĐÚNG 3 lần rồi dừng, không lộ đáp án', async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true })
    mockApi.nextExercise.mockResolvedValue(EXERCISE)
    mockApi.submitAttempt.mockRejectedValue(new ApiRequestError('x', 504, 'llm_timeout', [{ attempt_id: 'att-1' }]))
    mockApi.regradeAttempt.mockRejectedValue(new ApiRequestError('x', 504, 'llm_timeout', [{ attempt_id: 'att-1' }]))
    at('/learn', <LearnPage />)
    fireEvent.change(await screen.findByLabelText('Bản dịch tiếng Anh'), { target: { value: 'I go market' } })
    fireEvent.click(screen.getByRole('button', { name: /Nộp bài/ }))
    expect(await screen.findByText(/đang chờ chấm/)).toBeTruthy()
    expect(screen.getAllByText(/không phải lỗi của bạn/).length).toBeGreaterThan(0)
    for (let i = 0; i < 10; i++) await act(async () => { await vi.advanceTimersByTimeAsync(61_000) })
    expect(mockApi.regradeAttempt).toHaveBeenCalledTimes(3)
    expect(screen.getByText(/Đã dừng tự động chấm lại/)).toBeTruthy()
    expect(screen.queryByTestId('solution')).toBeNull()
  })

  it('chấm lại thành công → hiện kết quả + đáp án; nút "Hỏi gia sư" mở chat kèm attempt', async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true })
    const graded: Attempt = { attempt_id: 'att-2', exercise_id: 'ex1', grading_status: 'graded', graded_by: 'llm', is_correct: false, score: 0.5,
      feedback: { feedback_vi: 'Gần đúng' }, error_types: [], answer: { text: 'I go market' }, created_at: '2026-11-30T00:00:00Z',
      solution: { correct_answers: ['I went to the market yesterday.'], explanation: 'Dùng went.', source: {} } }
    mockApi.nextExercise.mockResolvedValue(EXERCISE)
    mockApi.submitAttempt.mockRejectedValue(new ApiRequestError('x', 429, 'service_busy', [{ attempt_id: 'att-2' }], 3))
    mockApi.regradeAttempt.mockResolvedValue(graded)
    render(<MemoryRouter initialEntries={['/learn']}><Routes>
      <Route path="/learn" element={<LearnPage />} /><Route path="/chat" element={<p>Trang chat</p>} />
    </Routes></MemoryRouter>)
    fireEvent.change(await screen.findByLabelText('Bản dịch tiếng Anh'), { target: { value: 'I go market' } })
    fireEvent.click(screen.getByRole('button', { name: /Nộp bài/ }))
    await act(async () => { await vi.advanceTimersByTimeAsync(6_000) })
    expect(await screen.findByTestId('solution')).toBeTruthy()
    expect(mockApi.regradeAttempt).toHaveBeenCalledTimes(1)
    fireEvent.click(screen.getByRole('button', { name: /Hỏi gia sư/ }))
    expect(await screen.findByText('Trang chat')).toBeTruthy()
  })

  it('hết bài → trạng thái trống thân thiện', async () => {
    mockApi.nextExercise.mockRejectedValue(new ApiRequestError('x', 404, 'exercise_not_available'))
    at('/learn', <LearnPage />)
    expect(await screen.findByText('Chưa có bài phù hợp lúc này')).toBeTruthy()
  })
})

describe('ReviewPage', () => {
  it('không có bài đến hạn → "Hôm nay không có bài ôn" + số bài ngày mai', async () => {
    mockApi.reviewDue.mockResolvedValue([])
    at('/review', <ReviewPage />)
    expect(await screen.findByText('Hôm nay không có bài ôn')).toBeTruthy()
    expect(screen.getByText(/Ngày mai có 2 bài/)).toBeTruthy()
  })

  it('làm bài ôn đúng → báo lên hộp', async () => {
    const mcq: Exercise = { ...EXERCISE, exercise_id: 'm1', exercise_type: 'mcq', prompt: { question: 'I ___ home.', options: ['go', 'went'] }, reason: { code: 'review_due', message: '' } }
    mockApi.reviewDue.mockResolvedValue([mcq])
    mockApi.submitAttempt.mockResolvedValue({ attempt_id: 'r1', exercise_id: 'm1', grading_status: 'graded', graded_by: 'rule', is_correct: true, score: 1,
      feedback: {}, error_types: [], answer: { text: 'went' }, created_at: '', solution: { correct_answers: ['went'], explanation: '', source: {} },
      stars_earned: 0, review: { box_before: 1, box: 2, due_at: null, completed: false, lapses: 0 } } satisfies Attempt)
    at('/review', <ReviewPage />)
    fireEvent.click(await screen.findByRole('radio', { name: /went/ }))
    fireEvent.click(screen.getByRole('button', { name: /Nộp bài/ }))
    expect(await screen.findByText(/Lên hộp 2\/5/)).toBeTruthy()
  })
})

describe('DashboardPage', () => {
  const DASH: Dashboard = {
    streak_days: 3, daily_goal: 10, done_today: 4, goal_progress: 0.4,
    activity_14d: [{ date: '2026-11-29', attempts: 2, correct: 1 }, { date: '2026-11-30', attempts: 4, correct: 3 }],
    accuracy_by_topic: {}, accuracy_by_type: { mcq: 0.5 }, first_attempts: 4, total_attempts: 6, stars: 2,
    mastery: [{ document_id: 'd', title: 'To be', level: 'A1', mastery: 0.8 }], top_errors: [], review: SUMMARY,
    level_suggestion: { from_level: 'A1', to_level: 'A2', strong_topics: 6, attempts: 20, status: 'tạm thời' }, recent_attempts: [],
  }

  it('biểu đồ có bảng thay thế, nhãn chữ cho thành thạo; lên cấp chỉ khi người học bấm', async () => {
    mockApi.dashboard.mockResolvedValue(DASH)
    mockApi.errorSummary.mockResolvedValue({ attempts: 0, graded: 0, correct: 0, top_error_types: [], accuracy_by_topic: {}, accuracy_by_type: {}, needs_practice: [] })
    mockApi.levelUp.mockResolvedValue({ current_level_code: 'A2' })
    at('/dashboard', <DashboardPage />)
    expect(await screen.findByText('3 ngày liên tiếp')).toBeTruthy()
    expect(screen.getByRole('table', { name: /Số bài làm và số bài đúng/ })).toBeTruthy()
    expect(screen.getByText('Vững')).toBeTruthy()
    expect(screen.getByText(/chỉ là/)).toBeTruthy()
    expect(mockApi.levelUp).not.toHaveBeenCalled()
    fireEvent.click(screen.getByRole('button', { name: /Tôi muốn lên A2/ }))
    await waitFor(() => expect(mockApi.levelUp).toHaveBeenCalledTimes(1))
  })
})

describe('AppLayout', () => {
  it('5 mục điều hướng, huy hiệu ôn tập, đăng xuất xóa token', async () => {
    mockApi.reviewSummary.mockResolvedValue({ ...SUMMARY, due_today: 12 })
    at('/learn', <AppLayout><p>nội dung</p></AppLayout>)
    for (const name of ['Học', 'Chat', 'Tiến bộ', 'Hồ sơ']) expect(screen.getByRole('link', { name })).toBeTruthy()
    expect(await screen.findByRole('link', { name: 'Ôn (9+ bài đến hạn)' })).toBeTruthy()
    fireEvent.click(screen.getByRole('button', { name: 'Đăng xuất' }))
    expect(mockApi.clearToken).toHaveBeenCalled()
  })
})
