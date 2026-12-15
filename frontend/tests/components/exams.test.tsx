// Luyện đề: người học tự chọn bậc, làm từng câu, lưu nháp, nộp khi còn câu trống phải hỏi, kết quả và làm lại (API giả, không mạng).
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import { MemoryRouter, Route, Routes, useLocation } from 'react-router-dom'
import { api, ApiRequestError } from '../../src/api/client'
import { ExamAttemptPage } from '../../src/pages/ExamAttemptPage'
import { ExamsPage } from '../../src/pages/ExamsPage'
import type { ExamAttempt, ExamPaper } from '../../src/types'

const NO_WRONG_WORD = /(?<![\p{L}\p{N}_])(sai|kém|yếu)(?![\p{L}\p{N}_])/iu

const paper = (id: string, level: string, extra: Partial<ExamPaper> = {}): ExamPaper => ({
  paper_id: id, title: `Đề ${id}`, level_code: level, source: '', duration_minutes: null, question_count: 3,
  best_score: null, times_done: 0, in_progress_attempt_id: null, ...extra,
})

const TAKING: ExamAttempt = {
  attempt_id: 'att1', paper_id: 'a2', title: 'Đề a2', level_code: 'A2', duration_minutes: 20, status: 'in_progress',
  started_at: '2026-12-15T00:00:00Z', completed_at: null, can_retry: true, answers: {}, result: null,
  questions: [
    { question_id: 'q1', position: 1, question_type: 'mcq', prompt: 'She ___ a student.', options: ['is', 'are'] },
    { question_id: 'q2', position: 2, question_type: 'fill', prompt: 'They ___ ready.', options: [] },
    { question_id: 'q3', position: 3, question_type: 'mcq', prompt: 'He ___ home.', options: ['went', 'goed'] },
  ],
}

const item = (n: number, ok: boolean, answer: string | null) => ({
  question_id: `q${n}`, position: n, prompt: `Câu hỏi ${n}`, options: [], answer, correct_answers: ['are', "'re"], is_correct: ok, explanation: 'Vì they', topic: 'to be',
})
const DONE: ExamAttempt = {
  ...TAKING, status: 'completed', completed_at: '2026-12-15T00:10:00Z', questions: null,
  result: { score: 1, max_score: 3, percent: 33.3, review_topics: [{ topic: 'to be', correct: 1, total: 3, percent: 33.3 }], review: [item(1, true, 'are'), item(2, false, 'is'), item(3, false, null)] },
}

const loc = () => screen.getByTestId('loc').textContent
function Loc() { const l = useLocation(); return <output data-testid="loc">{l.pathname + l.search}</output> }
function show(path: string) {
  return render(
    <MemoryRouter initialEntries={[path]}><Loc />
      <Routes><Route path="/exams" element={<ExamsPage />} /><Route path="/exams/:attemptId" element={<ExamAttemptPage />} /></Routes>
    </MemoryRouter>)
}
const press = (name: string | RegExp) => fireEvent.click(screen.getByRole('button', { name }))

beforeEach(() => {
  window.scrollTo = vi.fn() as never
  vi.spyOn(api, 'getMyProfile').mockResolvedValue({ current_level_code: 'A2' } as never)
  vi.spyOn(api, 'listExams').mockResolvedValue([paper('a1', 'A1'), paper('a2', 'A2'), paper('b1', 'B1', { best_score: 2, times_done: 1 })])
  vi.spyOn(api, 'examHistory').mockResolvedValue([])
  vi.spyOn(api, 'startExam').mockResolvedValue(TAKING)
  vi.spyOn(api, 'getExamAttempt').mockResolvedValue(TAKING)
  vi.spyOn(api, 'saveExamAnswers').mockResolvedValue(undefined as never)
  vi.spyOn(api, 'submitExam').mockResolvedValue(DONE)
})
afterEach(() => { cleanup(); vi.restoreAllMocks() })

describe('/exams — chọn đề', () => {
  it('mở sẵn bậc của người học, bấm bậc khác thì xem được đề bậc đó', async () => {
    show('/exams')
    expect(await screen.findByText('Đề a2')).toBeTruthy()
    expect(screen.queryByText('Đề b1')).toBeNull()
    press(/^B1/)
    expect(screen.getByText('Đề b1')).toBeTruthy()
    expect(screen.getByText('Điểm cao nhất: 2/3')).toBeTruthy()
    expect(screen.getByRole('button', { name: 'Làm lại: Đề b1' })).toBeTruthy()
    expect(loc()).toBe('/exams?level=B1')
  })

  it('Bắt đầu tạo lượt làm và mở trang làm bài', async () => {
    show('/exams')
    fireEvent.click(await screen.findByRole('button', { name: 'Bắt đầu: Đề a2' }))
    await waitFor(() => expect(loc()).toBe('/exams/att1'))
    expect(api.startExam).toHaveBeenCalledWith('a2')
  })

  it('bậc chưa có đề và tài khoản trẻ em đều có lời báo rõ', async () => {
    vi.mocked(api.listExams).mockResolvedValue([])
    show('/exams')
    expect(await screen.findByText(/Chưa có đề A2/)).toBeTruthy()
    cleanup()
    vi.mocked(api.listExams).mockRejectedValue(new ApiRequestError('x', 403, 'exam_not_for_child'))
    show('/exams')
    expect((await screen.findByRole('alert')).textContent).toContain('teen và người lớn')
  })
})

describe('/exams/:id — làm bài', () => {
  it('chọn, điền, quay lại vẫn giữ, nộp đủ câu thì gửi đúng câu trả lời', async () => {
    const { container } = show('/exams/att1')
    expect(await screen.findByText('Câu 1/3')).toBeTruthy()
    press('is'); press('Câu tiếp theo')
    fireEvent.change(screen.getByRole('textbox'), { target: { value: 'are' } })
    press('Câu trước')
    expect(screen.getByRole('button', { name: 'is' }).getAttribute('aria-pressed')).toBe('true')
    press('Câu tiếp theo')
    expect((screen.getByRole('textbox') as HTMLInputElement).value).toBe('are')
    press('Câu tiếp theo'); press('went')
    expect(container.textContent).not.toMatch(NO_WRONG_WORD)
    press('Nộp bài')
    expect(await screen.findByText('Bạn làm đúng 1/3 câu')).toBeTruthy()
    expect(api.submitExam).toHaveBeenCalledWith('att1', { q1: 'is', q2: 'are', q3: 'went' })
  })

  it('còn câu trống: hỏi trước, "Làm câu còn trống" đưa tới đúng câu, "Vẫn nộp" thì nộp', async () => {
    show('/exams/att1')
    await screen.findByText('Câu 1/3')
    press('is'); press('Câu tiếp theo'); press('Bỏ qua câu này'); press('went'); press('Nộp bài')
    expect(within(screen.getByRole('alertdialog')).getByText(/Còn 1 câu chưa trả lời/)).toBeTruthy()
    expect(api.submitExam).not.toHaveBeenCalled()
    press('Làm câu còn trống')
    expect(screen.getByText('Câu 2/3')).toBeTruthy()
    press('Bỏ qua câu này'); press('Nộp bài'); press('Vẫn nộp')
    await waitFor(() => expect(api.submitExam).toHaveBeenCalledWith('att1', { q1: 'is', q3: 'went' }))
  })

  it('mở lại bài dở: còn câu trả lời cũ và tới câu trống đầu tiên', async () => {
    vi.mocked(api.getExamAttempt).mockResolvedValue({ ...TAKING, answers: { q1: 'is' } })
    show('/exams/att1')
    expect(await screen.findByText('Câu 2/3')).toBeTruthy()
    press('Câu trước')
    expect(screen.getByRole('button', { name: 'is' }).getAttribute('aria-pressed')).toBe('true')
  })

  it('Thoát thì lưu trước; chưa lưu được thì hỏi lại', async () => {
    show('/exams/att1')
    await screen.findByText('Câu 1/3')
    vi.mocked(api.saveExamAnswers).mockRejectedValueOnce(new ApiRequestError('x', 0, 'network_error'))
    press('is'); press('Thoát')
    expect(await screen.findByRole('alertdialog')).toBeTruthy()
    expect(loc()).toBe('/exams/att1')
    press('Ở lại')
    fireEvent.click(screen.getByRole('button', { name: 'Thoát' }))
    await waitFor(() => expect(loc()).toBe('/exams?level=A2'))
    expect(api.saveExamAnswers).toHaveBeenLastCalledWith('att1', { q1: 'is' })
  })

  it('nộp bị lỗi mạng: ở lại trang, câu trả lời còn nguyên', async () => {
    vi.mocked(api.getExamAttempt).mockResolvedValue({ ...TAKING, answers: { q1: 'is', q2: 'are', q3: 'went' } })
    vi.mocked(api.submitExam).mockRejectedValueOnce(new ApiRequestError('x', 0, 'network_error'))
    show('/exams/att1')
    await screen.findByText('Câu 1/3')
    press('Câu tiếp theo'); press('Câu tiếp theo'); press('Nộp bài')
    expect((await screen.findByRole('alert')).textContent).toContain('Không thể kết nối')
    expect(screen.getByRole('button', { name: 'went' }).getAttribute('aria-pressed')).toBe('true')
    press('Nộp bài')
    expect(await screen.findByText('Bạn làm đúng 1/3 câu')).toBeTruthy()
  })
})

describe('/exams/:id — kết quả', () => {
  it('có phần nên ôn, đáp án từng câu, làm lại; không có chữ "sai/kém/yếu"', async () => {
    vi.mocked(api.getExamAttempt).mockResolvedValue(DONE)
    const { container } = show('/exams/att1')
    expect(await screen.findByRole('img', { name: 'Đúng 1 trên 3 câu' })).toBeTruthy()
    expect(screen.getByText('Nên ôn trước')).toBeTruthy()
    expect(screen.getAllByText("are hoặc 're")).toHaveLength(3)
    expect(screen.getByText('(bỏ trống)')).toBeTruthy()
    expect(container.textContent).not.toMatch(NO_WRONG_WORD)
    vi.mocked(api.startExam).mockResolvedValue({ ...TAKING, attempt_id: 'att2' })
    press('Làm lại đề này')
    await waitFor(() => expect(loc()).toBe('/exams/att2'))
  })

  it('đề đã ẩn thì không có nút làm lại', async () => {
    vi.mocked(api.getExamAttempt).mockResolvedValue({ ...DONE, can_retry: false })
    show('/exams/att1')
    await screen.findByText('Bạn làm đúng 1/3 câu')
    expect(screen.queryByRole('button', { name: 'Làm lại đề này' })).toBeNull()
  })
})
