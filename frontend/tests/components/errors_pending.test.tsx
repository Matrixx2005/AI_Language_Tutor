/** Tuần 14 – sửa lỗi 1: bài pending ở trang Lỗi của tôi có nút "Chấm lại" (máy chủ không tự chấm khi người học đã rời bài). */
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { api, ApiRequestError } from '../../src/api/client'
import { clearLanguageCache } from '../../src/hooks/useLanguageInfo'
import { ErrorsPage } from '../../src/pages/ErrorsPage'
import type { Attempt } from '../../src/types'

const DOC = 'gram-en-a1-be-001'

function attempt(id: string, over: Partial<Attempt> = {}): Attempt {
  return {
    attempt_id: id, exercise_id: `ex-${id}`, grading_status: 'pending', graded_by: 'pending', is_correct: null, score: null,
    feedback: {}, error_types: [], answer: { text: 'She are happy.' }, created_at: '2026-12-13T08:00:00Z', document_id: DOC, ...over,
  }
}

const SUMMARY = { attempts: 2, graded: 1, correct: 1, top_error_types: [], accuracy_by_topic: {}, accuracy_by_type: {}, needs_practice: [] }

beforeEach(() => {
  clearLanguageCache()
  vi.spyOn(api, 'getMyProfile').mockResolvedValue({ language_code: 'en' } as never)
  vi.spyOn(api, 'getLanguage').mockResolvedValue({
    language_code: 'en', display_name: 'English', display_name_vi: 'Tiếng Anh', levels: [], error_types: [],
    lessons: [{ document_id: DOC, title: 'Động từ to be', level: 'A1' }],
  })
  vi.spyOn(api, 'errorSummary').mockResolvedValue(SUMMARY)
})

afterEach(() => { cleanup(); vi.restoreAllMocks() })

const renderPage = () => render(<MemoryRouter initialEntries={['/errors']}><ErrorsPage /></MemoryRouter>)

describe('Lỗi của tôi – bài đang chờ chấm', () => {
  it('liệt kê bài pending (lấy từ lịch sử), "Chấm lại" gọi regradeAttempt; chấm xong thì tải lại và bài rời danh sách', async () => {
    const history = vi.spyOn(api, 'exerciseHistory')
      .mockResolvedValueOnce([attempt('p1'), attempt('g1', { grading_status: 'graded', graded_by: 'rule', is_correct: true, score: 1 })])
      .mockResolvedValueOnce([attempt('p1', { grading_status: 'graded', graded_by: 'llm', is_correct: true, score: 1 })])
    const regrade = vi.spyOn(api, 'regradeAttempt').mockResolvedValue(attempt('p1', { grading_status: 'graded', is_correct: true, score: 1 }))
    renderPage()
    const box = await screen.findByRole('region', { name: 'Bài đang chờ chấm' })
    expect(within(box).getAllByRole('listitem')).toHaveLength(1)  // bài đã chấm không vào đây
    expect(within(box).getByTestId('pending-p1')).toBeTruthy()
    fireEvent.click(await within(box).findByRole('button', { name: 'Chấm lại: Động từ to be' }))
    await waitFor(() => expect(regrade).toHaveBeenCalledWith('p1'))
    await waitFor(() => expect(history).toHaveBeenCalledTimes(2))
    await waitFor(() => expect(screen.queryByRole('region', { name: 'Bài đang chờ chấm' })).toBeNull())
  })

  it('chấm lại chưa được (vẫn pending / AI bận): báo nhẹ nhàng, bài vẫn ở danh sách để thử lại', async () => {
    vi.spyOn(api, 'exerciseHistory').mockResolvedValue([attempt('p1'), attempt('p2')])
    vi.spyOn(api, 'regradeAttempt')
      .mockResolvedValueOnce(attempt('p1'))
      .mockRejectedValueOnce(new ApiRequestError('Gia sư AI đang bận, bạn thử lại sau nhé.', 503, 'llm_unavailable'))
    renderPage()
    const box = await screen.findByRole('region', { name: 'Bài đang chờ chấm' })
    const [b1, b2] = within(box).getAllByRole('button', { name: /^Chấm lại/ })
    fireEvent.click(b1)
    expect(await within(within(box).getByTestId('pending-p1')).findByRole('status')).toHaveProperty('textContent', 'Chưa chấm được. Bạn thử lại sau ít phút nhé.')
    fireEvent.click(b2)
    expect((await within(within(box).getByTestId('pending-p2')).findByRole('status')).textContent).not.toBe('')
    expect(within(box).getAllByRole('listitem')).toHaveLength(2)
  })

  it('không có bài pending thì không hiện mục này', async () => {
    vi.spyOn(api, 'exerciseHistory').mockResolvedValue([attempt('g1', { grading_status: 'graded', is_correct: true, score: 1 })])
    renderPage()
    expect(await screen.findByText('Chưa có lỗi nào')).toBeTruthy()
    expect(screen.queryByRole('region', { name: 'Bài đang chờ chấm' })).toBeNull()
  })
})

// Tối ưu giao diện mục 5: câu thường thay tên loại lỗi, "Luyện 5 câu" theo đúng luồng /practice có sẵn, huy hiệu tuần từ số liệu thật.
describe('Lỗi của tôi – câu thường, Luyện 5 câu, huy hiệu tuần', () => {
  const wrong = (id: string) => attempt(id, { grading_status: 'graded', graded_by: 'rule', is_correct: false, score: 0, error_types: ['preposition'] })
  it('tiêu đề "Bạn hay nhầm giới từ", không hiện mã; nút Luyện 5 câu sang /practice; huy hiệu có số thật', async () => {
    vi.spyOn(api, 'exerciseHistory').mockResolvedValue([wrong('w1')])
    vi.spyOn(api, 'dashboard').mockResolvedValue({
      streak_days: 2, activity_14d: Array.from({ length: 14 }, (_, i) => ({ date: `2026-12-${String(i + 1).padStart(2, '0')}`, attempts: i >= 12 ? 3 : 0, correct: 0 })),
    } as never)
    render(<MemoryRouter initialEntries={['/errors']}><ErrorsPage /></MemoryRouter>)
    const box = await screen.findByRole('region', { name: 'Bạn hay nhầm giới từ' })
    expect(document.body.textContent).not.toContain('preposition')
    expect(within(box).getByRole('button', { name: /Luyện 5 câu/ })).toBeTruthy()
    const badge = await screen.findByRole('region', { name: 'Tuần này của bạn' })
    expect(badge.textContent).toContain('6 câu đã làm · 2/7 ngày có học · chuỗi 2 ngày')
  })

  it('không tải được số liệu tuần → không có huy hiệu (không bịa số)', async () => {
    vi.spyOn(api, 'exerciseHistory').mockResolvedValue([wrong('w2')])
    vi.spyOn(api, 'dashboard').mockRejectedValue(new ApiRequestError('x', 500, 'internal_error'))
    render(<MemoryRouter initialEntries={['/errors']}><ErrorsPage /></MemoryRouter>)
    await screen.findByRole('region', { name: 'Bạn hay nhầm giới từ' })
    expect(screen.queryByRole('region', { name: 'Tuần này của bạn' })).toBeNull()
  })
})

