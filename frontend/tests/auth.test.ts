// Tuần 8 UI — Trang đăng nhập/đăng ký: kiểm thử logic thuần (redirect, lỗi không lộ chi tiết, quy tắc mật khẩu, tab, cờ mã mời).
import { test } from 'node:test'
import assert from 'node:assert/strict'
import {
  evaluatePasswordStrength,
  extractInviteRequired,
  GENERIC_INVITE_ERROR,
  GENERIC_LOGIN_ERROR,
  healthUrlFromApiBase,
  mapAuthError,
  nextAuthTab,
  parseAuthMode,
  readCookie,
  sanitizeRedirect,
} from '../src/lib/auth.ts'

test('sanitizeRedirect: chỉ chấp nhận đường dẫn nội bộ, từ chối chuyển hướng mở', () => {
  assert.equal(sanitizeRedirect('/learn'), '/learn')
  assert.equal(sanitizeRedirect('/review'), '/review')
  assert.equal(sanitizeRedirect('/chat?attempt=abc-123'), '/chat?attempt=abc-123')
  // Từ chối mọi URL ngoài / protocol-relative / backslash / scheme / vòng lặp login
  for (const bad of [
    '//evil.com',
    '//evil.com/learn',
    'https://evil.com',
    'http://evil.com/learn',
    '/\\evil.com',
    'javascript:alert(1)',
    '/https:evil.com',
    'learn',
    '/login',
    '/register',
    '/learn\r\nSet-Cookie: a=1',
    '',
    null,
    undefined,
  ]) {
    assert.equal(sanitizeRedirect(bad), '/learn', `phải từ chối: ${String(bad)}`)
  }
})

test('mapAuthError: đăng nhập sai luôn trả MỘT câu chung, không lộ email hay mật khẩu sai', () => {
  const wrongCred = mapAuthError('login', { status: 401, code: 'invalid_credentials', message: 'Email không tồn tại' })
  const emailVal = mapAuthError('login', { status: 422, code: 'validation_error', details: [{ field: 'email', message: 'Email sai định dạng' }] })
  const passVal = mapAuthError('login', { status: 422, code: 'validation_error', details: [{ field: 'password', message: 'Mật khẩu quá ngắn' }] })
  assert.equal(wrongCred.formError, GENERIC_LOGIN_ERROR)
  assert.equal(emailVal.formError, GENERIC_LOGIN_ERROR)
  assert.equal(passVal.formError, GENERIC_LOGIN_ERROR)
  assert.deepEqual(emailVal.fieldErrors, {})
  assert.deepEqual(passVal.fieldErrors, {})
})

test('mapAuthError: mã mời sai/hết lượt trả một câu chung; rate limit có thời gian chờ; máy chủ tắt báo serverDown', () => {
  for (const code of ['invite_invalid', 'invite_expired', 'invite_exhausted', 'invite_required']) {
    const r = mapAuthError('register', { status: 400, code })
    assert.equal(r.formError, GENERIC_INVITE_ERROR)
    assert.equal(r.fieldErrors.invite_code, GENERIC_INVITE_ERROR)
  }
  const limited = mapAuthError('login', { status: 429, code: 'auth_rate_limited', retryAfterSeconds: 45 })
  assert.equal(limited.rateLimited, true)
  assert.equal(limited.retryAfterSeconds, 45)
  assert.equal(mapAuthError('login', { status: 0, code: 'network_error' }).serverDown, true)
  assert.equal(mapAuthError('login', { status: 503, code: 'http_error' }).serverDown, true)
})

test('evaluatePasswordStrength: chỉ dùng quy tắc của backend (8–128 ký tự và khác email)', () => {
  assert.equal(evaluatePasswordStrength('', 'a@b.vn').score, 0)
  assert.equal(evaluatePasswordStrength('1234567', 'a@b.vn').valid, false)
  // 8 ký tự thường (không cần chữ hoa/ký tự đặc biệt) vẫn ĐẠT đúng như backend
  assert.equal(evaluatePasswordStrength('abcdefgh', 'a@b.vn').valid, true)
  assert.equal(evaluatePasswordStrength('a@b.vn12', 'a@b.vn12').valid, false)
  assert.equal(evaluatePasswordStrength('a'.repeat(129), 'a@b.vn').valid, false)
  assert.equal(evaluatePasswordStrength('matkhau12345', 'a@b.vn').score, 3)
})

test('parseAuthMode, nextAuthTab, extractInviteRequired, healthUrlFromApiBase', () => {
  assert.equal(parseAuthMode('register'), 'register')
  assert.equal(parseAuthMode('login'), 'login')
  assert.equal(parseAuthMode('other', 'register'), 'register')
  assert.equal(nextAuthTab('login', 'ArrowRight'), 'register')
  assert.equal(nextAuthTab('register', 'ArrowLeft'), 'login')
  assert.equal(nextAuthTab('login', 'End'), 'register')
  assert.equal(nextAuthTab('register', 'Home'), 'login')
  assert.equal(nextAuthTab('login', 'Enter'), null)
  assert.equal(extractInviteRequired({ invite_required: true }), true)
  assert.equal(extractInviteRequired({ invite_only: true }), true)
  assert.equal(extractInviteRequired({ database: 'ok' }), false)
  assert.equal(extractInviteRequired(null), false)
  assert.equal(healthUrlFromApiBase('http://127.0.0.1:8000/api/v1'), 'http://127.0.0.1:8000/health')
  assert.equal(healthUrlFromApiBase('/api/v1'), '/health')
  assert.equal(readCookie('a=1; alt_csrf=tok-123; b=2', 'alt_csrf'), 'tok-123')
  assert.equal(readCookie('a=1', 'alt_csrf'), null)
})
