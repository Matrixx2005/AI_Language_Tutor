import { Navigate, useLocation } from 'react-router-dom'
import { api } from '../api/client'
import { sanitizeRedirect } from '../lib/auth'

/** Chỉ hiển thị khi đã đăng nhập; chưa có phiên → về /login kèm đường dẫn nội bộ định vào. */
export function ProtectedRoute({ children }: { children: React.ReactNode }) {
  const location = useLocation()
  if (api.hasToken) return <>{children}</>
  const target = sanitizeRedirect(`${location.pathname}${location.search}`, '')
  const nextQuery = target && target !== '/learn' ? `?next=${encodeURIComponent(target)}` : ''
  return <Navigate to={`/login${nextQuery}`} replace />
}
