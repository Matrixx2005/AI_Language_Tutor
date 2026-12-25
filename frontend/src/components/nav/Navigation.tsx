/**
 * Thanh bên trái (≥ 1024 px) + menu đáy nổi (< 1024 px) + menu tài khoản (nút avatar). Một <nav> chính duy nhất mỗi bố cục.
 * Vùng chạm ≥ 48 px, aria-current cho mục đang chọn, điều hướng bàn phím bằng Tab/Enter; menu tài khoản là nút mở/đóng
 * (aria-expanded), Esc để đóng — không bẫy Tab.
 */
import { useEffect, useRef, useState } from 'react'
import { Link, useLocation } from 'react-router-dom'
import { ChevronsLeft, ChevronsRight, ChevronUp } from 'lucide-react'
import { activeMainNav, badgeText, MAIN_NAV, moreNavItems, SIDE_NAV, type NavItem } from '../../lib/nav'
import { useTeacherFeature } from '../../hooks/useFeatures'
import { useBuddy } from '../../lib/buddy'
import { Buddy } from '../buddy/Buddy'
import { Icon, type IconName } from '../Icon'
import { tr } from '../../i18n.ts'

const ICONS: Record<NavItem['icon'], IconName> = { home: 'home', chat: 'chat', learn: 'book', review: 'cards', vocab: 'book', progress: 'trophy', errors: 'alert', explore: 'compass' }

function NavEntry({ item, dueToday, compact, variant }: { item: NavItem; dueToday: number | null; compact: boolean; variant: 'side' | 'bottom' }) {
  const location = useLocation()
  const current = activeMainNav(location.pathname, variant === 'side' ? SIDE_NAV : MAIN_NAV) === item.to
  const badge = item.badge === 'review' ? badgeText(dueToday) : null
  const label = badge ? tr('{0} ({1} bài đến hạn)', item.title, badge) : item.title
  return (
    // Link (không phải NavLink): NavLink tự đặt aria-current theo route của chính nó, đè giá trị đã tính cho trang con.
    <Link to={item.to} data-feature={item.feature} aria-current={current ? 'page' : undefined} aria-label={label} title={compact ? item.title : undefined}
      className={`nav-item nav-item-${variant} ${current ? 'is-current' : ''} ${compact ? 'is-compact' : ''}`}>
      <span className="nav-icon" aria-hidden="true">
        <Icon name={ICONS[item.icon]} size={variant === 'side' ? 24 : 22} />
        {badge && <span className="nav-badge">{badge}</span>}
      </span>
      {(!compact || variant === 'bottom') && <span className="nav-label">{item.label}</span>}
    </Link>
  )
}

/**
 * Menu tài khoản (tối ưu giao diện mục 3): nút avatar mở danh sách Hồ sơ, Tiến bộ, Lỗi của tôi, xuất dữ liệu, đăng xuất…
 * Nút thật, aria-expanded, Esc hoặc bấm ra ngoài để đóng; không bẫy Tab.
 */
export function AccountMenu({ onAction, learnerName = '', variant = 'side', compact = false }: {
  onAction: (id: 'export' | 'logout') => void; learnerName?: string; variant?: 'side' | 'top'; compact?: boolean
}) {
  const [open, setOpen] = useState(false)
  const ref = useRef<HTMLDivElement>(null)
  const location = useLocation()
  const teacherEnabled = useTeacherFeature()
  const buddy = useBuddy()
  useEffect(() => setOpen(false), [location.pathname])
  useEffect(() => {
    if (!open) return
    const onKey = (e: KeyboardEvent) => { if (e.key === 'Escape') setOpen(false) }
    const onClick = (e: MouseEvent) => { if (ref.current && !ref.current.contains(e.target as Node)) setOpen(false) }
    window.addEventListener('keydown', onKey)
    window.addEventListener('mousedown', onClick)
    return () => { window.removeEventListener('keydown', onKey); window.removeEventListener('mousedown', onClick) }
  }, [open])
  const showName = variant === 'side' && !compact
  return (
    <div ref={ref} className="relative">
      <button type="button" className={`account-button account-button--${variant} ${compact ? 'is-compact' : ''}`} aria-expanded={open} aria-controls="account-menu"
        aria-label={tr('Tài khoản và tùy chọn')} title={compact ? tr('Tài khoản và tùy chọn') : undefined} onClick={() => setOpen((v) => !v)}>
        <span className="account-avatar" aria-hidden="true"><Buddy kind={buddy.kind} color={buddy.color} size={30} /></span>
        {showName && <span className="min-w-0 flex-1 truncate text-left">{learnerName || tr('Tài khoản')}</span>}
        {showName && <ChevronUp size={18} aria-hidden="true" className={open ? '' : 'rotate-180'} />}
      </button>
      {open && (
        <ul id="account-menu" className={`more-menu ${variant === 'side' ? 'more-menu-up' : 'more-menu-down'}`}>
          {moreNavItems(teacherEnabled).map((m) => (
            <li key={m.label}>
              {m.kind === 'link'
                ? <Link to={m.to} className="more-item">{m.label}</Link>
                : <button type="button" className="more-item" onClick={() => { setOpen(false); onAction(m.id) }}>{m.label}</button>}
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}

export function SideNav({ dueToday, collapsed, learnerName = '', onToggle, onAction }: { dueToday: number | null; collapsed: boolean; learnerName?: string; onToggle: () => void; onAction: (id: 'export' | 'logout') => void }) {
  const buddy = useBuddy()
  return (
    <aside className={`side-nav ${collapsed ? 'is-collapsed' : ''}`}>
      <Link to="/learn" className="side-brand" aria-label={tr('Học cùng bạn — trang Học')}>
        <span className="side-brand-icon" aria-hidden="true">
          <Buddy kind={buddy.kind} color={buddy.color} size={34} title={buddy.name} />
        </span>
        {!collapsed && (
          <span className="min-w-0">
            <strong className="block truncate font-display text-lg leading-tight">{tr('Học cùng bạn')}</strong>
            <span className="block truncate text-xs muted-text">{learnerName ? `${learnerName} & ${buddy.name}` : buddy.name}</span>
          </span>
        )}
      </Link>
      <nav aria-label={tr('Điều hướng chính')} className="flex flex-1 flex-col gap-1.5">
        {SIDE_NAV.map((item) => <NavEntry key={item.to} item={item} dueToday={dueToday} compact={collapsed} variant="side" />)}
      </nav>
      <div className="flex flex-col gap-1.5">
        <AccountMenu onAction={onAction} learnerName={learnerName} compact={collapsed} />
        <button type="button" className={`nav-item nav-item-side ${collapsed ? 'is-compact' : ''}`} onClick={onToggle} aria-pressed={collapsed}
          aria-label={collapsed ? tr('Mở rộng thanh điều hướng') : tr('Thu gọn thanh điều hướng')}>
          <span className="nav-icon" aria-hidden="true">{collapsed ? <ChevronsRight size={22} /> : <ChevronsLeft size={22} />}</span>
          {!collapsed && <span className="nav-label">{tr('Thu gọn')}</span>}
        </button>
      </div>
    </aside>
  )
}

export function BottomTabs({ dueToday }: { dueToday: number | null }) {
  return (
    <nav aria-label={tr('Điều hướng chính')} className="bottom-tabs">
      {MAIN_NAV.map((item) => <NavEntry key={item.to} item={item} dueToday={dueToday} compact={false} variant="bottom" />)}
    </nav>
  )
}
