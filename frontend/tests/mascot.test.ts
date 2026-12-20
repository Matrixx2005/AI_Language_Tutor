// Tuần 8 UI: MascotDirector, quyết định bật/tắt chuyển động, máy yếu, chớp mắt tất định, cấu hình điều hướng, xuất dữ liệu.
import { test } from 'node:test'
import assert from 'node:assert/strict'
import {
  BLINK_MAX_MS, BLINK_MIN_MS, blinkScheduler, directMascot, isLowEndDevice, loopMotionAllowed, mulberry32, REACTION_MS, reactionAllowed,
  type MascotEvent, type MotionInputs,
} from '../src/lib/mascot.ts'
import { activeMainNav, MAIN_NAV, MORE_NAV } from '../src/lib/nav.ts'
import { buildExport, exportFileName } from '../src/lib/exportData.ts'

test('MascotDirector: mọi sự kiện → biểu cảm đúng; sai thì thân thiện', () => {
  const expect: Record<MascotEvent, string> = {
    thinking: 'think',
    answer_correct: 'happy',
    answer_wrong: 'oops',
    level_up: 'happy',
    review_due: 'idle',
    idle: 'idle',
    idle_long: 'sleepy',
    auth_focus_password: 'cover_eyes',
    auth_error: 'oops',
    auth_success: 'happy',
    auth_idle: 'sleepy',
  }
  for (const [event, expression] of Object.entries(expect)) assert.equal(directMascot(event as MascotEvent).expression, expression, event)
  assert.equal(directMascot('review_due', { dueCount: 3 }).bubble, 'Có 3 bài cần ôn hôm nay.')
  assert.equal(directMascot('review_due', { dueCount: 0 }).bubble, null)
  assert.doesNotMatch(directMascot('answer_wrong').bubble!, /sai|kém|tệ/i)
  assert.equal(directMascot('answer_correct').reaction, 'hop')
  assert.equal(directMascot('idle_long').reaction, null)
  assert.equal(directMascot('auth_focus_password').reaction, null) // che mắt tức thì, không hoạt ảnh lặp
  assert.equal(directMascot('auth_error').reaction, 'tilt')
  assert.equal(directMascot('auth_success').reaction, 'hop')
  assert.equal(directMascot('auth_idle').reaction, null)
  assert.ok(REACTION_MS >= 400 && REACTION_MS <= 700)
})

const ON: MotionInputs = { prefersReducedMotion: false, documentHidden: false, inViewport: true, userReducedMotion: false, lowEndDevice: false }

test('chuyển động lặp chỉ bật khi KHÔNG có lý do tắt nào', () => {
  assert.equal(loopMotionAllowed(ON), true)
  assert.equal(loopMotionAllowed({ ...ON, prefersReducedMotion: true }), false)
  assert.equal(loopMotionAllowed({ ...ON, documentHidden: true }), false)
  assert.equal(loopMotionAllowed({ ...ON, inViewport: false }), false)
  assert.equal(loopMotionAllowed({ ...ON, userReducedMotion: true }), false)
  assert.equal(loopMotionAllowed({ ...ON, lowEndDevice: true }), false)
  assert.equal(reactionAllowed(ON), true)
  assert.equal(reactionAllowed({ ...ON, prefersReducedMotion: true }), false)
  assert.equal(reactionAllowed({ ...ON, userReducedMotion: true }), false)
  assert.equal(reactionAllowed({ ...ON, lowEndDevice: true }), false)
})

test('máy yếu: ≤ 2 nhân hoặc ≤ 2 GB; thiếu thông tin thì không coi là yếu', () => {
  assert.equal(isLowEndDevice({ hardwareConcurrency: 2 }), true)
  assert.equal(isLowEndDevice({ hardwareConcurrency: 4, deviceMemory: 2 }), true)
  assert.equal(isLowEndDevice({ hardwareConcurrency: 8, deviceMemory: 8 }), false)
  assert.equal(isLowEndDevice({}), false)
  assert.equal(isLowEndDevice({ hardwareConcurrency: 0 }), false)
})

test('chớp mắt tất định theo hạt giống, khoảng 3–6 s', () => {
  const a = blinkScheduler(42), b = blinkScheduler(42), c = blinkScheduler(7)
  const sa = Array.from({ length: 50 }, a), sb = Array.from({ length: 50 }, b), sc = Array.from({ length: 50 }, c)
  assert.deepEqual(sa, sb)
  assert.notDeepEqual(sa, sc)
  assert.ok(sa.every((x) => x >= BLINK_MIN_MS && x <= BLINK_MAX_MS))
  assert.ok(new Set(sa).size > 10) // thật sự ngẫu nhiên, không đều đặn
  const r = mulberry32(1)
  assert.ok(Array.from({ length: 100 }, r).every((x) => x >= 0 && x < 1))
})

test('điều hướng (tối ưu giao diện mục 3): 4 mục chính, Tiến bộ + Lỗi của tôi vào menu tài khoản, khớp đường dẫn', () => {
  assert.equal(MAIN_NAV.length, 4)
  assert.deepEqual(MAIN_NAV.map((i) => i.label), ['Học', 'Ôn tập', 'Gia sư', 'Khám phá'])
  assert.deepEqual(MAIN_NAV.map((i) => i.to), ['/learn', '/review', '/chat', '/explore'])
  assert.deepEqual(MORE_NAV.map((i) => i.label), ['Tiến bộ', 'Lỗi của tôi', 'Đổi bạn đồng hành', 'Hồ sơ', 'Kiểm tra đầu vào', 'Xuất dữ liệu', 'Xóa tài khoản', 'Đăng xuất'])
  // Trang con tô đúng mục chính; trang tài khoản thì không tô mục nào.
  assert.equal(activeMainNav('/lesson'), '/learn')
  assert.equal(activeMainNav('/practice'), '/learn')
  assert.equal(activeMainNav('/vocab/sets/travel'), '/explore')  // Từ vựng là ô trong Khám phá
  assert.equal(activeMainNav('/packs/pack-a1'), '/explore')
  assert.equal(activeMainNav('/dashboard'), '/explore')
  assert.equal(activeMainNav('/errors'), '/explore')
  assert.equal(activeMainNav('/explore'), '/explore')
  assert.equal(MAIN_NAV.find((i) => i.to === '/review')?.badge, 'review')
  assert.equal(activeMainNav('/learn'), '/learn')
  assert.equal(activeMainNav('/chat'), '/chat')
  assert.equal(activeMainNav('/learner'), null) // không khớp nhầm tiền tố
  assert.equal(activeMainNav('/profile'), null)
})

test('xuất dữ liệu: có định dạng, thời điểm, không thêm mật khẩu', () => {
  const now = new Date('2026-12-01T08:00:00Z')
  const out = buildExport({ profile: { email: 'a@b.c' }, dashboard: {}, exerciseHistory: [], errorSummary: {}, chats: [] }, now)
  assert.equal(out.format, 'ai-language-tutor-export-v1')
  assert.equal(out.exported_at, '2026-12-01T08:00:00.000Z')
  assert.doesNotMatch(JSON.stringify(out), /password|access_token/)
  assert.equal(exportFileName(now), 'du-lieu-hoc-tap-2026-12-01.json')
})
