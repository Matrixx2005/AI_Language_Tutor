// Tối ưu giao diện mục 1e (sau đăng ký): các trang chính KHÔNG BAO GIỜ in mã nội bộ ra màn hình,
// kể cả khi máy chủ trả lỗi lạ có câu chứa mã, hay dữ liệu bài có topic/document_id/trạng thái duyệt thô.
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { act, cleanup, fireEvent, render, screen } from '@testing-library/react'
import { MemoryRouter, Route, Routes } from 'react-router-dom'

const LEAKS = ['gram-en-', 'llm_', 'unreviewed', 'document_id']
const LEAK_MESSAGE = 'llm_provider_error: gram-en-a1-zz document_id=unreviewed'

const overrides = vi.hoisted(() => ({} as Record<string, unknown>))
const mockApi = vi.hoisted(() => new Proxy({} as Record<string, unknown>, {
  get(_t, name: string) {
    if (name === 'hasToken') return true
    if (name === 'then') return undefined
    if (name in overrides) return overrides[name]
    // Mọi lời gọi khác: lỗi lạ có câu chứa mã nội bộ.
    return () => Promise.reject(new (globalThis as unknown as { __ApiErr: new (...a: unknown[]) => Error }).__ApiErr(LEAK_MESSAGE, 500, 'llm_weird_code'))
  },
}))

vi.mock('../../src/api/client', async (importOriginal) => {
  const actual = await importOriginal<typeof import('../../src/api/client')>()
  ;(globalThis as unknown as { __ApiErr: unknown }).__ApiErr = actual.ApiRequestError
  return { ...actual, api: mockApi }
})

const { clearLanguageCache } = await import('../../src/hooks/useLanguageInfo')
const PAGES = {
  LearnPage: (await import('../../src/pages/LearnPage')).LearnPage,
  ReviewPage: (await import('../../src/pages/ReviewPage')).ReviewPage,
  ReviewSessionPage: (await import('../../src/pages/ReviewSessionPage')).ReviewSessionPage,
  LessonPage: (await import('../../src/pages/LessonPage')).LessonPage,
  ErrorsPage: (await import('../../src/pages/ErrorsPage')).ErrorsPage,
  ProfilePage: (await import('../../src/pages/ProfilePage')).ProfilePage,
  PacksListPage: (await import('../../src/pages/PacksPage')).PacksListPage,
  DashboardPage: (await import('../../src/pages/DashboardPage')).DashboardPage,
  ChatPage: (await import('../../src/pages/ChatPage')).ChatPage,
  ExamsPage: (await import('../../src/pages/ExamsPage')).ExamsPage,
  ExamAttemptPage: (await import('../../src/pages/ExamAttemptPage')).ExamAttemptPage,
  VocabPage: (await import('../../src/pages/VocabPage')).VocabPage,
  ExplorePage: (await import('../../src/pages/ExplorePage')).ExplorePage,
  BuddyPickerPage: (await import('../../src/pages/BuddyPickerPage')).BuddyPickerPage,
  AccountDeletePage: (await import('../../src/pages/AccountDeletePage')).AccountDeletePage,
}
const { TodayCard } = await import('../../src/components/TodayCard')
const { RightRail } = await import('../../src/components/nav/Bars')

const LEAKY_EXERCISE = {
  exercise_id: 'ex-leak', language_code: 'en', level_code: 'A1', exercise_type: 'mcq', document_id: 'gram-en-a1-zz-999',
  topic: 'gram-en-a1-zz llm_topic', prompt: { question: 'I have ___ apple.', options: ['a', 'an'] },
  review_status: 'unreviewed', reason: { code: 'llm_reason', message: 'document_id gram-en-a1-zz unreviewed' },
}

function at(path: string, element: React.ReactNode) {
  return render(<MemoryRouter initialEntries={[path]}><Routes><Route path="*" element={element} /></Routes></MemoryRouter>)
}

async function settle() {
  await act(async () => { await new Promise((r) => setTimeout(r, 60)) })
}

function expectNoLeak() {
  const text = document.body.textContent ?? ''
  expect(text.length).toBeGreaterThan(0)
  for (const leak of LEAKS) expect(text, `lộ "${leak}"`).not.toContain(leak)
}

beforeEach(() => {
  clearLanguageCache()
  for (const k of Object.keys(overrides)) delete overrides[k]
})
afterEach(() => cleanup())

describe('không lộ mã nội bộ khi máy chủ trả lỗi lạ', () => {
  for (const [name, Page] of Object.entries(PAGES)) {
    it(name, async () => {
      at('/x', <Page />)
      await settle()
      expectNoLeak()
    })
  }
})

describe('không lộ mã nội bộ khi bấm nút mà máy chủ trả lỗi lạ', () => {
  it('BuddyPickerPage: lưu bạn đồng hành lỗi', async () => {
    at('/buddy', <PAGES.BuddyPickerPage />)
    await settle()
    for (const b of screen.getAllByRole('button')) if (!(b as HTMLButtonElement).disabled) fireEvent.click(b)
    await settle()
    expectNoLeak()
  })

  it('AccountDeletePage: xóa tài khoản lỗi', async () => {
    at('/account/delete', <PAGES.AccountDeletePage />)
    fireEvent.change(document.querySelector('input[type="password"]')!, { target: { value: 'mat-khau-1' } })
    fireEvent.click(screen.getByRole('checkbox'))
    fireEvent.submit(document.querySelector('form')!)
    await settle()
    expect(document.body.textContent).toContain('Chưa xóa được tài khoản. Vui lòng thử lại.')
    expectNoLeak()
  })

  it('TodayCard: đánh dấu hoàn thành lỗi → câu chung, không in err.message', async () => {
    overrides.getLanguage = () => Promise.resolve({ language_code: 'en', levels: [], error_types: [], lessons: [] })
    overrides.todayPlan = overrides.getTodayPlan = overrides.learnToday = () => Promise.resolve({
      plan_date: '2026-12-25', completed_today: false, completed_steps: 1, total_steps: 1, min_steps_to_complete: 1, estimated_minutes: 5,
      steps: [{ id: 's1', kind: 'exercise', title: 'Bài 1', completed: true, target_path: '/lesson', estimated_minutes: 2 }],
    })
    at('/learn', <TodayCard />)
    await settle()
    fireEvent.click(screen.getByRole('button', { name: /hoàn thành/i }))
    await settle()
    expect(document.body.textContent).toContain('Chưa làm được, thử lại nhé')
    expectNoLeak()
  })
})

describe('không lộ mã nội bộ trong dữ liệu bài', () => {
  beforeEach(() => {
    overrides.getLanguage = () => Promise.resolve({ language_code: 'en', levels: [], error_types: [], lessons: [] })
    overrides.getMyProfile = () => Promise.resolve({ language_code: 'en', age_group: 'adult' })
  })

  it('ReviewSessionPage: bài không có tên bài học → ẩn, không in topic', async () => {
    overrides.reviewDue = () => Promise.resolve([LEAKY_EXERCISE])
    overrides.vocabDue = () => Promise.resolve([])
    at('/review/session', <PAGES.ReviewSessionPage />)
    await settle()
    expect(document.body.textContent).toContain('I have ___ apple.')
    expectNoLeak()
  })

  it('LessonPage: lý do lạ và topic thô không hiện', async () => {
    overrides.nextExercise = () => Promise.resolve(LEAKY_EXERCISE)
    at('/lesson', <PAGES.LessonPage />)
    await settle()
    expect(document.body.textContent).toContain('I have ___ apple.')
    expectNoLeak()
  })

  it('RightRail: bài nên làm tiếp không in topic', async () => {
    at('/learn', <RightRail status={{ streak: 2, done: 1, goal: 5, dueToday: 0, next: LEAKY_EXERCISE as never }} />)
    await settle()
    expectNoLeak()
  })

  // V2 mục 1e: Gia sư, Khám phá, trang Học với dữ liệu máy chủ trả mã thay cho tên.
  const LEAKY_REC = { lesson_id: 'gram-en-a1-zz-999', title: 'gram-en-a1-zz-999', level: 'A1', reason_vi: 'Bạn nên ôn gram-en-a1-zz-999.', reason_code: 'llm_reason' }

  it('ChatPage: câu trả lời và nguồn chứa mã bài → không in mã', async () => {
    overrides.listChatSessions = () => Promise.resolve([{ session_id: 's1', title: 'Hỏi bài', created_at: '2026-12-25T00:00:00Z', updated_at: '2026-12-25T00:00:00Z' }])
    overrides.listChatMessages = () => Promise.resolve([
      { message_id: 'm1', role: 'user', content: 'Giải thích giúp mình', status: 'ok', error_code: null, created_at: '2026-12-25T00:00:00Z' },
      {
        message_id: 'm2', role: 'assistant', content: 'Dùng is với he. (Bài: gram-en-a1-zz-999) Xem gram-en-a1-zz-999.', status: 'ok', error_code: null,
        created_at: '2026-12-25T00:00:01Z', rag_mode: 'hybrid', rag_fallback: false,
        sources: [{ n: 1, document_id: 'gram-en-a1-zz-999', title: 'gram-en-a1-zz-999', level: 'A1', rank: 1, score: 1, text: 'document_id: gram-en-a1-zz-999', cited: true }],
      },
    ])
    overrides.chatQuickReplies = () => Promise.resolve({ items: [], quick_replies: [] })
    at('/chat', <PAGES.ChatPage />)
    await settle()
    expect(document.body.textContent).toContain('Dùng is với he.')
    const sources = screen.queryByTestId('toggle-sources-btn')
    if (sources) fireEvent.click(sources)
    expectNoLeak()
  })

  for (const name of ['ExplorePage', 'LearnPage'] as const) {
    it(`${name}: gợi ý bài trả mã thay cho tên → không in mã`, async () => {
      const Page = PAGES[name]
      overrides.learnRecommendations = () => Promise.resolve({ recommendations: [LEAKY_REC], lesson_statuses: {} })
      at('/x', <Page />)
      await settle()
      expect(document.body.textContent).toContain('Bạn nên ôn')
      expectNoLeak()
    })
  }
})
