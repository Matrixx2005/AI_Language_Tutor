// Tuần 8 UI — Trang Đăng nhập / Tạo tài khoản: mã mời theo cờ, lỗi không lộ chi tiết, chống gửi trùng,
// chuyển hướng nội bộ, không ghi mật khẩu/token vào storage, chuyển tab bằng bàn phím, sự kiện nhân vật auth_*, máy chủ tắt.
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { act, cleanup, fireEvent, render, screen } from '@testing-library/react'
import { MemoryRouter, Route, Routes, useLocation } from 'react-router-dom'
import { ApiRequestError } from '../../src/api/client'
import { GENERIC_INVITE_ERROR, GENERIC_LOGIN_ERROR, SERVER_OFFLINE_TITLE } from '../../src/lib/auth'
import { IDLE_LONG_MS, REACTION_MS } from '../../src/lib/mascot'

const mockApi = vi.hoisted(() => ({
  hasToken: false,
  login: vi.fn(),
  register: vi.fn(),
  getPublicAuthConfig: vi.fn(),
  checkHealth: vi.fn(),
}))

vi.mock('../../src/api/client', async (importOriginal) => ({
  ...(await importOriginal<typeof import('../../src/api/client')>()),
  api: mockApi,
}))

const { AuthPage } = await import('../../src/pages/AuthPage')
const { PrivacyPage } = await import('../../src/pages/PrivacyPage')

function LocationSpy() {
  const loc = useLocation()
  return <div data-testid="location">{`${loc.pathname}${loc.search}`}</div>
}

function renderAuth(initialEntry = '/login') {
  return render(
    <MemoryRouter initialEntries={[initialEntry]}>
      <Routes>
        <Route path="/login" element={<><AuthPage defaultMode="login" /><LocationSpy /></>} />
        <Route path="/register" element={<><AuthPage defaultMode="register" /><LocationSpy /></>} />
        <Route path="/privacy" element={<><PrivacyPage /><LocationSpy /></>} />
        <Route path="*" element={<LocationSpy />} />
      </Routes>
    </MemoryRouter>,
  )
}

beforeEach(() => {
  localStorage.clear()
  sessionStorage.clear()
  mockApi.hasToken = false
  mockApi.login.mockReset()
  mockApi.register.mockReset()
  mockApi.getPublicAuthConfig.mockReset()
  mockApi.getPublicAuthConfig.mockResolvedValue({ serverOnline: true, inviteRequired: false })
  window.matchMedia = ((q: string) => ({
    matches: false,
    media: q,
    addEventListener: () => {},
    removeEventListener: () => {},
  })) as unknown as typeof window.matchMedia
  ;(globalThis as unknown as { IntersectionObserver: unknown }).IntersectionObserver = class {
    observe() {}
    disconnect() {}
  }
  Object.defineProperty(document, 'hidden', { configurable: true, get: () => false })
  Object.defineProperty(navigator, 'hardwareConcurrency', { configurable: true, get: () => 8 })
})

afterEach(() => {
  cleanup()
  vi.useRealTimers()
})

describe('Trang đăng nhập / tạo tài khoản', () => {
  it('hiển thị / ẩn ô mã mời theo cờ cấu hình công khai', async () => {
    mockApi.getPublicAuthConfig.mockResolvedValueOnce({ serverOnline: true, inviteRequired: false })
    renderAuth('/login?mode=register')
    await act(async () => { await Promise.resolve() })
    expect(screen.queryByLabelText('Mã mời')).toBeNull()

    cleanup()
    mockApi.getPublicAuthConfig.mockResolvedValueOnce({ serverOnline: true, inviteRequired: true })
    mockApi.register.mockResolvedValueOnce({ user_id: 'u1' })
    renderAuth('/login?mode=register')
    const inviteInput = await screen.findByLabelText('Mã mời')
    expect(inviteInput.hasAttribute('required')).toBe(true)

    fireEvent.change(screen.getByLabelText('Email'), { target: { value: 'hocvien@example.com' } })
    fireEvent.change(screen.getByLabelText('Mật khẩu'), { target: { value: 'matkhau123' } })
    fireEvent.click(screen.getByTestId('register-age-adult'))
    fireEvent.change(inviteInput, { target: { value: 'DEMO-2026' } })
    fireEvent.click(screen.getByRole('checkbox'))
    await act(async () => {
      fireEvent.click(screen.getByRole('button', { name: 'Tạo tài khoản' }))
    })
    expect(mockApi.register).toHaveBeenCalledWith({
      email: 'hocvien@example.com',
      password: 'matkhau123',
      age_group: 'adult',
      invite_code: 'DEMO-2026',
    })
  })

  it('thông điệp lỗi đăng nhập KHÔNG lộ email hay mật khẩu nào sai; mã mời sai trả một câu chung', async () => {
    mockApi.login.mockRejectedValueOnce(new ApiRequestError('Email không tồn tại trong hệ thống', 401, 'invalid_credentials'))
    renderAuth('/login')
    await act(async () => { await Promise.resolve() })
    fireEvent.change(screen.getByLabelText('Email'), { target: { value: 'a@b.vn' } })
    fireEvent.change(screen.getByLabelText('Mật khẩu'), { target: { value: 'sai12345' } })
    await act(async () => {
      fireEvent.click(screen.getByRole('button', { name: 'Vào học' }))
    })
    const alert = screen.getByRole('alert')
    expect(alert.textContent).toContain(GENERIC_LOGIN_ERROR)
    expect(alert.textContent).not.toContain('không tồn tại')

    // Lỗi mã mời hết lượt cũng ra đúng một câu chung
    cleanup()
    mockApi.getPublicAuthConfig.mockResolvedValueOnce({ serverOnline: true, inviteRequired: true })
    mockApi.register.mockRejectedValueOnce(new ApiRequestError('Mã mời hết lượt', 400, 'invite_exhausted'))
    renderAuth('/login?mode=register')
    const inviteInput = await screen.findByLabelText('Mã mời')
    fireEvent.change(screen.getByLabelText('Email'), { target: { value: 'a@b.vn' } })
    fireEvent.change(screen.getByLabelText('Mật khẩu'), { target: { value: 'matkhau123' } })
    fireEvent.click(screen.getByTestId('register-age-adult'))
    fireEvent.change(inviteInput, { target: { value: 'HET-LUOT' } })
    fireEvent.click(screen.getByRole('checkbox'))
    await act(async () => {
      fireEvent.click(screen.getByRole('button', { name: 'Tạo tài khoản' }))
    })
    expect(screen.getAllByRole('alert').some((el) => el.textContent?.includes(GENERIC_INVITE_ERROR))).toBe(true)
  })

  it('chống gửi trùng khi bấm nhiều lần liên tiếp; hiển thị "Đang vào…" và khóa nút', async () => {
    let resolveLogin!: () => void
    mockApi.login.mockImplementation(() => new Promise<void>((res) => { resolveLogin = res }))
    renderAuth('/login')
    await act(async () => { await Promise.resolve() })
    fireEvent.change(screen.getByLabelText('Email'), { target: { value: 'a@b.vn' } })
    fireEvent.change(screen.getByLabelText('Mật khẩu'), { target: { value: 'matkhau123' } })
    const btn = screen.getByRole('button', { name: 'Vào học' })
    const form = btn.closest('form')!
    fireEvent.submit(form)
    fireEvent.submit(form)
    fireEvent.click(btn)
    expect(mockApi.login).toHaveBeenCalledTimes(1)
    expect(screen.getByRole('button', { name: 'Đang vào…' }).hasAttribute('disabled')).toBe(true)
    await act(async () => { resolveLogin(); await Promise.resolve() })
  })

  it('chuyển hướng chỉ nội bộ: từ chối //evil.com và https://evil.com, chấp nhận /review', async () => {
    vi.useFakeTimers()
    for (const [nextParam, expected] of [
      ['//evil.com', '/learn'],
      ['https://evil.com', '/learn'],
      ['/review', '/review'],
    ] as const) {
      mockApi.login.mockResolvedValueOnce({ access_token: 't', token_type: 'bearer', expires_in: 3600 })
      renderAuth(`/login?next=${encodeURIComponent(nextParam)}`)
      await act(async () => { await Promise.resolve() })
      fireEvent.change(screen.getByLabelText('Email'), { target: { value: 'a@b.vn' } })
      fireEvent.change(screen.getByLabelText('Mật khẩu'), { target: { value: 'matkhau123' } })
      await act(async () => {
        fireEvent.click(screen.getByRole('button', { name: 'Vào học' }))
      })
      // Rùa Bảo vui happy một lần ≤ 700 ms rồi mới chuyển trang
      expect(screen.getByTestId('mascot-static').getAttribute('data-expression')).toBe('happy')
      await act(async () => { vi.advanceTimersByTime(REACTION_MS) })
      expect(screen.getByTestId('location').textContent).toBe(expected)
      cleanup()
    }
  })

  it('KHÔNG ghi mật khẩu hay token vào localStorage / sessionStorage', async () => {
    const setLocal = vi.spyOn(Storage.prototype, 'setItem')
    mockApi.login.mockResolvedValueOnce({ access_token: 'secret-token', token_type: 'bearer', expires_in: 3600 })
    renderAuth('/login')
    await act(async () => { await Promise.resolve() })
    fireEvent.change(screen.getByLabelText('Email'), { target: { value: 'a@b.vn' } })
    fireEvent.change(screen.getByLabelText('Mật khẩu'), { target: { value: 'mat-khau-bi-mat' } })
    await act(async () => {
      fireEvent.click(screen.getByRole('button', { name: 'Vào học' }))
    })
    expect(setLocal).not.toHaveBeenCalled()
    expect(localStorage.length).toBe(0)
    expect(sessionStorage.length).toBe(0)
    setLocal.mockRestore()
  })

  it('chuyển tab bằng bàn phím (ArrowRight/ArrowLeft) và nhớ tab theo URL ?mode=', async () => {
    renderAuth('/login')
    await act(async () => { await Promise.resolve() })
    const loginTab = screen.getByRole('tab', { name: 'Đăng nhập' })
    const registerTab = screen.getByRole('tab', { name: 'Tạo tài khoản' })
    expect(loginTab.getAttribute('aria-selected')).toBe('true')
    fireEvent.keyDown(loginTab, { key: 'ArrowRight' })
    expect(registerTab.getAttribute('aria-selected')).toBe('true')
    expect(screen.getByTestId('location').textContent).toContain('mode=register')
    fireEvent.keyDown(registerTab, { key: 'ArrowLeft' })
    expect(loginTab.getAttribute('aria-selected')).toBe('true')
    expect(screen.getByTestId('location').textContent).toContain('mode=login')
  })

  it('nhân vật Rùa Bảo phản ứng đúng các sự kiện auth_focus_password, auth_error, auth_idle', async () => {
    vi.useFakeTimers()
    renderAuth('/login')
    await act(async () => { await Promise.resolve() })
    const pw = screen.getByLabelText('Mật khẩu')
    fireEvent.focus(pw)
    expect(screen.getByTestId('mascot-static').getAttribute('data-expression')).toBe('cover_eyes')
    fireEvent.blur(pw)
    expect(screen.getByTestId('mascot-static').getAttribute('data-expression')).toBe('idle')

    // Nhàn rỗi 60 s → sleepy
    await act(async () => { vi.advanceTimersByTime(IDLE_LONG_MS + 100) })
    expect(screen.getByTestId('mascot-static').getAttribute('data-expression')).toBe('sleepy')

    // Lỗi đăng nhập → oops thân thiện
    mockApi.login.mockRejectedValueOnce(new ApiRequestError('Sai', 401, 'invalid_credentials'))
    fireEvent.change(screen.getByLabelText('Email'), { target: { value: 'a@b.vn' } })
    fireEvent.change(pw, { target: { value: 'sai12345' } })
    await act(async () => {
      fireEvent.click(screen.getByRole('button', { name: 'Vào học' }))
    })
    expect(screen.getByTestId('mascot-static').getAttribute('data-expression')).toBe('oops')
  })

  it('hiển thị nhân vật Buddy 2D SVG và hộp cảnh báo demo, không còn nút 3D', async () => {
    renderAuth('/login')
    await act(async () => { await Promise.resolve() })
    expect(screen.getByRole('img', { name: /Bạn đồng hành/i })).toBeTruthy()
    expect(screen.getByRole('note').textContent).toContain('Bản demo')
    expect(screen.queryByRole('button', { name: /3D/i })).toBeNull()
  })

  it('máy chủ tắt: hiện "Máy chủ demo đang tắt, thử lại sau" và nút "Thử lại" gọi lại /health', async () => {
    mockApi.getPublicAuthConfig
      .mockResolvedValueOnce({ serverOnline: false, inviteRequired: false })
      .mockResolvedValueOnce({ serverOnline: true, inviteRequired: false })
    renderAuth('/login')
    expect(await screen.findByText(SERVER_OFFLINE_TITLE)).toBeTruthy()
    await act(async () => {
      fireEvent.click(screen.getByRole('button', { name: 'Thử lại' }))
    })
    expect(mockApi.getPublicAuthConfig).toHaveBeenCalledTimes(2)
    expect(await screen.findByRole('button', { name: 'Vào học' })).toBeTruthy()
  })

  it('autocomplete chuẩn và nút hiện/ẩn mật khẩu hoạt động', async () => {
    renderAuth('/login')
    await act(async () => { await Promise.resolve() })
    const email = screen.getByLabelText('Email')
    const pw = screen.getByLabelText('Mật khẩu')
    expect(email.getAttribute('autocomplete')).toBe('username')
    expect(pw.getAttribute('autocomplete')).toBe('current-password')
    expect(pw.getAttribute('type')).toBe('password')
    const toggle = screen.getByRole('button', { name: 'Hiện mật khẩu' })
    fireEvent.click(toggle)
    expect(pw.getAttribute('type')).toBe('text')
    expect(screen.getByRole('button', { name: 'Ẩn mật khẩu' }).getAttribute('aria-pressed')).toBe('true')
  })

  it('G2: form đăng ký không chọn sẵn nhóm tuổi, bắt buộc chọn Người lớn hoặc Bé (nút >= 48px, ARIA đúng)', async () => {
    mockApi.register.mockResolvedValueOnce({ user_id: 'u-child' })
    renderAuth('/login?mode=register')
    await act(async () => { await Promise.resolve() })

    const adultBtn = screen.getByTestId('register-age-adult')
    const childBtn = screen.getByTestId('register-age-child')
    expect(adultBtn.getAttribute('role')).toBe('radio')
    expect(childBtn.getAttribute('role')).toBe('radio')
    expect(adultBtn.getAttribute('aria-checked')).toBe('false')
    expect(childBtn.getAttribute('aria-checked')).toBe('false')
    expect(adultBtn.className).toContain('min-h-12')
    expect(childBtn.className).toContain('min-h-12')

    fireEvent.change(screen.getByLabelText('Email'), { target: { value: 'be@example.com' } })
    fireEvent.change(screen.getByLabelText('Mật khẩu'), { target: { value: 'matkhau123' } })
    fireEvent.click(screen.getByRole('checkbox'))

    // Chưa chọn nhóm tuổi → chặn gửi, hiện nhắc dịu
    await act(async () => {
      fireEvent.click(screen.getByRole('button', { name: 'Tạo tài khoản' }))
    })
    expect(mockApi.register).not.toHaveBeenCalled()
    expect(screen.getAllByRole('alert').some((el) => el.textContent?.includes('Người lớn hay Bé'))).toBe(true)

    // Chọn "Bé" → gửi đúng age_group: 'child'
    fireEvent.click(childBtn)
    expect(childBtn.getAttribute('aria-checked')).toBe('true')
    expect(adultBtn.getAttribute('aria-checked')).toBe('false')
    await act(async () => {
      fireEvent.click(screen.getByRole('button', { name: 'Tạo tài khoản' }))
    })
    expect(mockApi.register).toHaveBeenCalledWith({
      email: 'be@example.com',
      password: 'matkhau123',
      age_group: 'child',
    })
  })
})
