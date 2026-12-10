// Tuần 13 – Lượt 5 (H1): liên kết "Bỏ qua điều hướng" là điểm dừng Tab đầu tiên và chuyển focus vào vùng nội dung chính.
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'

const mockApi = vi.hoisted(() => ({
  hasToken: true,
  clearToken: vi.fn(),
  dashboard: vi.fn().mockResolvedValue({ streak_days: 0, done_today: 0, daily_goal: 4, review: { due_today: 0 } }),
  nextExercise: vi.fn().mockResolvedValue(null),
  reviewSummary: vi.fn().mockResolvedValue(null),
}))
vi.mock('../../src/api/client', async (importOriginal) => ({ ...(await importOriginal<typeof import('../../src/api/client')>()), api: mockApi }))
const { AppLayout } = await import('../../src/components/AppLayout')

/** Phần tử nhận focus khi bấm Tab lần đầu (jsdom không tự chuyển focus bằng Tab). */
function firstTabStop(): HTMLElement {
  const all = Array.from(document.querySelectorAll<HTMLElement>('a[href], button, input, select, textarea, summary, [tabindex]'))
  return all.filter((el) => el.tabIndex >= 0 && !el.hasAttribute('disabled'))[0]
}

beforeEach(() => { localStorage.clear(); document.body.innerHTML = '' })
afterEach(cleanup)

describe.each([
  { loggedIn: true, path: '/learn', name: 'Bỏ qua điều hướng' },
  { loggedIn: false, path: '/login', name: 'Chuyển tới nội dung chính' },
])('liên kết bỏ qua (đăng nhập: $loggedIn)', ({ loggedIn, path, name }) => {
  it('là điểm dừng Tab đầu tiên, có tên truy cập, Enter chuyển focus vào #main', () => {
    mockApi.hasToken = loggedIn
    render(<MemoryRouter initialEntries={[path]}><AppLayout><p>nội dung</p></AppLayout></MemoryRouter>)
    const link = screen.getByRole('link', { name })
    expect(firstTabStop()).toBe(link)
    link.focus()
    expect(document.activeElement).toBe(link)
    fireEvent.click(link) // trình duyệt phát click khi bấm Enter trên liên kết
    const main = document.getElementById('main')
    expect(main).toBeTruthy()
    expect(document.activeElement).toBe(main)
    expect(main!.textContent).toContain('nội dung')
    if (loggedIn) expect(main!.tagName).toBe('MAIN')
  })
})
