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
  attempt_id: 'att1', paper_id: 'a2', title: 'Đề a2', level_code: 'A2', duration_minutes: 20, status: 'in_progress', kind: 'full',
  started_at: '2026-12-15T00:00:00Z', completed_at: null, deadline_at: null, server_now: '2026-12-15T00:00:00Z', can_retry: true,
  time_up: false, elapsed_seconds: null, previous: null, answers: {}, result: null,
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
  vi.spyOn(api, 'retryIncorrectExam').mockResolvedValue({ ...TAKING, attempt_id: 'att3', kind: 'review' })
  localStorage.clear()
})
afterEach(() => { cleanup(); vi.restoreAllMocks(); vi.useRealTimers() })

describe('/exams — chọn đề', () => {
  it('mặc định hiện tất cả đề mọi bậc; ô bậc chỉ để lọc, bấm "Tất cả" thì hiện lại hết', async () => {
    show('/exams')
    expect(await screen.findByText('Đề a2')).toBeTruthy()
    expect(screen.getByText('Đề a1')).toBeTruthy()
    expect(screen.getByText('Đề b1')).toBeTruthy()
    expect(screen.getByRole('button', { name: /^Tất cả/ }).getAttribute('aria-pressed')).toBe('true')
    // Ô bậc của người học có ghi "bậc của bạn"; đề gom theo bậc, mỗi bậc một tiêu đề.
    expect(screen.getByRole('button', { name: 'A2, bậc của bạn, 1 đề' })).toBeTruthy()
    expect(screen.getByRole('button', { name: 'B1, 1 đề' })).toBeTruthy()
    expect(screen.getAllByRole('heading', { level: 2 }).map((h) => h.textContent)).toEqual(['Bậc A1', 'Bậc A2', 'Bậc B1'])
    const b1 = screen.getByRole('region', { name: 'Bậc B1' })
    expect(within(b1).getByRole('heading', { level: 3 }).textContent).toBe('Đề b1')
    press(/^B1/)
    expect(screen.queryByText('Đề a2')).toBeNull()
    expect(screen.getByText('Đề b1')).toBeTruthy()
    expect(screen.getByText('Điểm cao nhất: 2/3')).toBeTruthy()
    expect(screen.getByRole('button', { name: 'Làm lại: Đề b1' })).toBeTruthy()
    expect(loc()).toBe('/exams?level=B1')
    press(/^Tất cả/)
    expect(screen.getByText('Đề a1')).toBeTruthy()
    expect(loc()).toBe('/exams')
  })

  it('người học bậc nào cũng thấy và mở được đề bậc khác', async () => {
    vi.mocked(api.getMyProfile).mockResolvedValue({ current_level_code: 'A1' } as never)
    vi.mocked(api.listExams).mockResolvedValue([paper('b1', 'B1'), paper('a2', 'A2')])
    show('/exams')
    const cards = await screen.findAllByRole('heading', { level: 3 })
    expect(cards.map((h) => h.textContent)).toEqual(['Đề a2', 'Đề b1']) // xếp theo bậc
    expect(screen.getByRole('button', { name: 'A1, bậc của bạn, 0 đề' })).toBeTruthy()
    expect(screen.queryByRole('region', { name: 'Bậc A1' })).toBeNull() // "Tất cả" bỏ qua bậc chưa có đề
    fireEvent.click(screen.getByRole('button', { name: 'Bắt đầu: Đề b1' }))
    await waitFor(() => expect(loc()).toBe('/exams/att1'))
    expect(api.startExam).toHaveBeenCalledWith('b1')
  })

  it('Bắt đầu tạo lượt làm và mở trang làm bài', async () => {
    show('/exams')
    fireEvent.click(await screen.findByRole('button', { name: 'Bắt đầu: Đề a2' }))
    await waitFor(() => expect(loc()).toBe('/exams/att1'))
    expect(api.startExam).toHaveBeenCalledWith('a2')
  })

  it('chưa có đề nào, bậc chưa có đề, hoặc lỗi mạng đều có lời báo rõ', async () => {
    vi.mocked(api.listExams).mockResolvedValue([])
    show('/exams')
    expect(await screen.findByText('Chưa có đề nào. Bạn quay lại sau nhé!')).toBeTruthy()
    press(/^A2/)
    expect(screen.getByText(/Chưa có đề A2/)).toBeTruthy()
    cleanup()
    vi.mocked(api.listExams).mockRejectedValue(new ApiRequestError('x', 0, 'network_error'))
    show('/exams')
    expect((await screen.findByRole('alert')).textContent).toContain('Không thể kết nối')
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

describe('Luyện đề — thi thử có giờ, danh sách câu, đánh dấu', () => {
  it('đề có số phút: có nút Thi thử, gửi timed=true', async () => {
    vi.mocked(api.listExams).mockResolvedValue([paper('a2', 'A2', { duration_minutes: 20 })])
    show('/exams')
    fireEvent.click(await screen.findByRole('button', { name: 'Thi thử 20 phút: Đề a2' }))
    await waitFor(() => expect(loc()).toBe('/exams/att1'))
    expect(api.startExam).toHaveBeenCalledWith('a2', true)
  })

  it('đề không có số phút hoặc đang làm dở thì không có nút Thi thử', async () => {
    vi.mocked(api.listExams).mockResolvedValue([paper('a2', 'A2', { duration_minutes: 20, in_progress_attempt_id: 'att1', in_progress_deadline_at: '2026-12-15T00:20:00Z' })])
    show('/exams')
    expect(await screen.findByText('Đang thi thử, đồng hồ vẫn chạy')).toBeTruthy()
    expect(screen.queryByRole('button', { name: /Thi thử/ })).toBeNull()
  })

  it('đồng hồ đếm ngược theo giờ máy chủ, không theo đồng hồ máy người học', async () => {
    const serverNow = new Date(Date.now() - 3_600_000).toISOString() // máy người học chạy nhanh 1 giờ
    const deadline = new Date(Date.now() - 3_600_000 + 10 * 60_000).toISOString()
    vi.mocked(api.getExamAttempt).mockResolvedValue({ ...TAKING, deadline_at: deadline, server_now: serverNow })
    show('/exams/att1')
    const timer = await screen.findByRole('timer', { name: 'Thời gian còn lại' })
    expect(timer.textContent).toMatch(/^(10:00|09:5\d)$/)
    expect(api.submitExam).not.toHaveBeenCalled()
  })

  it('hết giờ thì tự nộp với câu trả lời đang có, không hỏi lại', async () => {
    const now = new Date().toISOString()
    vi.mocked(api.getExamAttempt).mockResolvedValue({ ...TAKING, answers: { q1: 'is' }, deadline_at: now, server_now: now })
    show('/exams/att1')
    await waitFor(() => expect(api.submitExam).toHaveBeenCalledWith('att1', { q1: 'is' }))
    expect(await screen.findByText('Bạn làm đúng 1/3 câu')).toBeTruthy()
    expect(screen.queryByRole('alertdialog')).toBeNull()
  })

  it('lưu nháp bị báo hết giờ thì tải lại bài để hiện kết quả', async () => {
    show('/exams/att1')
    await screen.findByText('Câu 1/3')
    vi.mocked(api.saveExamAnswers).mockRejectedValueOnce(new ApiRequestError('x', 409, 'exam_time_up'))
    vi.mocked(api.getExamAttempt).mockResolvedValue({ ...DONE, time_up: true })
    press('is'); press('Thoát')
    expect(await screen.findByText('Hết giờ: bài được nộp tự động với các câu đã lưu.')).toBeTruthy()
  })

  it('danh sách câu: nhảy tới câu bất kỳ, thấy câu đã trả lời và câu đánh dấu', async () => {
    show('/exams/att1')
    await screen.findByText('Câu 1/3')
    press('is')
    press('Đánh dấu xem lại')
    expect(screen.getByRole('button', { name: 'Đánh dấu xem lại' }).getAttribute('aria-pressed')).toBe('true')
    const toggle = screen.getByRole('button', { name: 'Danh sách câu (1/3 đã trả lời)' })
    expect(toggle.getAttribute('aria-expanded')).toBe('false')
    fireEvent.click(toggle)
    expect(toggle.getAttribute('aria-expanded')).toBe('true')
    const map = screen.getByRole('navigation', { name: 'Danh sách câu' })
    expect(within(map).getByRole('button', { name: 'Câu 1, đã trả lời, đang đánh dấu' }).getAttribute('aria-current')).toBe('step')
    fireEvent.click(within(map).getByRole('button', { name: 'Câu 3, chưa trả lời' }))
    expect(screen.getByText('Câu 3/3')).toBeTruthy()
    // Màn hẹp: nhảy câu xong thì sơ đồ thu lại (màn rộng luôn hiện bằng CSS).
    expect(screen.getByRole('button', { name: 'Danh sách câu (1/3 đã trả lời)' }).getAttribute('aria-expanded')).toBe('false')
  })

  it('nộp khi còn câu đánh dấu: hỏi trước và đưa về câu đã đánh dấu', async () => {
    vi.mocked(api.getExamAttempt).mockResolvedValue({ ...TAKING, answers: { q1: 'is', q2: 'are', q3: 'went' } })
    show('/exams/att1')
    await screen.findByText('Câu 1/3')
    press('Câu tiếp theo'); press('Đánh dấu xem lại'); press('Câu tiếp theo'); press('Nộp bài')
    expect(within(screen.getByRole('alertdialog')).getByText('Bạn đang đánh dấu 1 câu để xem lại.')).toBeTruthy()
    press('Xem câu đã đánh dấu')
    expect(screen.getByText('Câu 2/3')).toBeTruthy()
    expect(localStorage.getItem('alt_exam_flags_att1')).toBe('["q2"]') // tải lại trang vẫn còn dấu
    press('Danh sách câu (3/3 đã trả lời)'); press('Nộp bài ngay'); press('Vẫn nộp')
    await waitFor(() => expect(api.submitExam).toHaveBeenCalled())
    await screen.findByText('Bạn làm đúng 1/3 câu')
    expect(localStorage.getItem('alt_exam_flags_att1')).toBeNull()
  })
})

describe('Luyện đề — kết quả và ôn tập', () => {
  const RICH: ExamAttempt = {
    ...DONE, elapsed_seconds: 125, previous: { score: 0, max_score: 3, completed_at: '2026-12-14T00:00:00Z' },
    result: { ...DONE.result!, review_topics: [{ topic: 'to be', correct: 1, total: 3, percent: 33.3, lesson_id: 'gram-en-a1-be-001', lesson_name: 'Động từ to be' }] },
  }

  it('hiện thời gian làm, so với lần trước, lối sang bài học; vẫn không có chữ "sai/kém/yếu"', async () => {
    vi.mocked(api.getExamAttempt).mockResolvedValue(RICH)
    const { container } = show('/exams/att1')
    expect(await screen.findByText('Thời gian làm bài: 2 phút 5 giây')).toBeTruthy()
    expect(screen.getByText(/Lần trước: 0\/3\. Hơn lần trước 1 câu đúng\./)).toBeTruthy()
    expect(screen.getByRole('link', { name: 'Học bài: Động từ to be' }).getAttribute('href')).toBe('/lesson?topic=gram-en-a1-be-001')
    expect(container.textContent).not.toMatch(NO_WRONG_WORD)
  })

  it('lọc chỉ xem câu chưa đúng', async () => {
    vi.mocked(api.getExamAttempt).mockResolvedValue(RICH)
    show('/exams/att1')
    await screen.findByText('Xem lại từng câu')
    expect(screen.getAllByText(/^Câu \d: Câu hỏi/)).toHaveLength(3)
    fireEvent.click(screen.getByRole('checkbox', { name: 'Chỉ xem câu chưa đúng' }))
    expect(screen.getAllByText(/^Câu \d: Câu hỏi/)).toHaveLength(2)
  })

  it('làm lại các câu chưa đúng mở lượt mới', async () => {
    vi.mocked(api.getExamAttempt).mockResolvedValue(DONE)
    show('/exams/att1')
    fireEvent.click(await screen.findByRole('button', { name: 'Làm lại 2 câu chưa đúng' }))
    await waitFor(() => expect(loc()).toBe('/exams/att3'))
    expect(api.retryIncorrectExam).toHaveBeenCalledWith('att1')
  })

  it('đúng hết thì không có nút làm lại câu chưa đúng', async () => {
    vi.mocked(api.getExamAttempt).mockResolvedValue({ ...DONE, result: { ...DONE.result!, score: 3 } })
    show('/exams/att1')
    await screen.findByText('Bạn làm đúng 3/3 câu')
    expect(screen.queryByRole('button', { name: /câu chưa đúng/ })).toBeNull()
    expect(screen.getByRole('button', { name: 'Làm lại đề này' })).toBeTruthy()
  })
})

describe('Luyện đề — phòng thi: đoạn văn hiện một lần, chia Phần', () => {
  const STORY = 'Hugo is a student. He has English class on Friday.\n\nHe takes the train to work.'
  const CLOZE = 'Sunee and Chet (16) ___ married. They live (17) ___ an apartment.'
  const read = (q: string) => `Read the text.\n\n${STORY}\n\nQuestion: ${q}`
  const gap = (n: number) => `Read the text.\n\n${CLOZE}\n\nChoose the correct word for space (${n}).`
  const mcq = (id: string, prompt: string, options: string[]) => ({ question_id: id, position: Number(id.slice(1)), question_type: 'mcq' as const, prompt, options })
  const PAPER: ExamAttempt = {
    ...TAKING,
    questions: [
      mcq('q1', 'His name ___ Matt.', ['is', 'are']),
      mcq('q2', read('When does Hugo have class?'), ['On Monday', 'On Friday']),
      mcq('q3', read('How does Hugo go to work?'), ['By bus', 'By train']),
      mcq('q4', gap(16), ['are', 'am']),
      mcq('q5', gap(17), ['in', 'of']),
    ],
  }

  it('câu đọc hiểu chỉ hiện câu hỏi, đoạn văn hiện một lần; điền từ tô sáng đúng chỗ trống đang hỏi', async () => {
    vi.mocked(api.getExamAttempt).mockResolvedValue(PAPER)
    const { container } = show('/exams/att1')
    expect(await screen.findByText('Phần 1 · Câu hỏi ngắn · Câu 1')).toBeTruthy()
    expect(screen.queryByRole('heading', { name: 'Đoạn văn' })).toBeNull()
    press('is'); press('Câu tiếp theo')

    expect(screen.getByText('Phần 2 · Đọc hiểu · Câu 2–3')).toBeTruthy()
    expect(screen.getByRole('heading', { level: 1 }).textContent).toBe('When does Hugo have class?')
    expect(screen.getByRole('heading', { name: 'Đoạn văn' })).toBeTruthy()
    expect(screen.getAllByText(/Hugo is a student/)).toHaveLength(1)
    expect(screen.getByText('Read the text.')).toBeTruthy()
    press('On Friday') // chữ A/B/C/D chỉ để nhìn, không lẫn vào tên nút
    expect(screen.getByRole('button', { name: 'On Friday' }).getAttribute('aria-pressed')).toBe('true')

    // Màn hẹp: thu gọn đoạn văn, qua câu sau vẫn giữ thu gọn.
    press('Thu gọn')
    press('Câu tiếp theo')
    expect(screen.getByRole('heading', { level: 1 }).textContent).toBe('How does Hugo go to work?')
    expect(screen.getByRole('button', { name: 'Xem đoạn văn' }).getAttribute('aria-expanded')).toBe('false')

    const map = screen.getByRole('navigation', { name: 'Danh sách câu' })
    expect(within(map).getByText('Phần 3 · Đọc và điền từ')).toBeTruthy()
    fireEvent.click(within(map).getByRole('button', { name: 'Câu 4, chưa trả lời' }))
    expect(screen.getByText('Phần 3 · Đọc và điền từ · Câu 4–5')).toBeTruthy()
    expect(container.querySelector('mark.is-current')?.textContent).toBe('(16) ___')
    expect(container.querySelector('mark.is-current')?.getAttribute('aria-label')).toBe('Chỗ trống 16, câu đang làm')
    press('are'); press('Câu tiếp theo')
    expect(container.querySelector('mark.is-current')?.textContent).toBe('(17) ___')
    expect(container.querySelectorAll('mark')).toHaveLength(1)
    expect(container.textContent).not.toMatch(NO_WRONG_WORD)
  })

  it('đề không có đoạn văn: không ghi Phần, không có khung đoạn văn', async () => {
    show('/exams/att1')
    await screen.findByText('Câu 1/3')
    expect(screen.queryByText(/^Phần \d/)).toBeNull()
    expect(screen.queryByRole('heading', { name: 'Đoạn văn' })).toBeNull()
    expect(screen.getByText('Luyện tự do · gợi ý 20 phút')).toBeTruthy()
  })

  it('kết quả: điểm theo từng Phần, xem lại theo Phần, đoạn văn chỉ hiện một lần', async () => {
    const review = PAPER.questions!.map((q, k) => ({
      question_id: q.question_id, position: q.position, prompt: q.prompt, options: q.options, answer: q.options[k === 2 ? 0 : 1],
      correct_answers: [q.options[1]], is_correct: k !== 2, explanation: '', topic: '',
    }))
    vi.mocked(api.getExamAttempt).mockResolvedValue({
      ...DONE, result: { score: 4, max_score: 5, percent: 80, review_topics: [], review },
    })
    const { container } = show('/exams/att1')
    const parts = await screen.findByRole('heading', { name: 'Kết quả từng phần' })
    const box = parts.parentElement!
    expect(within(box).getAllByText(/^Phần \d · /).map((e) => e.textContent)).toEqual([
      'Phần 1 · Câu hỏi ngắn · Câu 1', 'Phần 2 · Đọc hiểu · Câu 2–3', 'Phần 3 · Đọc và điền từ · Câu 4–5',
    ])
    expect(within(box).getByText('1/2')).toBeTruthy()
    expect(screen.getAllByText(/Hugo is a student/)).toHaveLength(1)
    expect(screen.getByText('Câu 2: When does Hugo have class?')).toBeTruthy()
    fireEvent.click(screen.getByRole('checkbox', { name: 'Chỉ xem câu chưa đúng' }))
    expect(screen.getAllByText(/^Câu \d: /).map((e) => e.textContent)).toEqual(['Câu 3: How does Hugo go to work?'])
    expect(screen.queryByText(/Sunee and Chet/)).toBeNull() // Phần không còn câu nào thì ẩn cả đoạn văn
    expect(container.textContent).not.toMatch(NO_WRONG_WORD)
  })
})

describe('chữ gạch chân trong đề', () => {
  it('phương án và câu hỏi hiện gạch chân thật, gửi đi đúng chữ gốc; thẻ khác hiện nguyên văn', async () => {
    const options = ['h<u>a</u>t', 'n<u>a</u>me', '<b>x</b>']
    vi.mocked(api.getExamAttempt).mockResolvedValue({ ...TAKING, questions: [{ question_id: 'q1', position: 1, question_type: 'mcq', prompt: 'My brother <u>go</u> home.', options }] })
    show('/exams/att1')
    const heading = await screen.findByRole('heading', { level: 1 })
    expect(heading.textContent).toBe('My brother go home.')
    expect(heading.querySelector('u')?.textContent).toBe('go')
    const name = screen.getByText((_, el) => el?.tagName === 'STRONG' && el.textContent === 'name')
    expect(name.querySelector('u')?.textContent).toBe('a')
    expect(screen.getByText('<b>x</b>')).toBeTruthy()
    fireEvent.click(name.closest('button')!)
    press('Nộp bài')
    await waitFor(() => expect(api.submitExam).toHaveBeenCalledWith('att1', { q1: 'n<u>a</u>me' }))
  })
})
