// Tuần 14 – màn làm bài /lesson: lượt 5 bài, đúng/sai → thử lại, pending, lỗi mạng, hết bài, lặp bài, bài 404, phím N (API giả, không mạng).
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import { MemoryRouter, Route, Routes, useLocation, useNavigate } from 'react-router-dom'
import { api, ApiRequestError } from '../../src/api/client'
import { COPY } from '../../src/copy/vi'
import { clearLanguageCache } from '../../src/hooks/useLanguageInfo'
import { clearClientState } from '../../src/components/AppLayout'
import {
  END_REASON_TEXT, isRepeat, loadLesson, practiceTopic, recordEntry, saveLesson, sessionErrorTypes, sessionKey, slimAttempt, summarize, type LessonEntry,
} from '../../src/lib/lessonSession'
import { LessonPage } from '../../src/pages/LessonPage'
import type { Attempt, Exercise, RetryAttemptResponse } from '../../src/types'

const DOC = 'gram-en-a1-be-001'

function ex(id: string, type: Exercise['exercise_type'] = 'true_false'): Exercise {
  const prompt = type === 'translate_vi_en' ? { source_vi: `Câu ${id}` } : { statement: `Statement ${id}.` }
  return { exercise_id: id, language_code: 'en', level_code: 'A1', exercise_type: type, document_id: DOC, topic: 'verb be', prompt, review_status: 'approved' }
}

function retryRes(id: string, over: Partial<RetryAttemptResponse> = {}): RetryAttemptResponse {
  return {
    attempt_id: `att-${id}`, exercise_id: id, attempt_index: 1, is_correct: true, score: 1, is_final: true, can_retry: false,
    hint_level: 0, hint_vi: '', explain_vi: 'Giải thích.', error_type: null, lesson_card_path: '',
    solution: { correct_answers: ['Đúng'], explanation: 'She is.', source: {} }, ...over,
  }
}

function LocationProbe() {
  const loc = useLocation()
  return <output data-testid="loc">{loc.pathname + loc.search}</output>
}

function renderAt(path = '/lesson') {
  return render(
    <MemoryRouter initialEntries={[path]}>
      <Routes>
        <Route path="/lesson" element={<><LessonPage /><LocationProbe /></>} />
        <Route path="*" element={<LocationProbe />} />
      </Routes>
    </MemoryRouter>,
  )
}

/** Trả lời bài đúng/sai đang hiện rồi nộp. */
async function answerTrueFalse() {
  fireEvent.click(await screen.findByRole('radio', { name: /Đúng/ }))
  fireEvent.click(screen.getByRole('button', { name: /^Kiểm tra$/ }))
}

const progress = () => screen.getByRole('progressbar', { name: 'Tiến độ lượt học' })

beforeEach(() => {
  clearLanguageCache()
  vi.spyOn(api, 'getMyProfile').mockResolvedValue({ language_code: 'en' } as never)
  let n = 0
  vi.spyOn(api, 'nextExercise').mockImplementation(async () => ex(`ex-${++n}`))
  vi.spyOn(api, 'getExercise').mockImplementation(async (id: string) => ex(id))
  vi.spyOn(api, 'submitRetryAttempt').mockImplementation(async (id: string) => retryRes(id))
  vi.spyOn(api, 'getLanguage').mockResolvedValue({
    language_code: 'en', display_name: 'English', display_name_vi: 'Tiếng Anh', levels: [],
    error_types: [{ id: 'verb_form', name_vi: 'Dạng động từ', description_vi: '', topics: [], example_wrong: '', example_right: '' }],
    lessons: [{ document_id: DOC, title: 'Động từ to be', level: 'A1' }],
  })
})

afterEach(() => { cleanup(); vi.restoreAllMocks() })

describe('Màn làm bài /lesson', () => {
  it('lượt 5 bài: thanh tiến độ, kết quả tại chỗ, nút ở đáy, tổng kết có Luyện 5 câu và về trang Học', async () => {
    renderAt('/lesson')
    for (let i = 1; i <= 5; i++) {
      expect(await screen.findByText(`Statement ex-${i}.`)).toBeTruthy()
      expect(screen.getByRole('heading', { name: `Bài ${i}/5` })).toBeTruthy()
      expect(progress().getAttribute('aria-valuenow')).toBe(String(i - 1))
      expect(screen.getByRole('button', { name: /^Kiểm tra$/ }).parentElement?.className).toContain('lesson-sticky-actions')
      await answerTrueFalse()
      expect(await screen.findByText('Chính xác!')).toBeTruthy()
      // Tối ưu giao diện mục 4: thanh phản hồi xanh + pháo giấy (trang trí, aria-hidden), tiêu đề nảy.
      expect(screen.getByTestId('lesson-feedback').className).toContain('lesson-feedback--correct')
      expect(screen.getByTestId('lesson-feedback').querySelector('.confetti')?.getAttribute('aria-hidden')).toBe('true')
      expect(screen.getByRole('heading', { name: 'Chính xác!' }).className).toContain('result-pop')
      expect(progress().getAttribute('aria-valuenow')).toBe(String(i))
      const next = screen.getByRole('button', { name: i === 5 ? /Xem tổng kết/ : /Tiếp tục/ })
      expect(next.parentElement?.className).toContain('lesson-sticky-actions')
      fireEvent.click(next)
    }
    expect(await screen.findByRole('heading', { name: 'Xong lượt học!' })).toBeTruthy()
    expect(screen.getByText('Đúng 5/5')).toBeTruthy()
    expect(api.nextExercise).toHaveBeenCalledTimes(5)  // không gọi thêm bài thứ 6
    // Bài sau luôn kèm danh sách bài đã làm để máy chủ không chọn lại.
    expect(api.nextExercise).toHaveBeenNthCalledWith(1, { topic: null })
    expect(api.nextExercise).toHaveBeenNthCalledWith(5, { topic: null, exclude: ['ex-1', 'ex-2', 'ex-3', 'ex-4'] })
    expect(screen.getByRole('link', { name: /Luyện 5 câu/ }).getAttribute('href')).toBe(`/practice?topic=${DOC}&size=5`)
    expect(screen.getByRole('link', { name: /Về trang Học/ }).getAttribute('href')).toBe('/learn')
    expect(screen.queryByRole('region', { name: 'Điểm cần luyện thêm' })).toBeNull()  // không có lỗi thì không hiện
  })

  it('E: tổng kết có loại lỗi (tên tiếng Việt), Luyện 5 câu theo mã lỗi và Hỏi gia sư; bài đang chấm không vào danh sách', async () => {
    vi.mocked(api.nextExercise)
      .mockResolvedValueOnce(ex('w1'))
      .mockResolvedValueOnce(ex('w2'))
      .mockResolvedValueOnce(ex('ai-1', 'translate_vi_en'))
      .mockRejectedValueOnce(new ApiRequestError('Hết bài.', 404, 'exercise_not_available'))
    vi.mocked(api.submitRetryAttempt).mockImplementation(async (id: string) => retryRes(id, { is_correct: false, score: 0, error_type: 'verb_form', attempt_index: 3 }))
    vi.spyOn(api, 'submitAttempt').mockRejectedValue(new ApiRequestError('AI bận.', 503, 'llm_unavailable', [{ attempt_id: 'att-p' }] as never))
    vi.spyOn(api, 'regradeAttempt').mockRejectedValue(new ApiRequestError('AI bận.', 503, 'llm_unavailable'))
    renderAt('/lesson')
    for (const id of ['w1', 'w2']) {
      await screen.findByText(`Statement ${id}.`)
      await answerTrueFalse()
      fireEvent.click(await screen.findByRole('button', { name: /Tiếp tục/ }))
    }
    fireEvent.change(await screen.findByRole('textbox'), { target: { value: 'x' } })
    fireEvent.click(screen.getByRole('button', { name: /^Kiểm tra$/ }))
    fireEvent.click(await screen.findByRole('button', { name: /Tiếp tục/ }))

    const box = await screen.findByRole('region', { name: 'Điểm cần luyện thêm' })
    const row = within(box).getByTestId('lesson-error-verb_form')
    expect(row.textContent).toContain('Dạng động từ')
    expect(row.textContent).toContain('2 bài')
    expect(within(row).getByRole('link', { name: 'Luyện 5 câu: Dạng động từ' }).getAttribute('href')).toBe('/practice?error=verb_form&size=5')
    expect(within(row).getByRole('link', { name: 'Hỏi gia sư: Dạng động từ' }).getAttribute('href')).toBe('/chat?attempt=att-w1')
    expect(within(box).getAllByRole('listitem')).toHaveLength(1)
    expect(screen.getByText('1 bài đang chấm')).toBeTruthy()
    expect(screen.getByText('Đúng 0/2')).toBeTruthy()
  })

  it('sai → gợi ý thử lại (submitRetryAttempt), lần cuối chưa đúng thì hiện kết quả, Hỏi gia sư mang attempt', async () => {
    vi.mocked(api.submitRetryAttempt)
      .mockResolvedValueOnce(retryRes('ex-1', { is_correct: false, score: 0, is_final: false, can_retry: true, hint_level: 1, hint_vi: 'Nhìn chủ ngữ nhé.', retries_left: 2 }))
      .mockResolvedValueOnce(retryRes('ex-1', { attempt_index: 2, is_correct: false, score: 0, error_type: 'verb_form' }))
    renderAt('/lesson')
    await answerTrueFalse()
    expect(await screen.findByTestId('retry-hint-banner')).toBeTruthy()
    expect(screen.getByText('Nhìn chủ ngữ nhé.')).toBeTruthy()
    expect(screen.getByRole('region', { name: 'Bài tập' }).className).toContain('lesson-card--wrong')  // mục 4: viền đỏ
    expect(vi.mocked(api.submitRetryAttempt).mock.calls[0][2]).toBe(1)
    await answerTrueFalse()
    expect(await screen.findByText(/Chưa đúng/)).toBeTruthy()
    expect(vi.mocked(api.submitRetryAttempt).mock.calls[1][2]).toBe(2)
    expect(screen.getByTestId('lesson-feedback').className).toContain('lesson-feedback--wrong')
    expect(screen.getByTestId('lesson-feedback').querySelector('.confetti')).toBeNull()  // sai: không pháo giấy
    fireEvent.click(screen.getByRole('button', { name: /Hỏi gia sư về bài này/ }))
    await waitFor(() => expect(screen.getByTestId('loc').textContent).toBe('/chat?attempt=att-ex-1'))
  })

  it('bài chờ AI chấm: hiện "đang chờ chấm" + Chấm lại; tổng kết ghi "đang chấm", không tính chưa đúng', async () => {
    vi.mocked(api.nextExercise)
      .mockResolvedValueOnce(ex('ai-1', 'translate_vi_en'))
      .mockRejectedValueOnce(new ApiRequestError('Hết bài.', 404, 'exercise_not_available'))
    vi.spyOn(api, 'submitAttempt').mockRejectedValue(new ApiRequestError('AI đang bận.', 503, 'llm_unavailable', [{ attempt_id: 'att-p' }] as never))
    const regrade = vi.spyOn(api, 'regradeAttempt').mockResolvedValue({
      attempt_id: 'att-p', exercise_id: 'ai-1', grading_status: 'pending', graded_by: 'pending', is_correct: null, score: null,
      feedback: {}, error_types: [], answer: {}, created_at: '2026-12-13T00:00:00Z',
    } as Attempt)
    renderAt('/lesson')
    fireEvent.change(await screen.findByRole('textbox'), { target: { value: 'She is happy.' } })
    fireEvent.click(screen.getByRole('button', { name: /^Kiểm tra$/ }))
    expect(await screen.findByText('Bài đã được lưu, đang chờ chấm')).toBeTruthy()
    fireEvent.click(screen.getByRole('button', { name: /Chấm lại/ }))
    await waitFor(() => expect(regrade).toHaveBeenCalledWith('att-p'))
    fireEvent.click(await screen.findByRole('button', { name: /Tiếp tục/ }))
    expect(await screen.findByText('1 bài đang chấm')).toBeTruthy()
    expect(screen.queryByText(/^Đúng /)).toBeNull()  // không có bài đã chấm → không ghi "Đúng 0/0"
    expect(screen.getByText(END_REASON_TEXT.no_more)).toBeTruthy()
  })

  it('lỗi mạng khi tải bài: báo lỗi, bấm Thử lại thì tải được', async () => {
    vi.mocked(api.nextExercise)
      .mockRejectedValueOnce(new ApiRequestError('Không kết nối được máy chủ.', 0, 'network_error'))
      .mockResolvedValueOnce(ex('ex-ok'))
    renderAt('/lesson')
    expect(await screen.findByRole('alert')).toBeTruthy()
    fireEvent.click(screen.getByRole('button', { name: /Thử lại/ }))
    expect(await screen.findByText('Statement ex-ok.')).toBeTruthy()
  })

  it('không có bài nào ngay từ đầu: báo chưa có bài, có lối về trang Học', async () => {
    vi.mocked(api.nextExercise).mockRejectedValue(new ApiRequestError('Hết bài.', 404, 'exercise_not_available'))
    renderAt('/lesson?topic=gram-en-b1-x')
    expect(await screen.findByText('Chưa có bài phù hợp lúc này')).toBeTruthy()
    expect(api.nextExercise).toHaveBeenCalledWith({ topic: 'gram-en-b1-x' })
    expect(screen.getByRole('link', { name: 'Về trang Học' }).getAttribute('href')).toBe('/learn')
  })

  it('máy chủ trả lại bài vừa làm: dừng sớm, nói rõ, không lặp bài', async () => {
    vi.mocked(api.nextExercise).mockResolvedValue(ex('same'))
    renderAt('/lesson')
    await answerTrueFalse()
    fireEvent.click(await screen.findByRole('button', { name: /Tiếp tục/ }))
    expect(await screen.findByText(END_REASON_TEXT.repeat)).toBeTruthy()
    expect(screen.getByText('Đúng 1/1')).toBeTruthy()
  })

  it('?exercise=<id>: mở đúng bài bằng getExercise, bài sau do máy chủ chọn', async () => {
    renderAt('/lesson?exercise=plan-7')
    expect(await screen.findByText('Statement plan-7.')).toBeTruthy()
    expect(api.getExercise).toHaveBeenCalledWith('plan-7')
    expect(api.nextExercise).not.toHaveBeenCalled()
    await answerTrueFalse()
    expect(vi.mocked(api.submitRetryAttempt).mock.calls[0][0]).toBe('plan-7')  // nộp đúng bài của bước → bước được tích ở máy chủ
    fireEvent.click(await screen.findByRole('button', { name: /Tiếp tục/ }))
    expect(await screen.findByText('Statement ex-1.')).toBeTruthy()
    expect(api.nextExercise).toHaveBeenCalledWith({ topic: null, exclude: ['plan-7'] })
  })

  it('bài 404: báo không mở được, "Làm bài khác" chuyển sang lượt thường', async () => {
    vi.mocked(api.getExercise).mockRejectedValue(new ApiRequestError('Không tìm thấy bài tập.', 404, 'exercise_not_found'))
    renderAt('/lesson?exercise=gone')
    expect(await screen.findByText('Bài này hiện không mở được')).toBeTruthy()
    fireEvent.click(screen.getByRole('button', { name: 'Làm bài khác' }))
    expect(await screen.findByText('Statement ex-1.')).toBeTruthy()
    expect(screen.getByTestId('loc').textContent).toBe('/lesson')
  })

  it('bài 404 khi đang lọc chủ điểm: "Làm bài khác" giữ chủ điểm', async () => {
    vi.mocked(api.getExercise).mockRejectedValue(new ApiRequestError('Không tìm thấy bài tập.', 404, 'exercise_not_found'))
    renderAt('/lesson?topic=gram-en-a1-be&exercise=gone')
    expect(await screen.findByText('Bài này hiện không mở được')).toBeTruthy()
    fireEvent.click(screen.getByRole('button', { name: 'Làm bài khác' }))
    expect(await screen.findByText('Statement ex-1.')).toBeTruthy()
    expect(screen.getByTestId('loc').textContent).toBe('/lesson?topic=gram-en-a1-be')
    expect(api.nextExercise).toHaveBeenCalledWith({ topic: 'gram-en-a1-be' })
  })

  it('link mở bài sai mã (422) cũng báo "không mở được", không hiện lỗi kỹ thuật', async () => {
    vi.mocked(api.getExercise).mockRejectedValue(new ApiRequestError('Dữ liệu gửi lên không hợp lệ.', 422, 'validation_error'))
    renderAt('/lesson?exercise=khong-hop-le')
    expect(await screen.findByText('Bài này hiện không mở được')).toBeTruthy()
    expect(screen.queryByText(/không hợp lệ/)).toBeNull()
  })

  it('phím N sang bài tiếp; nút thoát về /learn', async () => {
    renderAt('/lesson')
    expect(screen.getByRole('link', { name: 'Thoát lượt học, về trang Học' }).getAttribute('href')).toBe('/learn')
    await answerTrueFalse()
    await screen.findByText('Chính xác!')
    fireEvent.keyDown(window, { key: 'n' })
    expect(await screen.findByText('Statement ex-2.')).toBeTruthy()
  })

  it('đã làm dở thì bấm thoát phải hỏi; "Ở lại" giữ nguyên bài, "Thoát" về /learn', async () => {
    renderAt('/lesson')
    await answerTrueFalse()
    await screen.findByText('Chính xác!')
    const exit = screen.getByRole('button', { name: 'Thoát lượt học' })
    fireEvent.click(exit)
    expect(screen.getByRole('alertdialog', { name: 'Thoát lượt học?' })).toBeTruthy()
    fireEvent.click(screen.getByRole('button', { name: 'Ở lại làm tiếp' }))
    expect(screen.queryByRole('alertdialog')).toBeNull()
    expect(screen.getByText('Chính xác!')).toBeTruthy()
    expect(document.activeElement).toBe(exit)
    fireEvent.click(exit)
    fireEvent.click(screen.getByRole('button', { name: 'Thoát' }))
    expect(screen.getByTestId('loc').textContent).toBe('/learn')
  })

  it('mở thẻ học nhanh ngay trên màn làm bài', async () => {
    const getCard = vi.spyOn(api, 'getLessonCard').mockResolvedValue({
      lesson_id: DOC, level: 'A1', title: 'Động từ to be (thẻ)', explanation_vi: 'I am.', examples: [], memory_tip_vi: '', estimated_minutes: 2,
    })
    renderAt('/lesson')
    await answerTrueFalse()
    fireEvent.click(await screen.findByRole('button', { name: COPY.QUICK_CARD_OPEN }))
    expect(await screen.findByRole('heading', { name: 'Động từ to be (thẻ)' })).toBeTruthy()
    expect(getCard).toHaveBeenCalledWith(DOC)
  })
})

describe('lessonSession (thuần)', () => {
  const att = (id: string, over: Partial<Attempt>): LessonEntry => ({
    exerciseId: id, documentId: id.startsWith('b') ? 'doc-b' : 'doc-a',
    attempt: { attempt_id: `a-${id}`, exercise_id: id, grading_status: 'graded', graded_by: 'rule', is_correct: true, score: 1, feedback: {}, error_types: [], answer: {}, created_at: '', ...over },
  })
  it('đếm đúng / chưa đúng / đang chấm; cập nhật không nhân đôi; chọn chủ điểm luyện', () => {
    let list: LessonEntry[] = []
    list = recordEntry(list, att('a1', {}))
    list = recordEntry(list, att('b1', { is_correct: false, score: 0 }))
    list = recordEntry(list, att('b2', { grading_status: 'pending', is_correct: null, score: null }))
    list = recordEntry(list, att('b1', { is_correct: false, score: 0.5 }))
    expect(summarize(list)).toEqual({ total: 3, correct: 1, notYet: 1, pending: 1 })
    expect(isRepeat(list, 'b1')).toBe(true)
    expect(practiceTopic(list, null)).toBe('doc-b')
    expect(practiceTopic(list, 'doc-x')).toBe('doc-x')
    // Lỗi chỉ lấy từ bài đã chấm chưa đúng; bài đúng và bài đang chấm bỏ qua.
    const withErr = [
      att('x1', { is_correct: false, score: 0, error_types: ['article', 'verb_form'] }),
      att('x2', { is_correct: false, score: 0, error_types: ['article'] }),
      att('x3', { is_correct: true, error_types: ['tense'] }),
      att('x4', { grading_status: 'pending', is_correct: null, score: null, error_types: ['spelling'] }),
    ]
    expect(sessionErrorTypes(withErr)).toEqual([
      { code: 'article', count: 2, attemptId: 'a-x1' }, { code: 'verb_form', count: 1, attemptId: 'a-x1' },
    ])
  })
})

// ---------- Sửa lỗi Tuần 14: chấm lại bài pending ở tổng kết; lưu lượt học khi sang /chat, /practice ----------

const USER = 'u-1'
const pendingAttempt = (over: Partial<Attempt> = {}): Attempt => ({
  attempt_id: 'att-p', exercise_id: 'ai-1', grading_status: 'pending', graded_by: 'pending', is_correct: null, score: null,
  feedback: {}, error_types: [], answer: {}, created_at: '2026-12-13T00:00:00Z', ...over,
})

/** Đi tới tổng kết với 1 bài pending (AI bận khi nộp, rồi hết bài). */
async function reachSummaryWithPending() {
  vi.mocked(api.nextExercise)
    .mockResolvedValueOnce(ex('ai-1', 'translate_vi_en'))
    .mockRejectedValueOnce(new ApiRequestError('Hết bài.', 404, 'exercise_not_available'))
  vi.spyOn(api, 'submitAttempt').mockRejectedValue(new ApiRequestError('AI đang bận.', 503, 'llm_unavailable', [{ attempt_id: 'att-p' }] as never))
  renderAt('/lesson')
  fireEvent.change(await screen.findByRole('textbox'), { target: { value: 'She is happy.' } })
  fireEvent.click(screen.getByRole('button', { name: /^Kiểm tra$/ }))
  fireEvent.click(await screen.findByRole('button', { name: /Tiếp tục/ }))
  expect(await screen.findByText('1 bài đang chấm')).toBeTruthy()
}

describe('Tổng kết: chấm lại bài đang chấm', () => {
  it('nút "Chấm lại" gọi regradeAttempt; chấm xong thì tổng kết cập nhật (đúng/chưa, loại lỗi), câu chữ đúng hành vi thật', async () => {
    const regrade = vi.spyOn(api, 'regradeAttempt').mockResolvedValue(
      pendingAttempt({ grading_status: 'graded', graded_by: 'llm', is_correct: false, score: 0, error_types: ['verb_form'] }))
    await reachSummaryWithPending()
    // Không còn hứa "kết quả sẽ có khi chấm xong" — rời trang thì không ai tự chấm.
    expect(screen.queryByText(/Kết quả sẽ có ở trang Lỗi của tôi khi chấm xong/)).toBeNull()
    expect(screen.getByText(/sẽ không tự chấm khi bạn rời trang này/)).toBeTruthy()
    regrade.mockClear()
    fireEvent.click(screen.getByRole('button', { name: 'Chấm lại 1 bài đang chấm' }))
    await waitFor(() => expect(regrade).toHaveBeenCalledWith('att-p'))
    expect(await screen.findByText('Đã chấm xong.')).toBeTruthy()
    expect(screen.queryByText('1 bài đang chấm')).toBeNull()
    expect(screen.getByText('Đúng 0/1')).toBeTruthy()
    expect(within(screen.getByRole('region', { name: 'Điểm cần luyện thêm' })).getByTestId('lesson-error-verb_form')).toBeTruthy()
  })

  it('chấm lại vẫn chưa được: bài vẫn "đang chấm", báo thử lại sau', async () => {
    vi.spyOn(api, 'regradeAttempt').mockRejectedValue(new ApiRequestError('AI bận.', 503, 'llm_unavailable'))
    await reachSummaryWithPending()
    fireEvent.click(screen.getByRole('button', { name: 'Chấm lại 1 bài đang chấm' }))
    expect(await screen.findByText(/Còn 1 bài chưa chấm được/)).toBeTruthy()
    expect(screen.getByText('1 bài đang chấm')).toBeTruthy()
  })
})

function ChatStub() {
  const navigate = useNavigate()
  return <button type="button" onClick={() => navigate(-1)}>Quay lại</button>
}

function renderWithChat(entry: string | { pathname: string; search?: string; state?: unknown } = '/lesson') {
  return render(
    <MemoryRouter initialEntries={[entry]}>
      <Routes>
        <Route path="/lesson" element={<><LessonPage /><LocationProbe /></>} />
        <Route path="/chat" element={<><ChatStub /><LocationProbe /></>} />
        <Route path="*" element={<LocationProbe />} />
      </Routes>
    </MemoryRouter>,
  )
}

describe('Lượt học được lưu khi sang trang khác', () => {
  beforeEach(() => {
    sessionStorage.clear()
    vi.mocked(api.getMyProfile).mockResolvedValue({ user_id: USER, language_code: 'en' } as never)
  })

  it('bài 3 → Hỏi gia sư → quay lại: về đúng bài 3 với kết quả, tiến độ 3/5, bài sau vẫn loại các bài đã làm; không lưu đáp án', async () => {
    vi.spyOn(api, 'exerciseHistory').mockResolvedValue([{
      attempt_id: 'att-ex-3', exercise_id: 'ex-3', grading_status: 'graded', graded_by: 'rule', is_correct: true, score: 1,
      feedback: { feedback_vi: 'Giải thích.' }, error_types: [], answer: { text: 'Đúng' }, created_at: '2026-12-13T00:00:00Z',
      solution: { correct_answers: ['Đúng'], explanation: 'She is.', source: {} },
    }])
    renderWithChat('/lesson')
    for (let i = 1; i <= 2; i++) {
      await screen.findByText(`Statement ex-${i}.`)
      await answerTrueFalse()
      fireEvent.click(await screen.findByRole('button', { name: /Tiếp tục/ }))
    }
    await screen.findByText('Statement ex-3.')
    await answerTrueFalse()
    expect(await screen.findByText('Chính xác!')).toBeTruthy()
    await waitFor(() => expect(Object.keys(sessionStorage).some((k) => k.includes(USER))).toBe(true))
    const stored = sessionStorage.getItem(Object.keys(sessionStorage).find((k) => k.includes(USER))!)!
    expect(stored).not.toContain('She is.')       // không lưu lời giải
    expect(stored).not.toContain('"text"')         // không lưu đáp án
    fireEvent.click(screen.getByRole('button', { name: /Hỏi gia sư về bài này/ }))
    await waitFor(() => expect(screen.getByTestId('loc').textContent).toBe('/chat?attempt=att-ex-3'))

    fireEvent.click(screen.getByRole('button', { name: 'Quay lại' }))
    expect(await screen.findByRole('heading', { name: 'Bài 3/5' })).toBeTruthy()
    expect(await screen.findByText('Chính xác!')).toBeTruthy()
    expect(screen.getByText('She is.')).toBeTruthy()  // lời giải lấy lại từ lịch sử bài làm
    expect(api.getExercise).toHaveBeenCalledWith('ex-3')
    expect(progress().getAttribute('aria-valuenow')).toBe('3')
    expect(api.nextExercise).toHaveBeenCalledTimes(3)  // không chọn bài mới khi quay lại
    fireEvent.click(screen.getByRole('button', { name: /Tiếp tục/ }))
    expect(await screen.findByText('Statement ex-4.')).toBeTruthy()
    expect(api.nextExercise).toHaveBeenLastCalledWith({ topic: null, exclude: ['ex-1', 'ex-2', 'ex-3'] })
  })

  it('bài pending khi quay lại: vẫn tự chấm lại (regrade), không bị bỏ quên', async () => {
    vi.mocked(api.nextExercise).mockResolvedValueOnce(ex('ai-1', 'translate_vi_en'))
    vi.spyOn(api, 'submitAttempt').mockRejectedValue(new ApiRequestError('AI đang bận.', 503, 'llm_unavailable', [{ attempt_id: 'att-p' }] as never))
    vi.spyOn(api, 'exerciseHistory').mockResolvedValue([pendingAttempt()])
    const regrade = vi.spyOn(api, 'regradeAttempt').mockResolvedValue(pendingAttempt({ grading_status: 'graded', is_correct: true, score: 1 }))
    renderWithChat('/lesson')
    fireEvent.change(await screen.findByRole('textbox'), { target: { value: 'She is happy.' } })
    fireEvent.click(screen.getByRole('button', { name: /^Kiểm tra$/ }))
    expect(await screen.findByText('Bài đã được lưu, đang chờ chấm')).toBeTruthy()
    await waitFor(() => expect(Object.keys(sessionStorage).some((k) => k.includes(USER))).toBe(true))
    cleanup()  // rời trang (sang trang khác), rồi quay lại bằng nút Back
    renderWithChat({ pathname: '/lesson', state: { lessonResume: true } })
    expect(await screen.findByText('Bài đã được lưu, đang chờ chấm')).toBeTruthy()
    expect(api.nextExercise).toHaveBeenCalledTimes(1)
    expect(regrade).not.toHaveBeenCalled()
    fireEvent.click(screen.getByRole('button', { name: /Chấm lại/ }))
    await waitFor(() => expect(regrade).toHaveBeenCalledWith('att-p'))
    expect(await screen.findByText('Chính xác!')).toBeTruthy()
  })

  it('tổng kết được giữ khi quay lại từ /practice; mở mới từ link (không quay lại) thì bắt đầu lượt mới', async () => {
    const key = sessionKey(USER, null, null)
    const graded = pendingAttempt({ attempt_id: 'a1', exercise_id: 'ex-1', grading_status: 'graded', graded_by: 'rule', is_correct: true, score: 1 })
    saveLesson(key, { entries: [{ exerciseId: 'ex-1', documentId: DOC, attempt: graded }], current: null, endReason: 'no_more' })
    renderWithChat({ pathname: '/lesson', state: { lessonResume: true } })
    expect(await screen.findByRole('heading', { name: 'Xong lượt học!' })).toBeTruthy()
    expect(screen.getByText('Đúng 1/1')).toBeTruthy()
    expect(api.nextExercise).not.toHaveBeenCalled()
    cleanup()

    renderWithChat('/lesson')  // link "Bắt đầu lượt 5 bài": không có dấu quay lại
    expect(await screen.findByText('Statement ex-1.')).toBeTruthy()
    expect(screen.getByRole('heading', { name: 'Bài 1/5' })).toBeTruthy()
    await waitFor(() => expect(loadLesson(key)?.endReason ?? null).toBeNull())
  })

  it('mở mới mà bài đầu không tải được: lượt cũ cùng khóa vẫn bị xóa (Back sau đó không hiện tổng kết cũ)', async () => {
    const key = sessionKey(USER, null, null)
    saveLesson(key, { entries: [], current: null, endReason: 'no_more' })
    vi.mocked(api.nextExercise).mockRejectedValue(new ApiRequestError('Hết bài.', 404, 'exercise_not_available'))
    renderWithChat('/lesson')
    expect(await screen.findByText('Chưa có bài phù hợp lúc này')).toBeTruthy()
    await waitFor(() => expect(loadLesson(key)).toBeNull())
  })

  it('bấm thoát hoặc "Về trang Học" thì xóa lượt đã lưu', async () => {
    renderWithChat('/lesson')
    await screen.findByText('Statement ex-1.')
    const key = sessionKey(USER, null, null)
    await waitFor(() => expect(loadLesson(key)).not.toBeNull())
    fireEvent.click(screen.getByRole('link', { name: 'Thoát lượt học, về trang Học' }))
    expect(loadLesson(key)).toBeNull()
    cleanup()

    saveLesson(key, { entries: [], current: null, endReason: 'no_more' })
    renderWithChat({ pathname: '/lesson', state: { lessonResume: true } })
    fireEvent.click(await screen.findByRole('link', { name: /Về trang Học/ }))
    expect(loadLesson(key)).toBeNull()
  })

  it('lưu trữ: sang ngày mới thì bỏ; đăng xuất xóa mọi lượt; chỉ giữ mã + trạng thái chấm; storage lỗi không làm vỡ trang', () => {
    const key = sessionKey(USER, 'gram-x', null)
    const full: Attempt = { ...pendingAttempt({ grading_status: 'graded', is_correct: false, score: 0, error_types: ['verb_form'] }),
      answer: { text: 'She are.' }, feedback: { feedback_vi: 'Xem lại.' }, solution: { correct_answers: ['She is.'], explanation: '', source: {} } }
    saveLesson(key, { entries: [{ exerciseId: 'ai-1', documentId: DOC, attempt: full }], current: null, endReason: null }, '2026-12-13')
    expect(loadLesson(key, '2026-12-14')).toBeNull()
    expect(sessionStorage.getItem(key)).toBeNull()

    saveLesson(key, { entries: [{ exerciseId: 'ai-1', documentId: DOC, attempt: full }], current: null, endReason: null }, '2026-12-13')
    const back = loadLesson(key, '2026-12-13')!
    expect(back.entries[0].attempt).toMatchObject({ attempt_id: 'att-p', is_correct: false, error_types: ['verb_form'], answer: {}, feedback: {}, solution: null })
    expect(slimAttempt(full).answer).toEqual({})

    sessionStorage.setItem('other', 'x')
    saveLesson(sessionKey('u-2', null, null), { entries: [], current: null, endReason: 'no_more' })
    clearClientState()
    expect(Object.keys(sessionStorage)).toEqual(['other'])

    sessionStorage.setItem(key, '{hỏng')
    expect(loadLesson(key)).toBeNull()
    const spy = vi.spyOn(Storage.prototype, 'setItem').mockImplementation(() => { throw new Error('QuotaExceededError') })
    expect(() => saveLesson(key, { entries: [], current: null, endReason: null })).not.toThrow()
    spy.mockRestore()
  })
})

describe('Hoàn thiện: thử lại giữa chừng và tên loại lỗi', () => {
  beforeEach(() => {
    sessionStorage.clear()
    vi.mocked(api.getMyProfile).mockResolvedValue({ user_id: USER, language_code: 'en' } as never)
  })

  it('tải lại trang giữa luồng thử lại: giữ gợi ý và lần thử kế tiếp (không được thêm lượt thử), không lưu đáp án', async () => {
    vi.mocked(api.submitRetryAttempt)
      .mockResolvedValueOnce(retryRes('ex-1', { is_correct: false, score: 0, is_final: false, can_retry: true, hint_level: 1, hint_vi: 'Nhìn chủ ngữ nhé.', retries_left: 2 }))
      .mockResolvedValueOnce(retryRes('ex-1', { attempt_index: 2 }))
    renderWithChat('/lesson')
    await answerTrueFalse()
    expect(await screen.findByText('Nhìn chủ ngữ nhé.')).toBeTruthy()
    await waitFor(() => expect(sessionStorage.getItem(sessionKey(USER, null, null)) ?? '').toContain('Nhìn chủ ngữ nhé.'))
    expect(sessionStorage.getItem(sessionKey(USER, null, null))).not.toContain('"text"')
    cleanup()

    renderWithChat({ pathname: '/lesson', state: { lessonResume: true } })
    expect(await screen.findByText('Nhìn chủ ngữ nhé.')).toBeTruthy()
    expect(screen.getByRole('heading', { name: 'Bài 1/5' })).toBeTruthy()
    await answerTrueFalse()
    expect(await screen.findByText('Chính xác!')).toBeTruthy()
    expect(vi.mocked(api.submitRetryAttempt).mock.calls.at(-1)![2]).toBe(2)  // lần thử 2, không quay về 1
  })

  it('mã lỗi ngoài bảng phân loại (dữ liệu cũ, vd. "grammar") hiện tên tiếng Việt, không hiện mã thô', async () => {
    vi.mocked(api.nextExercise)
      .mockResolvedValueOnce(ex('g1'))
      .mockRejectedValueOnce(new ApiRequestError('Hết bài.', 404, 'exercise_not_available'))
    vi.mocked(api.submitRetryAttempt).mockResolvedValue(retryRes('g1', { is_correct: false, score: 0, error_type: 'grammar', attempt_index: 3 }))
    renderAt('/lesson')
    await answerTrueFalse()
    expect(await screen.findByText('Ngữ pháp')).toBeTruthy()  // chip ở kết quả bài
    fireEvent.click(screen.getByRole('button', { name: /Tiếp tục/ }))
    const row = await screen.findByTestId('lesson-error-grammar')
    expect(row.textContent).toContain('Ngữ pháp')
    expect(row.textContent).not.toMatch(/grammar/)
    expect(within(row).getByRole('link', { name: 'Luyện 5 câu: Ngữ pháp' })).toBeTruthy()
  })
})
