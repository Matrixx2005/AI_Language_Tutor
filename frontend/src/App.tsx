import { lazy, Suspense } from 'react'
import { Navigate, Route, Routes } from 'react-router-dom'
import { api } from './api/client'
import { AppLayout } from './components/AppLayout'
import { ProtectedRoute } from './components/ProtectedRoute'
import { AccountDeletePage } from './pages/AccountDeletePage'
import { BuddyPickerPage } from './pages/BuddyPickerPage'
import { ChatPage } from './pages/ChatPage'
import { DashboardPage } from './pages/DashboardPage'
import { ErrorsPage } from './pages/ErrorsPage'
import { LearnPage } from './pages/LearnPage'
import { PackDetailPage, PackPrintPage, PacksListPage } from './pages/PacksPage'
import { PlacementPage } from './pages/PlacementPage'
import { PrivacyPage } from './pages/PrivacyPage'
import { ProfilePage } from './pages/ProfilePage'
import { ReviewPage } from './pages/ReviewPage'

// Tách chunk riêng cho trang đăng nhập/đăng ký để đo dung lượng và tải nhanh khi chưa đăng nhập.
const AuthPage = lazy(() => import('./pages/AuthPage').then((m) => ({ default: m.AuthPage })))
// /mascot-lab chỉ có trong bản dev (import.meta.env.DEV) — bản build không chứa trang này.
const MascotLabPage = import.meta.env.DEV ? lazy(() => import('./pages/MascotLabPage').then((m) => ({ default: m.MascotLabPage }))) : null

export default function App() {
  return <AppLayout><Routes>
    <Route path="/" element={<Navigate to={api.hasToken ? '/learn' : '/login'} replace />} />
    <Route path="/login" element={<Suspense fallback={null}><AuthPage defaultMode="login" /></Suspense>} />
    <Route path="/register" element={<Suspense fallback={null}><AuthPage defaultMode="register" /></Suspense>} />
    <Route path="/privacy" element={<PrivacyPage />} />
    <Route path="/profile" element={<ProtectedRoute><ProfilePage /></ProtectedRoute>} />
    <Route path="/buddy" element={<ProtectedRoute><BuddyPickerPage /></ProtectedRoute>} />
    <Route path="/chat" element={<ProtectedRoute><ChatPage /></ProtectedRoute>} />
    <Route path="/placement" element={<ProtectedRoute><PlacementPage /></ProtectedRoute>} />
    <Route path="/learn" element={<ProtectedRoute><LearnPage /></ProtectedRoute>} />
    <Route path="/review" element={<ProtectedRoute><ReviewPage /></ProtectedRoute>} />
    <Route path="/packs" element={<ProtectedRoute><PacksListPage /></ProtectedRoute>} />
    <Route path="/packs/:packId" element={<ProtectedRoute><PackDetailPage /></ProtectedRoute>} />
    <Route path="/packs/:packId/print" element={<ProtectedRoute><PackPrintPage /></ProtectedRoute>} />
    <Route path="/dashboard" element={<ProtectedRoute><DashboardPage /></ProtectedRoute>} />
    <Route path="/errors" element={<ProtectedRoute><ErrorsPage /></ProtectedRoute>} />
    <Route path="/account/delete" element={<ProtectedRoute><AccountDeletePage /></ProtectedRoute>} />
    {MascotLabPage && <Route path="/mascot-lab" element={<Suspense fallback={null}><MascotLabPage /></Suspense>} />}
    <Route path="*" element={<Navigate to="/" replace />} />
  </Routes></AppLayout>
}
