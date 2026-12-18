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
import { ExplorePage } from './pages/ExplorePage'
import { LearnEntry } from './pages/LearnEntry'
import { LessonPage } from './pages/LessonPage'
import { PackDetailPage, PackPrintPage, PacksListPage } from './pages/PacksPage'
import { PlacementPage } from './pages/PlacementPage'
import { PracticeSetPage } from './pages/PracticeSetPage'
import { PrivacyPage } from './pages/PrivacyPage'
import { ProfilePage } from './pages/ProfilePage'
import { ReviewPage } from './pages/ReviewPage'
import { WelcomePage } from './pages/WelcomePage'

// Tách chunk riêng cho trang đăng nhập/đăng ký để đo dung lượng và tải nhanh khi chưa đăng nhập.
const AuthPage = lazy(() => import('./pages/AuthPage').then((m) => ({ default: m.AuthPage })))
// Tuần 13 (sau đăng ký): Giáo viên ảo tách chunk riêng, chỉ tải khi mở /teacher.
const ExamsPage = lazy(() => import('./pages/ExamsPage').then((m) => ({ default: m.ExamsPage })))
const ExamAttemptPage = lazy(() => import('./pages/ExamAttemptPage').then((m) => ({ default: m.ExamAttemptPage })))
// Trang Từ vựng tách chunk riêng.
const VocabPage = lazy(() => import('./pages/VocabPage').then((m) => ({ default: m.VocabPage })))
const VocabSetPage = lazy(() => import('./pages/VocabSetPage').then((m) => ({ default: m.VocabSetPage })))
const VocabStudyPage = lazy(() => import('./pages/VocabStudyPage').then((m) => ({ default: m.VocabStudyPage })))
const TeacherPage = lazy(() => import('./pages/TeacherPage').then((m) => ({ default: m.TeacherPage })))

export default function App() {
  return <AppLayout><Routes>
    <Route path="/" element={<Navigate to={api.hasToken ? '/learn' : '/login'} replace />} />
    <Route path="/login" element={<Suspense fallback={null}><AuthPage defaultMode="login" /></Suspense>} />
    <Route path="/register" element={<Suspense fallback={null}><AuthPage defaultMode="register" /></Suspense>} />
    <Route path="/privacy" element={<PrivacyPage />} />
    <Route path="/profile" element={<ProtectedRoute><ProfilePage /></ProtectedRoute>} />
    <Route path="/welcome" element={<ProtectedRoute><WelcomePage /></ProtectedRoute>} />
    <Route path="/buddy" element={<ProtectedRoute><BuddyPickerPage /></ProtectedRoute>} />
    <Route path="/chat" element={<ProtectedRoute><ChatPage /></ProtectedRoute>} />
    <Route path="/placement" element={<ProtectedRoute><PlacementPage /></ProtectedRoute>} />
    <Route path="/learn" element={<ProtectedRoute><LearnEntry /></ProtectedRoute>} />
    <Route path="/lesson" element={<ProtectedRoute><LessonPage /></ProtectedRoute>} />
    <Route path="/explore" element={<ProtectedRoute><ExplorePage /></ProtectedRoute>} />
    <Route path="/practice" element={<ProtectedRoute><PracticeSetPage /></ProtectedRoute>} />
    <Route path="/review" element={<ProtectedRoute><ReviewPage /></ProtectedRoute>} />
    <Route path="/vocab" element={<ProtectedRoute><Suspense fallback={null}><VocabPage /></Suspense></ProtectedRoute>} />
    <Route path="/vocab/study" element={<ProtectedRoute><Suspense fallback={null}><VocabStudyPage /></Suspense></ProtectedRoute>} />
    <Route path="/vocab/sets/:setId" element={<ProtectedRoute><Suspense fallback={null}><VocabSetPage /></Suspense></ProtectedRoute>} />
    <Route path="/exams" element={<ProtectedRoute><Suspense fallback={null}><ExamsPage /></Suspense></ProtectedRoute>} />
    <Route path="/exams/:attemptId" element={<ProtectedRoute><Suspense fallback={null}><ExamAttemptPage /></Suspense></ProtectedRoute>} />
    <Route path="/packs" element={<ProtectedRoute><PacksListPage /></ProtectedRoute>} />
    <Route path="/packs/:packId" element={<ProtectedRoute><PackDetailPage /></ProtectedRoute>} />
    <Route path="/packs/:packId/print" element={<ProtectedRoute><PackPrintPage /></ProtectedRoute>} />
    <Route path="/dashboard" element={<ProtectedRoute><DashboardPage /></ProtectedRoute>} />
    <Route path="/errors" element={<ProtectedRoute><ErrorsPage /></ProtectedRoute>} />
    <Route path="/teacher" element={<ProtectedRoute><Suspense fallback={null}><TeacherPage /></Suspense></ProtectedRoute>} />
    <Route path="/account/delete" element={<ProtectedRoute><AccountDeletePage /></ProtectedRoute>} />
    <Route path="*" element={<Navigate to="/" replace />} />
  </Routes></AppLayout>
}
