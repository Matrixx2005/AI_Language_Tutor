import { afterEach, describe, expect, it, vi } from 'vitest'
import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { api } from '../../src/api/client'
import { ExerciseRunner } from '../../src/components/ExerciseRunner'
import { COPY } from '../../src/copy/vi'
import { clearLanguageCache } from '../../src/hooks/useLanguageInfo'
import { LessonPage } from '../../src/pages/LessonPage'
import { PracticeSetPage } from '../../src/pages/PracticeSetPage'
import type { Exercise } from '../../src/types'

afterEach(() => {
  cleanup()
  vi.restoreAllMocks()
})

function wrap(ui: React.ReactElement, initialEntries = ['/']) {
  return <MemoryRouter initialEntries={initialEntries}>{ui}</MemoryRouter>
}

describe('Tuần 12B — Luồng thử lại, 5 dạng bài mới & Phiên 5 câu', () => {
  it('luồng sai lần 1 (gợi ý 1, chưa lộ đáp án) -> sai lần 2 (gợi ý 2) -> sai lần 3 (lộ đáp án + loại lỗi)', async () => {
    const ex: Exercise = {
      exercise_id: 'ex-retry-1',
      language_code: 'en',
      level_code: 'A1',
      exercise_type: 'true_false',
      document_id: 'gram-en-a1-be-001',
      topic: 'verb be',
      prompt: { statement: 'She is a teacher.' },
      review_status: 'unreviewed',
      reason: { code: 'new_topic', message: 'Bài mới' },
    }
    vi.spyOn(api, 'nextExercise').mockResolvedValue(ex)
    vi.spyOn(api, 'dashboard').mockResolvedValue({ mastery: [], done_today: 0, daily_goal: 5 } as never)
    vi.spyOn(api, 'learnRecommendations').mockResolvedValue({ level: 'A1', recommendations: [], lesson_statuses: {} })
    vi.spyOn(api, 'listKidsTopics').mockResolvedValue({ items: [] })
    vi.spyOn(api, 'todayPlan').mockRejectedValue(new Error('skip'))
    clearLanguageCache()
    vi.spyOn(api, 'getMyProfile').mockResolvedValue({ language_code: 'en' } as never)
    vi.spyOn(api, 'getLanguage').mockResolvedValue({
      language_code: 'en', display_name: 'English', display_name_vi: 'Tiếng Anh',
      levels: [], error_types: [{ id: 'verb_tense', name_vi: 'Thì động từ', description_vi: '', topics: [], example_wrong: '', example_right: '' }],
      lessons: [{ document_id: 'gram-en-a1-be-001', title: 'Động từ to be', level: 'A1' }],
    })

    const retryMock = vi.spyOn(api, 'submitRetryAttempt')
      .mockResolvedValueOnce({
        attempt_id: 'a1', exercise_id: ex.exercise_id, attempt_index: 1, retries_left: 2,
        is_correct: false, score: 0, is_final: false, can_retry: true, hint_level: 1,
        hint_vi: 'Xem lại động từ đi với She nhé.', explain_vi: '', error_type: 'verb_tense',
        lesson_card_path: '/api/v1/lessons/gram-en-a1-be-001/card', solution: null,
      })
      .mockResolvedValueOnce({
        attempt_id: 'a2', exercise_id: ex.exercise_id, attempt_index: 2, retries_left: 1,
        is_correct: false, score: 0, is_final: false, can_retry: true, hint_level: 2,
        hint_vi: 'Với She mình dùng is.', explain_vi: '', error_type: 'verb_tense',
        lesson_card_path: '/api/v1/lessons/gram-en-a1-be-001/card', solution: null,
      })
      .mockResolvedValueOnce({
        attempt_id: 'a3', exercise_id: ex.exercise_id, attempt_index: 3, retries_left: 0,
        is_correct: false, score: 0, is_final: true, can_retry: false, hint_level: 2,
        hint_vi: 'Với She mình dùng is.', explain_vi: 'She đi với is.', error_type: 'verb_tense',
        lesson_card_path: '/api/v1/lessons/gram-en-a1-be-001/card',
        solution: { correct_answers: ['Đúng'], explanation: 'She is a teacher.' },
      })

    render(wrap(<LessonPage />, ['/lesson']))  // Tuần 14: làm bài ở màn /lesson
    await screen.findByText('She is a teacher.')

    // Lần 1: chọn Sai -> nộp -> thấy gợi ý cấp 1, còn 2 lần, chưa lộ đáp án
    fireEvent.click(screen.getByRole('radio', { name: /Sai/ }))
    fireEvent.click(screen.getByRole('button', { name: /^Kiểm tra$/ }))
    expect(await screen.findByText('Xem lại động từ đi với She nhé.')).toBeTruthy()
    expect(screen.getByText(COPY.RETRY_LEFT(2))).toBeTruthy()
    expect(screen.queryByTestId('solution')).toBeNull()

    // Bấm Thử lại rồi nộp lần 2 -> gợi ý cấp 2, còn 1 lần
    fireEvent.click(screen.getByRole('button', { name: COPY.RETRY_BTN }))
    fireEvent.click(screen.getByRole('button', { name: /^Kiểm tra$/ }))
    expect(await screen.findByText('Với She mình dùng is.')).toBeTruthy()
    expect(screen.getByText(COPY.RETRY_LEFT(1))).toBeTruthy()
    expect(screen.queryByTestId('solution')).toBeNull()

    // V2 mục 6: đang mở tấm phản hồi thì nút "Thử lại" đứng đúng chỗ nút Kiểm tra; Buddy đổi nét mặt.
    expect(screen.queryByRole('button', { name: /^Kiểm tra$/ })).toBeNull()
    expect(screen.getByTestId('retry-sheet').className).toContain('lesson-feedback--wrong')
    expect(screen.getByTestId('lesson-buddy').querySelector('[data-mood]')?.getAttribute('data-mood')).toBe('sad')
    fireEvent.click(screen.getByRole('button', { name: COPY.RETRY_BTN }))
    expect(screen.getByText('Với She mình dùng is.')).toBeTruthy()  // gợi ý vẫn còn khi làm lại

    // Lần 3 -> chốt cuối, hiện ResultPanel với đáp án & loại lỗi & nút thẻ học nhanh
    fireEvent.click(screen.getByRole('button', { name: /^Kiểm tra$/ }))
    expect(await screen.findByTestId('solution')).toBeTruthy()
    expect(await screen.findByText('Thì động từ')).toBeTruthy()  // tên tiếng Việt, không hiện mã thô
    expect(screen.getByRole('button', { name: COPY.QUICK_CARD_OPEN })).toBeTruthy()
    expect(retryMock).toHaveBeenCalledTimes(3)
  })

  it('5 dạng bài mới trong ExerciseRunner render, tương tác bàn phím/click và gửi đúng payload', () => {
    const onPayload = vi.fn()

    // 1) true_false với phím tắt "2"
    const tfEx: Exercise = {
      exercise_id: 'e-tf', language_code: 'en', level_code: 'A1', exercise_type: 'true_false',
      document_id: 'd1', topic: 't1', prompt: { statement: 'He are tall.' }, review_status: 'unreviewed',
    }
    const { unmount: u1 } = render(<ExerciseRunner exercise={tfEx} onSubmit={() => {}} onSubmitPayload={onPayload} />)
    fireEvent.keyDown(window, { key: '2' })
    fireEvent.click(screen.getByRole('button', { name: /^Kiểm tra$/ }))
    expect(onPayload).toHaveBeenLastCalledWith({ text: 'false' }, 'Sai')
    u1()

    // 2) match_pairs có TopicBlockSvg
    const mpEx: Exercise = {
      exercise_id: 'e-mp', language_code: 'en', level_code: 'A1', exercise_type: 'match_pairs',
      document_id: 'd1', topic: 'Animals',
      prompt: { left: ['cat', 'dog'], right: ['con mèo', 'con chó'], icons: { cat: 'cat', dog: 'dog' } },
      review_status: 'unreviewed',
    }
    const { container: c2, unmount: u2 } = render(<ExerciseRunner exercise={mpEx} onSubmit={() => {}} onSubmitPayload={onPayload} />)
    expect(c2.querySelectorAll('svg[role="img"]').length).toBe(2)
    fireEvent.click(screen.getByRole('button', { name: /cat/ }))
    fireEvent.click(screen.getByRole('button', { name: 'con mèo' }))
    fireEvent.click(screen.getByRole('button', { name: /dog/ }))
    fireEvent.click(screen.getByRole('button', { name: 'con chó' }))
    fireEvent.click(screen.getByRole('button', { name: /^Kiểm tra$/ }))
    expect(onPayload).toHaveBeenLastCalledWith({ pairs: { cat: 'con mèo', dog: 'con chó' } }, expect.any(String))
    u2()

    // 3) listen_choose với fallback chữ khi không có speechSynthesis + TopicBlockSvg
    const lcEx: Exercise = {
      exercise_id: 'e-lc', language_code: 'en', level_code: 'A1', exercise_type: 'listen_choose',
      document_id: 'd1', topic: 'Food',
      prompt: { speak_text: 'apple', options: ['apple', 'milk', 'rice'], svg_icon: 'apple' },
      review_status: 'unreviewed',
    }
    const { container: c3, unmount: u3 } = render(<ExerciseRunner exercise={lcEx} onSubmit={() => {}} onSubmitPayload={onPayload} />)
    expect(c3.querySelector('svg[role="img"]')).not.toBeNull()
    expect(screen.getByText(COPY.LISTEN_NO_VOICE)).toBeTruthy()
    fireEvent.click(screen.getByRole('radio', { name: /apple/ }))
    fireEvent.click(screen.getByRole('button', { name: /^Kiểm tra$/ }))
    expect(onPayload).toHaveBeenLastCalledWith({ text: 'apple' }, 'apple')
    u3()

    // 4) word_order_kids
    const woEx: Exercise = {
      exercise_id: 'e-wo', language_code: 'en', level_code: 'A1', exercise_type: 'word_order_kids',
      document_id: 'd1', topic: 't1', prompt: { tokens: ['is', 'She', 'happy'] }, review_status: 'unreviewed',
    }
    const { unmount: u4 } = render(<ExerciseRunner exercise={woEx} onSubmit={() => {}} onSubmitPayload={onPayload} />)
    fireEvent.click(screen.getByRole('button', { name: 'She' }))
    fireEvent.click(screen.getByRole('button', { name: 'is' }))
    fireEvent.click(screen.getByRole('button', { name: 'happy' }))
    fireEvent.click(screen.getByRole('button', { name: /^Kiểm tra$/ }))
    expect(onPayload).toHaveBeenLastCalledWith({ text: 'She is happy' }, 'She is happy')
    u4()

    // 5) fix_the_sentence
    const fxEx: Exercise = {
      exercise_id: 'e-fx', language_code: 'en', level_code: 'A1', exercise_type: 'fix_the_sentence',
      document_id: 'd1', topic: 't1',
      prompt: { tokens: ['She', 'are', 'happy'], wrong_index: 1, choices: ['is', 'are'] },
      review_status: 'unreviewed',
    }
    render(<ExerciseRunner exercise={fxEx} onSubmit={() => {}} onSubmitPayload={onPayload} />)
    fireEvent.click(screen.getByRole('button', { name: 'are' }))
    fireEvent.click(screen.getByRole('button', { name: 'is' }))
    fireEvent.click(screen.getByRole('button', { name: /^Kiểm tra$/ }))
    expect(onPayload).toHaveBeenLastCalledWith({ selected_index: 1, replacement: 'is' }, 'are → is')
  })

  it('PracticeSetPage chạy tuần tự bộ bài, hiện notice_vi khi kho thiếu và màn tổng kết cuối phiên', async () => {
    vi.spyOn(api, 'getLanguage').mockResolvedValue({
      language_code: 'en', display_name: 'English', display_name_vi: 'Tiếng Anh',
      levels: [], error_types: [], lessons: [],
    })
    vi.spyOn(api, 'createPracticeSet').mockResolvedValue({
      target_error_type: 'verb_tense',
      target_lesson_id: null,
      requested: 5,
      total: 2,
      notice_vi: 'Mình mới có 2 câu cho phần này.',
      exercises: [
        {
          exercise_id: 'p1', language_code: 'en', level_code: 'A1', document_id: 'gram-en-a1-be-001',
          exercise_type: 'true_false', error_type: 'verb_tense', prompt: { statement: 'Sentence 1' },
        },
        {
          exercise_id: 'p2', language_code: 'en', level_code: 'A1', document_id: 'gram-en-a1-be-001',
          exercise_type: 'true_false', error_type: 'verb_tense', prompt: { statement: 'Sentence 2' },
        },
      ],
    })
    vi.spyOn(api, 'submitRetryAttempt').mockResolvedValue({
      attempt_id: 'pa', exercise_id: 'p1', attempt_index: 1, retries_left: 0,
      is_correct: true, score: 1, is_final: true, can_retry: false, hint_level: 0,
      hint_vi: '', explain_vi: 'Tốt lắm!', error_type: null,
      lesson_card_path: '/api/v1/lessons/gram-en-a1-be-001/card',
      solution: { correct_answers: ['Đúng'], explanation: 'OK' },
    })
    vi.spyOn(api, 'learnRecommendations').mockResolvedValue({
      level: 'A1',
      recommendations: [{
        lesson_id: 'gram-en-a1-articles-003', title: 'A, an, and the', level: 'A1',
        reason_code: 'next_unlocked', reason_vi: 'Bài tiếp theo trên đường xếp khối!', mastery: 0, due_count: 0,
      }],
      lesson_statuses: {},
    })
    vi.spyOn(api, 'dashboard').mockResolvedValue({ done_today: 2, daily_goal: 5 } as never)

    render(
      wrap(
        <Routes>
          <Route path="/practice" element={<PracticeSetPage />} />
        </Routes>,
        ['/practice?error=verb_tense&size=5'],
      ),
    )

    // Hiện notice_vi trung thực & tiến độ Câu 1/2
    expect(await screen.findByTestId('practice-set-notice')).toBeTruthy()
    expect(screen.getByText('Mình mới có 2 câu cho phần này.')).toBeTruthy()
    expect(screen.getAllByText('Câu 1/2').length).toBeGreaterThanOrEqual(1)

    // Câu 1 -> nộp -> Câu tiếp theo
    fireEvent.click(screen.getByRole('radio', { name: /Đúng/ }))
    fireEvent.click(screen.getByRole('button', { name: /^Kiểm tra$/ }))
    fireEvent.click(await screen.findByRole('button', { name: /Câu tiếp theo/ }))

    // Câu 2 -> nộp -> Xem tổng kết
    await screen.findByText('Sentence 2')
    fireEvent.click(screen.getByRole('radio', { name: /Đúng/ }))
    fireEvent.click(screen.getByRole('button', { name: /^Kiểm tra$/ }))
    fireEvent.click(await screen.findByRole('button', { name: /Xem tổng kết/ }))

    // Màn tổng kết: đúng 2/2, gợi ý bài tiếp theo, mục tiêu ngày
    await waitFor(() => {
      expect(screen.getByText(COPY.PRACTICE_SUMMARY_TITLE)).toBeTruthy()
      expect(screen.getByText('Bạn làm đúng 2/2 câu.')).toBeTruthy()
      expect(screen.getByText(/Gợi ý học tiếp: A, an, and the/)).toBeTruthy()
    })
  })
})
