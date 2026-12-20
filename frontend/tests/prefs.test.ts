// Tối ưu giao diện mục 2 + 7 (sau đăng ký): tùy chọn gắn lên <html> — giảm chuyển động, chế độ tối; storage bị chặn vẫn chạy.
import { test } from 'node:test'
import assert from 'node:assert/strict'
import { applyDocumentPrefs, isDarkTheme, PREF_KEYS, setDarkTheme, writeFlag } from '../src/lib/prefs.ts'

function fakeStorage(blocked = false) {
  const data = new Map<string, string>()
  return {
    getItem: (k: string) => { if (blocked) throw new Error('blocked'); return data.get(k) ?? null },
    setItem: (k: string, v: string) => { if (blocked) throw new Error('blocked'); data.set(k, v) },
  }
}

test('chế độ tối: mặc định sáng; bật/tắt lưu theo thiết bị và gắn data-theme', () => {
  Object.defineProperty(globalThis, 'localStorage', { value: fakeStorage(), configurable: true })
  const root = { dataset: {} as Record<string, string | undefined> }
  applyDocumentPrefs(root)
  assert.equal(root.dataset.theme, 'light')
  assert.equal(isDarkTheme(), false)
  setDarkTheme(true)
  assert.equal(globalThis.localStorage.getItem(PREF_KEYS.theme), 'dark')
  applyDocumentPrefs(root)
  assert.equal(root.dataset.theme, 'dark')
  writeFlag('reducedMotion', true)
  applyDocumentPrefs(root)
  assert.equal(root.dataset.reducedMotion, '1')
  setDarkTheme(false)
  applyDocumentPrefs(root)
  assert.equal(root.dataset.theme, 'light')
})

test('localStorage bị chặn: không ném lỗi, về chế độ sáng', () => {
  Object.defineProperty(globalThis, 'localStorage', { value: fakeStorage(true), configurable: true })
  const root = { dataset: {} as Record<string, string | undefined> }
  assert.doesNotThrow(() => { setDarkTheme(true); applyDocumentPrefs(root) })
  assert.equal(root.dataset.theme, 'light')
  assert.equal(root.dataset.reducedMotion, '0')
})
