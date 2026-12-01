/**
 * Khung trang (Tuần 8 UI): banner demo, thanh dọc bên trái (rộng) hoặc thanh tab dưới đáy (< 768 px), thanh trên tối giản,
 * cột phải tóm tắt (≥ 1100 px). Chưa đăng nhập: đầu trang đơn giản (đăng nhập / tạo tài khoản).
 */
import { useState } from 'react'
import { BookOpen } from 'lucide-react'
import { Link, NavLink, useNavigate } from 'react-router-dom'
import { api } from '../api/client'
import { clearLanguageCache } from '../hooks/useLanguageInfo'
import { useLearnerStatus } from '../hooks/useLearnerStatus'
import { useMediaQuery } from '../hooks/useMediaQuery'
import { buildExport, exportFileName } from '../lib/exportData'
import { NARROW_MAX_PX, RIGHT_RAIL_MIN_PX } from '../lib/nav'
import { readFlag, writeFlag } from '../lib/prefs'
import { DemoBanner, RightRail, TopBar } from './nav/Bars'
import { BottomTabs, SideNav } from './nav/Navigation'

/** Xóa mọi trạng thái phía trình duyệt của phiên đăng nhập (token + bộ nhớ tạm). Tùy chọn giao diện được giữ. */
export function clearClientState() {
  api.clearToken()
  clearLanguageCache()
}

async function downloadMyData(): Promise<string> {
  const [profile, dashboard, exerciseHistory, errorSummary, sessions] = await Promise.all([
    api.getMyProfile(), api.dashboard(), api.exerciseHistory(), api.errorSummary(), api.listChatSessions(),
  ])
  const chats = await Promise.all(sessions.map(async (session) => ({ session, messages: await api.listChatMessages(session.session_id) })))
  const blob = new Blob([JSON.stringify(buildExport({ profile, dashboard, exerciseHistory, errorSummary, chats }), null, 2)], { type: 'application/json' })
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = exportFileName()
  a.click()
  setTimeout(() => URL.revokeObjectURL(url), 1000)
  return 'Đã tạo tệp dữ liệu của bạn.'
}

export function AppLayout({ children }: { children: React.ReactNode }) {
  const navigate = useNavigate()
  const loggedIn = api.hasToken
  const narrow = useMediaQuery(`(max-width: ${NARROW_MAX_PX}px)`)
  const wide = useMediaQuery(`(min-width: ${RIGHT_RAIL_MIN_PX}px)`)
  const status = useLearnerStatus(loggedIn, loggedIn && wide)
  const [collapsed, setCollapsed] = useState(() => readFlag('navCollapsed'))
  const [notice, setNotice] = useState('')

  function toggleCollapsed() {
    setCollapsed((c) => { writeFlag('navCollapsed', !c); return !c })
  }

  async function onAction(id: 'export' | 'logout') {
    if (id === 'logout') {
      clearClientState()
      navigate('/login', { replace: true })
      return
    }
    setNotice('Đang gom dữ liệu…')
    try {
      setNotice(await downloadMyData())
    } catch {
      setNotice('Chưa xuất được dữ liệu. Vui lòng thử lại.')
    }
  }

  if (!loggedIn) {
    return (
      <div className="min-h-screen bg-[var(--base-page)] text-[var(--base-text)]">
        <DemoBanner />
        <header className="border-b border-[var(--base-border)] bg-white">
          <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-2 px-4 py-3">
            <Link to="/login" className="flex min-h-12 items-center gap-3">
              <span className="grid size-10 place-items-center rounded-2xl bg-[var(--chat-soft)] text-[var(--chat-accent)]"><BookOpen size={20} aria-hidden="true" /></span>
              <strong className="text-base">Học cùng bạn</strong>
            </Link>
            <nav aria-label="Tài khoản" className="flex items-center gap-2 text-sm">
              <NavLink to="/login" className={({ isActive }) => `nav-link min-h-12 ${isActive ? 'nav-link-active' : ''}`}>Đăng nhập</NavLink>
              <NavLink to="/register" className="pill-button" data-feature="chat">Tạo tài khoản</NavLink>
            </nav>
          </div>
        </header>
        <main id="main" className="mx-auto max-w-6xl px-4 py-8 sm:px-8 sm:py-12">{children}</main>
      </div>
    )
  }

  return (
    <div className="min-h-screen bg-[var(--base-page)] text-[var(--base-text)]">
      <a href="#main" className="sr-only focus:not-sr-only focus:absolute focus:left-3 focus:top-3 focus:z-50 focus:rounded-lg focus:bg-white focus:px-3 focus:py-2">Bỏ qua điều hướng</a>
      <DemoBanner />
      <div className={`app-shell ${narrow ? 'is-narrow' : ''}`}>
        {!narrow && <SideNav dueToday={status.dueToday} collapsed={collapsed} onToggle={toggleCollapsed} onAction={onAction} />}
        <div className="app-main">
          <TopBar status={status} narrow={narrow} onAction={onAction} />
          {notice && <p role="status" className="mx-4 mt-2 text-sm muted-text">{notice}</p>}
          <div className="app-content">
            <main id="main" className="min-w-0 flex-1 px-4 py-6 sm:px-6 sm:py-8">{children}</main>
            {wide && <RightRail status={status} />}
          </div>
        </div>
      </div>
      {narrow && <BottomTabs dueToday={status.dueToday} />}
    </div>
  )
}
