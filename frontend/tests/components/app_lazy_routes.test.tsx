// Sau đăng ký (2026-12-20): mọi trang nạp lười — App hiện "Đang tải…" (có role=status) rồi mới tới trang thật,
// thanh điều hướng (AppLayout) vẫn ở nguyên trong lúc tải.
import { afterEach, describe, expect, it, vi } from 'vitest'
import { cleanup, render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'

const mockApi = vi.hoisted(() => ({
  hasToken: false,
  clearToken: vi.fn(),
  dashboard: vi.fn().mockResolvedValue({ streak_days: 0, done_today: 0, daily_goal: 4, review: { due_today: 0 } }),
  nextExercise: vi.fn().mockResolvedValue(null),
  reviewSummary: vi.fn().mockResolvedValue(null),
}))
vi.mock('../../src/api/client', async (importOriginal) => ({ ...(await importOriginal<typeof import('../../src/api/client')>()), api: mockApi }))
const { default: App } = await import('../../src/App')

afterEach(cleanup)

describe('App nạp trang lười', () => {
  it('/privacy: hiện "Đang tải…" trong lúc tải, sau đó là trang thật; vùng nội dung chính có sẵn từ đầu', async () => {
    render(<MemoryRouter initialEntries={['/privacy']}><App /></MemoryRouter>)
    expect(screen.getByRole('status').textContent).toBe('Đang tải…')
    expect(document.getElementById('main')).toBeTruthy()
    expect(await screen.findByRole('heading', { name: /Chính sách riêng tư/ }, { timeout: 10000 })).toBeTruthy()
    expect(screen.queryByText('Đang tải…')).toBeNull()
  })
})
