// Ánh xạ mã lỗi máy chủ (src/lib/apiErrors.ts).
import { test } from 'node:test'
import assert from 'node:assert/strict'
import { LIMIT_CODES, LLM_CODES, busyMessage, canRetry, isLimitCode, isLlmCode, messageForCode, messageForError } from '../src/lib/apiErrors.ts'

test('phân nhóm mã: giới hạn ứng dụng và lỗi gia sư AI tách biệt', () => {
  for (const code of LIMIT_CODES) { assert.ok(isLimitCode(code), code); assert.ok(!isLlmCode(code), code) }
  for (const code of LLM_CODES) { assert.ok(isLlmCode(code), code); assert.ok(!isLimitCode(code), code) }
  assert.ok(!isLimitCode('internal_error'))
  assert.ok(!isLlmCode('internal_error'))
  assert.ok(!isLimitCode('placement_superseded'))
})

test('canRetry: chỉ chặn lỗi mà gửi lại y nguyên vô ích', () => {
  for (const code of ['llm_content_blocked', 'llm_not_configured', 'message_too_long', 'validation_error']) {
    assert.equal(canRetry(code), false, code)
  }
  for (const code of ['llm_timeout', 'llm_provider_error', 'llm_rate_limited', 'chat_rate_limited', 'internal_error', 'network_error', 'unknown']) {
    assert.equal(canRetry(code), true, code)
  }
})

test('messageForCode: ưu tiên bản dịch, rồi thông điệp máy chủ, rồi câu chung', () => {
  assert.equal(messageForCode('chat_rate_limited', 'Too many'), 'Bạn đang gửi tin hơi nhanh.')
  assert.equal(messageForCode('chat_daily_limit_reached'), 'Bạn đã dùng hết lượt hỏi gia sư AI hôm nay.')
  assert.equal(messageForCode('message_too_long', 'Tin nhắn dài tối đa 2000 ký tự.'), 'Tin nhắn dài tối đa 2000 ký tự.')
  assert.equal(messageForCode(null), 'Chưa làm được, thử lại nhé.')
  assert.equal(messageForCode('ma_la'), 'Chưa làm được, thử lại nhé.')
  assert.equal(messageForCode('ma_la', 'llm_provider_error at gram-en-a1'), 'Chưa làm được, thử lại nhé.')  // mã lạ: không hiện câu máy chủ
  assert.equal(messageForCode('validation_error', 'Lỗi ở document_id'), 'Chưa làm được, thử lại nhé.')  // câu có mã nội bộ: chặn
  assert.equal(messageForError(new Error('TypeError: x.document_id is undefined')), 'Chưa làm được, thử lại nhé.')
  assert.equal(messageForError({ code: 'invalid_credentials', message: 'Email hoặc mật khẩu không đúng.' }), 'Email hoặc mật khẩu không đúng.')
  assert.equal(messageForError({ code: 'ma_la', message: 'raw' }, 'Câu riêng'), 'Câu riêng')
  // Mọi mã giới hạn và mã gia sư AI đều có bản dịch tiếng Việt.
  for (const code of [...LIMIT_CODES, ...LLM_CODES]) assert.notEqual(messageForCode(code, 'SERVER'), 'SERVER', code)
})

test('Tuần 13 bước 4: giới hạn của giáo viên ảo có câu riêng, không rơi vào "Gia sư AI đang bận"', () => {
  assert.equal(busyMessage(429, 'teacher_daily_limit'), 'Hôm nay bạn đã luyện đủ số phiên với giáo viên rồi. Mai mình nói tiếp nhé!')
  assert.equal(busyMessage(429, 'teacher_rate_limited'), 'Bạn đang gửi hơi nhanh. Đợi một chút nhé.')
  assert.ok(isLimitCode('teacher_daily_limit') && isLimitCode('teacher_rate_limited'))
  assert.match(busyMessage(503, 'service_busy') ?? '', /đang bận/)
})
