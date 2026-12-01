import { lazy, Suspense } from 'react'
import { Navigate, Route, Routes } from 'react-router-dom'
import { api } from './api/client'
import { AppLayout } from './components/AppLayout'
import { ProtectedRoute } from './components/ProtectedRoute'
import { AccountDeletePage } from './pages/AccountDeletePage'
import { ChatPage } from './pages/ChatPage'
import { DashboardPage } from './pages/DashboardPage'
import { ErrorsPage } from './pages/ErrorsPage'
import { LearnPage } from './pages/LearnPage'
import { LoginPage } from './pages/LoginPage'
import { PlacementPage } from './pages/PlacementPage'
import { ProfilePage } from './pages/ProfilePage'
import { RegisterPage } from './pages/RegisterPage'
import { ReviewPage } from './pages/ReviewPage'

// /mascot-lab chỉ có trong bản dev (import.meta.env.DEV) — bản build không chứa trang này.
const MascotLabPage = import.meta.env.DEV ? lazy(() => import('./pages/MascotLabPage').then((m) => ({ default: m.MascotLabPage }))) : null

export default function App() {
  return <AppLayout><Routes>
    <Route path="/" element={<Navigate to={api.hasToken ? '/learn' : '/login'} replace />} />
    <Route path="/login" element={<LoginPage />} />
    <Route path="/register" element={<RegisterPage />} />
    <Route path="/profile" element={<ProtectedRoute><ProfilePage /></ProtectedRoute>} />
    <Route path="/chat" element={<ProtectedRoute><ChatPage /></ProtectedRoute>} />
    <Route path="/placement" element={<ProtectedRoute><PlacementPage /></ProtectedRoute>} />
    <Route path="/learn" element={<ProtectedRoute><LearnPage /></ProtectedRoute>} />
    <Route path="/review" element={<ProtectedRoute><ReviewPage /></ProtectedRoute>} />
    <Route path="/dashboard" element={<ProtectedRoute><DashboardPage /></ProtectedRoute>} />
    <Route path="/errors" element={<ProtectedRoute><ErrorsPage /></ProtectedRoute>} />
    <Route path="/account/delete" element={<ProtectedRoute><AccountDeletePage /></ProtectedRoute>} />
    {MascotLabPage && <Route path="/mascot-lab" element={<Suspense fallback={null}><MascotLabPage /></Suspense>} />}
    <Route path="*" element={<Navigate to="/" replace />} />
  </Routes></AppLayout>
}
