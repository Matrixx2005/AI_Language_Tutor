// Mẫu B (docs/design/onboarding-mau.zip): /welcome chọn bậc → /buddy?first=1 → /welcome?step=3 mời làm bài.
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { act, cleanup, fireEvent, render, screen } from '@testing-library/react'
import { MemoryRouter, Route, Routes, useLocation } from 'react-router-dom'

const mockApi = vi.hoisted(() => ({
  hasToken: true,
  getMyProfile: vi.fn(),
  getLanguage: vi.fn(),
  updateMyProfile: vi.fn(),
  updateBuddy: vi.fn(),
  login: vi.fn(),
  register: vi.fn(),
  getPublicAuthConfig: vi.fn(),
  checkHealth: vi.fn(),
}))

vi.mock('../../src/api/client', async (importOriginal) => ({
  ...(await importOriginal<typeof import('../../src/api/client')>()),
  api: mockApi,
}))

const { WelcomePage } = await import('../../src/pages/WelcomePage')
const { BuddyPickerPage } = await import('../../src/pages/BuddyPickerPage')
const { AuthPage } = await import('../../src/pages/AuthPage')
const { clearLanguageCache } = await import('../../src/hooks/useLanguageInfo')

function LocationSpy() {
  const loc = useLocation()
  return <div data-testid="loc">{`${loc.pathname}${loc.search}`}</div>
}

function renderAt(entry: string) {
  return render(
    <MemoryRouter initialEntries={[entry]}>
      <Routes>
        <Route path="/welcome" element={<><WelcomePage /><LocationSpy /></>} />
        <Route path="/buddy" element={<><BuddyPickerPage /><LocationSpy /></>} />
        <Route path="/login" element={<><AuthPage defaultMode="login" /><LocationSpy /></>} />
        <Route path="*" element={<LocationSpy />} />
      </Routes>
    </MemoryRouter>,
  )
}

const profile = (over: Record<string, unknown> = {}) => ({
  user_id: 'u1', email: 'a@example.com', language_code: 'en', current_level_code: 'A1', age_group: 'adult', ...over,
})
const LEVELS = [
  { code: 'A1', display_name: 'Beginner', display_name_vi: 'Sơ cấp' },
  { code: 'A2', display_name: 'Elementary', display_name_vi: 'Sơ trung cấp' },
  { code: 'B1', display_name: 'Intermediate', display_name_vi: 'Trung cấp' },
]

afterEach(cleanup)

beforeEach(() => {
  localStorage.clear()
  sessionStorage.clear()
  clearLanguageCache()
  for (const fn of [mockApi.getMyProfile, mockApi.getLanguage, mockApi.updateMyProfile, mockApi.updateBuddy, mockApi.register, mockApi.getPublicAuthConfig]) fn.mockReset()
  mockApi.getMyProfile.mockResolvedValue(profile())
  mockApi.getLanguage.mockResolvedValue({ language_code: 'en', levels: LEVELS, lessons: [], error_types: [] })
  mockApi.getPublicAuthConfig.mockResolvedValue({ serverOnline: true, inviteRequired: false })
  window.matchMedia = ((q: string) => ({ matches: false, media: q, addEventListener: () => {}, removeEventListener: () => {} })) as unknown as typeof window.matchMedia
  ;(globalThis as unknown as { IntersectionObserver: unknown }).IntersectionObserver = class { observe() {} disconnect() {} }
})

describe('/welcome — luồng người mới đầy đủ (onboarding-day-du)', () => {
  const pressed = (name: RegExp | string) => screen.getByRole('button', { name }).getAttribute('aria-pressed')
  const loc = () => screen.getByTestId('loc').textContent
  async function next() { await act(async () => { fireEvent.click(screen.getByRole('button', { name: 'Tiếp tục' })) }) }

  it('đi hết 5 bước + /buddy: lưu bậc, mục tiêu, số câu bằng PATCH /profile/me; Quay lại giữ lựa chọn; MauB hiện đúng 3 lựa chọn', async () => {
    let current = profile({ learning_goal: null, daily_goal: 10 })
    mockApi.getMyProfile.mockImplementation(async () => current)
    mockApi.updateMyProfile.mockImplementation(async (patch: Record<string, unknown>) => (current = { ...current, ...patch }))
    mockApi.updateBuddy.mockResolvedValue({ buddy_kind: 'dino', buddy_color: 'cam', buddy_name: 'Bé Mèo' })
    renderAt('/welcome')

    // Bước 1: bậc (A1 chọn sẵn), không có Quay lại
    expect(await screen.findByRole('heading', { name: 'Bạn đang ở bậc nào?' })).toBeTruthy()
    expect(screen.getByRole('img', { name: 'Bước 1 trên 5' })).toBeTruthy()
    expect(screen.getByRole('group', { name: 'Trình độ' }).querySelectorAll('button')).toHaveLength(4)
    expect(pressed(/A1 · Mới bắt đầu/)).toBe('true')
    expect(screen.queryByRole('button', { name: 'Quay lại' })).toBeNull()
    fireEvent.click(screen.getByRole('button', { name: /A2 · Giao tiếp đơn giản/ }))
    await next()
    expect(mockApi.updateMyProfile).toHaveBeenLastCalledWith({ current_level_code: 'A2' })
    expect(loc()).toBe('/welcome?step=2')

    // Bước 2: mục tiêu (chưa có learning_goal → chưa chọn sẵn)
    expect(screen.getByRole('heading', { name: 'Bạn học tiếng Anh để làm gì?' })).toBeTruthy()
    expect(screen.getByRole('img', { name: 'Bước 2 trên 5' })).toBeTruthy()
    expect(screen.getByRole('group', { name: 'Mục tiêu' }).querySelectorAll('[aria-pressed="true"]')).toHaveLength(0)
    fireEvent.click(screen.getByRole('button', { name: /Du lịch/ }))
    fireEvent.click(screen.getByRole('button', { name: 'Quay lại' }))
    expect(loc()).toBe('/welcome')
    expect(pressed(/A2 · Giao tiếp đơn giản/)).toBe('true')
    await next()
    expect(pressed(/Du lịch/)).toBe('true')
    await next()
    expect(mockApi.updateMyProfile).toHaveBeenLastCalledWith({ learning_goal: 'Du lịch' })

    // Bước 3: số câu mỗi ngày (10 chọn sẵn theo hồ sơ)
    expect(screen.getByRole('heading', { name: 'Mỗi ngày bạn làm mấy câu?' })).toBeTruthy()
    expect(pressed(/^10/)).toBe('true')
    fireEvent.click(screen.getByRole('button', { name: /^20/ }))
    expect(screen.getByText('câu mỗi ngày').previousElementSibling?.textContent).toBe('20')
    expect(screen.getByText('Đổi được bất cứ lúc nào trong Hồ sơ.')).toBeTruthy()
    await next()
    expect(mockApi.updateMyProfile).toHaveBeenLastCalledWith({ daily_goal: 20 })

    // Bước 4: riêng tư — phải đánh dấu mới tiếp tục được
    expect(screen.getByRole('heading', { name: 'Dữ liệu gửi cho AI' })).toBeTruthy()
    expect((screen.getByRole('button', { name: 'Đánh dấu ô trên để tiếp tục' }) as HTMLButtonElement).disabled).toBe(true)
    fireEvent.click(screen.getByRole('button', { name: /Mình đã đọc và hiểu/ }))
    expect(pressed(/Mình đã đọc và hiểu/)).toBe('true')
    const calls = mockApi.updateMyProfile.mock.calls.length
    await next()
    expect(mockApi.updateMyProfile.mock.calls.length).toBe(calls) // không có gì mới để lưu
    expect(loc()).toBe('/buddy?first=1')
    expect(screen.getByRole('link', { name: 'Quay lại' }).getAttribute('href')).toBe('/welcome?step=4')

    // /buddy → Bước 5 (MauB) với đúng 3 lựa chọn
    await act(async () => { fireEvent.click(screen.getByRole('button', { name: 'Chọn bạn này' })) })
    expect(loc()).toBe('/welcome?step=5')
    expect(await screen.findByRole('heading', { name: 'Chào bạn! Mình muốn hiểu bạn hơn.' })).toBeTruthy()
    expect(screen.getByRole('img', { name: 'Bước 5 trên 5' })).toBeTruthy()
    const chips = [...screen.getByRole('list', { name: 'Bạn đã chọn' }).querySelectorAll('li')].map((li) => li.textContent)
    expect(chips).toEqual(['Trình độ A2', 'Du lịch', '20 câu/ngày'])
    expect(screen.getByRole('link', { name: 'Thử sức nào!' }).getAttribute('href')).toBe('/placement')
    expect(screen.getByRole('link', { name: 'Để sau' }).getAttribute('href')).toBe('/learn')
    expect(screen.queryByText(/giọng/i)).toBeNull()
  })

  it('không chọn gì: không ghi đè giá trị cũ; MauB hiện giá trị đang dùng', async () => {
    mockApi.getMyProfile.mockResolvedValue(profile({ current_level_code: 'B1', learning_goal: 'Luyện thi IELTS', daily_goal: 7 }))
    sessionStorage.setItem('alt_welcome_choices:u1', JSON.stringify({ reached: 4, privacyRead: true }))
    renderAt('/welcome')
    await screen.findByRole('heading', { name: 'Bạn đang ở bậc nào?' })
    await next()
    expect(screen.getByRole('group', { name: 'Mục tiêu' }).querySelectorAll('[aria-pressed="true"]')).toHaveLength(0)
    await next()
    expect(screen.getByRole('group', { name: 'Số câu' }).querySelectorAll('[aria-pressed="true"]')).toHaveLength(0)
    expect(screen.getByText('câu mỗi ngày').previousElementSibling?.textContent).toBe('7')
    await next()
    await next()
    expect(mockApi.updateMyProfile).not.toHaveBeenCalled()
    cleanup()
    renderAt('/welcome?step=5')
    const chips = [...(await screen.findByRole('list', { name: 'Bạn đã chọn' })).querySelectorAll('li')].map((li) => li.textContent)
    expect(chips).toEqual(['Trình độ B1', 'Luyện thi IELTS', '7 câu/ngày'])
  })

  it('"Mình chưa biết" không đổi bậc trên máy chủ, MauB ghi "Chưa biết trình độ"', async () => {
    renderAt('/welcome')
    fireEvent.click(await screen.findByRole('button', { name: /Mình chưa biết/ }))
    await next()
    expect(mockApi.updateMyProfile).not.toHaveBeenCalled()
    expect(JSON.parse(sessionStorage.getItem('alt_welcome_choices:u1')!).level).toBe('?')
    sessionStorage.setItem('alt_welcome_choices:u1', JSON.stringify({ reached: 5, level: '?' }))
    cleanup()
    renderAt('/welcome?step=5')
    expect((await screen.findByRole('list', { name: 'Bạn đã chọn' })).textContent).toContain('Chưa biết trình độ')
  })

  it('tải lại trang: ở đúng bước đang làm và giữ lựa chọn; gõ bước chưa tới thì về bước xa nhất đã tới', async () => {
    sessionStorage.setItem('alt_welcome_choices:u1', JSON.stringify({ reached: 3, goal: 'Công việc', daily: 5 }))
    renderAt('/welcome?step=3')
    expect(await screen.findByRole('heading', { name: 'Mỗi ngày bạn làm mấy câu?' })).toBeTruthy()
    expect(screen.getByRole('button', { name: /^5/ }).getAttribute('aria-pressed')).toBe('true')
    cleanup()
    renderAt('/welcome?step=2')
    expect((await screen.findByRole('button', { name: /Công việc/ })).getAttribute('aria-pressed')).toBe('true')
    cleanup()
    renderAt('/welcome?step=5')
    await screen.findByRole('heading', { name: 'Mỗi ngày bạn làm mấy câu?' })
    expect(loc()).toBe('/welcome?step=3')
    cleanup()
    sessionStorage.clear()
    renderAt('/welcome?step=4')
    await screen.findByRole('heading', { name: 'Bạn đang ở bậc nào?' })
    expect(loc()).toBe('/welcome')
  })

  it('lưu lỗi thì ở lại bước, báo lỗi, không sang bước sau', async () => {
    mockApi.updateMyProfile.mockRejectedValueOnce(new Error('network'))
    renderAt('/welcome')
    fireEvent.click(await screen.findByRole('button', { name: /B1 · Khá tự tin/ }))
    await next()
    expect(loc()).toBe('/welcome')
    expect(screen.getByRole('alert')).toBeTruthy()
  })

  it('nhóm bé không thấy /welcome: chuyển thẳng /learn', async () => {
    mockApi.getMyProfile.mockResolvedValue(profile({ age_group: 'child' }))
    renderAt('/welcome?step=2')
    await act(async () => { await Promise.resolve() })
    expect(loc()).toBe('/learn')
    expect(screen.queryByRole('heading')).toBeNull()
  })

  it('đăng ký: người lớn được chuyển tới /welcome sau khi đăng nhập, bé tới /buddy', async () => {
    for (const [age, expected] of [['adult', '/welcome'], ['child', '/buddy']] as const) {
      mockApi.hasToken = false
      mockApi.register.mockResolvedValueOnce({ user_id: 'u1' })
      const view = renderAt('/login?mode=register')
      await act(async () => { await Promise.resolve() })
      fireEvent.change(screen.getByLabelText('Email'), { target: { value: 'hv@example.com' } })
      fireEvent.change(screen.getByLabelText('Mật khẩu'), { target: { value: 'matkhau123' } })
      fireEvent.click(screen.getByTestId(`register-age-${age}`))
      fireEvent.click(screen.getByRole('checkbox'))
      await act(async () => { fireEvent.click(screen.getByRole('button', { name: 'Tạo tài khoản' })) })
      const next = new URLSearchParams(screen.getByTestId('loc').textContent!.split('?')[1]).get('next')
      expect(next).toBe(expected)
      view.unmount()
    }
  })
})
