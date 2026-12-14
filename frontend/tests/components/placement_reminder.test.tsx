// Mẫu C (docs/design/onboarding-mau.zip): thẻ "Mình chưa biết trình độ của bạn" ở trang Học.
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { act, cleanup, fireEvent, render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'

const mockApi = vi.hoisted(() => ({ getMyProfile: vi.fn(), listPlacementAttempts: vi.fn() }))
vi.mock('../../src/api/client', async (importOriginal) => ({
  ...(await importOriginal<typeof import('../../src/api/client')>()),
  api: mockApi,
}))
const { PlacementReminderCard } = await import('../../src/components/PlacementReminderCard')

const profile = (over: Record<string, unknown> = {}) => ({ user_id: 'u1', current_level_code: 'A1', age_group: 'adult', ...over })
const attempt = (status: 'in_progress' | 'completed', applied_at: string | null = null) => ({ attempt_id: 'a', status, applied_at })

async function renderCard() {
  const view = render(<MemoryRouter><PlacementReminderCard /></MemoryRouter>)
  await act(async () => { await Promise.resolve(); await Promise.resolve() })
  return view
}

afterEach(cleanup)
beforeEach(() => {
  localStorage.clear()
  mockApi.getMyProfile.mockReset().mockResolvedValue(profile())
  mockApi.listPlacementAttempts.mockReset().mockResolvedValue([])
  window.matchMedia = ((q: string) => ({ matches: false, media: q, addEventListener: () => {}, removeEventListener: () => {} })) as unknown as typeof window.matchMedia
  ;(globalThis as unknown as { IntersectionObserver: unknown }).IntersectionObserver = class { observe() {} disconnect() {} }
})

describe('Thẻ nhắc kiểm tra đầu vào — mẫu C', () => {
  it('hiện mức tự chọn, nút "Kiểm tra ngay" tới /placement', async () => {
    mockApi.getMyProfile.mockResolvedValue(profile({ current_level_code: 'A2' }))
    mockApi.listPlacementAttempts.mockResolvedValue([attempt('in_progress')])
    await renderCard()
    expect(screen.getByRole('region', { name: 'Mình chưa biết trình độ của bạn' })).toBeTruthy()
    expect(screen.getByText('Bạn đang học ở mức tự chọn: A2.')).toBeTruthy()
    expect(screen.getByRole('link', { name: 'Kiểm tra ngay' }).getAttribute('href')).toBe('/placement')
  })

  it('đã dùng kết quả bài kiểm tra → không hiện', async () => {
    mockApi.listPlacementAttempts.mockResolvedValue([attempt('completed', '2026-12-01T00:00:00Z')])
    await renderCard()
    expect(screen.queryByText('Mình chưa biết trình độ của bạn')).toBeNull()
  })

  it('đã làm xong bài kiểm tra nhưng giữ mức cũ (chưa áp dụng) → không hiện', async () => {
    mockApi.listPlacementAttempts.mockResolvedValue([attempt('completed', null)])
    await renderCard()
    expect(screen.queryByText('Mình chưa biết trình độ của bạn')).toBeNull()
  })

  it('nhóm bé → không hiện', async () => {
    mockApi.getMyProfile.mockResolvedValue(profile({ age_group: 'child' }))
    await renderCard()
    expect(screen.queryByText('Mình chưa biết trình độ của bạn')).toBeNull()
  })

  it('"Ẩn lời nhắc" ẩn ngay và nhớ cho lần sau (theo tài khoản)', async () => {
    const first = await renderCard()
    fireEvent.click(screen.getByRole('button', { name: 'Ẩn lời nhắc' }))
    expect(screen.queryByText('Mình chưa biết trình độ của bạn')).toBeNull()
    first.unmount()
    await renderCard()
    expect(screen.queryByText('Mình chưa biết trình độ của bạn')).toBeNull()
    cleanup()
    mockApi.getMyProfile.mockResolvedValue(profile({ user_id: 'u2' }))
    await renderCard()
    expect(screen.getByText('Mình chưa biết trình độ của bạn')).toBeTruthy()
  })

  it('lỗi mạng → không hiện, không văng lỗi', async () => {
    mockApi.listPlacementAttempts.mockRejectedValue(new Error('network'))
    await renderCard()
    expect(screen.queryByText('Mình chưa biết trình độ của bạn')).toBeNull()
  })
})
