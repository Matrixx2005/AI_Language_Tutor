/**
 * Khung trang: thanh bên trái 240 px (≥ 1024 px) hoặc menu đáy nổi (< 1024 px), thanh trên tối giản,
 * cột phải tóm tắt (≥ 1100 px; trang Học có cột riêng). Chưa đăng nhập: đầu trang đơn giản (đăng nhập / tạo tài khoản).
 */
import { useEffect, useRef, useState, type MouseEvent } from 'react'
import { useLocation, useNavigate } from 'react-router-dom'
import { api } from '../api/client'
import { clearLanguageCache } from '../hooks/useLanguageInfo'
import { useLearnerStatus } from '../hooks/useLearnerStatus'
import { useMediaQuery } from '../hooks/useMediaQuery'
import { saveStoredBuddy } from '../lib/buddy'
import { exportFileName } from '../lib/exportData'
import { isReducedMotionPreferred } from '../lib/motion'
import { clearAllLessons } from '../lib/lessonSession'
import { NARROW_MAX_PX, RIGHT_RAIL_MIN_PX } from '../lib/nav'
import { readFlag, writeFlag } from '../lib/prefs'
import { RightRail, TopBar } from './nav/Bars'
import { BottomTabs, SideNav } from './nav/Navigation'
import { tr } from '../i18n.ts'

/** H1: "Bỏ qua điều hướng" — chuyển focus thật vào vùng nội dung (không chỉ đổi #hash trên địa chỉ). */
function focusMain(event: MouseEvent) {
  const main = document.getElementById('main')
  if (!main) return
  event.preventDefault()
  main.focus()
}

/** Xóa mọi trạng thái phía trình duyệt của phiên đăng nhập (token + bộ nhớ tạm). Tùy chọn giao diện được giữ. */
export function clearClientState() {
  api.clearToken()
  clearLanguageCache()
  clearAllLessons()
  delete document.documentElement.dataset.age
}

async function downloadMyData(): Promise<string> {
  const payload = await api.exportAccount()
  const blob = new Blob([JSON.stringify(payload, null, 2)], { type: 'application/json' })
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = exportFileName()
  a.click()
  setTimeout(() => URL.revokeObjectURL(url), 1000)
  return tr('Đã tạo tệp dữ liệu của bạn.')
}

/** Chuyển trang: nội dung mờ dần vào trong 200 ms, chỉ transform/opacity; không chạy khi giảm chuyển động. */
function usePageTransition(pathname: string) {
  const first = useRef(true)
  useEffect(() => {
    if (first.current) { first.current = false; return }
    if (isReducedMotionPreferred()) return
    document.getElementById('main')?.animate?.([{ opacity: 0, transform: 'translateY(8px)' }, { opacity: 1, transform: 'none' }], { duration: 200, easing: 'ease-out' })
  }, [pathname])
}

export function AppLayout({ children }: { children: React.ReactNode }) {
  const navigate = useNavigate()
  const location = useLocation()
  const loggedIn = api.hasToken
  const isChatRoute = location.pathname === '/chat'
  // Tuần 14: màn làm bài /lesson tập trung — không thanh dọc, thanh trên, thanh tab dưới hay cột phải.
  // Luyện đề: một lượt làm đề (/exams/<id>) cũng là "phòng thi" tập trung; danh sách đề /exams vẫn có khung thường.
  const isFocusRoute = location.pathname === '/lesson' || location.pathname === '/review/session' || /^\/exams\/[^/]+$/.test(location.pathname)
  // Trang Học, Ôn tập và Khám phá tự có cột phải riêng → không dùng cột chung (khỏi lặp nút "Ôn ngay").
  const showRail = !isChatRoute && !isFocusRoute && location.pathname !== '/learn' && location.pathname !== '/review' && location.pathname !== '/explore'
  const narrow = useMediaQuery(`(max-width: ${NARROW_MAX_PX}px)`)
  const wide = useMediaQuery(`(min-width: ${RIGHT_RAIL_MIN_PX}px)`)
  const status = useLearnerStatus(loggedIn, loggedIn && wide && showRail)
  usePageTransition(location.pathname)
  const [collapsed, setCollapsed] = useState(() => readFlag('navCollapsed'))
  const [notice, setNotice] = useState('')
  const [learnerName, setLearnerName] = useState('')

  useEffect(() => {
    if (!loggedIn) return
    let active = true
    Promise.resolve(api.getMyProfile?.()).then((p) => {
      if (!active || !p) return
      document.documentElement.dataset.age = p.age_group ?? ''  // CSS giảm hiệu ứng cho tài khoản trẻ em
      setLearnerName(p.display_name || p.email.split('@')[0] || '')
      if (p.buddy_kind && p.buddy_color) {
        saveStoredBuddy({ kind: p.buddy_kind, color: p.buddy_color, name: p.buddy_name })
      }
    }).catch(() => { /* bỏ qua nếu chưa tải được hồ sơ */ })
    return () => { active = false }
  }, [loggedIn])

  function toggleCollapsed() {
    setCollapsed((c) => { writeFlag('navCollapsed', !c); return !c })
  }

  async function onAction(id: 'export' | 'logout') {
    if (id === 'logout') {
      // Gửi lệnh đăng xuất TRƯỚC khi xóa cookie CSRF: nếu xóa trước, máy chủ trả 403 csrf_failed
      // và cookie phiên HttpOnly alt_session không bị xóa (phiên vẫn còn hiệu lực trên máy dùng chung).
      await api.logout?.()
      clearClientState()
      navigate('/login', { replace: true })
      return
    }
    setNotice(tr('Đang gom dữ liệu…'))
    try {
      setNotice(await downloadMyData())
    } catch {
      setNotice(tr('Chưa xuất được dữ liệu. Vui lòng thử lại.'))
    }
  }

  if (!loggedIn) {
    return (
      <div className="min-h-screen text-[var(--base-text)]">
        <a href="#main" onClick={focusMain} className="skip-link sr-only focus:not-sr-only">{tr('Chuyển tới nội dung chính')}</a>
        <div id="main" tabIndex={-1}>{children}</div>
      </div>
    )
  }

  if (isFocusRoute) {
    return (
      <div className="min-h-screen text-[var(--base-text)]">
        <main id="main" tabIndex={-1} className="min-w-0 px-4 py-4 sm:px-6">{children}</main>
      </div>
    )
  }

  return (
    <div className="min-h-screen text-[var(--base-text)]">
      <a href="#main" onClick={focusMain} className="skip-link sr-only focus:not-sr-only">{tr('Bỏ qua điều hướng')}</a>
      <div className={`app-shell ${narrow ? 'is-narrow' : ''}`}>
        {!narrow && <SideNav dueToday={status.dueToday} collapsed={collapsed} learnerName={learnerName} onToggle={toggleCollapsed} onAction={onAction} />}
        <div className="app-main">
          <TopBar status={status} narrow={narrow} onAction={onAction} />
          {notice && <p role="status" className="mx-4 mt-2 text-sm muted-text">{notice}</p>}
          <div className="app-content">
            <main id="main" tabIndex={-1} className="min-w-0 flex-1 px-4 py-6 sm:px-6 sm:py-8">{children}</main>
            {wide && showRail && <RightRail status={status} />}
          </div>
        </div>
      </div>
      {narrow && <BottomTabs dueToday={status.dueToday} />}
    </div>
  )
}
