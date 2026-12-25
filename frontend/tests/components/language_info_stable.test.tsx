// Hồi quy: chưa có (hoặc không tải được) dữ liệu ngôn ngữ thì useLanguageInfo vẫn trả cùng một tham chiếu,
// nếu không trang "Lỗi của tôi" tính lại nhóm lỗi vô hạn (React: Maximum update depth exceeded).
import { afterEach, beforeEach, expect, it, vi } from 'vitest'
import { act, cleanup, render, renderHook, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { api } from '../../src/api/client'
import { clearLanguageCache, useLanguageInfo } from '../../src/hooks/useLanguageInfo'
import { ErrorsPage } from '../../src/pages/ErrorsPage'

beforeEach(() => {
  clearLanguageCache()
  vi.spyOn(api, 'getMyProfile').mockRejectedValue(new Error('x'))
  vi.spyOn(api, 'exerciseHistory').mockResolvedValue([])
  vi.spyOn(api, 'errorSummary').mockResolvedValue({ top_error_types: [] } as never)
  vi.spyOn(api, 'dashboard').mockRejectedValue(new Error('x'))
})
afterEach(() => { cleanup(); vi.restoreAllMocks() })

it('giữ nguyên tham chiếu giữa các lần vẽ', async () => {
  const { result, rerender } = renderHook(() => useLanguageInfo())
  await act(async () => { await new Promise((r) => setTimeout(r, 20)) })
  const first = result.current
  rerender()
  expect(result.current.errorTypes).toBe(first.errorTypes)
  expect(result.current.lessons).toBe(first.lessons)
  expect(result.current.errorNames).toBe(first.errorNames)
})

it('ErrorsPage không lặp vô hạn khi không tải được tên loại lỗi', async () => {
  const error = vi.spyOn(console, 'error').mockImplementation(() => {})
  render(<MemoryRouter><ErrorsPage /></MemoryRouter>)
  await act(async () => { await new Promise((r) => setTimeout(r, 150)) })
  expect(screen.getByRole('heading', { name: 'Lỗi của tôi' })).toBeTruthy()
  expect(error.mock.calls.filter(([m]) => String(m).includes('Maximum update depth'))).toEqual([])
})
