/** Cấu hình điều hướng (Tuần 8 UI) — thuần, test bằng node:test. */
import type { Feature } from '../styles/tokens'

export interface NavItem {
  to: string
  label: string
  /** Tên đầy đủ cho trình đọc màn hình / chú thích khi thu gọn. */
  title: string
  feature: Feature
  icon: 'chat' | 'learn' | 'review' | 'progress' | 'errors'
  badge?: 'review'
}

/** Tối đa 5 mục chính. */
export const MAIN_NAV: NavItem[] = [
  { to: '/chat', label: 'Học', title: 'Học cùng gia sư AI', feature: 'chat', icon: 'chat' },
  { to: '/learn', label: 'Bài tập', title: 'Bài tập hôm nay', feature: 'learn', icon: 'learn' },
  { to: '/review', label: 'Ôn tập', title: 'Ôn tập hôm nay', feature: 'review', icon: 'review', badge: 'review' },
  { to: '/dashboard', label: 'Tiến bộ', title: 'Tiến bộ của bạn', feature: 'progress', icon: 'progress' },
  { to: '/errors', label: 'Lỗi của tôi', title: 'Lỗi của tôi', feature: 'learn', icon: 'errors' },
]

export type MoreAction = { kind: 'link'; to: string; label: string } | { kind: 'action'; id: 'export' | 'logout'; label: string }

/** Mục phụ, gom vào "Xem thêm" ở cuối thanh. */
export const MORE_NAV: MoreAction[] = [
  { kind: 'link', to: '/buddy', label: 'Đổi bạn đồng hành' },
  { kind: 'link', to: '/profile', label: 'Hồ sơ' },
  { kind: 'link', to: '/placement', label: 'Kiểm tra đầu vào' },
  { kind: 'action', id: 'export', label: 'Xuất dữ liệu' },
  { kind: 'link', to: '/account/delete', label: 'Xóa tài khoản' },
  { kind: 'action', id: 'logout', label: 'Đăng xuất' },
]

/** Mục chính đang chọn cho đường dẫn hiện tại (khớp tiền tố). */
export function activeMainNav(pathname: string): string | null {
  return MAIN_NAV.find((i) => pathname === i.to || pathname.startsWith(`${i.to}/`))?.to ?? null
}

/** Dưới 900 px: thanh tab dưới đáy 5 nút có chữ thay cho thanh dọc. */
export const NARROW_MAX_PX = 899
/** Cột phải chỉ hiện khi rộng ≥ 1100 px. */
export const RIGHT_RAIL_MIN_PX = 1100

/** Huy hiệu số bài ôn trên thanh điều hướng: ẩn khi 0/không rõ, "9+" khi nhiều. */
export function badgeText(count: number | null | undefined): string | null {
  if (count == null || count <= 0 || !Number.isFinite(count)) return null
  return count > 9 ? '9+' : String(Math.floor(count))
}

/** Tuần 13 (sau đăng ký): mục "Giáo viên ảo" chỉ xuất hiện trong "Xem thêm" khi máy chủ bật TEACHER_ENABLED. */
export const TEACHER_NAV: MoreAction = { kind: 'link', to: '/teacher', label: 'Giáo viên ảo (nói chuyện)' }

export function moreNavItems(teacherEnabled: boolean): MoreAction[] {
  return teacherEnabled ? [TEACHER_NAV, ...MORE_NAV] : MORE_NAV
}
