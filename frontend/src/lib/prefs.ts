/**
 * Tùy chọn giao diện của người dùng, lưu localStorage (mọi truy cập bọc try/catch — chế độ riêng tư/bị chặn vẫn chạy).
 * Đổi tùy chọn → phát sự kiện 'prefs-changed' để các thành phần cập nhật.
 */
export const PREF_KEYS = {
  navCollapsed: 'alt_pref_nav_collapsed',
  reducedMotion: 'alt_pref_reduced_motion',
  hideMascot: 'alt_pref_hide_mascot',
  disable3d: 'alt_pref_disable_3d',
  uiLanguage: 'alt_pref_ui_language',
} as const

export type PrefKey = keyof typeof PREF_KEYS

export function readPref(key: PrefKey, fallback = ''): string {
  try {
    return globalThis.localStorage?.getItem(PREF_KEYS[key]) ?? fallback
  } catch {
    return fallback
  }
}

export function readFlag(key: PrefKey): boolean {
  return readPref(key) === '1'
}

export function writePref(key: PrefKey, value: string): void {
  try {
    globalThis.localStorage?.setItem(PREF_KEYS[key], value)
  } catch {
    // Không lưu được (bị chặn) → chỉ giữ trong phiên hiện tại.
  }
  try {
    globalThis.dispatchEvent?.(new Event('prefs-changed'))
  } catch {
    // môi trường không có Event (node:test)
  }
}

export function writeFlag(key: PrefKey, on: boolean): void {
  writePref(key, on ? '1' : '0')
}
