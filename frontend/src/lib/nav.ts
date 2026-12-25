/** Cấu hình điều hướng (Tuần 8 UI) — thuần, test bằng node:test. */
import type { Feature } from '../styles/tokens'
import { tr } from '../i18n.ts'

export interface NavItem {
  to: string
  label: string
  /** Tên đầy đủ cho trình đọc màn hình / chú thích khi thu gọn. */
  title: string
  feature: Feature | 'explore' | 'errors'
  icon: 'home' | 'chat' | 'learn' | 'review' | 'vocab' | 'progress' | 'errors' | 'explore'
  badge?: 'review'
}

/**
 * Tối ưu giao diện mục 3 (sau đăng ký): 4 mục chính — Học, Ôn tập, Gia sư, Khám phá.
 * Từ vựng là ô trong Khám phá (và lối tắt ở trang Học), /vocab tô mục Khám phá.
 */
export const MAIN_NAV: NavItem[] = [
  { to: '/learn', label: tr('Học'), title: tr('Học hôm nay'), feature: 'learn', icon: 'home' },
  { to: '/review', label: tr('Ôn tập'), title: tr('Ôn tập hôm nay'), feature: 'review', icon: 'review', badge: 'review' },
  { to: '/chat', label: tr('Gia sư'), title: tr('Hỏi gia sư AI'), feature: 'chat', icon: 'chat' },
  { to: '/explore', label: tr('Khám phá'), title: tr('Khám phá thêm'), feature: 'explore', icon: 'explore' },
]

/** Thanh trái (≥ 1024 px) có thêm "Lỗi của tôi" trước Khám phá; menu đáy vẫn 4 mục. */
export const SIDE_NAV: NavItem[] = [
  ...MAIN_NAV.slice(0, 3),
  { to: '/errors', label: tr('Lỗi của tôi'), title: tr('Lỗi của tôi'), feature: 'errors', icon: 'errors' },
  ...MAIN_NAV.slice(3),
]

export type MoreAction = { kind: 'link'; to: string; label: string } | { kind: 'action'; id: 'export' | 'logout'; label: string }

/** Mục phụ, gom vào menu tài khoản (nút avatar). */
export const MORE_NAV: MoreAction[] = [
  { kind: 'link', to: '/dashboard', label: tr('Tiến bộ') },
  { kind: 'link', to: '/errors', label: tr('Lỗi của tôi') },
  { kind: 'link', to: '/buddy', label: tr('Đổi bạn đồng hành') },
  { kind: 'link', to: '/profile', label: tr('Hồ sơ') },
  { kind: 'link', to: '/placement', label: tr('Kiểm tra đầu vào') },
  { kind: 'action', id: 'export', label: tr('Xuất dữ liệu') },
  { kind: 'link', to: '/account/delete', label: tr('Xóa tài khoản') },
  { kind: 'action', id: 'logout', label: tr('Đăng xuất') },
]

/** Trang con thuộc mục chính nào (để tô đúng mục khi đang ở trang không có trên thanh). */
const NAV_PARENT: Record<string, string> = {
  '/lesson': '/learn', '/practice': '/learn',
  '/vocab': '/explore', '/exams': '/explore', '/packs': '/explore', '/teacher': '/explore', '/dashboard': '/explore', '/errors': '/explore',
}

function matches(pathname: string, to: string): boolean {
  return pathname === to || pathname.startsWith(`${to}/`)
}

/** Mục đang chọn trong danh sách đang hiển thị (khớp tiền tố, rồi trang con). */
export function activeMainNav(pathname: string, items: NavItem[] = MAIN_NAV): string | null {
  const direct = items.find((i) => matches(pathname, i.to))?.to
  if (direct) return direct
  return Object.entries(NAV_PARENT).find(([child]) => matches(pathname, child))?.[1] ?? null
}

/** Dưới 1024 px: menu đáy nổi thay cho thanh bên trái (240 px từ 1024 px). */
export const NARROW_MAX_PX = 1023
/** Cột phải chỉ hiện khi rộng ≥ 1100 px. */
export const RIGHT_RAIL_MIN_PX = 1100

/** Huy hiệu số bài ôn trên thanh điều hướng: ẩn khi 0/không rõ, "9+" khi nhiều. */
export function badgeText(count: number | null | undefined): string | null {
  if (count == null || count <= 0 || !Number.isFinite(count)) return null
  return count > 9 ? '9+' : String(Math.floor(count))
}

/** Tuần 13 (sau đăng ký): mục "Giáo viên ảo" chỉ xuất hiện trong menu tài khoản khi máy chủ bật TEACHER_ENABLED. */
export const TEACHER_NAV: MoreAction = { kind: 'link', to: '/teacher', label: tr('Giáo viên ảo (nói chuyện)') }

export function moreNavItems(teacherEnabled: boolean): MoreAction[] {
  return teacherEnabled ? [TEACHER_NAV, ...MORE_NAV] : MORE_NAV
}
