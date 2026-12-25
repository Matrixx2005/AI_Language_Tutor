import { afterEach, describe, expect, it, vi } from 'vitest'
import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { MemoryRouter, Route, Routes, useLocation } from 'react-router-dom'
import { api, ApiRequestError } from '../../src/api/client'
import { ActivityChart } from '../../src/components/Charts'
import { WeaknessReportPanel } from '../../src/components/WeaknessReportPanel'
import { WEEKLY_LETTER_STORAGE_KEY, WeeklyLetterCard } from '../../src/components/WeeklyLetterCard'
import { DashboardPage } from '../../src/pages/DashboardPage'
import { LearnPage } from '../../src/pages/LearnPage'
import type { ErrorMiniLessonResponse, WeaknessReportResponse, WeeklyLetterResponse } from '../../src/types'

afterEach(() => {
  cleanup()
  vi.restoreAllMocks()
  window.localStorage.clear()
})

const SAMPLE_REPORT: WeaknessReportResponse = {
  age_group: 'adult',
  level_code: 'A1',
  is_empty: false,
  empty_message_vi: null,
  taxonomy_note: 'Nhãn gợi ý.',
  weaknesses: [
    {
      error_code: 'article',
      name_vi: 'Mạo từ a/an/the thiếu hoặc thừa',
      group_id: 'articles_nouns',
      group_name_vi: 'Mạo từ và danh từ',
      label_tag: 'gợi ý',
      status_vi: 'Ưu tiên luyện thêm',
      reason_vi: 'Gặp 4 lần trong 14 ngày',
      count_14d: 4,
      related_mastery: 0.22,
      progress_percent: 22,
      related_lesson_ids: ['gram-en-a1-articles-003'],
      primary_lesson_id: 'gram-en-a1-articles-003',
      practice_path: '/practice?error=article&size=5',
      minilesson_path: '/api/v1/learn/error-minilesson?error=article',
    },
    ...(['preposition', 'word_order', 'comparison', 'modal_verb'] as const).map((code, i) => ({
      error_code: code,
      name_vi: `Chủ điểm ${code}`,
      group_id: 'verbs',
      group_name_vi: 'Động từ',
      label_tag: 'gợi ý',
      status_vi: 'Cần luyện thêm',
      reason_vi: `Gặp ${2 + i} lần trong 14 ngày`,
      count_14d: 2 + i,
      related_mastery: 0.4,
      progress_percent: 40,
      related_lesson_ids: [],
      primary_lesson_id: null,
      practice_path: `/practice?error=${code}&size=5`,
      minilesson_path: `/api/v1/learn/error-minilesson?error=${code}`,
    })),
  ],
  strengths: [{ document_id: 'gram-en-a2-past-simple-006', title: 'Past simple', mastery: 0.85, reason_vi: 'Nắm vững 85%' }],
  trend_14d: { status: 'improving', label_vi: 'tiến bộ', recent_14d_events: 3, previous_14d_events: 6 },
  radar_axes: [
    { group_id: 'articles_nouns', group_name_vi: 'Mạo từ và danh từ', label_tag: 'gợi ý', score: 22, covered_lessons: 1, total_lessons: 4 },
    { group_id: 'verbs', group_name_vi: 'Động từ', label_tag: 'gợi ý', score: 85, covered_lessons: 1, total_lessons: 8 },
    { group_id: 'sentence_structure', group_name_vi: 'Cấu trúc câu', label_tag: 'gợi ý', score: null, covered_lessons: 0, total_lessons: 3 },
    { group_id: 'preposition_lexical', group_name_vi: 'Giới từ và chọn từ', label_tag: 'gợi ý', score: null, covered_lessons: 0, total_lessons: 2 },
    { group_id: 'spelling', group_name_vi: 'Chính tả', label_tag: 'gợi ý', score: null, covered_lessons: 0, total_lessons: 0 },
  ],
}

const SAMPLE_LETTER: WeeklyLetterResponse = {
  buddy_kind: 'dino',
  buddy_name: 'Bé Mèo',
  age_group: 'adult',
  iso_year: 2026,
  iso_week: 49,
  iso_week_key: '2026-W49',
  local_date: '2026-12-05',
  template_index: 0,
  has_activity: true,
  active_days_7d: 4,
  total_exercises_7d: 9,
  trend_status: 'improving',
  trend_label_vi: 'tiến bộ',
  title_vi: 'Thư tuần từ Bé Mèo',
  body_vi: 'Chào bạn, tuần qua bạn đã học 4 ngày và làm 9 bài luyện.',
  word_count: 14,
  next_label_vi: 'Luyện gói câu ngắn',
  next_path: '/practice?error=article&size=5',
}

function Where() {
  const loc = useLocation()
  return <p data-testid="where">{loc.pathname}{loc.search}</p>
}

describe('Tuần 13 Lượt 2 — Điểm cần luyện, Biểu đồ 5 trục & Thư Bé Mèo', () => {
  it('thẻ Điểm cần luyện hiện tối đa 5 dòng, có bảng chữ thay thế cho biểu đồ 5 trục (null -> Chưa có dữ liệu) và mở được bài học nhỏ', async () => {
    const mini: ErrorMiniLessonResponse = {
      error_code: 'article',
      title_vi: 'Mạo từ a/an/the thiếu hoặc thừa',
      group_id: 'articles_nouns',
      group_name_vi: 'Mạo từ và danh từ',
      label_tag: 'gợi ý',
      taxonomy_note: 'Nhãn gợi ý.',
      age_group: 'adult',
      rule_vi: 'Dùng an trước âm nguyên âm.',
      lesson_card: null,
      tip_vi: 'Kiểm tra danh từ số ít.',
      examples: [
        { wrong: 'She is teacher.', right: 'She is a teacher.', label_tag: 'gợi ý' },
        { wrong: 'I ate a apple.', right: 'I ate an apple.', label_tag: 'gợi ý' },
      ],
      practice_path: '/practice?error=article&size=5',
    }
    vi.spyOn(api, 'errorMiniLesson').mockResolvedValue(mini)

    render(
      <MemoryRouter initialEntries={['/dashboard']}>
        <Routes>
          <Route path="/dashboard" element={<WeaknessReportPanel report={SAMPLE_REPORT} />} />
          <Route path="*" element={<Where />} />
        </Routes>
      </MemoryRouter>,
    )

    expect(screen.getAllByTestId(/^weakness-row-/)).toHaveLength(5)
    expect(screen.getByTestId('weakness-radar-svg')).toBeTruthy()
    const table = screen.getByRole('table', { name: /Bảng mức nắm bài theo 5 nhóm gợi ý/ })
    expect(table.textContent).toContain('22%')
    expect(table.textContent).toContain('Chưa có dữ liệu')
    expect(table.textContent).not.toContain('0%')

    fireEvent.click(screen.getAllByRole('button', { name: 'Xem bài học nhỏ' })[0])
    expect(await screen.findByTestId('error-minilesson-panel')).toBeTruthy()
    expect(screen.getByText(/She is a teacher\./)).toBeTruthy()

    fireEvent.click(screen.getAllByRole('button', { name: 'Luyện 5 câu' })[0])
    expect(await screen.findByTestId('where')).toBeTruthy()
    expect(screen.getByTestId('where').textContent).toBe('/practice?error=article&size=5')
  })

  it('nhóm child chỉ hiện tối đa 3 dòng, hiển thị "Cần luyện thêm" và nút >= 48px', () => {
    const childReport: WeaknessReportResponse = { ...SAMPLE_REPORT, age_group: 'child' }
    render(
      <MemoryRouter>
        <WeaknessReportPanel report={childReport} />
      </MemoryRouter>,
    )
    const rows = screen.getAllByTestId(/^weakness-row-/)
    expect(rows).toHaveLength(3)
    expect(screen.getAllByText('Cần luyện thêm').length).toBeGreaterThanOrEqual(3)
    const practiceBtn = screen.getAllByRole('button', { name: 'Luyện 5 câu' })[0]
    expect(practiceBtn.className).toContain('min-h-12')
  })

  it('thư tuần đóng được, lưu localStorage và không hiện lại trong cùng ngày', () => {
    const { unmount } = render(
      <MemoryRouter>
        <WeeklyLetterCard letter={SAMPLE_LETTER} />
      </MemoryRouter>,
    )
    expect(screen.getByTestId('weekly-letter-card')).toBeTruthy()
    fireEvent.click(screen.getByTestId('close-weekly-letter-btn'))
    expect(screen.queryByTestId('weekly-letter-card')).toBeNull()
    expect(window.localStorage.getItem(WEEKLY_LETTER_STORAGE_KEY)).toBe('2026-12-05')
    unmount()

    // Render lại trong cùng ngày 2026-12-05 -> vẫn ẩn
    render(
      <MemoryRouter>
        <WeeklyLetterCard letter={SAMPLE_LETTER} />
      </MemoryRouter>,
    )
    expect(screen.queryByTestId('weekly-letter-card')).toBeNull()
  })

  it('cờ tắt trên DashboardPage và LearnPage -> không hiện thẻ và không báo lỗi', async () => {
    vi.spyOn(api, 'getMyProfile').mockResolvedValue({ language_code: 'en' } as never)
    vi.spyOn(api, 'getLanguage').mockResolvedValue({ language_code: 'en', display_name: 'English', display_name_vi: 'Tiếng Anh', levels: [], error_types: [], lessons: [] })
    vi.spyOn(api, 'dashboard').mockResolvedValue({
      streak_days: 1, daily_goal: 10, done_today: 1, goal_progress: 0.1, activity_14d: [],
      accuracy_by_topic: {}, accuracy_by_type: {}, first_attempts: 1, total_attempts: 1, stars: 1,
      mastery: [], top_errors: [], review: { due_today: 0, due_tomorrow: 0, active: 0, completed: 0, daily_cap: 15, due_by_topic: {} },
      level_suggestion: null, recent_attempts: [],
    })
    vi.spyOn(api, 'errorSummary').mockResolvedValue({ attempts: 0, graded: 0, correct: 0, top_error_types: [], accuracy_by_topic: {}, accuracy_by_type: {}, needs_practice: [] })
    vi.spyOn(api, 'weaknessReport').mockRejectedValue(new ApiRequestError('off', 404, 'weakness_report_disabled'))
    vi.spyOn(api, 'weeklyLetter').mockRejectedValue(new ApiRequestError('off', 404, 'weekly_letter_disabled'))
    vi.spyOn(api, 'nextExercise').mockRejectedValue(new ApiRequestError('empty', 404, 'exercise_not_available'))
    vi.spyOn(api, 'todayPlan').mockRejectedValue(new ApiRequestError('empty', 404, 'not_found'))
    vi.spyOn(api, 'learnRecommendations').mockResolvedValue({ level: 'A1', recommendations: [], lesson_statuses: {} })
    vi.spyOn(api, 'listKidsTopics').mockResolvedValue({ items: [] })

    const { unmount } = render(<MemoryRouter><DashboardPage /></MemoryRouter>)
    expect(await screen.findByText('Tiến bộ của bạn')).toBeTruthy()
    await waitFor(() => expect(api.weaknessReport).toHaveBeenCalled())
    expect(screen.queryByTestId('weakness-report-card')).toBeNull()
    expect(screen.queryByRole('alert')).toBeNull()
    unmount()

    render(<MemoryRouter><LearnPage /></MemoryRouter>)
    expect(await screen.findByText(/hôm nay học gì nào\?/i)).toBeTruthy()  // Tuần 14: đổi tiêu đề trang Học
    await waitFor(() => expect(api.weeklyLetter).toHaveBeenCalled())
    expect(screen.queryByTestId('weekly-letter-card')).toBeNull()
    expect(screen.queryByRole('alert')).toBeNull()
  })

  it('G7: chữ trục biểu đồ Tiến bộ >= 12 px vẫn giữ bảng thay thế và liên kết Lỗi của tôi có lớp vùng bấm >= 44 px', async () => {
    const { unmount } = render(
      <MemoryRouter>
        <ActivityChart data={[{ date: '2026-12-01', attempts: 3, correct: 2 }, { date: '2026-12-02', attempts: 4, correct: 4 }]} />
        <WeaknessReportPanel report={SAMPLE_REPORT} />
      </MemoryRouter>,
    )

    const axisLabels = screen.getByTestId('activity-axis-labels')
    expect(axisLabels.className).toContain('text-xs')
    expect(axisLabels.className).not.toContain('text-[11px]')

    const radarTexts = Array.from(screen.getByTestId('weakness-radar-svg').querySelectorAll('text'))
    expect(radarTexts.length).toBe(5)
    for (const node of radarTexts) {
      expect(Number(node.getAttribute('font-size'))).toBeGreaterThanOrEqual(12)
    }
    expect(screen.getByRole('table', { name: 'Bảng mức nắm bài theo 5 nhóm gợi ý' })).toBeTruthy()
    unmount()

    vi.spyOn(api, 'getLanguage').mockResolvedValue({ language_code: 'en', display_name: 'English', display_name_vi: 'Tiếng Anh', levels: [], error_types: [], lessons: [] })
    vi.spyOn(api, 'weeklyLetter').mockRejectedValue(new ApiRequestError('off', 404, 'weekly_letter_disabled'))
    vi.spyOn(api, 'todayPlan').mockRejectedValue(new ApiRequestError('empty', 404, 'not_found'))
    vi.spyOn(api, 'learnRecommendations').mockResolvedValue({ level: 'A1', recommendations: [], lesson_statuses: {} })
    vi.spyOn(api, 'listKidsTopics').mockResolvedValue({ items: [] })
    vi.spyOn(api, 'nextExercise').mockResolvedValue({
      exercise_id: 'ex-g7-1',
      language_code: 'en',
      level_code: 'A1',
      exercise_type: 'mcq',
      topic: 'articles',
      document_id: 'gram-en-a1-articles-003',
      prompt: { question: 'I want ___ apple.', options: ['an', 'a', 'the', 'two'] },
      reason: { code: 'weak_topic', topic: 'articles', mastery: 0.3 },
    } as never)

    render(<MemoryRouter><LearnPage /></MemoryRouter>)
    const errLink = await screen.findByRole('link', { name: 'Lỗi của tôi' })
    expect(errLink.className).toContain('shortcut-card')  // tối ưu giao diện mục 2: thẻ lối tắt, cao >= 44 px
  })
})
