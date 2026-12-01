// Tuần 8: trang Xóa tài khoản nối với POST /api/v1/account/delete (sai mật khẩu 403 không đăng xuất, 429 đếm ngược, 204 xóa phiên về /login).
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { act, cleanup, fireEvent, render, screen } from '@testing-library/react'
import { MemoryRouter, Route, Routes, useLocation } from 'react-router-dom'
import { ApiRequestError } from '../../src/api/client'

const mockApi = vi.hoisted(() => ({
  hasToken: true,
  clearToken: vi.fn(),
  deleteAccount: vi.fn(),
}))

vi.mock('../../src/api/client', async (importOriginal) => ({
  ...(await importOriginal<typeof import('../../src/api/client')>()),
  api: mockApi,
}))

const { AccountDeletePage } = await import('../../src/pages/AccountDeletePage')

function LoginSpy() {
  const loc = useLocation()
  const state = loc.state as { message?: string } | null
  return <div data-testid="login-page">{state?.message || loc.pathname}</div>
}

function renderPage() {
  return render(
    <MemoryRouter initialEntries={['/account/delete']}>
      <Routes>
        <Route path="/account/delete" element={<AccountDeletePage />} />
        <Route path="/login" element={<LoginSpy />} />
      </Routes>
    </MemoryRouter>,
  )
}

beforeEach(() => {
  mockApi.clearToken.mockReset()
  mockApi.deleteAccount.mockReset()
})
afterEach(cleanup)

describe('AccountDeletePage', () => {
  it('sai mật khẩu (403): báo lỗi, KHÔNG xóa token đăng nhập', async () => {
    mockApi.deleteAccount.mockRejectedValueOnce(new ApiRequestError('Mật khẩu không đúng.', 403, 'password_incorrect'))
    renderPage()
    fireEvent.change(screen.getByLabelText('Nhập lại mật khẩu để xác nhận'), { target: { value: 'sai-mat-khau' } })
    fireEvent.click(screen.getByRole('checkbox'))
    await act(async () => {
      fireEvent.click(screen.getByRole('button', { name: 'Xóa vĩnh viễn tài khoản' }))
    })
    expect(screen.getByRole('alert').textContent).toContain('Mật khẩu không đúng')
    expect(mockApi.clearToken).not.toHaveBeenCalled()
  })

  it('xóa thành công (204): xóa trạng thái phiên và chuyển về /login kèm thông báo', async () => {
    mockApi.deleteAccount.mockResolvedValueOnce(undefined)
    renderPage()
    fireEvent.change(screen.getByLabelText('Nhập lại mật khẩu để xác nhận'), { target: { value: 'mat-khau-dung' } })
    fireEvent.click(screen.getByRole('checkbox'))
    await act(async () => {
      fireEvent.click(screen.getByRole('button', { name: 'Xóa vĩnh viễn tài khoản' }))
    })
    expect(mockApi.deleteAccount).toHaveBeenCalledWith('mat-khau-dung')
    expect(mockApi.clearToken).toHaveBeenCalledTimes(1)
    expect(screen.getByTestId('login-page').textContent).toContain('đã được xóa')
  })
})
