// Trang Từ vựng: bộ từ, buổi học (ôn trước → thẻ mới → kiểm tra cuối buổi), làm lại câu chưa đúng, lỗi gõ nhỏ, từ tự lưu (API giả).
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { api, ApiRequestError } from '../../src/api/client'
import { ReviewPage } from '../../src/pages/ReviewPage'
import { VocabPage } from '../../src/pages/VocabPage'
import { VocabSetPage } from '../../src/pages/VocabSetPage'
import { VocabStudyPage } from '../../src/pages/VocabStudyPage'
import { SaveWordButton } from '../../src/components/vocab/SaveWordButton'
import type { VocabAnswerResult, VocabCard, VocabSetSummary, VocabSummary, VocabWordRow } from '../../src/types'

const summary = (over: Partial<VocabSummary> = {}): VocabSummary => ({ total_started: 5, mastered: 1, due_today: 0, daily_new_limit: 5, new_today: 0, ...over })
const travel: VocabSetSummary = { id: 'travel', title_vi: 'Du lịch', kind: 'topic', icon: 'plane', level: 'A1–B1', total: 30, started: 5, mastered: 1, percent: 12 }
const row = (word: string, meaning: string, over: Partial<VocabWordRow> = {}): VocabWordRow => ({
  word, pos: 'noun', level: 'A1', meaning_vi: meaning, common_mistake_vi: '', example: { en: `A ${word}.`, vi: 'Ví dụ.', source: 'topic' },
  status: 'learning', hard: false, own: false, box: 1, due_at: '2026-12-18T00:00:00Z', due_today: false, lapses: 0, ...over,
})
const card = (word: string, meaning: string): VocabCard => ({
  word, ngsl_rank: 1, level: 'A1', level_note: '', pos: 'noun', meaning_vi: meaning, common_mistake_vi: '', examples: [], review_status: 'unreviewed', box: 0, due_at: null, lapses: 0,
})
const graded = (over: Partial<VocabAnswerResult>): VocabAnswerResult => ({ status: 'correct', final: true, counted: true, answer: 'vé', answer_id: '0', word: row('ticket', 'vé'), ...over })

function at(path: string) {
  return render(
    <MemoryRouter initialEntries={[path]}><Routes>
      <Route path="/review" element={<ReviewPage />} />
      <Route path="/vocab" element={<VocabPage />} />
      <Route path="/vocab/study" element={<VocabStudyPage />} />
      <Route path="/vocab/sets/:setId" element={<VocabSetPage />} />
    </Routes></MemoryRouter>,
  )
}

beforeEach(() => {
  vi.spyOn(api, 'vocabHome').mockResolvedValue({ summary: summary({ due_today: 3 }), recent_due: 2, hard: 1, sets: [travel] })
  vi.spyOn(api, 'vocabSummary').mockResolvedValue(summary())
})
afterEach(() => { cleanup(); vi.restoreAllMocks() })

const click = (name: string | RegExp) => fireEvent.click(screen.getByRole('button', { name }))

describe('Trang Từ vựng', () => {
  it('đường dẫn cũ /review?tab=vocab chuyển sang trang Từ vựng; hiện việc ôn hôm nay và bộ từ', async () => {
    at('/review?tab=vocab')
    expect(await screen.findByText('Hôm nay có 3 từ cần ôn')).toBeTruthy()
    expect(screen.getByRole('link', { name: 'Ôn ngay' }).getAttribute('href')).toBe('/vocab/study?mode=review')
    expect(within(screen.getByRole('region', { name: 'Theo chủ đề' })).getByRole('link', { name: /Du lịch/ }).getAttribute('href')).toBe('/vocab/sets/travel')
    expect(screen.getByRole('progressbar', { name: 'Mức thuộc bộ Du lịch' }).getAttribute('aria-valuenow')).toBe('12')
  })

  it('chưa có bộ nào được xem → "đang chuẩn bị", không có nút học', async () => {
    vi.mocked(api.vocabHome).mockResolvedValue({ summary: summary({ total_started: 0 }), recent_due: 0, hard: 0, sets: [] })
    at('/vocab')
    expect(await screen.findByText(/đang được chuẩn bị/)).toBeTruthy()
    expect(screen.queryByRole('link', { name: 'Học từ mới' })).toBeNull()
  })

  it('trang bộ: học tiếp theo số từ còn lại trong ngày; hết hạn mức thì chỉ chỗ đổi', async () => {
    vi.spyOn(api, 'vocabSet').mockResolvedValue({ ...travel, words: [row('ticket', 'vé'), row('map', 'bản đồ', { status: 'new' })] })
    vi.mocked(api.vocabSummary).mockResolvedValue(summary({ new_today: 3 }))
    at('/vocab/sets/travel')
    expect((await screen.findByRole('link', { name: 'Học 2 từ tiếp theo' })).getAttribute('href')).toBe('/vocab/study?mode=learn&set=travel')
    expect(screen.getByRole('link', { name: 'Kiểm tra bộ này' })).toBeTruthy()
    cleanup()
    vi.mocked(api.vocabSummary).mockResolvedValue(summary({ new_today: 5 }))
    at('/vocab/sets/travel')
    expect(await screen.findByRole('link', { name: 'Đổi số từ mới mỗi ngày' })).toBeTruthy()
    expect(screen.queryByRole('link', { name: /từ tiếp theo/ })).toBeNull()
  })

  it('trang bộ: nghĩa chỉ hiện sau khi lật thẻ; tìm không dấu, lọc và đổi sang danh sách', async () => {
    vi.spyOn(api, 'vocabSet').mockResolvedValue({ ...travel, total: 12, started: 6, words: [row('ticket', 'vé'), row('map', 'bản đồ', { status: 'new' })] })
    at('/vocab/sets/travel')
    const card = await screen.findByRole('button', { name: /^map/ })
    expect(screen.getByRole('img', { name: 'Đã xây 1/3 viên gạch, mỗi viên là 5 từ' })).toBeTruthy()
    expect(screen.queryByText('bản đồ')).toBeNull()
    fireEvent.click(card)
    expect(card.getAttribute('aria-expanded')).toBe('true')
    expect(screen.getByText('bản đồ')).toBeTruthy()
    fireEvent.change(screen.getByRole('searchbox', { name: 'Tìm từ hoặc nghĩa' }), { target: { value: 'ban do' } })
    expect(screen.queryByRole('button', { name: /^ticket/ })).toBeNull()
    expect(screen.getByRole('button', { name: /^map/ })).toBeTruthy()
    fireEvent.change(screen.getByRole('searchbox'), { target: { value: 'zzz' } })
    expect(screen.getByRole('status').textContent).toContain('Chưa thấy từ nào khớp')
    fireEvent.change(screen.getByRole('searchbox'), { target: { value: '' } })
    fireEvent.click(screen.getByRole('button', { name: 'Chưa học1' }))
    expect(screen.queryByRole('button', { name: /^ticket/ })).toBeNull()
    click('Danh sách')
    expect(within(screen.getByRole('list', { name: 'Danh sách từ' })).getByText('bản đồ')).toBeTruthy()
    localStorage.removeItem('alt_pref_vocab_list')
  })

  it('bộ đang học dở hiện lời mời học tiếp; chưa học bộ nào thì ẩn', async () => {
    vi.mocked(api.vocabHome).mockResolvedValue({ summary: summary(), recent_due: 0, hard: 0, sets: [{ ...travel, total: 50, started: 7 }] })
    at('/vocab')
    expect((await screen.findByRole('link', { name: /Học tiếp bộ đang dở/ })).getAttribute('href')).toBe('/vocab/sets/travel')
    cleanup()
    vi.mocked(api.vocabHome).mockResolvedValue({ summary: summary(), recent_due: 0, hard: 0, sets: [{ ...travel, total: 50, started: 0 }] })
    at('/vocab')
    await screen.findByRole('link', { name: /Du lịch/ })
    expect(screen.queryByText('Học tiếp bộ đang dở')).toBeNull()
  })

  it('từ của tôi: lọc, thêm từ, bỏ lưu', async () => {
    vi.spyOn(api, 'vocabWords').mockResolvedValue([row('ticket', 'vé', { hard: true }), row('owl', 'con cú', { own: true, status: 'new' })])
    const add = vi.spyOn(api, 'vocabAddWord').mockResolvedValue(row('kite', 'cái diều', { own: true }))
    const remove = vi.spyOn(api, 'vocabRemoveWord').mockResolvedValue(undefined)
    vi.spyOn(window, 'confirm').mockReturnValue(true)
    at('/vocab?tab=mine')
    fireEvent.click(await screen.findByRole('button', { name: 'Hay quên (1)' }))
    expect(screen.getByText('ticket')).toBeTruthy()
    expect(screen.queryByText('owl')).toBeNull()
    click('Tự lưu (1)')
    click('Bỏ lưu từ owl')
    await waitFor(() => expect(remove).toHaveBeenCalledWith('owl'))
    fireEvent.change(screen.getByLabelText('Từ tiếng Anh'), { target: { value: ' kite ' } })
    click('Lưu từ')
    await waitFor(() => expect(add).toHaveBeenCalledWith({ word: 'kite', meaning_vi: '' }))
    expect(await screen.findByText('Đã lưu từ kite.')).toBeTruthy()
  })
})

describe('Buổi học từ vựng', () => {
  it('học từ mới: mời ôn trước, "Để sau" → thẻ → nối từ cuối buổi → tổng kết', async () => {
    vi.mocked(api.vocabSummary).mockResolvedValue(summary({ due_today: 4 }))
    vi.spyOn(api, 'vocabNew').mockResolvedValue([card('ticket', 'vé'), card('map', 'bản đồ')])
    const review = vi.spyOn(api, 'vocabReview').mockResolvedValue({} as never)
    const start = vi.spyOn(api, 'vocabStartQuiz').mockResolvedValue({ quiz_id: 'z', kind: 'check', questions: [
      { id: 'q0', type: 'match', pairs: [{ word: 'ticket', meaning_vi: 'vé' }, { word: 'map', meaning_vi: 'bản đồ' }] }] })
    at('/vocab/study?mode=learn&set=travel')
    expect(await screen.findByText('Ôn 4 từ đã học trước nhé?')).toBeTruthy()
    click('Để sau')
    for (const [word, remembered] of [['ticket', false], ['map', true], ['ticket', true]] as const) {
      await screen.findByText(word)
      click('Xem nghĩa')
      click(remembered ? 'Nhớ rồi' : 'Chưa nhớ')
      await waitFor(() => expect(review).toHaveBeenLastCalledWith(expect.objectContaining({ word, remembered })))
    }
    await screen.findByRole('heading', { name: 'Nối từ với nghĩa' })
    expect(api.vocabNew).toHaveBeenCalledWith(5, 'travel')
    expect(start).toHaveBeenCalledWith({ kind: 'check', words: ['map', 'ticket'] })
    click('ticket'); click('bản đồ')
    expect(screen.getByText('Chưa khớp, bạn thử cặp khác nhé.')).toBeTruthy()
    click('ticket'); click('vé'); click('bản đồ'); click('map'); click('Tiếp tục')
    expect(await screen.findByText(/Bạn vừa học 2 từ mới/)).toBeTruthy()
    expect(screen.getByRole('link', { name: 'Về bộ từ' }).getAttribute('href')).toBe('/vocab/sets/travel')
  })

  it('câu chưa đúng quay lại cuối lượt đến khi đúng; tổng kết chỉ tính lần đầu', async () => {
    vi.spyOn(api, 'vocabStartQuiz').mockResolvedValue({ quiz_id: 'z', kind: 'due', questions: [
      { id: 'q0', type: 'en_vi', text: 'ticket', options: [{ id: '0', text: 'vé' }, { id: '1', text: 'gió' }] },
      { id: 'q1', type: 'cloze', sentence: 'Look at the _____.', sentence_vi: 'Nhìn bản đồ.', hint: 'm _ _' }] })
    const answer = vi.spyOn(api, 'vocabAnswer')
      .mockResolvedValueOnce(graded({ status: 'wrong' }))
      .mockResolvedValueOnce({ status: 'near', final: false, counted: false })
      .mockResolvedValueOnce(graded({ word: row('map', 'bản đồ'), answer_id: null }))
      .mockResolvedValueOnce(graded({ counted: false }))
    at('/vocab/study?mode=review')
    fireEvent.click(await screen.findByRole('button', { name: /gió/ }))
    expect(await screen.findByText('Chưa đúng, mình xem lại nhé.')).toBeTruthy()
    click('Tiếp tục')
    const input = await screen.findByLabelText('Từ tiếng Anh')
    expect(screen.getByText('m _ _')).toBeTruthy()
    fireEvent.change(input, { target: { value: 'mapp' } })
    click('Kiểm tra')
    expect(await screen.findByText(/Gần đúng rồi!/)).toBeTruthy()
    fireEvent.change(input, { target: { value: 'map' } })
    click('Kiểm tra')
    await screen.findByText('Đúng rồi!')
    click('Tiếp tục')
    expect(await screen.findByText('Làm lại câu chưa đúng')).toBeTruthy()
    const texts = within(screen.getByRole('list', { name: 'Các lựa chọn' })).getAllByRole('button').map((b) => b.textContent ?? '')
    fireEvent.keyDown(window, { key: String(texts.findIndex((t) => t.includes('vé')) + 1) })
    await screen.findByText('Đúng rồi!')
    expect(answer).toHaveBeenLastCalledWith('z', 'q0', '0')
    click('Tiếp tục')
    expect(await screen.findByText('Đúng ngay lần đầu 1/2 câu.')).toBeTruthy()
    expect(within(screen.getByRole('region', { name: 'Từ cần để ý' })).getByText('ticket')).toBeTruthy()
  })

  it('máy không có giọng đọc: bấm nghe thì hiện nghĩa để vẫn làm được', async () => {
    vi.spyOn(api, 'vocabStartQuiz').mockResolvedValue({ quiz_id: 'z', kind: 'due', questions: [{ id: 'q0', type: 'listen_type', speak: 'map', text: 'bản đồ' }] })
    at('/vocab/study?mode=review')
    await screen.findByRole('heading', { name: 'Nghe rồi gõ lại từ' })
    expect(screen.queryByText('bản đồ')).toBeNull()
    click('Nghe từ')
    expect(screen.getByText('bản đồ')).toBeTruthy()
  })

  it('lỗi máy chủ: báo lỗi và thử lại đúng bước; hết hạn mức từ mới thì báo rõ', async () => {
    const start = vi.spyOn(api, 'vocabStartQuiz').mockRejectedValueOnce(new ApiRequestError('mất mạng', 0, 'network_error')).mockResolvedValueOnce({ quiz_id: 'z', kind: 'due', questions: [] })
    at('/vocab/study?mode=review')
    fireEvent.click(await screen.findByRole('button', { name: 'Thử lại' }))
    expect(await screen.findByText(/Hiện không có từ nào cần ôn/)).toBeTruthy()
    expect(start).toHaveBeenCalledTimes(2)
    cleanup()
    vi.mocked(api.vocabSummary).mockResolvedValue(summary({ new_today: 5 }))
    vi.spyOn(api, 'vocabNew').mockResolvedValue([])
    at('/vocab/study?mode=learn')
    expect(await screen.findByText(/đã học đủ 5 từ mới/)).toBeTruthy()
  })
})

describe('Lưu từ từ gia sư / gói bài', () => {
  it('từ chưa có nghĩa thì hỏi nghĩa; từ đã có thì coi như đã lưu', async () => {
    const add = vi.spyOn(api, 'vocabAddWord').mockRejectedValueOnce(new ApiRequestError('x', 422, 'vocab_meaning_required')).mockResolvedValueOnce(row('owl', 'con cú'))
    render(<SaveWordButton word="owl" />)
    click('Lưu từ owl vào Từ vựng')
    fireEvent.change(await screen.findByLabelText('Nghĩa tiếng Việt'), { target: { value: 'con cú' } })
    click('Lưu từ')
    expect(await screen.findByText('Đã lưu')).toBeTruthy()
    expect(add).toHaveBeenLastCalledWith({ word: 'owl', meaning_vi: 'con cú' })
    cleanup()
    add.mockRejectedValueOnce(new ApiRequestError('x', 409, 'vocab_word_exists'))
    render(<SaveWordButton word="owl" />)
    click('Lưu từ owl vào Từ vựng')
    expect(await screen.findByText('Đã lưu')).toBeTruthy()
  })
})
