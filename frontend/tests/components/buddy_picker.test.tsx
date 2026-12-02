import { beforeEach, describe, expect, it, vi } from 'vitest'
import { act, fireEvent, render, screen } from '@testing-library/react'
import { MemoryRouter, Route, Routes, useLocation } from 'react-router-dom'

const mockApi = vi.hoisted(() => ({
  updateBuddy: vi.fn(),
}))

vi.mock('../../src/api/client', async (importOriginal) => ({
  ...(await importOriginal<typeof import('../../src/api/client')>()),
  api: mockApi,
}))

const { BuddyPickerPage } = await import('../../src/pages/BuddyPickerPage')

function LocationSpy() {
  const loc = useLocation()
  return <div data-testid="loc">{loc.pathname}</div>
}

function renderPicker() {
  return render(
    <MemoryRouter initialEntries={['/buddy']}>
      <Routes>
        <Route path="/buddy" element={<><BuddyPickerPage /><LocationSpy /></>} />
        <Route path="/learn" element={<LocationSpy />} />
      </Routes>
    </MemoryRouter>,
  )
}

describe('Màn chọn bạn đồng hành (/buddy — Tuần 11)', () => {
  beforeEach(() => {
    localStorage.clear()
    mockApi.updateBuddy.mockReset()
    window.matchMedia = ((q: string) => ({
      matches: false,
      media: q,
      addEventListener: () => {},
      removeEventListener: () => {},
    })) as unknown as typeof window.matchMedia
  })

  it('chọn nhân vật, đổi màu, đặt tên hợp lệ và lưu về /learn', async () => {
    mockApi.updateBuddy.mockResolvedValueOnce({
      buddy_kind: 'bunny',
      buddy_color: 'hong',
      buddy_name: 'Thỏ Xinh',
    })
    renderPicker()

    const bunnyBtn = screen.getByRole('button', { name: /Thỏ Bông/i })
    fireEvent.click(bunnyBtn)
    expect(bunnyBtn.getAttribute('aria-pressed')).toBe('true')

    const pinkBtn = screen.getByRole('button', { name: 'Màu Hồng' })
    fireEvent.click(pinkBtn)
    expect(pinkBtn.getAttribute('aria-pressed')).toBe('true')

    const nameInput = screen.getByLabelText(/Đặt tên cho bạn/i)
    fireEvent.change(nameInput, { target: { value: 'Thỏ Xinh' } })

    await act(async () => {
      fireEvent.click(screen.getByRole('button', { name: 'Chọn bạn này' }))
    })
    expect(mockApi.updateBuddy).toHaveBeenCalledWith({
      buddy_kind: 'bunny',
      buddy_color: 'hong',
      buddy_name: 'Thỏ Xinh',
    })
    expect(screen.getByTestId('loc').textContent).toBe('/learn')
  })

  it('chặn tên rỗng và tên quá 14 ký tự, nút Ngẫu nhiên hoạt động', () => {
    renderPicker()
    const nameInput = screen.getByLabelText(/Đặt tên cho bạn/i)

    fireEvent.change(nameInput, { target: { value: '   ' } })
    fireEvent.click(screen.getByRole('button', { name: 'Chọn bạn này' }))
    expect(screen.getByRole('alert').textContent).toContain('1–14 ký tự')
    expect(mockApi.updateBuddy).not.toHaveBeenCalled()

    fireEvent.change(nameInput, { target: { value: 'Tên này quá mười bốn ký tự' } })
    fireEvent.click(screen.getByRole('button', { name: 'Chọn bạn này' }))
    expect(screen.getByRole('alert').textContent).toContain('tối đa 14 ký tự')
    expect(mockApi.updateBuddy).not.toHaveBeenCalled()

    fireEvent.click(screen.getByRole('button', { name: 'Ngẫu nhiên' }))
    expect(screen.queryByRole('alert')).toBeNull()
  })
})
