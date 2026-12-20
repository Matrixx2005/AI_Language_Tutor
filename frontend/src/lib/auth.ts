/**
 * Logic THUẦN cho trang Đăng nhập / Tạo tài khoản (Tuần 8 UI).
 * Không phụ thuộc React/DOM — kiểm thử trực tiếp bằng node:test.
 */
import { GENERIC_ERROR, messageForCode } from './apiErrors.ts'
import { tr } from '../i18n.ts'

export type AuthMode = 'login' | 'register'
export const AUTH_MODES: readonly AuthMode[] = ['login', 'register'] as const

/** Quy tắc mật khẩu khớp NGUYÊN VĂN backend/app/schemas/auth.py (không tự bịa thêm quy tắc). */
export const PASSWORD_MIN_LENGTH = 8
export const PASSWORD_MAX_LENGTH = 128

/** Câu thông báo chung cho lỗi đăng nhập — KHÔNG lộ riêng email hay mật khẩu sai. */
export const GENERIC_LOGIN_ERROR = tr('Email hoặc mật khẩu chưa đúng. Vui lòng kiểm tra lại.')
/** Câu thông báo chung cho lỗi mã mời — không lộ chi tiết trạng thái mã. */
export const GENERIC_INVITE_ERROR = tr('Mã mời không hợp lệ hoặc đã hết lượt sử dụng.')
export const SERVER_OFFLINE_TITLE = tr('Máy chủ demo đang tắt, thử lại sau')

export function parseAuthMode(value: string | null | undefined, fallback: AuthMode = 'login'): AuthMode {
  return value === 'register' ? 'register' : value === 'login' ? 'login' : fallback
}

/** Chuyển tab bằng bàn phím theo mẫu WAI-ARIA tablist (ArrowLeft / ArrowRight / Home / End). */
export function nextAuthTab(current: AuthMode, key: string): AuthMode | null {
  if (key === 'ArrowRight' || key === 'ArrowLeft') return current === 'login' ? 'register' : 'login'
  if (key === 'Home') return 'login'
  if (key === 'End') return 'register'
  return null
}

/**
 * Chống chuyển hướng mở (open redirect): CHỈ chấp nhận đường dẫn nội bộ cùng nguồn.
 * Từ chối //evil.com, https://evil.com, /\evil.com, javascript:..., ký tự điều khiển, hoặc trỏ lại /login|/register.
 */
export function sanitizeRedirect(target: string | null | undefined, fallback = '/learn'): string {
  if (!target) return fallback
  const trimmed = target.trim()
  if (!trimmed.startsWith('/')) return fallback
  if (trimmed.startsWith('//') || trimmed.startsWith('/\\')) return fallback
  if (/[\r\n\t\0]/.test(trimmed)) return fallback
  // Tách phần path để kiểm tra scheme ẩn và chặn vòng lặp về trang đăng nhập.
  const pathname = trimmed.split(/[?#]/)[0]
  if (pathname.includes('\\') || pathname.includes(':')) return fallback
  if (pathname === '/login' || pathname === '/register') return fallback
  return trimmed
}

export interface PasswordCheck {
  lengthOk: boolean
  maxLengthOk: boolean
  differsFromEmail: boolean
  valid: boolean
  /** 0 = rỗng, 1 = chưa đạt, 2 = đạt tối thiểu, 3 = đủ dài (≥ 12 ký tự, vẫn chỉ dựa trên quy tắc độ dài sẵn có). */
  score: 0 | 1 | 2 | 3
  label: string
}

/**
 * Thanh độ mạnh mật khẩu CHỈ dùng đúng 2 quy tắc của backend (8–128 ký tự và khác email).
 * Không tự đặt thêm quy tắc chữ hoa / ký tự đặc biệt.
 */
export function evaluatePasswordStrength(password: string, email: string): PasswordCheck {
  if (!password) {
    return { lengthOk: false, maxLengthOk: true, differsFromEmail: true, valid: false, score: 0, label: tr('Nhập mật khẩu từ 8 đến 128 ký tự') }
  }
  const lengthOk = password.length >= PASSWORD_MIN_LENGTH
  const maxLengthOk = password.length <= PASSWORD_MAX_LENGTH
  const normalizedEmail = email.trim().toLowerCase()
  const differsFromEmail = !normalizedEmail || password.trim().toLowerCase() !== normalizedEmail
  if (!maxLengthOk) {
    return { lengthOk, maxLengthOk, differsFromEmail, valid: false, score: 1, label: tr('Tối đa {0} ký tự', PASSWORD_MAX_LENGTH) }
  }
  if (!differsFromEmail) {
    return { lengthOk, maxLengthOk, differsFromEmail, valid: false, score: 1, label: tr('Mật khẩu không được trùng với email') }
  }
  if (!lengthOk) {
    return { lengthOk, maxLengthOk, differsFromEmail, valid: false, score: 1, label: tr('Cần ít nhất {0} ký tự ({1}/{2})', PASSWORD_MIN_LENGTH, password.length, PASSWORD_MIN_LENGTH) }
  }
  if (password.length >= 12) {
    return { lengthOk, maxLengthOk, differsFromEmail, valid: true, score: 3, label: tr('Đạt yêu cầu (mật khẩu dài)') }
  }
  return { lengthOk, maxLengthOk, differsFromEmail, valid: true, score: 2, label: tr('Đạt yêu cầu') }
}

/** Đọc giá trị cookie theo tên từ chuỗi `document.cookie` (hàm thuần để test CSRF header). */
export function readCookie(cookieHeader: string, name: string): string | null {
  if (!cookieHeader) return null
  for (const part of cookieHeader.split(';')) {
    const idx = part.indexOf('=')
    if (idx === -1) continue
    if (part.slice(0, idx).trim() === name) {
      return decodeURIComponent(part.slice(idx + 1).trim())
    }
  }
  return null
}

/** Suy ra URL /health từ VITE_API_BASE_URL (ví dụ http://127.0.0.1:8000/api/v1 → http://127.0.0.1:8000/health; /api/v1 → /health). */
export function healthUrlFromApiBase(apiBaseUrl: string): string {
  const clean = apiBaseUrl.replace(/\/+$/, '')
  const root = clean.replace(/\/api\/v\d+$/, '')
  return `${root}/health`
}

/** Đọc cờ chế độ mã mời từ cấu hình công khai (/system/status hoặc config tương đương). Mặc định false nếu backend chưa hỗ trợ. */
export function extractInviteRequired(payload: unknown): boolean {
  if (!payload || typeof payload !== 'object') return false
  const obj = payload as Record<string, unknown>
  return Boolean(obj.invite_required ?? obj.invite_only ?? obj.registration_invite_required ?? false)
}

export interface AuthErrorLike {
  status?: number
  code?: string
  message?: string
  details?: Array<Record<string, string>>
  retryAfterSeconds?: number
}

export interface AuthErrorView {
  serverDown: boolean
  rateLimited: boolean
  retryAfterSeconds?: number
  formError: string
  fieldErrors: Record<string, string>
}

const INVITE_ERROR_CODES = new Set(['invite_invalid', 'invite_expired', 'invite_exhausted', 'invite_required', 'invalid_invite_code'])

export function isServerUnavailableError(err: AuthErrorLike | null | undefined): boolean {
  if (!err) return false
  return err.status === 0 || err.code === 'network_error' || err.status === 502 || err.status === 503 || err.status === 504
}

/**
 * Chuẩn hóa lỗi xác thực cho UI:
 * - Đăng nhập: sai thông tin luôn trả MỘT câu chung, không phân biệt email hay mật khẩu sai.
 * - Mã mời: sai/hết lượt luôn trả MỘT câu chung.
 * - Quá giới hạn: trả rateLimited + retryAfterSeconds.
 * - Máy chủ tắt: trả serverDown = true.
 */
export function mapAuthError(mode: AuthMode, err: AuthErrorLike): AuthErrorView {
  if (isServerUnavailableError(err)) {
    return { serverDown: true, rateLimited: false, formError: SERVER_OFFLINE_TITLE, fieldErrors: {} }
  }
  if (err.code === 'auth_rate_limited' || err.status === 429) {
    return {
      serverDown: false,
      rateLimited: true,
      retryAfterSeconds: err.retryAfterSeconds ?? 60,
      formError: '',
      fieldErrors: {},
    }
  }
  if (mode === 'login') {
    // Không bao giờ tách riêng "email không tồn tại" hay "sai mật khẩu".
    return { serverDown: false, rateLimited: false, formError: GENERIC_LOGIN_ERROR, fieldErrors: {} }
  }
  // Đăng ký
  if (err.code && INVITE_ERROR_CODES.has(err.code)) {
    return { serverDown: false, rateLimited: false, formError: GENERIC_INVITE_ERROR, fieldErrors: { invite_code: GENERIC_INVITE_ERROR } }
  }
  if (err.code === 'email_already_registered' || err.status === 409) {
    return {
      serverDown: false,
      rateLimited: false,
      formError: tr('Không thể tạo tài khoản với email này. Hãy kiểm tra lại hoặc chuyển sang Đăng nhập.'),
      fieldErrors: {},
    }
  }
  if (err.code === 'validation_error') {
    const fieldErrors: Record<string, string> = {}
    for (const item of err.details ?? []) {
      if (item.field === 'invite_code') fieldErrors.invite_code = GENERIC_INVITE_ERROR
      else if (item.field) fieldErrors[item.field] = item.message
    }
    return {
      serverDown: false,
      rateLimited: false,
      formError: fieldErrors.invite_code ? GENERIC_INVITE_ERROR : tr('Vui lòng kiểm tra lại thông tin đã nhập.'),
      fieldErrors,
    }
  }
  // Mã lạ: không hiện nguyên văn câu máy chủ (tối ưu giao diện, mục 1a).
  const known = messageForCode(err.code, err.message)
  return { serverDown: false, rateLimited: false, formError: known === GENERIC_ERROR ? tr('Tạo tài khoản chưa thành công. Vui lòng thử lại.') : known, fieldErrors: {} }
}
