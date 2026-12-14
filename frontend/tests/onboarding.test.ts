// Chào mừng + thẻ nhắc kiểm tra đầu vào (src/lib/onboarding.ts) — mẫu B + C.
import { test } from 'node:test'
import assert from 'node:assert/strict'
import { afterRegisterPath, onboardingEnabled, shouldShowReminder, welcomeStep } from '../src/lib/onboarding.ts'

test('chỉ người lớn/teen đi qua /welcome; bé giữ luồng cũ (chọn bạn đồng hành rồi vào học)', () => {
  assert.equal(onboardingEnabled('adult'), true)
  assert.equal(onboardingEnabled('teen'), true)
  assert.equal(onboardingEnabled(undefined), true)
  assert.equal(onboardingEnabled('child'), false)
  assert.equal(afterRegisterPath('adult'), '/welcome')
  assert.equal(afterRegisterPath('child'), '/buddy')
})

test('bước /welcome: chỉ 1 hoặc 3 (bước 2 là /buddy)', () => {
  assert.equal(welcomeStep(null), 1)
  assert.equal(welcomeStep('3'), 3)
  assert.equal(welcomeStep('2'), 1)
  assert.equal(welcomeStep('abc'), 1)
})

test('thẻ nhắc: ẩn khi đã dùng kết quả bài kiểm tra, khi là bé hoặc khi đã bấm "Ẩn lời nhắc"', () => {
  const none: { applied_at: string | null }[] = []
  const notApplied = [{ applied_at: null }]
  const applied = [{ applied_at: null }, { applied_at: '2026-12-01T00:00:00Z' }]
  assert.equal(shouldShowReminder('adult', none, false), true)
  assert.equal(shouldShowReminder('adult', notApplied, false), true)
  assert.equal(shouldShowReminder('adult', applied, false), false)
  assert.equal(shouldShowReminder('child', none, false), false)
  assert.equal(shouldShowReminder('teen', none, true), false)
})
