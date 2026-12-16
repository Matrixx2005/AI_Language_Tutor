/** Thời gian chờ: đọc Retry-After, đếm ngược theo mốc kết thúc, định dạng tiếng Việt. Không phụ thuộc React. */
import { tr } from '../i18n.ts'

/**
 * Retry-After (RFC 9110): số giây nguyên hoặc ngày giờ HTTP. Trả số giây nguyên (≥ 0) hoặc undefined
 * nếu thiếu/không hợp lệ.
 */
export function parseRetryAfter(value: string | null | undefined, nowMs: number = Date.now()): number | undefined {
  if (!value) return undefined
  const trimmed = value.trim()
  if (/^\d+$/.test(trimmed)) return Number.parseInt(trimmed, 10)
  // Chỉ nhận ngày HTTP (IMF-fixdate, ví dụ "Tue, 24 Nov 2026 10:00:30 GMT"): Date.parse quá dễ dãi,
  // "-5" bị hiểu thành năm -5.
  if (!/^[A-Za-z]{3}, /.test(trimmed)) return undefined
  const at = Date.parse(trimmed)
  if (Number.isNaN(at)) return undefined
  return Math.max(0, Math.ceil((at - nowMs) / 1000))
}

/** Giây còn lại tính từ MỐC KẾT THÚC (không trôi khi tab bị ẩn hay timer chạy chậm). */
export function secondsLeft(endMs: number, nowMs: number): number {
  return Math.max(0, Math.ceil((endMs - nowMs) / 1000))
}

/** "12 giây", "2 phút 5 giây", "1 giờ 3 phút". */
export function formatWait(seconds: number): string {
  const s = Math.max(0, Math.ceil(seconds))
  if (s < 60) return tr('{0} giây', s)
  if (s < 3600) {
    const minutes = Math.floor(s / 60)
    const rest = s % 60
    return rest ? tr('{0} phút {1} giây', minutes, rest) : tr('{0} phút', minutes)
  }
  const hours = Math.floor(s / 3600)
  const minutes = Math.ceil((s % 3600) / 60)
  if (minutes === 60) return tr('{0} giờ', hours + 1)
  return minutes ? tr('{0} giờ {1} phút', hours, minutes) : tr('{0} giờ', hours)
}

/** Dạng xấp xỉ cho thời gian dài (ví dụ hết lượt trong ngày): "khoảng 5 giờ 12 phút". */
export function formatWaitApprox(seconds: number): string {
  const s = Math.max(0, Math.ceil(seconds))
  if (s < 60) return tr('khoảng {0} giây', Math.max(1, s))
  if (s < 3600) return tr('khoảng {0} phút', Math.ceil(s / 60))
  return tr('khoảng {0}', formatWait(s))
}
