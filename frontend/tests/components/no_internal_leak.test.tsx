// Tối ưu giao diện mục 1e (sau đăng ký): các trang chính KHÔNG BAO GIỜ in mã nội bộ ra màn hình,
// kể cả khi máy chủ trả lỗi lạ có câu chứa mã, hay dữ liệu bài có topic/document_id/trạng thái duyệt thô.
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { act, cleanup, render } from '@testing-library/react'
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
  LessonPage: (await import('../../src/pages/LessonPage')).LessonPage,
  ErrorsPage: (await import('../../src/pages/ErrorsPage')).ErrorsPage,
  ProfilePage: (await import('../../src/pages/ProfilePage')).ProfilePage,
  PacksListPage: (await import('../../src/pages/PacksPage')).PacksListPage,
  DashboardPage: (await import('../../src/pages/DashboardPage')).DashboardPage,
  ChatPage: (await import('../../src/pages/ChatPage')).ChatPage,
}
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

describe('không lộ mã nội bộ trong dữ liệu bài', () => {
  beforeEach(() => {
    overrides.getLanguage = () => Promise.resolve({ language_code: 'en', levels: [], error_types: [], lessons: [] })
    overrides.getMyProfile = () => Promise.resolve({ language_code: 'en', age_group: 'adult' })
  })

  it('ReviewPage: bài không có tên bài học → ẩn, không in topic', async () => {
    overrides.reviewDue = () => Promise.resolve([LEAKY_EXERCISE])
    overrides.reviewSummary = () => Promise.resolve({ due_today: 1, due_tomorrow: 0, active: 1, completed: 0, daily_cap: 15, due_by_topic: {} })
    at('/review', <PAGES.ReviewPage />)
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
})
