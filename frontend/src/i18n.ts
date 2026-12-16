/**
 * Ngôn ngữ giao diện (Việt/Anh). Chuỗi tiếng Việt trong mã nguồn chính là khóa; bản tiếng Anh nằm ở `i18n.en.ts`.
 * Đổi ngôn ngữ thì tải lại trang, nên hằng số cấp module (nhãn, thực đơn…) gọi `tr` lúc nạp vẫn đúng.
 * Test `tests/i18n.test.ts` báo lỗi khi có chuỗi chưa bọc `tr` hoặc chưa có bản tiếng Anh.
 */
import { EN } from './i18n.en.ts'
import { readPref, writePref } from './lib/prefs.ts'

export type UiLanguage = 'vi' | 'en'
export const UI_LANGUAGE_HEADER = 'X-UI-Language'

export const uiLanguage: UiLanguage = readPref('uiLanguage', 'vi') === 'en' ? 'en' : 'vi'
export const dateLocale = uiLanguage === 'en' ? 'en-GB' : 'vi-VN'

type Arg = string | number | boolean | null | undefined

/** Điền `{0}`; bản tiếng Anh dùng thêm `{0|day|days}` để chọn số ít/số nhiều theo tham số. */
export function format(text: string, args: Arg[]): string {
  if (args.length === 0) return text
  return text.replace(/\{(\d+)(?:\|([^|}]*)\|([^}]*))?\}/g, (_m, i: string, one?: string, many?: string) => {
    const value = args[Number(i)]
    if (one !== undefined) return Number(value) === 1 ? one : (many ?? '')
    return value === null || value === undefined || typeof value === 'boolean' ? '' : String(value)
  })
}

export function tr(vi: string, ...args: Arg[]): string {
  return format(uiLanguage === 'en' ? (EN[vi] ?? vi) : vi, args)
}

export function changeUiLanguage(next: UiLanguage): void {
  writePref('uiLanguage', next)
  if (next !== uiLanguage) window.location.reload()
}
