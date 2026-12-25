// Bản gộp mục 7: trang Ôn tập (số thật từ API) và màn làm thẻ ôn (lật thẻ, 3 nút tự đánh giá, lỗi cần ôn do máy chủ chấm).
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { api, ApiRequestError } from '../../src/api/client'
import { ReviewPage } from '../../src/pages/ReviewPage'
import { ReviewSessionPage } from '../../src/pages/ReviewSessionPage'

const row = (word: string, extra = {}) => ({ word, pos: 'noun', level: 'A1', meaning_vi: 'nghĩa', common_mistake_vi: '', example: null, status: 'learning', hard: false, own: false, box: 1, due_at: '2020-01-01T00:00:00Z', due_today: true, lapses: 0, ...extra })
const word = (w: string, extra = {}) => ({ word: w, ngsl_rank: 1, level: 'A1', level_note: '', pos: 'noun', meaning_vi: `nghĩa ${w}`, common_mistake_vi: '', review_status: 'approved', box: 1, due_at: null, lapses: 0,
  examples: [{ id: `x-${w}`, en: `I see a ${w}.`, vi: `Tôi thấy ${w}.`, source: 'topic', review_status: 'approved' }], ...extra })
const EX = { exercise_id: 'm1', language_code: 'en', level_code: 'A1', exercise_type: 'mcq', document_id: 'gram-en-a1-zz', topic: 'llm_topic', prompt: { question: 'I ___ home.', options: ['go', 'went'] }, review_status: 'unreviewed', reason: null }

const show = (el: React.ReactNode) => render(<MemoryRouter>{el}</MemoryRouter>)

beforeEach(() => {
  vi.spyOn(api, 'getMyProfile').mockResolvedValue({ language_code: 'en' } as never)
  vi.spyOn(api, 'getLanguage').mockResolvedValue({ language_code: 'en', levels: [], error_types: [], lessons: [] } as never)
  vi.spyOn(api, 'reviewSummary').mockResolvedValue({ due_today: 1, due_tomorrow: 0, active: 1, completed: 0, daily_cap: 15, due_by_topic: {}, box_counts: [0, 1, 0, 0, 0], box_intervals_days: [1, 2, 4, 8, 16] })
  vi.spyOn(api, 'reviewDue').mockResolvedValue([EX] as never)
  vi.spyOn(api, 'dashboard').mockRejectedValue(new Error('x'))
  vi.spyOn(api, 'vocabWords').mockResolvedValue([row('cat'), row('dog', { box: 2 }), row('sun', { due_today: false, due_at: null, status: 'mastered', box: 5 })] as never)
  vi.spyOn(api, 'vocabDue').mockResolvedValue([word('cat'), word('dog')] as never)
  vi.spyOn(api, 'vocabReview').mockResolvedValue({ word: 'x', box: 1, due_at: null, idempotent_replay: false })
})
afterEach(() => { cleanup(); vi.restoreAllMocks() })

describe('trang Ôn tập', () => {
  it('N thẻ = từ đến hạn + lỗi cần ôn; hộp và danh sách theo dữ liệu thật; không có dữ liệu hôm nay thì ẩn cột', async () => {
    show(<ReviewPage />)
    expect(await screen.findByRole('heading', { name: '3 thẻ đến hạn' })).toBeTruthy()
    expect(screen.getByText('2 từ vựng · 1 lỗi cần ôn')).toBeTruthy()
    expect(screen.getByRole('link', { name: /Ôn ngay/ }).getAttribute('href')).toBe('/review/session')
    const boxes = within(screen.getByRole('region', { name: 'Hộp ôn tập của bạn' })).getAllByRole('listitem').map((li) => li.textContent)
    expect(boxes).toEqual(['1Hộp 11 ngày', '2Hộp 22 ngày', '0Hộp 34 ngày', '0Hộp 48 ngày', '0Hộp 516 ngày', '1Đã thuộc'])
    expect(screen.getAllByText('Bây giờ')).toHaveLength(3)
    expect(screen.queryByRole('complementary')).toBeNull()
    expect(document.body.textContent).not.toMatch(/gram-en|llm_/)
  })

  it('hết thẻ → lời khen và gợi ý luyện thêm; chưa học từ nào thì ẩn hộp', async () => {
    vi.mocked(api.reviewDue).mockResolvedValue([])
    vi.mocked(api.reviewSummary).mockResolvedValue({ due_today: 0, due_tomorrow: 0, active: 0, completed: 0, daily_cap: 15, due_by_topic: {} })
    vi.mocked(api.vocabWords).mockResolvedValue([])
    show(<ReviewPage />)
    expect(await screen.findByText('Hôm nay hết thẻ rồi, giỏi quá!')).toBeTruthy()
    expect(screen.getByRole('link', { name: 'Luyện đề' })).toBeTruthy()
    expect(screen.queryByText('Hộp ôn tập của bạn')).toBeNull()
  })
})

describe('làm thẻ ôn', () => {
  const flip = () => fireEvent.click(screen.getByRole('button', { name: 'Lật thẻ' }))

  it('lật thẻ, ba nút đánh giá đều ghi lịch, thẻ mới luôn úp, rồi tổng kết', async () => {
    vi.mocked(api.reviewDue).mockResolvedValue([])
    show(<ReviewSessionPage />)
    expect(await screen.findByText('cat')).toBeTruthy()
    expect(screen.getByText('1/2')).toBeTruthy()
    expect(screen.queryByText('nghĩa cat')).toBeNull()
    expect(document.activeElement).toBe(screen.getByRole('button', { name: 'Lật thẻ' })) // Enter/Space lật được ngay
    // V2 mục 7b: trước khi lật, mặt sau và nghĩa chưa có trong DOM.
    expect(screen.queryByTestId('flip-back')).toBeNull()
    expect(document.body.textContent).not.toContain('nghĩa cat')
    expect(screen.getByTestId('flip-inner').className).not.toContain('is-flipped')
    flip()
    expect(screen.getByTestId('flip-inner').className).toContain('is-flipped')
    expect(document.activeElement).toBe(screen.getByTestId('flip-back'))
    expect(screen.getByText('nghĩa cat')).toBeTruthy()
    expect(screen.getByText('Tôi thấy cat.')).toBeTruthy()
    fireEvent.click(screen.getByRole('button', { name: 'Gần nhớ' }))
    expect(await screen.findByText('dog')).toBeTruthy()
    expect(screen.queryByText('nghĩa dog')).toBeNull()
    flip()
    fireEvent.keyDown(window, { key: '1' })
    const end = await screen.findByTestId('review-summary')
    expect([...end.querySelectorAll('dd')].map((d) => d.textContent)).toEqual(['0', '1', '1'])
    expect(vi.mocked(api.vocabReview).mock.calls.map(([d]) => [d.word, d.remembered, d.near])).toEqual([['cat', false, true], ['dog', false, false]])
    expect(within(end).getByRole('link', { name: 'Về Ôn tập' }).getAttribute('href')).toBe('/review')
  })

  it('lưu lỗi → ở lại thẻ, báo câu thân thiện, không đếm', async () => {
    vi.mocked(api.vocabReview).mockRejectedValue(new ApiRequestError('llm_x', 500, 'llm_weird'))
    show(<ReviewSessionPage />)
    await screen.findByText('cat')
    flip()
    fireEvent.click(screen.getByRole('button', { name: 'Nhớ rồi' }))
    expect(await screen.findByText(/Chưa làm được, thử lại nhé/)).toBeTruthy()
    expect(screen.getByText('nghĩa cat')).toBeTruthy()
    expect(screen.getByText('1/3')).toBeTruthy()
  })

  it('lỗi cần ôn: máy chủ chấm, báo lên hộp, giữ nhãn Bản thử có chú giải', async () => {
    vi.mocked(api.vocabDue).mockResolvedValue([])
    vi.spyOn(api, 'submitAttempt').mockResolvedValue({ attempt_id: 'r1', exercise_id: 'm1', grading_status: 'graded', graded_by: 'rule', is_correct: true, score: 1, feedback: {}, error_types: [], answer: { text: 'went' }, created_at: '',
      solution: { correct_answers: ['went'], explanation: '', source: {} }, stars_earned: 0, review: { box_before: 1, box: 2, due_at: null, completed: false, lapses: 0 } } as never)
    show(<ReviewSessionPage />)
    fireEvent.click(await screen.findByRole('button', { name: 'Bản thử' }))
    expect(screen.getByText('Nội dung đang chờ kiểm duyệt.')).toBeTruthy()
    fireEvent.click(screen.getByRole('radio', { name: /went/ }))
    fireEvent.click(screen.getByRole('button', { name: /^Kiểm tra$/ }))
    expect(await screen.findByText(/Lên hộp 2\/5/)).toBeTruthy()
    fireEvent.click(screen.getByRole('button', { name: /Thẻ tiếp theo/ }))
    await waitFor(() => expect(screen.getByTestId('review-summary')).toBeTruthy())
  })
})
