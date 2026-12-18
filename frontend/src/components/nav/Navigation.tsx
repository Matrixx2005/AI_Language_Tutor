/**
 * Thanh điều hướng dọc + thanh tab dưới đáy + "Xem thêm" (Tuần 8 UI). Một <nav> chính duy nhất trên mỗi bố cục.
 * Vùng chạm ≥ 48 px, aria-current cho mục đang chọn, điều hướng bàn phím bằng Tab/Enter; "Xem thêm" là nút mở/đóng
 * (aria-expanded), Esc để đóng — không bẫy Tab.
 */
import { useEffect, useRef, useState } from 'react'
import { Link, useLocation } from 'react-router-dom'
import { AlertTriangle, BookMarked, BookOpenCheck, ChevronsLeft, ChevronsRight, Compass, Ellipsis, MessagesSquare, Repeat, Sprout } from 'lucide-react'
import { activeMainNav, badgeText, MAIN_NAV, moreNavItems, type NavItem } from '../../lib/nav'
import { useTeacherFeature } from '../../hooks/useFeatures'
import { useBuddy } from '../../lib/buddy'
import { Buddy } from '../buddy/Buddy'
import { tr } from '../../i18n.ts'

const ICONS = { chat: MessagesSquare, learn: BookOpenCheck, review: Repeat, vocab: BookMarked, progress: Sprout, errors: AlertTriangle, explore: Compass } as const

function NavEntry({ item, dueToday, compact, variant }: { item: NavItem; dueToday: number | null; compact: boolean; variant: 'side' | 'bottom' }) {
  const location = useLocation()
  const current = activeMainNav(location.pathname) === item.to
  const Icon = ICONS[item.icon]
  const badge = item.badge === 'review' ? badgeText(dueToday) : null
  const label = badge ? tr('{0} ({1} bài đến hạn)', item.title, badge) : item.title
  return (
    // Link (không phải NavLink): NavLink tự đặt aria-current theo route của chính nó, đè giá trị đã tính cho trang con.
    <Link to={item.to} data-feature={item.feature} aria-current={current ? 'page' : undefined} aria-label={label} title={compact ? item.title : undefined}
      className={`nav-item nav-item-${variant} ${current ? 'is-current' : ''} ${compact ? 'is-compact' : ''}`}>
      <span className="nav-icon" aria-hidden="true">
        <Icon size={variant === 'side' ? 24 : 22} />
        {badge && <span className="nav-badge">{badge}</span>}
      </span>
      {(!compact || variant === 'bottom') && <span className="nav-label">{item.label}</span>}
    </Link>
  )
}

export function MoreMenu({ onAction, compact = false, placement = 'up' }: { onAction: (id: 'export' | 'logout') => void; compact?: boolean; placement?: 'up' | 'down' }) {
  const [open, setOpen] = useState(false)
  const ref = useRef<HTMLDivElement>(null)
  const location = useLocation()
  const teacherEnabled = useTeacherFeature()
  useEffect(() => setOpen(false), [location.pathname])
  useEffect(() => {
    if (!open) return
    const onKey = (e: KeyboardEvent) => { if (e.key === 'Escape') setOpen(false) }
    const onClick = (e: MouseEvent) => { if (ref.current && !ref.current.contains(e.target as Node)) setOpen(false) }
    window.addEventListener('keydown', onKey)
    window.addEventListener('mousedown', onClick)
    return () => { window.removeEventListener('keydown', onKey); window.removeEventListener('mousedown', onClick) }
  }, [open])
  return (
    <div ref={ref} className="relative">
      <button type="button" className={`nav-item nav-item-side ${compact ? 'is-compact' : ''}`} aria-expanded={open} aria-controls="more-menu"
        aria-label={tr('Xem thêm')} title={compact ? tr('Xem thêm') : undefined} onClick={() => setOpen((v) => !v)}>
        <span className="nav-icon" aria-hidden="true"><Ellipsis size={24} /></span>
        {!compact && <span className="nav-label">{tr('Xem thêm')}</span>}
      </button>
      {open && (
        <ul id="more-menu" className={`more-menu ${placement === 'up' ? 'more-menu-up' : 'more-menu-down'}`}>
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
        {MAIN_NAV.map((item) => <NavEntry key={item.to} item={item} dueToday={dueToday} compact={collapsed} variant="side" />)}
      </nav>
      <div className="flex flex-col gap-1.5">
        <MoreMenu onAction={onAction} compact={collapsed} />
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
