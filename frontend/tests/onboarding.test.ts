// Chào mừng + thẻ nhắc kiểm tra đầu vào (src/lib/onboarding.ts) — mẫu B + C.
import { test } from 'node:test'
import assert from 'node:assert/strict'
import {
  afterRegisterPath, allowedStep, onboardingEnabled, profilePatch, readChoices, saveChoices, shouldShowReminder, summaryChips, welcomeStep,
} from '../src/lib/onboarding.ts'

test('chỉ người lớn/teen đi qua /welcome; bé giữ luồng cũ (chọn bạn đồng hành rồi vào học)', () => {
  assert.equal(onboardingEnabled('adult'), true)
  assert.equal(onboardingEnabled('teen'), true)
  assert.equal(onboardingEnabled(undefined), true)
  assert.equal(onboardingEnabled('child'), false)
  assert.equal(afterRegisterPath('adult'), '/welcome')
  assert.equal(afterRegisterPath('child'), '/buddy')
})

test('bước /welcome: 1–5, giá trị lạ về 1; không mở bước chưa tới, tải lại giữ bước đang ở', () => {
  assert.equal(welcomeStep(null), 1)
  assert.equal(welcomeStep('3'), 3)
  assert.equal(welcomeStep('5'), 5)
  assert.equal(welcomeStep('6'), 1)
  assert.equal(welcomeStep('2.5'), 1)
  assert.equal(welcomeStep('abc'), 1)
  assert.equal(allowedStep(5, 1), 1)
  assert.equal(allowedStep(3, 3), 3)
  assert.equal(allowedStep(2, 4), 2) // quay lại bước trước luôn được
})

const profile = { current_level_code: 'A1', learning_goal: 'Luyện thi IELTS', daily_goal: 10 }

test('PATCH chỉ gồm trường đã chọn và khác giá trị cũ; "Mình chưa biết" không đổi bậc', () => {
  assert.deepEqual(profilePatch({ reached: 1 }, profile), {})
  assert.deepEqual(profilePatch({ reached: 4, level: 'A1', daily: 10 }, profile), {})
  assert.deepEqual(profilePatch({ reached: 4, level: '?' }, profile), {})
  assert.deepEqual(profilePatch({ reached: 4, level: 'B1', goal: 'Du lịch', daily: 20 }, profile),
    { current_level_code: 'B1', learning_goal: 'Du lịch', daily_goal: 20 })
})

test('thẻ tóm tắt mẫu B: lựa chọn vừa chọn, chưa chọn thì giá trị đang dùng, không có thì bỏ', () => {
  assert.deepEqual(summaryChips({ reached: 5, level: 'A2', goal: 'Giao tiếp', daily: 5 }, profile), ['Trình độ A2', 'Giao tiếp', '5 câu/ngày'])
  assert.deepEqual(summaryChips({ reached: 5, level: '?' }, profile), ['Chưa biết trình độ', 'Luyện thi IELTS', '10 câu/ngày'])
  assert.deepEqual(summaryChips({ reached: 5 }, { current_level_code: 'A1', learning_goal: null }), ['Trình độ A1'])
})

test('lựa chọn lưu theo phiên và theo tài khoản; dữ liệu hỏng thì bắt đầu lại từ bước 1', () => {
  const store = new Map<string, string>()
  ;(globalThis as { sessionStorage?: unknown }).sessionStorage = {
    getItem: (k: string) => store.get(k) ?? null, setItem: (k: string, v: string) => { store.set(k, v) },
  }
  try {
    saveChoices('u1', { reached: 3, level: 'B1', daily: 20, privacyRead: true })
    assert.deepEqual(readChoices('u1'), { reached: 3, level: 'B1', daily: 20, privacyRead: true })
    assert.deepEqual(readChoices('u2'), { reached: 1 })
    store.set('alt_welcome_choices:u3', '{hỏng')
    assert.deepEqual(readChoices('u3'), { reached: 1 })
    store.set('alt_welcome_choices:u4', JSON.stringify({ reached: 99, level: 7 }))
    assert.deepEqual(readChoices('u4'), { reached: 5 })
  } finally {
    delete (globalThis as { sessionStorage?: unknown }).sessionStorage
  }
})

test('thẻ nhắc: ẩn khi đã có lượt kiểm tra hoàn thành (dù giữ mức cũ), khi là bé hoặc khi đã bấm "Ẩn lời nhắc"', () => {
  const none: { status: string }[] = []
  const inProgress = [{ status: 'in_progress' }]
  const completedKeptLevel = [{ status: 'completed' }] // hoàn thành nhưng không áp dụng (giữ mức cũ)
  assert.equal(shouldShowReminder('adult', none, false), true)
  assert.equal(shouldShowReminder('adult', inProgress, false), true)
  assert.equal(shouldShowReminder('adult', completedKeptLevel, false), false)
  assert.equal(shouldShowReminder('adult', [{ status: 'in_progress' }, { status: 'completed' }], false), false)
  assert.equal(shouldShowReminder('child', none, false), false)
  assert.equal(shouldShowReminder('teen', none, true), false)
})
