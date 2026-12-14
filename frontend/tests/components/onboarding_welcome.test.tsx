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
  clearLanguageCache()
  for (const fn of [mockApi.getMyProfile, mockApi.getLanguage, mockApi.updateMyProfile, mockApi.updateBuddy, mockApi.register, mockApi.getPublicAuthConfig]) fn.mockReset()
  mockApi.getMyProfile.mockResolvedValue(profile())
  mockApi.getLanguage.mockResolvedValue({ language_code: 'en', levels: LEVELS, lessons: [], error_types: [] })
  mockApi.getPublicAuthConfig.mockResolvedValue({ serverOnline: true, inviteRequired: false })
  window.matchMedia = ((q: string) => ({ matches: false, media: q, addEventListener: () => {}, removeEventListener: () => {} })) as unknown as typeof window.matchMedia
  ;(globalThis as unknown as { IntersectionObserver: unknown }).IntersectionObserver = class { observe() {} disconnect() {} }
})

describe('/welcome — mẫu B', () => {
  it('Bước 1: 4 thẻ bậc (A1 chọn sẵn), chọn A2 → PATCH current_level_code rồi sang /buddy?first=1', async () => {
    mockApi.updateMyProfile.mockResolvedValueOnce(profile({ current_level_code: 'A2' }))
    renderAt('/welcome')
    expect(await screen.findByRole('heading', { name: 'Bạn đang ở bậc nào?' })).toBeTruthy()
    expect(screen.getByRole('img', { name: 'Bước 1 trên 3' })).toBeTruthy()
    const group = screen.getByRole('group', { name: 'Trình độ' })
    const cards = group.querySelectorAll('button')
    expect(cards).toHaveLength(4)
    expect(screen.getByRole('button', { name: /A1 · Mới bắt đầu/ }).getAttribute('aria-pressed')).toBe('true')
    fireEvent.click(screen.getByRole('button', { name: /A2 · Giao tiếp đơn giản/ }))
    expect(screen.getByRole('button', { name: /A2/ }).getAttribute('aria-pressed')).toBe('true')
    await act(async () => { fireEvent.click(screen.getByRole('button', { name: 'Tiếp tục' })) })
    expect(mockApi.updateMyProfile).toHaveBeenCalledWith({ current_level_code: 'A2' })
    expect(screen.getByTestId('loc').textContent).toBe('/buddy?first=1')
    expect(screen.getByRole('img', { name: 'Bước 2 trên 3' })).toBeTruthy()
  })

  it('"Mình chưa biết" không đổi bậc trên máy chủ', async () => {
    renderAt('/welcome')
    fireEvent.click(await screen.findByRole('button', { name: /Mình chưa biết/ }))
    await act(async () => { fireEvent.click(screen.getByRole('button', { name: 'Tiếp tục' })) })
    expect(mockApi.updateMyProfile).not.toHaveBeenCalled()
    expect(screen.getByTestId('loc').textContent).toBe('/buddy?first=1')
  })

  it('Bước 3: bạn đồng hành mời, "Thử sức nào!" → /placement, "Để sau" → /learn', async () => {
    renderAt('/welcome?step=3')
    expect(await screen.findByRole('heading', { name: 'Chào bạn! Mình muốn hiểu bạn hơn.' })).toBeTruthy()
    expect(screen.getByRole('img', { name: 'Bước 3 trên 3' })).toBeTruthy()
    expect(screen.getByRole('link', { name: 'Thử sức nào!' }).getAttribute('href')).toBe('/placement')
    expect(screen.getByRole('link', { name: 'Để sau' }).getAttribute('href')).toBe('/learn')
  })

  it('nhóm bé không thấy /welcome: chuyển thẳng /learn', async () => {
    mockApi.getMyProfile.mockResolvedValue(profile({ age_group: 'child' }))
    renderAt('/welcome')
    await act(async () => { await Promise.resolve() })
    expect(screen.getByTestId('loc').textContent).toBe('/learn')
    expect(screen.queryByText('Bạn đang ở bậc nào?')).toBeNull()
  })

  it('/buddy?first=1: lưu xong sang /welcome?step=3 (không có first vẫn về /learn — xem buddy_picker.test)', async () => {
    mockApi.updateBuddy.mockResolvedValue({ buddy_kind: 'dino', buddy_color: 'cam', buddy_name: 'Bé Mèo' })
    renderAt('/buddy?first=1')
    await act(async () => { fireEvent.click(screen.getByRole('button', { name: 'Chọn bạn này' })) })
    expect(screen.getByTestId('loc').textContent).toBe('/welcome?step=3')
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
