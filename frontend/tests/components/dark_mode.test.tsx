// Tối ưu giao diện mục 7 (sau đăng ký): công tắc chế độ tối trong Hồ sơ — nút thật (aria-pressed), nhớ theo thiết bị.
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { api, ApiRequestError } from '../../src/api/client'
import { clearLanguageCache } from '../../src/hooks/useLanguageInfo'
import { watchDocumentPrefs } from '../../src/lib/prefs'
import { ProfilePage } from '../../src/pages/ProfilePage'

const off = () => Promise.reject(new ApiRequestError('off', 404, 'not_found'))

beforeEach(() => {
  localStorage.clear()
  clearLanguageCache()
  vi.spyOn(api, 'getMyProfile').mockResolvedValue({ email: 'a@b.c', language_code: 'en', age_group: 'adult', daily_goal: 5 } as never)
  vi.spyOn(api, 'getLanguage').mockResolvedValue({ language_code: 'en', levels: [], error_types: [], lessons: [] } as never)
  vi.spyOn(api, 'dashboard').mockImplementation(off as never)
  vi.spyOn(api, 'vocabSummary').mockImplementation(off as never)
  vi.spyOn(api, 'weeklyLetter').mockImplementation(off as never)
  watchDocumentPrefs()
})
afterEach(() => { cleanup(); vi.restoreAllMocks(); document.documentElement.dataset.theme = 'light' })

describe('Chế độ tối', () => {
  it('bật trong Hồ sơ → <html data-theme="dark">, lưu localStorage; mở lại trang vẫn bật; tắt về sáng', async () => {
    render(<MemoryRouter><ProfilePage /></MemoryRouter>)
    const sw = await screen.findByRole('button', { name: 'Chế độ tối' })
    expect(sw.getAttribute('aria-pressed')).toBe('false')
    expect(document.documentElement.dataset.theme).toBe('light')
    fireEvent.click(sw)
    expect(sw.getAttribute('aria-pressed')).toBe('true')
    expect(document.documentElement.dataset.theme).toBe('dark')
    expect(localStorage.getItem('alt_pref_theme')).toBe('dark')
    cleanup()
    render(<MemoryRouter><ProfilePage /></MemoryRouter>)
    const again = await screen.findByRole('button', { name: 'Chế độ tối' })
    expect(again.getAttribute('aria-pressed')).toBe('true')
    fireEvent.click(again)
    expect(document.documentElement.dataset.theme).toBe('light')
  })
})
