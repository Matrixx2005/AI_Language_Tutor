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
  /** Tối ưu giao diện mục 7: 'dark' | 'light' (mặc định sáng), nhớ theo thiết bị. */
  theme: 'alt_pref_theme',
  /** Trang bộ từ: '1' = xem dạng danh sách, mặc định thẻ lật. */
  vocabList: 'alt_pref_vocab_list',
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

/**
 * Gắn tùy chọn lên <html> để CSS dùng được (tối ưu giao diện, sau đăng ký): data-reduced-motion="1" tắt mọi animation,
 * data-theme="dark" bật chế độ tối.
 * Gọi một lần lúc khởi động và mỗi khi 'prefs-changed'.
 */
export function applyDocumentPrefs(root: { dataset: Record<string, string | undefined> } | null = globalThis.document?.documentElement ?? null): void {
  if (!root) return
  root.dataset.reducedMotion = readFlag('reducedMotion') ? '1' : '0'
  root.dataset.theme = isDarkTheme() ? 'dark' : 'light'
}

export function isDarkTheme(): boolean {
  return readPref('theme') === 'dark'
}

export function setDarkTheme(on: boolean): void {
  writePref('theme', on ? 'dark' : 'light')
}

export function watchDocumentPrefs(): void {
  applyDocumentPrefs()
  try {
    // Tab ẩn → tạm dừng hiệu ứng CSS (đỡ pin); mở lại thì chạy tiếp.
    const doc = globalThis.document
    const sync = () => { doc.documentElement.dataset.tabHidden = doc.visibilityState === 'hidden' ? '1' : '0' }
    doc?.addEventListener('visibilitychange', sync)
    globalThis.addEventListener?.('prefs-changed', () => applyDocumentPrefs())
  } catch {
    // môi trường không có sự kiện
  }
}
