import { useEffect, useState } from 'react'
import { BookOpen, BookOpenCheck, LogOut, MessagesSquare, Repeat, Sprout, UserRound } from 'lucide-react'
import { Link, NavLink, useLocation, useNavigate } from 'react-router-dom'
import { api } from '../api/client'
import { clearLanguageCache } from '../hooks/useLanguageInfo'
import { badgeText } from '../lib/nav'

const NAV = [
  { to: '/learn', label: 'Học', icon: BookOpenCheck, feature: 'learn' },
  { to: '/review', label: 'Ôn', icon: Repeat, feature: 'review' },
  { to: '/chat', label: 'Chat', icon: MessagesSquare, feature: 'chat' },
  { to: '/dashboard', label: 'Tiến bộ', icon: Sprout, feature: 'progress' },
  { to: '/profile', label: 'Hồ sơ', icon: UserRound, feature: 'chat' },
] as const

/** Xóa mọi trạng thái phía trình duyệt của phiên đăng nhập (token + bộ nhớ tạm). */
export function clearClientState() {
  api.clearToken()
  clearLanguageCache()
}

export function AppLayout({ children }: { children: React.ReactNode }) {
  const navigate = useNavigate()
  const location = useLocation()
  const loggedIn = api.hasToken
  const [dueToday, setDueToday] = useState<number | null>(null)

  // Huy hiệu số bài ôn đến hạn: tải khi đổi trang hoặc khi trang Ôn tập báo vừa làm xong một bài. Lỗi → ẩn huy hiệu.
  useEffect(() => {
    if (!loggedIn) { setDueToday(null); return }
    let active = true
    const refresh = () => api.reviewSummary().then((s) => { if (active) setDueToday(s.due_today) }).catch(() => { if (active) setDueToday(null) })
    refresh()
    window.addEventListener('review-changed', refresh)
    return () => { active = false; window.removeEventListener('review-changed', refresh) }
  }, [loggedIn, location.pathname])

  function logout() {
    clearClientState()
    setDueToday(null)
    navigate('/login', { replace: true })
  }

  const badge = badgeText(dueToday)

  return (
    <div className="min-h-screen bg-[var(--base-page)] text-[var(--base-text)]">
      <a href="#main" className="sr-only focus:not-sr-only focus:absolute focus:left-3 focus:top-3 focus:z-50 focus:rounded-lg focus:bg-white focus:px-3 focus:py-2">Bỏ qua điều hướng</a>
      <header className="border-b border-[var(--base-border)] bg-white/90">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-2 px-3 py-3 sm:px-8">
          <Link to={loggedIn ? '/learn' : '/login'} className="flex min-h-11 items-center gap-3">
            <span className="grid size-10 place-items-center rounded-2xl bg-[var(--chat-soft)] text-[var(--chat-accent)]"><BookOpen size={20} aria-hidden="true" /></span>
            <span className="hidden min-[420px]:block"><strong className="block text-sm tracking-tight">Học cùng bạn</strong><span className="text-xs text-[var(--base-muted)]">AI Language Tutor</span></span>
          </Link>
          <nav aria-label="Điều hướng chính" className="flex items-center gap-0.5 text-sm sm:gap-1">
            {loggedIn ? <>
              {NAV.map(({ to, label, icon: Icon, feature }) => (
                <NavLink key={to} to={to} data-feature={feature} aria-label={to === '/review' && badge ? `${label} (${badge} bài đến hạn)` : label}
                  className={({ isActive }) => `nav-link relative min-h-11 min-w-11 justify-center ${isActive ? 'nav-link-active' : ''}`}>
                  <Icon size={17} aria-hidden="true" /><span className="hidden md:inline">{label}</span>
                  {to === '/review' && badge && (
                    <span aria-hidden="true" className="absolute -right-0.5 -top-0.5 grid min-w-5 place-items-center rounded-full bg-[var(--review-accent)] px-1 text-[11px] font-bold leading-5 text-white">{badge}</span>
                  )}
                </NavLink>
              ))}
              <button type="button" onClick={logout} aria-label="Đăng xuất" className="nav-link min-h-11 min-w-11 justify-center text-[var(--base-muted)] hover:text-[var(--base-text)]"><LogOut size={17} aria-hidden="true" /><span className="hidden lg:inline">Đăng xuất</span></button>
            </> : <>
              <NavLink to="/login" className={({ isActive }) => `nav-link min-h-11 ${isActive ? 'nav-link-active' : ''}`}>Đăng nhập</NavLink>
              <NavLink to="/register" className="inline-flex min-h-11 items-center rounded-full bg-[var(--chat-accent)] px-4 font-medium text-white transition hover:bg-[var(--chat-strong)]">Tạo tài khoản</NavLink>
            </>}
          </nav>
        </div>
      </header>
      <main id="main" className="mx-auto max-w-6xl px-4 py-8 sm:px-8 sm:py-12">{children}</main>
      <footer className="mx-auto max-w-6xl px-5 pb-8 text-xs text-[var(--base-muted)] sm:px-8">Một bước nhỏ mỗi ngày, tiến bộ theo cách của bạn.</footer>
    </div>
  )
}
